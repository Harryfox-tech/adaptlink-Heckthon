"""Fixtures are test-only. No student data or model provider is required."""
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.types.json import Jsonb

from app.api.deps.student_auth import require_student
from app.api.routes import growth as notes, simulator_v2
from app.schemas.auth import AuthUser
from app.schemas.career_card import CareerCard, TrainingEvidence
from app.services import career_card_service as cards
from app.services.growth_model import growth, recommend, rps
from app.services.simulator_v2_migrations import migrate
from app.services.simulator_v2_repository import SessionRepository

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def row(day, level=2, assisted=False, task=None):
    material = task or f"test {day}"
    return {
        "session_id": str(day), "protocol_version": "v2", "status": "completed",
        "scenario_id": "job-project-defense", "task_id": "t", "material": material,
        "title": "test", "report": {
            "id": f"report{day}", "rubric_version": "v1", "version": 1,
            "created_at": (NOW + timedelta(days=day)).isoformat(), "next_steps": [], "limits": "",
            "criteria": [{"criterion_id": "J-METRIC", "label": "指标推理", "independent_level": level,
                          "observation_ids": ["o"]}]},
        "observations": [{"criterion_id": "J-METRIC", "task_id": "t", "id": "o", "level": level,
                          "evidence_refs": [{"source_id": "student"}],
                          "eligibility": "assisted_observation" if assisted else "independent_observation",
                          "provenance": {"actor_origin": "human", "protocol_version": "v2",
                                         "engine_origin": "real", "assistance": "hint" if assisted else "none"}}],
    }


def tracks(*rows):
    return growth(rows, NOW)["tracks"]


class ModelTests(unittest.TestCase):
    def test_no_invented_grades(self):
        self.assertEqual(tracks(), [])
        for field, value in [("engine_origin", "mock"), ("actor_origin", "agent"),
                             ("assistance", "hint"), ("protocol_version", "legacy")]:
            invalid = row(0)
            invalid["observations"][0]["provenance"][field] = value
            self.assertFalse(tracks(invalid))
        invalid = row(0)
        invalid["report"]["review_required"] = True
        self.assertFalse(tracks(invalid, row(1), row(0, None)))
        self.assertIsNone(tracks(row(0, 3, True))[0]["estimate"])

    def test_repeat_assistance_and_scope(self):
        initial = row(-4, 2, task="Case A")
        repeat = row(-2, 3, task="case  a")
        t = tracks(repeat, initial, row(0, 3, True))[0]
        self.assertEqual((t["independent"], t["repeated"], t["assisted"]), (1, 1, 1))
        self.assertEqual(t["estimate"], tracks(initial)[0]["estimate"])
        repeat["difficulty"] = "stretch"
        self.assertEqual(len(tracks(initial, repeat)), 2)
        initial["report"]["rubric_version"] = "v2"
        self.assertEqual(len(tracks(initial, row(-1))), 2)

    def test_sequential_update_order_and_uncertainty(self):
        good = [row(-i, 3) for i in range(7)]
        est = tracks(*good)[0]["estimate"]
        self.assertEqual(est, tracks(*reversed(good))[0]["estimate"])
        self.assertAlmostEqual(sum(est["forecast"]), 1, places=4)
        self.assertGreater(est["mean"], tracks(row(0, 1))[0]["estimate"]["mean"])
        self.assertLess(np.ptp(est["interval"]), np.ptp(tracks(row(0, 3))[0]["estimate"]["interval"]))
        self.assertGreater(est["mean"], tracks(*[row(-i-800, 3) for i in range(7)])[0]["estimate"]["mean"])
        self.assertGreater(np.ptp(est["time_weights"]), 0)
        self.assertEqual(est["replay"]["n"], 6)
        self.assertGreater(est["information_bits"], 0)

    def test_future_label_cannot_train_its_own_forecast(self):
        prior = tracks(row(-1, 1))[0]["estimate"]
        for level in (1, 2, 3):
            replay = tracks(row(-1, 1), row(0, level))[0]["estimate"]["replay"]
            self.assertAlmostEqual(replay["rps"], rps(np.array(prior["forecast"]), level), places=4)
        corrected = row(-1)
        corrected["report"]["version"] = 2
        self.assertIsNone(tracks(corrected, row(0))[0]["estimate"]["replay"])

    def test_temporal_benchmark_deduplicates_and_clusters_by_student(self):
        from scripts.evaluate_growth import evaluate, Observation
        dataset = [Observation(learner=f"{owner:032x}", track=f"{track:032x}", task=f"{i:032x}",
                               at=NOW + timedelta(days=i-3), level=2)
                   for owner in range(30) for track in (1, 2) for i in range(5)]
        result = evaluate(dataset + dataset, NOW)
        self.assertEqual(result["eligible_students"], 30)
        self.assertEqual(result["eligible_tracks"], 60)
        self.assertEqual(result["status"], "inconclusive")
        self.assertEqual(result["rps"]["last"], 0)
        self.assertEqual(evaluate(dataset, NOW-timedelta(days=1))["status"], "insufficient_data")
        self.assertEqual(evaluate(dataset[:10], NOW)["status"], "descriptive_only")

    def test_custom_retest_preserves_constraints(self):
        from app.schemas.simulator_v2 import SessionCreate
        from app.services.simulator_v2_engine import initial_snapshot
        request = SessionCreate(scenario_id="custom-challenge", goal="test", source_session_id="parent",
                                idempotency_key="custom-retest", mode="diagnosis",
                                custom_training={"focus":["C-PLAN"], "constraints":"x"*1000})
        snapshot = initial_snapshot(request)
        self.assertIn("x"*1000, snapshot["material"])
        self.assertIn("复测条件", snapshot["material"])
        self.assertEqual(snapshot["materials"][0]["text"], snapshot["material"])

    def test_missing_independent_observation_has_priority(self):
        other = row(-1, 3, True)
        other["difficulty"] = "stretch"
        first = tracks(other, row(0))[0]
        self.assertIsNone(first["estimate"])
        self.assertIn("source=-1", recommend(first)["url"])


