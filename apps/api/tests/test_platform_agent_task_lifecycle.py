"""Opt-in integration checks against a disposable PostgreSQL schema."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psycopg
from psycopg import sql

from app.core.db import get_psycopg_conninfo
from app.services import platform_agent_task_service as tasks
from isolated_database import require_isolated_conninfo


@unittest.skipUnless(os.getenv("PLATFORM_AGENT_TEST_DB") == "1", "opt-in isolated PostgreSQL schema")
class TaskLifecycleDatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = require_isolated_conninfo(get_psycopg_conninfo())
        if not cls.base:
            raise unittest.SkipTest("DATABASE_URL missing")
        cls.schema = "agent_task_test_" + uuid4().hex
        with psycopg.connect(cls.base, connect_timeout=5) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(cls.schema)))
        cls.real_connect = psycopg.connect

    def isolated_connect(self, conninfo):
        conn = self.real_connect(conninfo)
        conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(self.schema)))
        return conn

    @classmethod
    def tearDownClass(cls):
        assert cls.schema.startswith("agent_task_test_") and len(cls.schema) == 48
        with psycopg.connect(cls.base, connect_timeout=5) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(cls.schema)))

    def test_plan_receipts_replay_pause_retarget_and_owner_scope(self):
        with patch.object(tasks.psycopg, "connect", side_effect=self.isolated_connect):
            task = tasks.create_task("student-1", "student")
            tid = task["task_id"]
            self.assertEqual(tasks.create_task("student-1", "student")["task_id"], tid)
            self.assertIsNone(tasks.get_task(tid, "student-2", "student"))
            planned = tasks.set_plan(tid, "student-1", "student", "完成目标岗位投递", ["核对岗位", "提交投递"])
            self.assertEqual(planned["plan"][1]["status"], "pending")
            key = uuid4().hex
            self.assertEqual(tasks.begin_action(tid, "student-1", "student", key, "applyForJob", 0, 1)["replay"], False)
            self.assertEqual(tasks.finish_action(tid, "student-1", "student", key, {"ok": True, "action": "application_submitted", "message": "已核验"})["status"], "succeeded")
            self.assertEqual(tasks.begin_action(tid, "student-1", "student", key, "applyForJob", 0, 1), {"replay": True, "result": {"ok": True, "action": "application_submitted", "message": "已核验"}})
            current = tasks.get_task(tid, "student-1", "student")
            self.assertEqual(current["plan"][1]["status"], "completed")
            self.assertEqual(current["actions"][0]["status"], "succeeded")
            repeated_plan = tasks.set_plan(tid, "student-1", "student", "完成目标岗位投递", ["核对岗位", "提交投递"])
            self.assertEqual(repeated_plan["plan"][1]["status"], "completed")

            tasks.control_task(tid, "student-1", "student", "pause")
            with self.assertRaisesRegex(ValueError, "暂停"):
                tasks.begin_action(tid, "student-1", "student", uuid4().hex, "createJob", 0, 0)
            tasks.control_task(tid, "student-1", "student", "resume")
            changed = tasks.control_task(tid, "student-1", "student", "change_goal", "准备面试")
            self.assertEqual(changed["revision"], 1)
            self.assertEqual(changed["plan"], [])
            with self.assertRaisesRegex(ValueError, "目标已改变"):
                tasks.begin_action(tid, "student-1", "student", uuid4().hex, "startTraining", 0, None)
            with self.assertRaisesRegex(ValueError, "不属于"):
                tasks.control_task(tid, "student-2", "student", "pause")

    def test_interrupted_and_unverified_actions_can_be_reconciled(self):
        with patch.object(tasks.psycopg, "connect", side_effect=self.isolated_connect):
            tid = tasks.create_task("enterprise-1", "enterprise")["task_id"]
            key = uuid4().hex
            self.assertFalse(tasks.begin_action(tid, "enterprise-1", "enterprise", key, "createJob", 0, None)["replay"])
            self.assertEqual(tasks.get_task(tid, "enterprise-1", "enterprise")["actions"][0]["status"], "started")
            self.assertFalse(tasks.begin_action(tid, "enterprise-1", "enterprise", key, "createJob", 0, None)["replay"])
            tasks.finish_action(tid, "enterprise-1", "enterprise", key, {"ok": True, "action": "job_created_unverified"})
            self.assertEqual(tasks.get_task(tid, "enterprise-1", "enterprise")["phase"], "needs_review")
            self.assertFalse(tasks.begin_action(tid, "enterprise-1", "enterprise", key, "createJob", 0, None)["replay"])
            tasks.finish_action(tid, "enterprise-1", "enterprise", key, {"ok": True, "action": "job_created"})
            self.assertEqual(tasks.get_task(tid, "enterprise-1", "enterprise")["actions"][0]["status"], "succeeded")


if __name__ == "__main__":
    unittest.main()
