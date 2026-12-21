"""Opt-in integration tests; only the explicitly supplied isolated localhost test database."""
import copy
import io
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import psycopg
from psycopg.types.json import Jsonb

from app.analysis.export import bundle
from app.services import adaptation_service as workspace, decision_service as service
from test_decision_engine import fixture

DSN=os.getenv("DECISION_TEST_DSN","")
SAFE=bool(DSN and urlsplit(DSN).hostname in ("127.0.0.1","localhost") and urlsplit(DSN).username=="adaptation_test")


@unittest.skipUnless(SAFE,"requires isolated DECISION_TEST_DSN localhost / adaptation_test")
class DecisionStorageTest(unittest.TestCase):
    def setUp(self):
        self.owner="decision-test-"+uuid.uuid4().hex
        self.patches=[patch.object(service,"get_psycopg_conninfo",return_value=DSN),patch.object(workspace,"get_psycopg_conninfo",return_value=DSN)]
        for item in self.patches:item.start()
        snapshot,self.config=fixture()
        snapshot["scope_signature"]=workspace.scope_signature(snapshot["scope"])
        for d in snapshot["datasets"]:
            d.update(scope_signature=snapshot["scope_signature"],label=d["kind"],source_url="",row_count=len(d["rows"]),sha256="test",imported_at=workspace.now_iso())
        with service.connect() as conn:
            conn.execute(workspace.CREATE_SQL);conn.execute(service.DDL)
            payload={"scope":snapshot["scope"],"constraints":{},"datasets":snapshot["datasets"],"events":[]}
            conn.execute("INSERT INTO app_adaptation_workspaces(owner_id,role,payload) VALUES (%s,'school',%s)",(self.owner,Jsonb(payload)))
        self.state=service.save_configuration(self.owner,"school",0,self.config)

    def tearDown(self):
        with service.connect() as conn:
            for table in ("app_adaptation_runs","app_adaptation_evidence","app_adaptation_workspaces"):
                conn.execute("DELETE FROM "+table+" WHERE owner_id=%s",(self.owner,))
        for item in reversed(self.patches):item.stop()

    def test_persist_run_idempotency_ownership_and_replay(self):
        job,new=service.start(self.owner,"school",1,"request-"+uuid.uuid4().hex)
        self.assertTrue(new)
        with service.connect() as conn:
            key=conn.execute("SELECT request_key FROM app_adaptation_runs WHERE id=%s",(job["id"],)).fetchone()[0]
        repeated,new=service.start(self.owner,"school",1,key)
        self.assertFalse(new);self.assertEqual(job["id"],repeated["id"])
        service.execute(self.owner,"school",job["id"])
        state=service.state(self.owner,"school")
        self.assertEqual(state["latest"]["status"],"completed",state["latest"]["error"])
        self.assertIsNone(service.state(self.owner,"enterprise")["latest"])
        with self.assertRaises(ValueError):service.export_inputs("other-owner","school",job["id"])
        with self.assertRaises(ValueError):service.export_inputs(self.owner,"enterprise",job["id"])
        data=bundle(*service.export_inputs(self.owner,"school",job["id"]))
        with tempfile.TemporaryDirectory(prefix="adaptlink-replay-") as folder:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:archive.extractall(folder)
            completed=subprocess.run([sys.executable,"run.py"],cwd=folder,capture_output=True,text=True,encoding="utf-8")
            self.assertEqual(completed.returncode,0,completed.stderr)
            self.assertIn("PASS",completed.stdout)
        updated=copy.deepcopy(self.config);updated["scenarios"][0]["demand_growth"]["value"]=-.05
        service.save_configuration(self.owner,"school",1,updated)
        self.assertTrue(service.state(self.owner,"school")["latest"]["stale"])
        with self.assertRaises(workspace.WorkspaceConflict):service.resume(self.owner,"school",job["id"])

    def test_resume_expired_lease(self):
        job,_=service.start(self.owner,"school",1,"request-"+uuid.uuid4().hex)
        with service.connect() as conn:
            conn.execute("UPDATE app_adaptation_runs SET status='running',lease_until=NOW()-INTERVAL '1 minute' WHERE id=%s",(job["id"],))
        self.assertEqual(service.state(self.owner,"school")["latest"]["status"],"interrupted")
        service.resume(self.owner,"school",job["id"])
        service.execute(self.owner,"school",job["id"])
        self.assertEqual(service.state(self.owner,"school")["latest"]["status"],"completed")

    def test_failed_run_retains_snapshot(self):
        job,_=service.start(self.owner,"school",1,"request-"+uuid.uuid4().hex)
        with patch.object(service,"run",side_effect=RuntimeError("private provider connection string")):
            service.execute(self.owner,"school",job["id"])
        state=service.state(self.owner,"school")
        self.assertEqual(state["latest"]["status"],"failed")
        self.assertNotIn("private",state["latest"]["error"])
        service.resume(self.owner,"school",job["id"]);service.execute(self.owner,"school",job["id"])
        self.assertEqual(service.state(self.owner,"school")["latest"]["status"],"completed")

    def test_concurrent_submissions_create_one_active_run(self):
        def submit(_):
            try:return service.start(self.owner,"school",1,"request-"+uuid.uuid4().hex)
            except workspace.WorkspaceConflict:return None
        with ThreadPoolExecutor(max_workers=2) as pool:outcomes=list(pool.map(submit,range(2)))
        self.assertEqual(sum(r is not None for r in outcomes),1)
        job=next(r[0] for r in outcomes if r)
        service.execute(self.owner,"school",job["id"])
        service.execute(self.owner,"school",job["id"])
        self.assertEqual(service.state(self.owner,"school")["latest"]["status"],"completed")
