from dataclasses import replace
import os
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
import uuid

import psycopg

from app.competition import catalog, skill_feedback as learning
from app.services import planning_service, research_service, skill_feedback_service as service
from test_competition_research import fixture


def labeled(i, anchor="java", yes="spring", no="docker"):
    return learning.Review(learning.document_key(str(i)), (anchor,), ("docker", "sql", "spring"), yes, no)


class FeedbackModelTest(unittest.TestCase):
    def test_same_job_stays_in_one_split_and_cannot_multiply_votes(self):
        self.assertEqual(learning.document_key(" Java １２ "), learning.document_key("JAVA12"))
        row = labeled(1)
        model = learning.train([row] * 100)
        self.assertEqual(model.metrics["train_n"] + model.metrics["validation_n"], 1)
        model = learning.train([row, replace(row, preferred=row.other, other=row.preferred)])
        self.assertEqual(model.metrics["train_n"] + model.metrics["validation_n"], 0)

    def test_feedback_learns_context_dependent_opposite_orders(self):
        rows = [labeled(i) if i % 2 else labeled(i, "linux", "docker", "spring") for i in range(240)]
        model = learning.train(rows)
        self.assertEqual(model.metrics["status"], "active")
        self.assertEqual(model.order(["java"], rows[0].candidates)[0], "spring")
        self.assertEqual(model.order(["linux"], rows[0].candidates)[0], "docker")
        self.assertTrue(model.metrics["candidate_accuracy"] > model.metrics["baseline_accuracy"])

    def test_validation_disagrees_with_training_and_rejects_update(self):
        rows = [labeled(i) for i in range(160)]
        rows = [replace(r, preferred=r.other, other=r.preferred) if learning.holdout(r.document) else r for r in rows]
        model = learning.train(rows)
        self.assertEqual(model.metrics["status"], "baseline")
        self.assertLess(model.metrics["candidate_accuracy"], model.metrics["baseline_accuracy"])
        self.assertEqual(model.order(["java"], rows[0].candidates), list(rows[0].candidates))


DSN = os.getenv("DECISION_TEST_DSN", "")
SAFE = urlsplit(DSN).hostname in ("localhost", "127.0.0.1") and urlsplit(DSN).username == "adaptation_test"


