"""Only isolated fixtures. These are behavioral checks, not measured recommendation accuracy."""
import os
import unittest
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import numpy as np
from fastapi import HTTPException
from psycopg import sql

from app.schemas.recommendations import RecommendationItem
from app.services import job_path, job_ranker
from app.services.simulator_v2_repository import SessionRepository

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evaluate_job_ranker import Snapshot, evaluate


def job(i, *skills, mark=None):
    return RecommendationItem(job_id=str(i), title=str(i), company="test", skills=list(skills),
                              match_score=0, reasons=[], preference=mark, baseline_index=i)


class RankTests(unittest.TestCase):
    def test_personalization_changes_unmarked_order_and_reverses(self):
        rows = [job(0, "摄影"), job(1, "Java", "Spring"), job(2, "Spring", "Java", mark="follow")]
        ranked, mode, trained = job_ranker.rank(rows, [])
        self.assertTrue(trained)
        self.assertEqual(mode, "learning")
        self.assertEqual([j.job_id for j in ranked], ["2", "1", "0"])
        self.assertEqual(rows[1].preference_effect, "up")
        self.assertEqual(rows[1].match_score, 0)
        rows[2].preference = "less"
        self.assertEqual([j.job_id for j in job_ranker.rank(rows, [])[0]], ["0", "1", "2"])
        self.assertEqual(rows[1].preference_effect, "down")
        rows[2].preference = None
        self.assertEqual([j.job_id for j in job_ranker.rank(rows, [])[0]], ["0", "1", "2"])

        self.assertIsNone(rows[1].preference_effect)

    def test_stale_session_cannot_create_practice(self):
        from app.api.routes.simulator_v2 import create_session
        from app.schemas.simulator_v2 import SessionCreate
        with self.assertRaises(HTTPException) as failure:
            create_session(SessionCreate(idempotency_key="cross-account"), SimpleNamespace(id="one"), "two")
        self.assertEqual(failure.exception.status_code,409)

    def test_learned_skill_bridge_and_fallback(self):
        rows = [job(0, "Spring", "MySQL"), job(1, "Java"), job(2, "翻译")]
        kernel, _ = job_ranker.representation(rows)
        self.assertGreater(kernel[0, 1], 0)
        self.assertEqual(kernel[0, 2], 0)
        self.assertGreaterEqual(np.linalg.eigvalsh(kernel).min(), -1e-10)
        with patch.object(job_ranker, "seed", side_effect=ValueError), self.assertLogs(level="WARNING"):
            lexical, trained = job_ranker.representation(rows)
        self.assertFalse(trained)
        self.assertEqual(lexical[0, 1], 0)

    def test_contradictions_stop_personalization(self):
        mean, var, mode = job_ranker.posterior(np.ones((7,7)), np.array([1,-1,1,-1,1,-1,0]))
        self.assertEqual(mode, "guarded")
        np.testing.assert_array_equal(mean, 0)
        np.testing.assert_array_equal(var, 1)

    def test_supported_patterns_reduce_uncertainty(self):
        features = np.array([[1,0]]*3 + [[0,1]]*3 + [[1,0],[0,1]])
        mean, variance, mode = job_ranker.posterior(features @ features.T, np.array([1]*3 + [-1]*3 + [0,0]))
        self.assertEqual(mode, "personal")
        self.assertGreater(mean[-2], 0)
        self.assertLess(mean[-1], 0)
        self.assertLess(variance[-1], 1)

    def test_only_exact_rubric_evidence_and_three_independent_tasks(self):
        t = {"scenario":"custom-challenge","skill":"C-COMM","label":"表达说服","independent":2,
             "difficulty":"applied","estimate":{"interval":[2,2.6],"timeline":[{"date":"2026-01-01","url":"/report"}]}}
        communication = job(1,"表达说服")
        self.assertEqual(job_ranker.evidence_for(communication,[t]), 0)
        t["independent"] = 3
        self.assertEqual(job_ranker.evidence_for(job(0,"Java"),[t]), 0)
        self.assertGreater(job_ranker.evidence_for(communication,[t]), 0)
        self.assertEqual(communication.evidence.url, "/report")

    def test_practice_uses_missing_skill_and_changes_focus(self):
        target = SimpleNamespace(title="开发",required_skills=["Java","Spring"])
        a = job_path.practice_spec(target,"java",[])
        self.assertEqual(a["topic"],"Spring")
        self.assertEqual(a["label"],"证据核验")
        b = job_path.practice_spec(target,"java",[{"scenario":"custom-challenge","difficulty":"applied",
            "version":"custom-1","skill":"C-EVIDENCE","independent":1,
            "estimate":{"forecast":[.25,.5,.25],"information_bits":.12}}],1)
        self.assertNotEqual(a["label"],b["label"])
        self.assertNotEqual(a["training"]["constraints"],b["training"]["constraints"])

    def test_temporal_evaluation_hides_future_labels(self):
        sample = Snapshot.model_validate(dict(learner="e"*32,cutoff="2026-02-01T00:00:00Z", jobs=[
            dict(key=str(i)*32,title=str(i),skills=[s],coverage=0,label=mark,
                 marked_at="2026-0"+("1" if i==0 else "3")+"-01T00:00:00Z")
            for i,(s,mark) in enumerate([("Java","follow"),("摄影","less"),("Java","follow")])]))
        self.assertEqual(evaluate([])["status"],"insufficient_data")
        self.assertEqual(evaluate([sample])["pairwise_concordance"]["full_personal"],1.)
        sample.jobs[1].label, sample.jobs[2].label = "follow", "less"
        self.assertEqual(evaluate([sample])["pairwise_concordance"]["full_personal"],0.)
        with self.assertRaises(ValueError):
            evaluate([sample,sample])


