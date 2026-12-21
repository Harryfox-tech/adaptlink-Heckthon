from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.deps.platform_auth import require_enterprise_user, require_platform_user  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas.auth import AuthUser  # noqa: E402
from app.services import collaboration_store, demand_service, participation_service, transformation_service  # noqa: E402
from app.services import auth_service  # noqa: E402


SCHOOL = AuthUser(id="school-test", role="school", email="school@example.test", display_name="高校测试")
STUDENT = AuthUser(id="student-test", role="student", email="student@example.test", display_name="学生测试")
ENTERPRISE = AuthUser(id="enterprise-test", role="enterprise", email="enterprise@example.test", display_name="企业测试")


class PublicTransformationRoutesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.database_patch = patch.object(collaboration_store, "get_psycopg_conninfo", return_value=None)
        self.database_patch.start()
        app.dependency_overrides.clear()
        transformation_service._projects_store.clear()
        transformation_service._applications_store.clear()
        demand_service._demands_store.clear()
        demand_service._intentions_store.clear()
        participation_service._participations_store.clear()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.client.close()
        self.database_patch.stop()

    def as_user(self, user: AuthUser) -> None:
        app.dependency_overrides[require_platform_user] = lambda: user
        app.dependency_overrides[require_enterprise_user] = lambda: user

    def test_project_publish_apply_and_owner_review(self) -> None:
        payload = {
            "creatorId": "forged-id", "creatorRole": "enterprise", "projectType": "achievement_push",
            "title": "可转化材料工艺", "description": "提供材料工艺验证与转化合作。", "domain": "新材料",
            "requiredAbilities": ["材料科学"], "contactName": "联系人", "contactEmail": "contact@example.test",
        }
        self.assertEqual(self.client.post("/api/v1/transformation/projects", json=payload).status_code, 401)
        self.as_user(SCHOOL)
        created = self.client.post("/api/v1/transformation/projects", json=payload)
        self.assertEqual(created.status_code, 200, created.text)
        project_id = created.json()["project_id"]
        detail = self.client.get(f"/api/v1/transformation/projects/{project_id}").json()
        self.assertEqual(detail["project"]["creatorId"], SCHOOL.id)
        self.assertEqual(detail["project"]["creatorRole"], SCHOOL.role)
        self.assertEqual(self.client.get("/api/v1/transformation/stats").json()["open_projects"], 1)

        self.as_user(STUDENT)
        application = self.client.post("/api/v1/transformation/applications", json={
            "projectId": project_id, "applicantId": "forged-id", "applicantRole": "school", "message": "希望参与"
        })
        self.assertEqual(application.status_code, 200, application.text)
        application_id = application.json()["application_id"]
        self.assertEqual(self.client.post("/api/v1/transformation/applications", json={"projectId": project_id}).json()["application_id"], application_id)
        self.assertEqual(self.client.get(f"/api/v1/transformation/projects/{project_id}/applications").status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/transformation/applications/check/{project_id}/forged-id").status_code, 403)

        self.as_user(SCHOOL)
        reviewed = self.client.put(f"/api/v1/transformation/applications/{application_id}/status?status=accepted")
        self.assertEqual(reviewed.status_code, 200, reviewed.text)
        self.assertEqual(reviewed.json()["applicantId"], STUDENT.id)
        self.assertEqual(self.client.get(f"/api/v1/transformation/projects/{project_id}/applications").json()["applications"][0]["status"], "accepted")

    def test_demand_publish_filter_detail_and_participation(self) -> None:
        payload = {
            "title": "工业视觉验证合作", "description": "需要高校团队协作验证工业视觉算法。",
            "domain": "智能制造", "cooperationMode": "联合开发", "budgetRange": "50-200万",
            "enterpriseName": "测试制造企业", "contactName": "技术负责人", "contactEmail": "contact@example.test",
            "requiredAbilities": ["计算机视觉"], "verificationTasks": ["现场精度测试"],
        }
        self.assertEqual(self.client.post("/api/v1/demands", json=payload).status_code, 401)
        self.as_user(ENTERPRISE)
        created = self.client.post("/api/v1/demands", json=payload)
        self.assertEqual(created.status_code, 200, created.text)
        demand_id = created.json()["demand_id"]
        listed = self.client.get("/api/v1/demands?domain=智能制造&keyword=视觉").json()
        self.assertEqual(listed["total"], 1)
        self.assertEqual(self.client.get("/api/v1/demands?domain=新能源").json()["total"], 0)
        self.assertEqual(self.client.get(f"/api/v1/demands/{demand_id}").json()["demand"]["creatorId"], ENTERPRISE.id)

        self.as_user(STUDENT)
        participation = self.client.post("/api/v1/demands/participations", json={"demandId": demand_id, "message": "愿意参与"})
        self.assertEqual(participation.status_code, 200, participation.text)
        participation_id = participation.json()["participation_id"]
        self.assertEqual(self.client.get(f"/api/v1/demands/participations/student/{STUDENT.id}").json()["total"], 1)
        self.assertEqual(self.client.get("/api/v1/demands/participations/student/other").status_code, 403)
        self.assertEqual(self.client.put(f"/api/v1/demands/participations/{participation_id}/status?status=accepted").status_code, 403)

        self.as_user(ENTERPRISE)
        reviewed = self.client.put(f"/api/v1/demands/participations/{participation_id}/status?status=accepted")
        self.assertEqual(reviewed.status_code, 200, reviewed.text)
        self.assertEqual(reviewed.json()["status"], "accepted")

    def test_enterprise_registration_in_memory_does_not_block(self) -> None:
        with patch.object(auth_service, "_conninfo", return_value=None):
            company = auth_service.register_company("临时测试企业")
            self.assertTrue(company.ok)
            account = auth_service.register(
                role="enterprise", email="test-enterprise@example.test", password="PreviewPass123",
                display_name="测试用户", company_id=company.company_id,
            )
            self.assertTrue(account.ok, account.error)

    def test_database_error_does_not_claim_demand_was_saved(self) -> None:
        self.as_user(ENTERPRISE)
        payload = {
            "title": "数据库故障测试", "description": "发布失败时不能误报为成功。",
            "domain": "智能制造", "cooperationMode": "联合开发",
            "enterpriseName": "测试企业", "contactName": "联系人",
            "contactEmail": "contact@example.test",
        }
        with patch.object(collaboration_store, "get_psycopg_conninfo", return_value="postgresql://unavailable"), patch.object(
            collaboration_store, "_get_pool", side_effect=OSError("database unavailable")
        ):
            with self.assertRaises(OSError):
                demand_service.create_demand({**payload, "creatorId": ENTERPRISE.id, "creatorRole": ENTERPRISE.role})
        self.assertFalse(demand_service._demands_store)


if __name__ == "__main__":
    unittest.main()
