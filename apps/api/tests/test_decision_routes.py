import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps.platform_auth import require_platform_user
from app.api.routes import decision
from app.schemas.auth import AuthUser


class DecisionRoutesTest(unittest.TestCase):
    def setUp(self):
        self.app=FastAPI();self.app.include_router(decision.router,prefix="/decision");self.client=TestClient(self.app)
    def login(self,role):
        self.app.dependency_overrides[require_platform_user]=lambda:AuthUser(id="owner",role=role,email="test@example.test",display_name="test")
    def test_student_cannot_access_any_decision_endpoint(self):
        self.login("student")
        for method,path,body in (("GET","",None),("GET","/configuration-template",None),("GET","/configuration-schema",None),("GET","/runs/id/export",None),("POST","/runs",{"revision":0,"request_key":"request-abcdefghijkl"}),("POST","/runs/id/resume",None),("PUT","/configuration",{})):
            response=self.client.request(method,"/decision"+path,json=body)
            self.assertEqual(response.status_code,403,path)
    def test_storage_missing_does_not_return_fake_run(self):
        self.login("school")
        with patch.object(decision.service,"get_psycopg_conninfo",return_value=None):
            state=self.client.get("/decision").json()
            self.assertFalse(state["storage_available"]);self.assertIsNone(state["latest"])
            response=self.client.post("/decision/runs",json={"revision":0,"request_key":"request-abcdefghijkl"})
            self.assertEqual(response.status_code,503)
    def test_blank_template_and_strict_request_contract(self):
        self.login("enterprise")
        template=self.client.get("/decision/configuration-template").json()
        self.assertEqual(template["skills"],[]);self.assertIsNone(template["base_year"])
        response=self.client.post("/decision/runs",json={"revision":0,"request_key":"request-abcdefghijkl","owner_id":"other"})
        self.assertEqual(response.status_code,422)
        schema=self.client.get("/decision/configuration-schema").json()
        self.assertIn("courses",schema["properties"])
