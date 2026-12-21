import sys
import unittest
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services import application_service as applications
from app.services import adaptation_service as adaptation


class OrganizationLedgerTests(unittest.TestCase):
    def test_candidate_names_and_filters_are_joined_only_to_company_applications(self):
        queries = []

        class Cursor:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def execute(self, sql, params=None): queries.append((sql, params))
            def fetchall(self):
                return [("app-1", "student-1", "job-1", "company-1", "分析师", "公司", "interviewing", datetime(2026, 11, 11, tzinfo=timezone.utc), "cv.pdf", 82, None, "小陈")]

        class Connection:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def cursor(self): return Cursor()

        with patch.object(applications, "_conninfo", return_value="isolated"), patch.object(applications, "_ensure_tables"), patch.object(applications.psycopg, "connect", return_value=Connection()):
            items = applications.list_enterprise_applications("company-1", keyword="小陈", status="面试中", limit=50, offset=50, sort="fit")
        sql, params = queries[0]
        self.assertIn("a.company_id = %s", sql)
        self.assertIn("LEFT JOIN app_auth_students s ON s.id = a.student_id", sql)
        self.assertIn("s.display_name ILIKE %s", sql)
        self.assertIn("resume_fit_score DESC NULLS LAST", sql)
        self.assertEqual(params[0], "company-1")
        self.assertEqual(params[-2:], (50, 50))
        self.assertEqual(items[0]["student_name"], "小陈")
        self.assertEqual(items[0]["status"], "面试中")
        self.assertIsNone(items[0]["assessment_score"])

    def test_counts_merge_legacy_statuses_without_loading_or_capping_candidates(self):
        queries = []

        class Cursor:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def execute(self, sql, params): queries.append((sql, params))
            def fetchall(self): return [("interviewing", 55), ("面试中", 10), ("已投递", 200)]

        class Connection:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def cursor(self): return Cursor()

        with patch.object(applications, "_conninfo", return_value="isolated"), patch.object(applications, "_ensure_tables"), patch.object(applications.psycopg, "connect", return_value=Connection()):
            counts = applications.enterprise_application_counts("company-a", job_id="job-a", keyword="陈")
        self.assertEqual(counts, {"面试中": 65, "已投递": 200})
        self.assertEqual(queries[0][1][:2], ["company-a", "job-a"])
        self.assertNotIn("LIMIT", queries[0][0])

    def test_curriculum_rows_keep_source_and_exclude_stale_and_other_account_data(self):
        scope = {"organization": "学院", "major": "专业", "region": "地区", "period": "2026", "objective": "复核"}
        signature = adaptation.scope_signature(scope)
        payload = {"scope": scope, "datasets": [
            {"id": "current", "kind": "curriculum", "scope_signature": signature, "source_name": "教务文件", "rows": [{"course_name": "课程", "learning_outcomes": "分析", "credits": 3}]},
            {"id": "stale", "kind": "curriculum", "scope_signature": "old", "source_name": "旧版本", "rows": [{"course_name": "旧课程"}]},
            {"id": "jobs", "kind": "jobs", "scope_signature": signature, "source_name": "岗位", "rows": [{"job_title": "分析师"}]},
        ]}
        queries = []

        class Connection:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def execute(self, sql, params):
                queries.append((sql, params))
                self.row = (payload,) if params == ("owner-a", "school") else None
                return self
            def fetchone(self): return self.row

        with patch.object(adaptation, "get_psycopg_conninfo", return_value="isolated"), patch.object(adaptation.psycopg, "connect", side_effect=lambda *a, **k: Connection()):
            own = adaptation.get_curriculum_records("owner-a", "school")
            other = adaptation.get_curriculum_records("owner-b", "school")
        self.assertEqual(len(own), 1)
        self.assertEqual(own[0]["source_name"], "教务文件")
        self.assertEqual(own[0]["credits"], 3)
        self.assertEqual(other, [])
        self.assertTrue(all("owner_id = %s AND role = %s" in sql for sql, _ in queries))


if __name__ == "__main__":
    unittest.main()
