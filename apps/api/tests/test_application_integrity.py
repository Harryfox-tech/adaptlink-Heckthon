import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services import application_service as service
from app.schemas.students import AssessmentGenerateRequest, AssessmentSubmitRequest, ApplicationSubmitRequest, ResumeAnalysisRequest


class ApplicationIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.profile={key:"合成测试" for key in ["target_role","business_focus","personal_edge","challenge_boundary","success_signal"]}
        self.owner="application-integrity-test"

    def tearDown(self):
        service.APPLICATION_PACKAGE_STORE.pop(self.owner,None)
        for analysis in service.RESUME_ANALYSIS_STORE.pop(self.owner,[]):
            service.RESUME_SOURCE_STORE.pop(analysis.analysis_id,None)
        for key,value in list(service.ASSESSMENT_STORE.items()):
            if value.student_id==self.owner:service.ASSESSMENT_STORE.pop(key,None)

    def test_answer_length_does_not_create_capability_score(self):
        assessment=service.generate_assessment(self.owner,AssessmentGenerateRequest(target_job="分析实习",target_profile=self.profile))
        for answer in ["不会","很多文字"*1000]:
            payload=AssessmentSubmitRequest(assessment_id=assessment.assessment_id,target_job="分析实习",target_profile=self.profile,answers=[{"question_id":"one","answer":answer}])
            with patch.object(service,"_save_assessment"):
                result=service.submit_assessment(self.owner,payload)
            self.assertIsNone(result.overall_score)
            self.assertEqual(result.dimensions,[])
            self.assertFalse(result.capability_eligible)
        with self.assertRaises(ValueError):service.submit_assessment("other",payload)

    def test_application_does_not_publish_client_scores_or_private_training_history(self):
        payload=ApplicationSubmitRequest.model_validate({
            "job_id":"qa-job","job_title":"分析实习","company":"QA","resume_name":"qa.txt","resume_text":"合成简历",
            "target_job":"分析实习","target_profile":self.profile,
            "resume_analysis":{"analysis_id":"qa-analysis","student_id":self.owner,"resume_name":"qa.txt","target_job":"分析实习",
                "extracted":{"candidate_name":"QA","education":[],"skills":[],"projects":[],"internship_experience":[]},
                "analysis":{"fit_score":50,"fit_summary":"材料相关性参考","highlights":[],"risks":[],"suggestions":[]},"created_at":"2026-09-27"},
            "assessment_result":{"assessment_id":"client-authored","overall_score":100,"summary":"虚构满分能力","dimensions":[{"dimension":"编码","score":100,"comment":"仅按长度"}],"recommendations":[],"created_at":"2026-09-27"},
        })
        with patch.object(service,"_conninfo",return_value=None),patch.object(service,"_save_application"):
            result=service.submit_application(self.owner,payload)
            listed=service.get_student_application_items(self.owner)
        self.assertIsNone(result.application.assessment_score)
        self.assertFalse(result.application.has_assessment)
        self.assertFalse(listed[0].has_assessment)
        self.assertEqual(result.package.simulation_digest,[])
        self.assertEqual(result.package.assessment_result.dimensions,[])
        self.assertNotIn("虚构",result.package.assessment_result.summary)
        self.assertEqual(payload.assessment_result.overall_score,100)
        with patch.object(service,"_conninfo",return_value=None):
            self.assertEqual(service.get_enterprise_application_packages(self.owner,"unrelated-company"),[])
            self.assertEqual(service.list_enterprise_applications("unrelated-company"),[])

    def test_unresolved_company_does_not_grant_enterprise_access(self):
        from types import SimpleNamespace
        from fastapi import HTTPException
        from app.api.routes import enterprise
        with patch.object(enterprise,"get_application_package_by_id",return_value=SimpleNamespace(company_id=None)):
            with self.assertRaises(HTTPException) as error:
                enterprise.enterprise_application_package("private-package",("employee","company"))
            self.assertEqual(error.exception.status_code,404)
        with patch.object(service,"_conninfo",side_effect=AssertionError("must not access any database without a company")):
            self.assertEqual(service.get_enterprise_application_packages(self.owner,None),[])

    def test_resume_draft_keeps_original_text_for_owner_only(self):
        model_result = {"fit_score": 55, "fit_summary": "与目标有部分关联", "highlights": [], "risks": [], "suggestions": []}
        with patch.object(service,"_conninfo",return_value=None),patch.object(service,"should_try_real_llm",return_value=True), \
             patch.object(service, "llm_generate_json", return_value=(model_result, None)):
            analysis=service.analyze_resume(self.owner,ResumeAnalysisRequest(resume_name="qa.txt",resume_text="合成简历：我完成了项目复盘。",target_job="分析实习"))
            draft=service.get_resume_draft(self.owner)
            foreign=service.get_resume_draft("other-student")
        self.assertEqual(draft.resume_text,"合成简历：我完成了项目复盘。")
        self.assertEqual(draft.analysis.analysis_id,analysis.analysis_id)
        self.assertIsNone(foreign)

    def test_resume_analysis_failure_does_not_create_a_score(self):
        payload = ResumeAnalysisRequest(resume_name="qa.txt", resume_text="简历：我完成了项目复盘。", target_job="分析实习")
        with patch.object(service, "should_try_real_llm", return_value=True), \
             patch.object(service, "llm_generate_json", return_value=({"fit_summary": "缺少分数"}, None)), \
             patch.object(service, "_save_resume_analysis") as save:
            with self.assertRaises(ValueError):
                service.analyze_resume(self.owner, payload)
            save.assert_not_called()


if __name__=="__main__":unittest.main()
