import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.deps.platform_auth import require_platform_user
from app.api.routes import research
from app.schemas.auth import AuthUser
from app.services.adaptation_service import WorkspaceStorageError


class ResearchRoutesTest(unittest.TestCase):
    def setUp(self):
        self.app=FastAPI();self.app.include_router(research.router,prefix="/research");self.client=TestClient(self.app)
    def login(self,role):self.app.dependency_overrides[require_platform_user]=lambda:AuthUser(id="owner",role=role,email="test@example.test",display_name="test")
    def test_student_cannot_access_research_sources_or_mutations(self):
        self.login("student")
        for method,path in (("GET",""),("GET","/digest/campus"),("GET","/digest/reference"),("GET","/digest/passages/id"),("GET","/briefs/id/export"),("POST","/catalog"),("POST","/query"),("POST","/search"),("POST","/briefs"),("POST","/job-skills")):
            self.assertEqual(self.client.request(method,"/research"+path).status_code,403,path)
    def test_strict_scope_and_owner_not_accepted_from_client(self):
        self.login("enterprise");body={"digest":"a"*64,"scope":{"start_year":2023,"end_year":2024}}
        with patch.object(research.service,"query",return_value={"count":1}) as called:
            r=self.client.post("/research/query",json=body);self.assertEqual(r.status_code,200)
            self.assertEqual(called.call_args.args[:3],("owner","enterprise","a"*64))
            for bad in ({**body,"owner_id":"other"},{**body,"scope":{**body["scope"],"bachelor_only":"true"}},{**body,"scope":{**body["scope"],"source":"sql"}}):self.assertEqual(self.client.post("/research/query",json=bad).status_code,422)
    def test_upload_error_and_unavailable_storage(self):
        self.login("school")
        self.assertEqual(self.client.post("/research/catalog",files={"file":("bad.json",b"{}")}).status_code,422)
        with patch.object(research.service,"connect",side_effect=WorkspaceStorageError("local unavailable")):
            state=self.client.get("/research").json();self.assertFalse(state["storage_available"]);self.assertIsNone(state["catalog"])
    def test_unknown_account_source_returns_useful_error(self):
        self.login("school")
        with patch.object(research.service,"passage",side_effect=ValueError("未找到当前账号的原文")):
            r=self.client.get("/research/abc/passages/case%3A1%3A2%3A0");self.assertEqual(r.status_code,422)
