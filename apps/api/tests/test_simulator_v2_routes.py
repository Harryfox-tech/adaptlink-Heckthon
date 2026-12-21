import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.deps.student_auth import require_student
from app.api.routes import simulator_v2 as routes
from app.schemas.auth import AuthUser
from app.services.simulator_v2_engine import EvaluationError
from app.services.simulator_v2_repository import StoreError


class SimulatorRoutesTests(unittest.TestCase):
    def setUp(self):
        app=FastAPI()
        app.include_router(routes.router,prefix="/v2")
        app.dependency_overrides[routes.enabled]=lambda:None
        app.dependency_overrides[require_student]=lambda:AuthUser(id="owner",role="student",email="qa@example.test",display_name="QA")
        self.app=app
        self.client=TestClient(app)

    def test_context_reads_only_authenticated_owner(self):
        with patch.object(routes.repository,"list_sessions",return_value=[]) as read:
            response=self.client.get("/v2/context")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["reports"],[])
        read.assert_called_once_with("owner")

    def test_linked_session_cannot_read_someone_elses_history(self):
        with patch.object(routes.repository,"get",side_effect=StoreError(404,"训练不存在")) as read,patch.object(routes.repository,"create") as create:
            response=self.client.post("/v2/sessions",json={"idempotency_key":"linked-session","source_session_id":"foreign"})
        self.assertEqual(response.status_code,404)
        read.assert_called_once_with("foreign","owner")
        create.assert_not_called()

    def test_upload_checks_owner_before_parsing_or_writing(self):
        with patch.object(routes.repository,"get",side_effect=StoreError(404,"训练不存在")),patch.object(routes,"extract_artifact") as parse,patch.object(routes.repository,"attach_artifact") as write:
            response=self.client.post("/v2/sessions/foreign/artifacts",data={"expected_version":"1"},files={"file":("private.txt",b"sample")})
        self.assertEqual(response.status_code,404)
        parse.assert_not_called()
        write.assert_not_called()

    def test_replay_does_not_return_old_evidence_snapshots_or_execute_model(self):
        rows=[{"sequence":1,"event_type":"task_ready","data":{"materials":[{"text":"withdrawn-secret"}]}},
              {"sequence":2,"event_type":"report_ready","data":{"observations":[{"quote":"withdrawn-secret"}]}}]
        with patch.object(routes.repository,"events",return_value=rows) as read,patch.object(routes,"process_action") as run:
            response=self.client.get("/v2/sessions/own/events",headers={"Last-Event-ID":"0"})
        self.assertEqual(response.status_code,200)
        self.assertNotIn("withdrawn-secret",response.text)
        self.assertIn('"refresh_required": true',response.text)
        read.assert_called_once_with("own","owner",0)
        run.assert_not_called()

    def test_missing_auth_never_reads_context(self):
        del self.app.dependency_overrides[require_student]
        with patch.object(routes.repository,"list_sessions") as read:
            self.assertEqual(self.client.get("/v2/context").status_code,401)
        read.assert_not_called()

    def test_failed_run_records_safe_specific_diagnostic_code(self):
        with patch.object(routes.repository,"begin",return_value=({}, {"action":{"type":"submit_answer"}})),patch.object(routes,"advance",side_effect=EvaluationError("model_or_schema_error")),patch.object(routes.repository,"fail") as fail:
            routes.process_action("session","run")
        fail.assert_called_once_with("session","run","model_or_schema_error")
        with patch.object(routes.repository,"begin",return_value=({}, {"action":{"type":"submit_answer"}})),patch.object(routes,"advance",side_effect=ValueError("quote may contain student content")),patch.object(routes.repository,"fail") as fail:
            routes.process_action("session","run")
        fail.assert_called_once_with("session","run","invalid_evaluation_output")

    def test_share_confirmation_requires_explicit_true_and_authenticated_owner(self):
        with patch.object(routes.shares,"change",return_value={"status":"active"}) as change:
            self.assertEqual(self.client.post("/v2/shares/one/confirm",json={"confirmed":False}).status_code,422)
            change.assert_not_called()
            self.assertEqual(self.client.post("/v2/shares/one/confirm",json={"confirmed":True}).status_code,200)
            change.assert_called_once_with("one","owner","confirm")

    def test_student_auth_cannot_read_recipient_reports(self):
        with patch.object(routes.auth_service,"require_user",side_effect=ValueError("wrong role")),patch.object(routes.shares,"received") as read:
            self.assertEqual(self.client.get("/v2/received-shares").status_code,401)
            read.assert_not_called()

    def test_school_recipient_uses_authenticated_account_not_query_parameter(self):
        teacher=AuthUser(id="teacher-a",role="school",email="teacher@example.test",display_name="Teacher")
        with patch.object(routes.auth_service,"require_user",side_effect=[ValueError("wrong role"),teacher]),patch.object(routes.shares,"received",return_value=[]) as read:
            response=self.client.get("/v2/received-shares?recipient=teacher-b",headers={"Authorization":"Bearer test-token"})
            self.assertEqual(response.status_code,200)
            read.assert_called_once_with("school","teacher-a","teacher-a")


if __name__=="__main__":unittest.main()
