import copy
import csv
import io
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.deps.platform_auth import require_platform_user
from app.api.routes import adaptation as routes
from app.schemas.auth import AuthUser
from app.schemas.adaptation import AnalysisScope, AnalysisConstraints
from app.services import adaptation_service as service


class Result:
    def __init__(self, row=None): self.row = row
    def fetchone(self): return self.row


class MemoryConnection:
    """Exercises SQL branches/ownership and transaction rollback without a real DB."""
    def __init__(self, rows, queries): self.rows, self.queries = rows, queries
    def __enter__(self): self.before = copy.deepcopy(self.rows); return self
    def __exit__(self, error_type, error, traceback):
        if error_type: self.rows.clear(); self.rows.update(self.before)
    def execute(self, sql, args=None):
        self.queries.append((sql, args))
        if sql.startswith("INSERT"):
            key = tuple(args[:2])
            self.rows.setdefault(key, (0, copy.deepcopy(args[2].obj), datetime.now(timezone.utc)))
            return Result()
        if sql.startswith("SELECT"):
            row = self.rows.get(tuple(args))
            return Result(copy.deepcopy(row[:2] if row and "FOR UPDATE" in sql else row))
        if sql.startswith("UPDATE"):
            key = tuple(args[1:]); previous = self.rows[key]
            row = (previous[0] + 1, copy.deepcopy(args[0].obj), datetime.now(timezone.utc))
            self.rows[key] = row
            return Result((row[0], row[2]))
        return Result()


class AdaptationWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.rows, self.queries = {}, []
        self.db = patch.object(service, "get_psycopg_conninfo", return_value="postgresql://unit-test.invalid/not-used")
        self.connect = patch.object(service.psycopg, "connect", side_effect=lambda *a, **k: MemoryConnection(self.rows, self.queries))
        self.db.start(); self.connect.start(); self.addCleanup(self.db.stop); self.addCleanup(self.connect.stop)
        app = FastAPI(); app.include_router(routes.router, prefix="/adaptation")
        self.app = app; self.client = TestClient(app); self.login("owner-a")
        self.scope = {"organization": "验收学院", "major": "验收专业", "region": "验收地区", "industry": "", "period": "2026", "curriculum_version": "2026级", "objective": "核验资料与课程约束"}

    def login(self, owner, role="school"):
        self.app.dependency_overrides[require_platform_user] = lambda: AuthUser(id=owner, role=role, email="qa@example.test", display_name="QA")

    def save(self, revision=0, scope=None, constraints=None):
        return self.client.put("/adaptation", json={"revision": revision, "scope": scope or self.scope, "constraints": constraints or {}})

    def upload(self, revision, kind="curriculum", text="课程名称,学习目标,学分\n验收课程,核验真实依据,3\n", filename="courses.csv"):
        return self.client.post("/adaptation/datasets", data={"revision": str(revision), "kind": kind, "source_name": "隔离验收材料"}, files={"file": (filename, text.encode("utf-8"), "text/csv")})

    def test_student_cannot_read_save_or_download_organization_sources(self):
        self.login("student", "student")
        for method, path in (("get", "/adaptation"), ("get", "/adaptation/templates/jobs"), ("get", "/adaptation/export")):
            self.assertEqual(getattr(self.client, method)(path).status_code, 403)
        self.assertEqual(self.save().status_code, 403)

    def test_no_data_has_no_invented_results_and_scope_can_be_saved_and_read(self):
        initial = self.client.get("/adaptation").json()
        self.assertEqual(initial["datasets"], [])
        self.assertEqual(initial["analysis_status"], "not_started")
        saved = self.save().json()
        read = self.client.get("/adaptation").json()
        self.assertEqual(read["scope"], self.scope)
        self.assertEqual(read["revision"], 1)
        self.assertEqual(read["events"], saved["events"])
        self.assertEqual(read["stages"][0]["status"], "needs_data")

    def test_accounts_and_roles_are_isolated_in_every_query(self):
        self.save()
        self.login("owner-b")
        self.assertEqual(self.client.get("/adaptation").json()["revision"], 0)
        self.login("owner-a", "enterprise")
        self.assertEqual(self.client.get("/adaptation").json()["scope"]["major"], "")
        selects = [(sql, args) for sql, args in self.queries if sql.startswith("SELECT")]
        self.assertTrue(all("owner_id = %s AND role = %s" in sql for sql, _ in selects))
        self.assertIn(("owner-a", "enterprise"), [args for _, args in selects])

    def test_stale_revision_does_not_overwrite_another_tab(self):
        self.save()
        conflict = self.save(revision=0, scope={**self.scope, "objective": "过期页面"})
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(self.client.get("/adaptation").json()["scope"]["objective"], self.scope["objective"])

    def test_storage_unavailable_never_claims_cloud_save(self):
        with patch.object(service, "get_psycopg_conninfo", return_value=None):
            initial = self.client.get("/adaptation").json()
            self.assertEqual(initial["storage_status"], "unavailable")
            self.assertEqual(self.save().status_code, 503)
            self.assertEqual(self.client.get("/adaptation/export").status_code, 503)

    def test_template_is_header_only_and_cannot_be_imported_as_data(self):
        response = self.client.get("/adaptation/templates/curriculum")
        parsed = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        self.assertEqual(len(parsed), 1)
        self.assertIn("learning_outcomes", parsed[0])
        self.save()
        response = self.upload(1, text=response.content.decode("utf-8-sig"))
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get("/adaptation").json()["datasets"], [])

    def test_import_requires_complete_scope(self):
        self.save(scope={"major": "验收专业"})
        self.assertEqual(self.upload(1).status_code, 422)
        self.assertEqual(self.client.get("/adaptation").json()["revision"], 1)

    def test_valid_data_enables_inputs_but_never_claims_analysis_completed(self):
        self.save()
        result = self.upload(1).json()
        self.assertEqual(result["datasets"][0]["row_count"], 1)
        self.assertNotIn("rows", result["datasets"][0])
        result = self.upload(2, "jobs", "job_title,skills\n验收岗位,核验真实依据\n", "jobs.csv").json()
        gap = next(item for item in result["stages"] if item["id"] == "gap")
        self.assertEqual(gap["status"], "inputs_ready")
        self.assertEqual(result["analysis_status"], "not_started")
        checked = self.client.post("/adaptation/check", json={"revision": 3}).json()
        self.assertTrue(checked["checked_at"])
        self.assertEqual(checked["analysis_status"], "not_started")

    def test_duplicate_file_does_not_inflate_counts_or_version(self):
        self.save(); self.upload(1)
        self.assertEqual(self.upload(2, filename="renamed.csv").status_code, 422)
        state = self.client.get("/adaptation").json()
        self.assertEqual(state["revision"], 2)
        self.assertEqual(len(state["datasets"]), 1)

    def test_scope_change_retains_but_excludes_old_sources(self):
        self.save(); self.upload(1)
        changed = self.save(2, {**self.scope, "region": "不同地区"}).json()
        self.assertFalse(changed["datasets"][0]["scope_matches"])
        self.assertEqual(next(item for item in changed["checks"] if item["key"] == "curriculum")["status"], "needs_review")

    def test_reordered_columns_cannot_bypass_duplicate_detection(self):
        self.save(); self.upload(1)
        response = self.upload(2, text="学分,学习目标,课程名称\n3,核验真实依据,验收课程\n", filename="reordered.csv")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(len(self.client.get("/adaptation").json()["datasets"]), 1)

    def test_credit_limit_is_checked_on_imported_values(self):
        self.save(constraints={"credit_limit": 2})
        result = self.upload(1).json()
        check = next(item for item in result["checks"] if item["key"] == "credits")
        self.assertEqual(check["status"], "conflict")
        self.assertIn("3", check["detail"])

    def test_export_contains_preparation_only_and_no_raw_records_or_owner(self):
        self.save(); self.upload(1)
        output = self.client.get("/adaptation/export")
        self.assertEqual(output.status_code, 200)
        result = output.json()
        self.assertEqual(result["document_type"], "adaptation_preparation")
        self.assertNotIn("owner_id", result["workspace"])
        self.assertNotIn("learning_outcomes", output.text)
        self.assertEqual(result["workspace"]["analysis_status"], "not_started")

    def test_cannot_remove_another_account_source(self):
        self.save(); record = self.upload(1).json()["datasets"][0]
        self.login("owner-b"); self.save()
        self.assertEqual(self.client.request("DELETE", "/adaptation/datasets/" + record["id"], json={"revision": 1}).status_code, 422)
        self.login("owner-a")
        self.assertEqual(len(self.client.get("/adaptation").json()["datasets"]), 1)

    def test_invalid_and_ambiguous_numeric_inputs_are_rejected(self):
        for value in ("NaN", "Infinity", "-1", "85"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                service.parse_dataset("employment", "records.csv", f"major,graduation_year,employment_rate\n验收专业,2026,{value}\n".encode())
        result = service.parse_dataset("employment", "records.csv", "major,graduation_year,employment_rate\n验收专业,2026,85%\n".encode())
        self.assertEqual(result[0]["employment_rate"], .85)

    def test_duplicate_alias_and_non_array_json_are_rejected(self):
        for filename, text in (("bad.json", "{}"), ("bad.csv", "course_name,课程名称,learning_outcomes\nA,B,核验\n")):
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                service.parse_dataset("curriculum", filename, text.encode())

    def test_extra_scope_fields_cannot_select_another_owner(self):
        response = self.client.put("/adaptation", json={"revision": 0, "owner_id": "other", "scope": self.scope, "constraints": {}})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__": unittest.main()
