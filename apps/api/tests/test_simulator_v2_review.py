import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.schemas.simulator_v2 import SessionCreate
from app.services.simulator_v2_engine import initial_snapshot, report, advance, EvaluationError
from app.services.simulator_v2_review import ReviewDecision


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.snapshot=initial_snapshot(SessionCreate(idempotency_key="review-test"))
        self.snapshot["messages"].append({"id":"answer", "speaker":"student", "text":"相对增长20%，增加2个百分点"})
        self.snapshot["observations"]=[{"id":"observation", "criterion_id":"J-METRIC", "task_id":self.snapshot["task_id"],
            "level":1, "eligibility":"assisted_observation", "observation":"原判断", "limits":"本次任务", "evidence_refs":[{"source_id":"answer", "quote":"相对增长20%"}]}]
        report(self.snapshot,"结束")
        self.action={"type":"request_review", "observation_id":"observation", "text":"原文明确区分了百分点，请复核。"}

    def test_revised_report_keeps_versions_and_assistance(self):
        decision=ReviewDecision(outcome="revised",level=3,explanation="原文区分了相对与绝对变化",evidence=[{"source_id":"answer","quote":"相对增长20%，增加2个百分点"}],limits="仅本次辅助表现")
        with patch("app.services.simulator_v2_engine.structured_call",return_value=decision):
            revised,_=advance(self.snapshot,self.action)
        self.assertEqual(revised["report"]["version"],2)
        self.assertEqual(revised["report"]["supersedes_id"],self.snapshot["report"]["id"])
        self.assertEqual(revised["report_versions"][0]["observations"][0]["level"],1)
        self.assertEqual(revised["observations"][0]["eligibility"],"assisted_observation")
        self.assertIsNone(revised["report"]["criteria"][0]["independent_level"])
        self.assertEqual(revised["report"]["criteria"][0]["assisted_level"],3)
        self.assertEqual(self.snapshot["observations"][0]["level"],1)

    def test_unresolved_does_not_keep_an_effective_level(self):
        with patch("app.services.simulator_v2_engine.structured_call",return_value=ReviewDecision(outcome="unresolved",level=None,explanation="原依据不足",limits="需要新任务")):
            revised,_=advance(self.snapshot,self.action)
        self.assertTrue(revised["report"]["review_required"])
        self.assertIsNone(revised["report"]["criteria"][0]["assisted_level"])
        self.assertEqual(revised["reviews"][0]["outcome"],"unresolved")

    def test_appeal_or_other_task_cannot_be_used_as_new_evidence(self):
        self.snapshot["messages"].append({"id":"other-task", "speaker":"student", "text":"我会做"})
        def invalid(output_type,instructions,context,usage):
            self.assertNotIn("other-task",context["valid_original_sources"])
            return ReviewDecision(outcome="revised",level=3,explanation="错误提升",evidence=[{"source_id":"other-task","quote":"我会做"}],limits="测试")
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=invalid),self.assertRaises(ValueError):
            advance(self.snapshot,self.action)

    def test_stale_observation_cannot_be_confirmed(self):
        self.snapshot["observations"][0]["review_required"]=True
        with patch("app.services.simulator_v2_engine.structured_call",return_value=ReviewDecision(outcome="confirmed",level=1,explanation="维持",limits="测试")),self.assertRaises(EvaluationError):
            advance(self.snapshot,self.action)

    def test_claim_dispute_revises_support_without_creating_ability_score(self):
        self.snapshot["claims"]=[{"id":"claim", "task_id":self.snapshot["task_id"],"statement":"增长由本人造成", "support_status":"supported",
                                  "evidence_refs":[{"source_id":"answer","quote":"相对增长20%"}]}]
        self.action["observation_id"]="claim"
        result=ReviewDecision(outcome="revised",level=None,support_status="unverifiable",explanation="数值变化不证明个人归因",limits="仅支持数值",evidence=[{"source_id":"answer","quote":"相对增长20%"}])
        with patch("app.services.simulator_v2_engine.structured_call",return_value=result):
            revised,_=advance(self.snapshot,self.action)
        self.assertEqual(revised["claims"][0]["support_status"],"unverifiable")
        self.assertEqual(revised["observations"],self.snapshot["observations"])
