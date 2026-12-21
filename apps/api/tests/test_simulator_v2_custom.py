import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pydantic import ValidationError
from app.schemas.simulator_v2 import SessionCreate, Evaluation, Plan, EvaluationAudit
from app.services.simulator_v2_engine import initial_snapshot, advance
from app.services.simulator_v2_context import learning_context
from app.services.simulator_v2_repository import SessionRepository


class CustomTrainingTests(unittest.TestCase):
    def request(self, **patches):
        return SessionCreate.model_validate({"scenario_id":"custom-challenge", "goal":"回应项目贡献方面的追问", "idempotency_key":"custom-qa-key",
            "custom_training":{"title":"岗位准备", "brief":"申请运营岗位", "material":"我修改了表单，未做随机实验", "constraints":"不能停止业务", "audience":"项目面试官", "focus":["C-EVIDENCE","C-COMM"], "format":"dialogue", "difficulty":"stretch", "action_limit":4}, **patches})

    def test_task_really_uses_goal_material_audience_focus_and_budget(self):
        snapshot=initial_snapshot(self.request())
        self.assertEqual(snapshot["npc_role"], "项目面试官")
        self.assertEqual(snapshot["action_limit"], 4)
        self.assertEqual(set(snapshot["criteria"]), {"C-EVIDENCE","C-COMM"})
        self.assertIn("不能停止业务", snapshot["material"])
        self.assertIn("未做随机实验", snapshot["material"])
        self.assertIn("开场", snapshot["messages"][0]["text"])
        self.assertIn("两种可行", snapshot["messages"][0]["text"])

    def test_contract_rejects_unbounded_or_ignored_customization(self):
        base=self.request().model_dump()
        for value in [{**base,"goal":" "}, {**base,"custom_training":None}, {**base,"scenario_id":"job-project-defense"},
                      {**base,"custom_training":{**base["custom_training"],"focus":["C-PLAN","C-PLAN"]}},
                      {**base,"custom_training":{**base["custom_training"],"action_limit":99}},
                      {**base,"custom_training":{**base["custom_training"],"focus":["invented"]}}]:
            with self.assertRaises(ValidationError):SessionCreate.model_validate(value)

    def test_custom_evaluation_does_not_inherit_teaching_calculations(self):
        snapshot=initial_snapshot(self.request())
        def fake(kind,instructions,context,usage):
            if kind is Evaluation:
                self.assertIsNone(context["reference_check"])
                return Evaluation.model_validate({"observations":[{"criterion_id":"C-COMM","level":2,"observation":"向面试官说明贡献与未知", "evidence":[{"source_id":context["latest_message_id"],"quote":"我会提供配置记录"}]}]})
            return Plan(next_action="summarize",criterion_id="C-COMM",reason_summary="已观察",reply="先整理这次表现")
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=fake):
            result,status=advance(snapshot,{"type":"submit_answer","text":"我会提供配置记录"})
        self.assertEqual(result["checks"],[])
        self.assertEqual(result["report"]["criteria"][1]["independent_level"],2)
        self.assertIn("未经外部真实性认证",result["report"]["limits"])

    def test_transfer_preserves_user_material_and_resets_assistance(self):
        snapshot=initial_snapshot(self.request());snapshot["assistance"]="hint"
        result,status=advance(snapshot,{"type":"transfer_retest"})
        self.assertIn("未做随机实验",result["material"])
        self.assertIn("合成练习条件",result["material"])
        self.assertEqual(result["assistance"],"none")
        self.assertNotEqual(result["task_id"],snapshot["task_id"])
        self.assertEqual(result["custom_training"],snapshot["custom_training"])

    def test_diagnosis_hides_observations_and_context_retains_custom_contract(self):
        from app.api.routes.simulator_v2 import public_session
        snapshot=initial_snapshot(self.request(mode="diagnosis"))
        snapshot["observations"]=[{"id":"o","criterion_id":"C-COMM","eligibility":"independent_observation","level":2}]
        self.assertEqual(public_session(snapshot)["observations"],[])
        from app.services.simulator_v2_engine import report
        report(snapshot,"结束");snapshot.update(session_id="own",status="inconclusive")
        context=learning_context([snapshot])
        self.assertEqual(context["reports"][0]["custom_training"],snapshot["custom_training"])
        self.assertIn("custom-challenge",context["next_task"]["url"])

if __name__=="__main__":unittest.main()
