import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps.platform_auth import require_platform_user
from app.api.routes import platform_agent_tasks
from app.schemas.auth import AuthUser


class PlatformAgentTaskRouteTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(platform_agent_tasks.router, prefix="/tasks")
        app.dependency_overrides[require_platform_user] = lambda: AuthUser(
            id="student-1", role="student", email="qa@example.test", display_name="QA"
        )
        self.client = TestClient(app)

    def test_current_task_uses_authenticated_account_and_role(self):
        with patch.object(platform_agent_tasks, "get_current_task", return_value=None) as current:
            response = self.client.get("/tasks/current")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["task"])
        current.assert_called_once_with("student-1", "student")

    def test_new_task_can_resume_or_replace_current_task(self):
        with patch.object(platform_agent_tasks, "create_task", return_value={"task_id": "task-1"}) as create:
            self.assertEqual(self.client.post("/tasks", json={"replace": False}).status_code, 200)
            self.assertEqual(self.client.post("/tasks", json={"replace": True}).status_code, 200)
        self.assertEqual(create.call_args_list[0].kwargs, {"replace": False})
        self.assertEqual(create.call_args_list[1].kwargs, {"replace": True})

    def test_save_rejects_task_not_owned_by_current_account(self):
        with patch.object(platform_agent_tasks, "save_task_messages", side_effect=ValueError("not owned")) as save:
            response = self.client.put("/tasks/task-other", json={"messages": []})
        self.assertEqual(response.status_code, 404)
        save.assert_called_once_with("task-other", "student-1", "student", [])

    def test_stale_tab_cannot_read_restore_or_create_tasks_after_account_changes(self):
        old_tab = {"X-AdaptLink-Account": "student-2"}
        with (
            patch.object(platform_agent_tasks, "get_current_task") as current,
            patch.object(platform_agent_tasks, "create_task") as create,
            patch.object(platform_agent_tasks, "get_task") as detail,
            patch.object(platform_agent_tasks, "save_task_messages") as save,
        ):
            self.assertEqual(self.client.get("/tasks/current", headers=old_tab).status_code, 409)
            self.assertEqual(self.client.post("/tasks", headers=old_tab, json={"replace": False}).status_code, 409)
            self.assertEqual(self.client.get("/tasks/task-1", headers=old_tab).status_code, 409)
            self.assertEqual(self.client.put("/tasks/task-1", headers=old_tab, json={"messages": []}).status_code, 409)
            for operation in (current, create, detail, save):
                operation.assert_not_called()

    def test_save_rejects_oversized_history_before_database_write(self):
        with patch.object(platform_agent_tasks, "save_task_messages") as save:
            response = self.client.put("/tasks/task-1", json={"messages": [{"content": "x" * 250_001}]})
        self.assertEqual(response.status_code, 413)
        save.assert_not_called()

    def test_plan_and_action_use_authenticated_owner(self):
        with patch.object(platform_agent_tasks, "set_plan", return_value={"goal": "投递岗位"}) as plan:
            response = self.client.put("/tasks/task-1/plan", json={"goal": "投递岗位", "steps": ["核验岗位", "提交申请"]})
        self.assertEqual(response.status_code, 200)
        plan.assert_called_once_with("task-1", "student-1", "student", "投递岗位", ["核验岗位", "提交申请"])

        with patch.object(platform_agent_tasks, "begin_action", return_value={"replay": False, "result": None}) as begin:
            response = self.client.post("/tasks/task-1/actions", json={"action_key": "a" * 64, "tool_name": "applyForJob", "revision": 2, "step_index": 1})
        self.assertEqual(response.status_code, 200)
        begin.assert_called_once_with("task-1", "student-1", "student", "a" * 64, "applyForJob", 2, 1)

    def test_paused_task_rejects_execution(self):
        with patch.object(platform_agent_tasks, "begin_action", side_effect=ValueError("链仔任务已暂停")):
            response = self.client.post("/tasks/task-1/actions", json={"action_key": "a" * 64, "tool_name": "applyForJob", "revision": 0})
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