@unittest.skipUnless(os.getenv("SIMULATOR_V2_TEST_DB") == "1", "isolated PostgreSQL only")
class PreferenceTests(unittest.TestCase):
    def test_owner_revoke_and_closed_job(self):
        from isolated_database import require_isolated_conninfo
        store = SessionRepository(require_isolated_conninfo(os.environ["DATABASE_URL"]), "pref_test_"+uuid4().hex)
        schema = sql.Identifier(store.schema)
        try:
            with store.connection() as conn:
                conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
                conn.execute((Path(__file__).resolve().parents[1]/"migrations/014_job_preferences.sql").read_text())
                conn.execute("CREATE TABLE app_enterprise_jobs(job_id text PRIMARY KEY,status text, required_skills jsonb DEFAULT '[]',created_at timestamptz DEFAULT NOW())")
                conn.execute("INSERT INTO app_enterprise_jobs(job_id,status) VALUES ('a','open'),('b','closed')")
            with patch.object(job_path, "repository",store):
                job_path.set_preference("one","a","follow")
                job_path.set_preference("two","a","less")
                self.assertIsNone(job_path.current_target("two"))
                with patch.object(job_path, "plan_for_job", return_value={"job_id":"a"}):
                    self.assertEqual(job_path.current_target("one"),{"job_id":"a","new_jobs":0})
                    with store.connection() as conn:
                        conn.execute("UPDATE app_enterprise_jobs SET required_skills=to_jsonb(ARRAY['Python'])")
                        conn.execute("INSERT INTO app_enterprise_jobs(job_id,status,required_skills) VALUES ('new','open',to_jsonb(ARRAY['python']))")
                    self.assertEqual(job_path.current_target("one")["new_jobs"],1)
                    job_path.set_preference("one","new","less")
                    self.assertEqual(job_path.current_target("one")["new_jobs"],0)
                    job_path.set_preference("one","new","clear")
                with self.assertRaises(HTTPException):
                    job_path.set_preference("one","b","follow")
                job_path.set_preference("one","a","clear")
                self.assertIsNone(job_path.current_target("one"))
                with store.connection() as conn:
                    self.assertEqual(conn.execute("SELECT owner_id FROM app_student_job_preferences").fetchall(),
                                     [{"owner_id":"two"}])
        finally:
            with store.connection() as conn:
                conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(schema))
            store.close()
