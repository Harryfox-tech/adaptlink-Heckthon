import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps.platform_auth import require_platform_user
from app.api.routes import school
from app.services import school_service
from app.schemas.auth import AuthUser
from app.schemas.school import SchoolProjectItem, SchoolProjectsResponse


class SchoolProjectRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.app.include_router(school.router, prefix="/school")
        self.client = TestClient(self.app)

    def login_as(self, role: str):
        self.app.dependency_overrides[require_platform_user] = lambda: AuthUser(
            id="school-owner" if role == "school" else "other-user",
            role=role,
            email="qa@example.test",
            display_name="QA",
        )

    def test_project_list_requires_school_account(self):
        self.login_as("student")
        self.assertEqual(self.client.get("/school/projects").status_code, 403)
        self.assertEqual(self.client.post("/school/projects/publish", json={"name": "测试项目", "need": "数据分析", "slots": 2}).status_code, 403)
        self.assertEqual(self.client.get("/school/dashboard").status_code, 403)
        self.assertEqual(self.client.post("/school/settings", json={"role_rows": [], "governance_rows": []}).status_code, 403)

    def test_published_projects_are_returned_from_service(self):
        self.login_as("school")
        item = SchoolProjectItem(project_id="proj-1", name="真实项目", need="数据分析", slots=2, status="招募中", created_at="2026-09-29T00:00:00+00:00")
        with patch.object(school, "get_school_projects", return_value=SchoolProjectsResponse(projects=[item])):
            response = self.client.get("/school/projects")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["projects"][0]["project_id"], "proj-1")

    def test_publish_passes_actor_and_does_not_claim_success_when_storage_fails(self):
        self.login_as("school")
        with patch.object(school, "publish_school_project", side_effect=ValueError("项目未保存，请稍后重试")) as publish:
            response = self.client.post("/school/projects/publish", json={"name": "测试项目", "need": "数据分析", "slots": 2})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(publish.call_args.kwargs["created_by"], "school-owner")

    def test_unbound_school_does_not_receive_global_student_profiles(self):
        self.login_as("school")
        self.assertEqual(self.client.get("/school/students").json(), [])
        detail = self.client.get("/school/students/student-1")
        self.assertEqual(detail.status_code, 403)
        self.assertIn("未绑定学生名册", detail.json()["detail"])

    def test_settings_are_scoped_to_authenticated_school_account(self):
        self.login_as("school")
        with patch.object(school, "get_school_settings") as get_settings:
            get_settings.return_value = {"role_rows": [], "governance_rows": []}
            self.assertEqual(self.client.get("/school/settings").status_code, 200)
        get_settings.assert_called_once_with(owner_id="school-owner")

    def test_export_does_not_claim_a_file_was_generated(self):
        self.login_as("school")
        response = self.client.post("/school/analytics/export", json={
            "time_range": "2026Q1", "school": "信息学院", "major": "信息管理",
            "version": "院级版", "export_type": "PDF",
        })
        self.assertEqual(response.status_code, 501)

    def test_unbound_school_reporting_never_reads_global_student_simulations(self):
        self.login_as("school")
        with patch.object(school_service.psycopg, "connect", side_effect=AssertionError("global data read")):
            for path, field in (
                ("/school/dashboard", "metrics"),
                ("/school/employment", "major_rows"),
                ("/school/interventions", "strategies"),
                ("/school/partnerships", "partners"),
                ("/school/analytics", "report_rows"),
            ):
                with self.subTest(path=path):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()[field], [])


if __name__ == "__main__":
    unittest.main()
