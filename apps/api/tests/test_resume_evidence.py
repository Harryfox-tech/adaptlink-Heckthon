import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.schemas.resume_optimizer import ResumeOptimizeRequest
from app.services.resume_evidence_service import propose_resume, ResumeProposal, ResumeReview
from app.services.resume_optimizer_service import optimize_resume
from app.services.resume_optimizer_agent_service import optimize_resume_with_agent, optimize_resume_agent_stream
from app.services.simulator_v2_engine import EvaluationError


class ResumeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.request=ResumeOptimizeRequest(student_id="owner",original_resume="团队完成了问卷收集，我负责整理数据。",target_job="数据分析实习")
        self.proposal=ResumeProposal(edits=[{"before":self.request.original_resume,"after":"负责整理团队问卷收集的数据。","reason":"先说明本人职责"}],questions=["能否提供数据整理成果或样例？"])

    def fake(self,kind,*args):
        if kind is ResumeProposal:return self.proposal
        return ResumeReview(verdicts=[{"edit_index":0,"supported":True,"reason":"保留个人与团队的职责边界"}])

    def test_both_entry_points_return_unapplied_source_linked_draft_without_autoplay(self):
        with patch("app.services.resume_evidence_service.structured_call",side_effect=self.fake),patch("app.services.simulation_auto_run_service.run_auto_simulation") as simulate:
            for entry in [optimize_resume,optimize_resume_with_agent]:
                result=entry(self.request)
                self.assertEqual(result.optimized_resume,self.request.original_resume)
                self.assertEqual(result.proposed_resume,self.proposal.edits[0].after)
                self.assertIsNone(result.final_score)
                self.assertTrue(result.requires_confirmation)
                self.assertEqual(result.evidence_changes[0]["before"],self.request.original_resume)
            simulate.assert_not_called()

    def test_new_numeric_claim_is_rejected_before_review(self):
        self.proposal.edits[0].after="负责整理300份问卷数据。"
        with patch("app.services.resume_evidence_service.structured_call",return_value=self.proposal) as call,self.assertRaises(EvaluationError):
            propose_resume(self.request)
        self.assertEqual(call.call_count,1)

    def test_reviewer_rejects_expanded_personal_contribution(self):
        self.proposal.edits[0].after="独立完成全部问卷收集与分析。"
        with patch("app.services.resume_evidence_service.structured_call",side_effect=[self.proposal,ResumeReview(verdicts=[{"edit_index":0,"supported":False,"reason":"扩大了个人贡献"}])]):
            result=propose_resume(self.request)
        self.assertEqual(result.proposed_resume,self.request.original_resume)
        self.assertEqual(result.evidence_changes,[])
        self.assertIn("待补证：扩大了个人贡献",result.suggested_resume_modifications)

    def test_invented_source_and_duplicate_review_fail_closed(self):
        self.proposal.edits[0].before="不存在的原文"
        with patch("app.services.resume_evidence_service.structured_call",return_value=self.proposal),self.assertRaises(EvaluationError):propose_resume(self.request)
        self.proposal.edits[0].before=self.request.original_resume
        with patch("app.services.resume_evidence_service.structured_call",side_effect=[self.proposal,ResumeReview(verdicts=[])]),self.assertRaises(EvaluationError):propose_resume(self.request)

    def test_stream_failure_has_no_fake_result_or_raw_exception(self):
        with patch("app.services.resume_optimizer_agent_service.propose_resume",side_effect=RuntimeError("private-detail")):
            data="".join(optimize_resume_agent_stream(self.request))
        self.assertIn("event: error",data)
        self.assertNotIn("event: result",data)
        self.assertNotIn("private-detail",data)


if __name__=="__main__":unittest.main()
