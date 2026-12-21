import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import enterprise_service
from app.services import application_service
from app.schemas.enterprise import EnterpriseRecruitmentFeedbackRequest


class EnterpriseCandidateScopeTests(unittest.TestCase):
    def test_global_simulation_users_are_not_auto_imported_into_talent_pool(self):
        with patch.object(enterprise_service, "get_psycopg_conninfo", side_effect=AssertionError("must not read global simulations")):
            self.assertEqual(enterprise_service.list_talent_pool(None, None, None).items, [])

    def test_candidate_detail_requires_a_package_for_this_company(self):
        with patch.object(enterprise_service, "get_enterprise_application_packages", return_value=[]) as packages:
            with self.assertRaisesRegex(ValueError, "候选人资料不存在"):
                enterprise_service.get_candidate_detail("student-1", company_id="company-1")
        packages.assert_called_once_with("student-1", company_id="company-1")

    def test_feedback_rejects_candidate_without_application_to_this_company_job(self):
        payload = EnterpriseRecruitmentFeedbackRequest(
            candidate_id="student-1", job_id="job-1", business_score=80,
            communication_score=75, problem_solving_score=90, conclusion="测试",
        )
        with patch.object(application_service, "get_enterprise_application_packages", return_value=[]) as packages:
            with patch.object(enterprise_service, "get_psycopg_conninfo", side_effect=AssertionError("must not write")):
                with self.assertRaisesRegex(ValueError, "没有此候选人"):
                    enterprise_service.save_recruitment_feedback(payload, company_id="company-1")
        packages.assert_called_once_with("student-1", "company-1")


if __name__ == "__main__":
    unittest.main()