@unittest.skipUnless(os.getenv("SIMULATOR_V2_TEST_DB") == "1", "isolated PostgreSQL only")
class StorageTests(unittest.TestCase):
    def setUp(self):
        from isolated_database import require_isolated_conninfo
        self.store = SessionRepository(require_isolated_conninfo(os.environ["DATABASE_URL"]),
                                       "growth_test_" + uuid4().hex)
        with self.store.connection() as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.store.schema)))
            migrate(conn)
            migrate(conn)
        for module in (notes, cards, simulator_v2):
            mock = patch.object(module, "repository", self.store)
            mock.start()
            self.addCleanup(mock.stop)
        app = FastAPI()
        app.include_router(notes.router, prefix="/notes")
        app.include_router(simulator_v2.router, prefix="/v2")
        app.dependency_overrides[simulator_v2.enabled] = lambda: None
        app.dependency_overrides[require_student] = lambda: AuthUser(
            id=self.owner, role="student", email="local@test.invalid", display_name="test")
        self.owner = "one"
        self.client = TestClient(app)

    def tearDown(self):
        with self.store.connection() as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(self.store.schema)))
        self.store.close()

    def test_consent_isolation_and_stale_writes(self):
        url = "/notes/" + str(uuid4())
        data = {"body": "private", "revision": 0}
        self.assertEqual(self.client.put(url, json=data).status_code, 200)
        self.assertFalse(self.client.get("/notes/agent").json()["items"])
        self.assertEqual(self.client.put(url, json=data).status_code, 409)
        data.update(revision=1, agent_visible=True)
        self.assertEqual(self.client.put(url, json=data).status_code, 200)
        self.assertEqual(self.client.get("/notes/agent").json()["items"][0]["body"], "private")
        self.owner = "two"
        self.assertFalse(self.client.get("/notes").json()["items"])
        self.assertEqual(self.client.get("/notes", headers={"X-AdaptLink-Account":"one"}).status_code, 409)
        self.assertEqual(self.client.delete(url+"?revision=2").status_code, 409)
        self.owner = "one"
        data.update(revision=2, agent_visible=False)
        self.assertEqual(self.client.put(url, json=data).status_code, 200)
        self.assertFalse(self.client.get("/notes/agent").json()["items"])
        self.assertEqual(self.client.delete(url+"?revision=3").status_code, 200)
        self.assertFalse(self.client.get("/notes").json()["items"])

    def test_second_planning_retest_changes_task_but_preserves_hours(self):
        from app.services.simulator_v2_engine import initial_snapshot
        from app.schemas.simulator_v2 import SessionCreate
        request = SessionCreate(scenario_id="academic-team-plan", source_session_id="base",
                                idempotency_key="planning-variant")
        previous = {**initial_snapshot(request), "session_id":"base", "status":"completed",
                    "report":row(-1)["report"]}
        with patch.object(self.store, "get", return_value=previous):
            result = self.client.post("/v2/sessions", json=request.model_dump()).json()
        self.assertTrue(result["material"].startswith(previous["material"]))
        self.assertIn("复测条件", result["material"])
        self.assertEqual(result["assistance"], "none")

    def test_live_records_only(self):
        with self.store.connection() as conn:
            conn.execute("""INSERT INTO sim_v2_sessions(id,owner_student_id,create_key,create_hash,
                state_version,status,snapshot) VALUES ('id','one','key','hash',1,'completed',%s)""",
                (Jsonb(row(-10)),))
        result = self.client.get("/v2/context").json()
        entry = result["growth"]["tracks"][0]["estimate"]["timeline"][0]
        self.assertIn("source=id", result["next_task"]["url"])
        forged = CareerCard(training_evidence=[TrainingEvidence(key=entry["key"], label="fake",
                            date="fake", level=3, difficulty="fake")])
        with patch.object(cards,"get_settings") as settings:
            settings.return_value.simulator_v2_enabled = True
            real = cards.resolve_training("one", forged, saving=True).training_evidence[0]
            self.assertEqual((real.label,real.level), ("指标推理",2))
            with self.assertRaises(ValueError):
                cards.resolve_training("two", forged, saving=True)
            with self.store.connection() as conn:
                conn.execute("""UPDATE sim_v2_sessions SET snapshot=jsonb_set(snapshot,
                    '{report,review_required}', 'true')""")
            self.assertFalse(cards.resolve_training("one", forged).training_evidence)
            self.assertFalse(self.client.get("/v2/context").json()["growth"]["tracks"])
