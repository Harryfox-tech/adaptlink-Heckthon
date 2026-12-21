import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.deps.student_auth import require_student
from app.api.routes import simulations as routes
from app.schemas.auth import AuthUser
from app.schemas.common import SimulationMessage
from app.schemas.simulations import SimulationAggregate, SimulationStartRequest
from app.services import memory_service, simulation_agent_service, simulation_agent_tools, simulation_service
from app.services.simulation_agent_tools import new_episode_state, state_to_simulation_episode
from app.services.simulation_provenance import Provenance, current_actor, synthetic_simulation


class SimulationIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.app.include_router(routes.router, prefix="/simulations")
        self.user = AuthUser(id="owner", role="student", email="a@example.test", display_name="A")
        self.app.dependency_overrides[require_student] = lambda: self.user
        self.client = TestClient(self.app)
        self.state = new_episode_state("owner", "job", "项目答辩", "test")
        self.episode = state_to_simulation_episode(self.state)
        self.row = {"episode_id": self.episode.episode_id, "student_id": "owner", "agent_type": "storyline", "state": self.state}

    def requests(self):
        eid = self.episode.episode_id
        return [
            ("GET", f"/episode/{eid}", None),
            ("POST", f"/episode/{eid}/action", {"choice": "回答"}),
            ("POST", f"/episode/{eid}/talk", {"message": "请解释"}),
            ("POST", "/agent/act", {"episode_id": eid, "choice": "回答"}),
            ("POST", "/agent/act/stream", {"episode_id": eid, "choice": "回答"}),
            ("GET", f"/agent-state/{eid}", None),
            ("DELETE", f"/agent-state/{eid}", None),
        ]

    def test_story_generation_accepts_string_choices_and_models_with_text_objects(self):
        original_choices = ["先了解组员的顾虑", "对齐任务分工"]
        model_output = {
            "title": "小组合作出现分歧",
            "description": "组员对交付顺序有不同看法。",
            "opening_line": "你会如何推动大家达成共识？",
            "choices": original_choices,
        }
        request = {"student_id": "owner", "simulation_type": "growth", "target": "练习协调分歧"}
        using_objects = [{"id": code, "text": title} for code, title in zip("AB", original_choices)]

        with patch.object(simulation_agent_service, "_retrieve_memories"), patch.object(
            simulation_agent_service, "_persist_state"
        ) as save, patch.object(simulation_agent_service, "get_langgraph_checkpointer") as checkpoints, patch.object(
            simulation_agent_tools, "should_try_real_llm", return_value=True
        ), patch.object(simulation_agent_tools, "llm_generate_json") as generate:
            generate.side_effect = [
                (model_output, None),
                ({**model_output, "choices": using_objects}, None),
            ]
            for _ in range(2):
                res = self.client.post("/simulations/agent/start/stream", json=request)
                self.assertEqual(res.status_code, 200)
                lines = res.text.splitlines()
                result = json.loads(lines[lines.index("event: result") + 1].removeprefix("data: "))
                self.assertEqual(result["engine"], "openai")
                self.assertEqual(result["episode"]["currentEvent"]["choices"], original_choices)
                self.assertEqual(result["episode"]["currentEvent"]["openingLine"], model_output["opening_line"])
                self.assertEqual(save.call_args.args[0]["currentEvent"]["choices"], original_choices)
            self.assertEqual(generate.call_count, 2)
            checkpoints.assert_not_called()

        previous_state = {
            **self.state,
            "currentEvent": {"title": model_output["title"], "choices": using_objects},
        }
        self.assertEqual(state_to_simulation_episode(previous_state).current_event.choices, original_choices)

    def test_story_stream_reports_failures_after_streaming_starts(self):
        def broken(*args):
            yield 'event: trace\ndata: {"line":"preparing"}\n\n'
            raise RuntimeError("internal model credentials or DB details")

        for action, body in (
            ("start", {"student_id": "owner", "simulation_type": "growth", "target": "解决小组分歧"}),
            ("act", {"episode_id": self.episode.episode_id, "choice": "先了解原因"}),
        ):
            with self.subTest(action=action), patch.object(routes, "load_agent_state", return_value=self.row), patch.object(
                routes, f"run_agent_{action}_stream", side_effect=broken
            ), self.assertLogs(routes.logger, level="ERROR"):
                res = self.client.post(f"/simulations/agent/{action}/stream", json=body)
                self.assertEqual(res.status_code, 200)
                self.assertEqual(res.headers["X-Accel-Buffering"], "no")
                self.assertIn("event: trace", res.text)
                self.assertIn("event: error", res.text)
                self.assertIn("稍后重试", res.text)
                self.assertNotIn("internal model credentials", res.text)

    def test_foreign_and_unknown_objects_are_hidden_before_side_effects(self):
        self.user = self.user.model_copy(update={"id": "other"})
        with patch.object(routes, "load_agent_state", return_value=self.row), patch.object(routes, "get_episode", return_value=self.episode), patch.object(routes, "run_agent_act") as act, patch.object(routes, "talk_episode") as talk, patch.object(routes, "delete_agent_state") as delete:
            for method, path, body in self.requests():
                with self.subTest(path=path):
                    self.assertEqual(self.client.request(method, "/simulations"+path, json=body).status_code, 404)
            act.assert_not_called()
            talk.assert_not_called()
            delete.assert_not_called()

    def test_legacy_episode_also_requires_ownership(self):
        self.user = self.user.model_copy(update={"id": "other"})
        with patch.object(routes, "load_agent_state", return_value=None), patch.object(routes, "get_episode", return_value=self.episode):
            for method, path, body in self.requests()[:3]:
                self.assertEqual(self.client.request(method, "/simulations"+path, json=body).status_code, 404)

    def test_conflicting_embedded_owner_is_not_trusted(self):
        self.row["state"]={**self.state,"studentId":"other"}
        with patch.object(routes,"load_agent_state",return_value=self.row),patch.object(routes,"run_agent_act") as act:
            for method,path,body in self.requests():
                self.assertEqual(self.client.request(method,"/simulations"+path,json=body).status_code,404)
            act.assert_not_called()

    def test_owner_can_read_but_cannot_replace_server_state(self):
        with patch.object(routes, "load_agent_state", return_value=self.row), patch.object(routes, "save_agent_state") as save, patch.object(routes, "persist_agent_episode") as persist:
            self.assertEqual(self.client.get('/simulations/agent-state/'+self.episode.episode_id).status_code, 200)
            self.assertEqual(self.client.put('/simulations/agent-state', json={"episode_id": self.episode.episode_id, "student_id": "owner", "state": {"score":100}}).status_code, 409)
            self.assertEqual(self.client.post('/simulations/episode/persist', json={"episode":self.episode.model_dump()}).status_code, 409)
            save.assert_not_called()
            persist.assert_not_called()

    def test_missing_auth_is_rejected(self):
        self.app.dependency_overrides.clear()
        with patch("app.services.auth_service.require_user", side_effect=ValueError("登录已失效")):
            for method, path, body in self.requests():
                self.assertEqual(self.client.request(method, '/simulations'+path, json=body).status_code, 401)

    def test_unavailable_model_creates_no_score_or_record(self):
        request = SimulationStartRequest(student_id="owner", simulation_type="job", scene="测试",
                                         messages=[SimulationMessage(role="user", content="回答")])
        with patch.object(simulation_service, "should_try_real_llm", return_value=False), patch.object(simulation_service.simulation_persistence_service, "save_simulation") as save:
            with self.assertRaises(simulation_service.SimulationEvaluationUnavailable):
                simulation_service.run_simulation_and_persist(request)
            save.assert_not_called()

    def test_synthetic_real_model_results_never_persist(self):
        request = SimulationStartRequest(student_id="owner", simulation_type="job", scene="测试",
                                         messages=[SimulationMessage(role="user", content="回答")])
        aggregate = SimulationAggregate(session_id="fixture", simulation_type="job", overall_score=70, summary="测试",
                                        recommendations=[], ability_scores=[], agent_reviews=[])
        with synthetic_simulation(), patch.object(simulation_service, "should_try_real_llm", return_value=True), patch.object(simulation_service, "run_llm_simulation", return_value=(aggregate, None)), patch.object(simulation_service.simulation_persistence_service, "save_simulation") as save:
            result, _, _ = simulation_service.run_simulation_and_persist(request)
            self.assertEqual(result.result_origin, "synthetic")
            save.assert_not_called()
        self.assertEqual(current_actor(), "human")

    def test_missing_database_does_not_invent_student_memories(self):
        with patch.object(memory_service, "get_psycopg_conninfo", return_value=None):
            self.assertEqual(memory_service.retrieve_relevant_memories("owner"), [])
            self.assertEqual(memory_service.list_memories("owner"), [])

    def test_provenance_eligibility_is_conservative(self):
        self.assertEqual(Provenance().eligibility, "legacy_only")
        real = Provenance(engine_origin="real", protocol_version="v2")
        self.assertEqual(real.eligibility, "independent_observation")
        self.assertEqual(real.model_copy(update={"assistance":"hint"}).eligibility, "assisted_observation")
        self.assertEqual(real.model_copy(update={"actor_origin":"agent"}).eligibility, "synthetic_only")


if __name__ == "__main__":
    unittest.main()