@unittest.skipUnless(SAFE, "requires isolated local PostgreSQL")
class FeedbackStorageTest(unittest.TestCase):
    def setUp(self):
        self.prefix = "feedback-test-" + uuid.uuid4().hex
        self.owner = self.prefix + "A"
        for module in (service, research_service):
            connection = patch.object(module, "connect", side_effect=lambda: psycopg.connect(DSN))
            connection.start()
            self.addCleanup(connection.stop)
        self.pack = fixture()
        m = self.pack["market"]
        m["facts"] = [[2023, 0, 1, 1, 1, 1 | 1 << i, 1, 0, (8-i)*25] for i in range(1, 7)]
        n = sum(r[-1] for r in m["facts"])
        m["counts"].update(unique_ads=n, eligible_before_dedup=n, city_window_raw=n, exact_duplicates=0)
        self.digest = research_service.upload(self.owner, "school", catalog.encode(self.pack))["catalog"]["digest"]
        self.scope = {"start_year": 2023, "end_year": 2024}
        self.space, _ = service.cohort(m, "digital", self.scope)
        self.kwargs = dict(digest=self.digest, profile="digital", scope=self.scope, review=True)
        with service.storage():
            pass
        self.addCleanup(self.clean)

    def clean(self):
        with psycopg.connect(DSN) as conn:
            for table in ("app_skill_feedback", "app_research_catalogs"):
                conn.execute(f"DELETE FROM {table} WHERE owner_id LIKE %s", (self.prefix+"%",))

    def infer(self, text, owner=None, role="school"):
        return research_service.job_skills(owner or self.owner, role, description=text, **self.kwargs)["inference"]

    def payload(self, text, result):
        pool = result["review_candidates"]
        return dict(digest=self.digest, market_profile="digital", scope=self.scope, description=text,
                    key=result["review"]["key"], basis=result["review"]["basis"],
                    preferred=pool[-1], other=pool[0], shared=False)

    def test_persist_revise_retract_and_owner_binding(self):
        text = "熟悉 Python，有相应项目经验。"
        result = self.infer(text)
        value = self.payload(text, result)
        service.save(self.owner, "school", value)
        service.save(self.owner, "school", value)
        mine = self.infer(text)
        self.assertEqual(mine["review"]["saved"]["preferred"], value["preferred"])
        self.assertEqual(mine["feedback_learning"]["train_n"] + mine["feedback_learning"]["validation_n"], 0)
        changed = service.save(self.owner, "school", dict(value, preferred=value["other"], other=value["preferred"]))
        self.assertEqual(self.infer(text)["review"]["saved"], changed)
        peer = self.prefix+"B"
        research_service.upload(peer, "enterprise", catalog.encode(self.pack))
        with self.assertRaises(ValueError):
            service.save(peer, "enterprise", value)
        with self.assertRaises(ValueError):
            service.save(self.owner, "school", dict(value, preferred="unknown"))
        service.withdraw(peer, "enterprise", value["key"])
        self.assertIsNone(self.infer(text, peer, "enterprise")["review"]["saved"])
        self.assertEqual(self.infer(text)["review"]["saved"], changed)
        service.withdraw(self.owner, "school", value["key"])
        self.assertIsNone(self.infer(text)["review"]["saved"])

    def test_shared_learning_reaches_new_account_only_after_opt_in_and_quorum(self):
        # Seed independent, controlled annotations into the same persisted schema.
        result = self.infer("熟悉 Python")
        pool = result["review_candidates"]
        donors = [self.prefix + str(i) for i in range(3)]
        with psycopg.connect(DSN) as conn:
            for i in range(144):
                key = learning.document_key(f"业务案例{i}")
                conn.execute("""INSERT INTO app_skill_feedback VALUES
                    (%s,'enterprise',%s,%s,%s,%s,%s,%s,%s,false,now())""",
                    (donors[i % 3], self.space, key, key, ["python"], pool, pool[-1], pool[0]))
        self.assertEqual(self.infer("Python 开发")["feedback_learning"]["train_n"], 0)
        for idx, owner in enumerate(donors):
            with psycopg.connect(DSN) as conn:
                conn.execute("UPDATE app_skill_feedback SET shared=true WHERE owner_id=%s", (owner,))
            live = self.infer("Python 开发")
            self.assertEqual(live["feedback_learning"]["status"], "active" if idx == 2 else "collecting")
        self.assertEqual(live["suggestions"][0]["id"], pool[-1])
        self.assertGreater(live["suggestions"][0]["score"], live["suggestions"][1]["score"])
        self.assertIsNone(live["review"]["saved"])
        request = {"major": "软件工程", "version": 2024, "decision_year": 2026,
                   "goal": "按真实岗位核查课程要求", "skill_focus": ["python"]}
        context = planning_service._live_context(self.owner, "school", self.digest, self.scope, request)
        evidence = next(e for e in context["evidence"] if e["id"].startswith("joint_skills:"))
        self.assertIn(live["feedback_learning"]["model_id"], evidence["quote"])
        with self.assertRaises(ValueError):
            service.stop_sharing(self.owner, "school", donors[0])
        self.assertEqual(service.stop_sharing(donors[0], "enterprise", donors[0])["changed"], 48)
        self.assertEqual(self.infer("Python 开发")["suggestions"][0]["id"], pool[0])

    def test_storage_outage_serves_base_without_accepting_a_vote(self):
        with patch.object(service, "load_model", side_effect=service.WorkspaceStorageError("offline")):
            result = self.infer("熟悉 Python")
        self.assertEqual(result["status"], "trained")
        self.assertEqual(result["feedback_learning"]["status"], "unavailable")
        self.assertNotIn("review", result)

    def test_label_without_catalog_is_kept_and_compared_using_current_model(self):
        from app.competition import skill_pretrained
        from test_skill_pretrained import patterned_market

        owner = self.prefix + "new"
        text = "Python"
        data = research_service.job_skills(owner, "school", None, "digital", text, review=True)["inference"]
        market = patterned_market()
        adapted = skill_pretrained.choose("digital", market, {}).fitted
        _, after = service.review_order(market, adapted, ("python",), ("python",))
        before = data["review_candidates"]
        obsolete = next(skill for skill in before if skill not in after)
        label = self.payload(text, data)
        service.save(owner, "school", dict(label, digest=None, scope=None, preferred=obsolete,
                                            other=next(s for s in before if s != obsolete)))
        base = skill_pretrained.seed("digital").fitted
        original = service.load_model(owner, "school", self.space, market=market, fitted=base)
        adjusted = service.load_model(owner, "school", self.space, market=market, fitted=adapted)
        self.assertEqual(original.metrics["train_n"] + original.metrics["validation_n"], 1)
        self.assertEqual(adjusted.metrics["train_n"] + adjusted.metrics["validation_n"], 0)

    def test_scheduled_release_uses_only_consent_and_is_invalidated_on_withdrawal(self):
        from app.competition.skill_pretrained import seed, standard_market
        from app.services import shared_skill_training

        market = standard_market("digital")
        fitted = seed("digital").fitted
        _, pool = service.review_order(market, fitted, ("python",), ("python",))
        donors = [self.prefix + str(i) for i in range(4)]
        with psycopg.connect(DSN) as conn:
            for i in range(160):
                key = learning.document_key(f"{self.prefix}共享岗位{i}")
                conn.execute("""INSERT INTO app_skill_feedback VALUES
                    (%s,'enterprise',%s,%s,%s,%s,%s,%s,%s,%s,now(),%s,%s)""",
                    (donors[i % 4], self.space, key, key, ["python"], list(pool), pool[-1], pool[0],
                     i % 4 != 3, ["python"], ["python"]))
        self.assertEqual(service.load_model(self.owner, "school", self.space, market=market,
                                           fitted=fitted, published=True).metrics["status"], "collecting")
        dirty = shared_skill_training.train_and_publish()
        self.assertIn(self.space, dirty)
        self.assertNotIn(self.space, shared_skill_training.train_and_publish())
        active = service.load_model(self.owner, "school", self.space, market=market, fitted=fitted, published=True)
        self.assertTrue(active.metrics["published"])
        self.assertEqual(active.metrics["train_n"] + active.metrics["validation_n"], 120)
        self.assertEqual(active.order(["python"], pool)[0], pool[-1])
        same_job = learning.document_key(f"{self.prefix}共享岗位0")
        self.assertEqual(service.load_model(self.owner, "school", self.space, market=market, fitted=fitted,
                                           exclude=same_job, published=True).metrics["status"], "collecting")
        self.assertEqual(service.stop_sharing(donors[0], "enterprise", donors[0])["changed"], 40)
        self.assertEqual(service.load_model(self.owner, "school", self.space, market=market, fitted=fitted,
                                           published=True).metrics["status"], "collecting")
        self.assertEqual(shared_skill_training.train_and_publish()[self.space], "collecting")
