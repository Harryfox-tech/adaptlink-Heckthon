import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.enterprise import Job
from app.services import enterprise_reporting_service as reporting
from app.services import enterprise_service


class EnterpriseReportingScopeTests(unittest.TestCase):
    def test_dashboard_counts_only_company_owned_jobs_and_applications(self):
        applications = [
            {"status": "已投递", "applied_at": "2026-09-28T00:00:00+00:00"},
            {"status": "面试中", "applied_at": "2026-09-28T00:00:00+00:00"},
        ]
        job = Job(job_id="job-1", company_id="company-1", title="分析师", location="上海", required_skills=["分析"])
        with patch.object(reporting, "list_enterprise_applications", return_value=applications) as list_applications:
            with patch.object(reporting, "list_jobs", return_value=[job]) as list_company_jobs:
                data = reporting.get_company_dashboard("company-1")
        self.assertEqual([metric.value for metric in data.metrics[:3]], ["1", "2", "1"])
        list_applications.assert_called_once_with(company_id="company-1", limit=200, offset=0)
        list_company_jobs.assert_called_once_with(company_id="company-1")

    def test_unattributed_analytics_and_partnerships_are_empty(self):
        self.assertEqual(reporting.get_company_analytics("company-1").heat_rows, [])
        self.assertEqual(reporting.get_company_partnerships("company-1").schools, [])

    def test_job_list_has_no_static_fallback_when_database_is_unconfigured(self):
        with patch.object(enterprise_service, "get_psycopg_conninfo", return_value=None):
            self.assertEqual(enterprise_service.list_jobs(company_id="company-1"), [])


if __name__ == "__main__":
    unittest.main()
