import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps.student_auth import require_student
from app.api.routes import students
from app.schemas.auth import AuthUser


class AgentApplicationRouteTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(students.router, prefix="/students")
        app.dependency_overrides[require_student] = lambda: AuthUser(
            id="owner", role="student", email="owner@example.test", display_name="Owner"
        )
        self.client = TestClient(app)

    def test_resume_draft_and_job_lookup_reject_other_student(self):
        with patch.object(students, "get_resume_draft") as draft, patch.object(students, "get_open_job_for_application") as job:
            self.assertEqual(self.client.get("/students/foreign/resume-draft").status_code, 403)
            self.assertEqual(self.client.get("/students/foreign/jobs/job-1").status_code, 403)
            draft.assert_not_called()
            job.assert_not_called()

    def test_missing_draft_or_unregistered_job_is_not_pretended_ready(self):
        with patch.object(students, "get_resume_draft", return_value=None), patch.object(students, "get_open_job_for_application", return_value=None):
            self.assertEqual(self.client.get("/students/owner/resume-draft").status_code, 404)
            response = self.client.get("/students/owner/jobs/PO-003")
            self.assertEqual(response.status_code, 404)
            self.assertIn("无法通过平台完成真实投递", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
