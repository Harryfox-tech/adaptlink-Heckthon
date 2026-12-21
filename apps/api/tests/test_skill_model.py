from collections import Counter
import unittest

import numpy as np

from app.competition import skill_model
from app.competition.skill_decisions import job_mentions
from test_competition_research import fixture


class SkillModelTest(unittest.TestCase):
    def test_closed_form_matches_explicit_per_target_denoising_objective(self):
        groups = {0: {0: 30, 3: 45, 5: 40, 1: 21}, 1: {0: 40, 6: 52, 5: 21, 2: 28}}
        table = Counter({(group, mask): n for group, rows in groups.items() for mask, n in rows.items()})
        fitted = skill_model.fit({2023: table}, 3, role_aware=True)
        p = skill_model.PARAMETERS["keep"]
        ridge = skill_model.PARAMETERS["ridge"] * sum(table.values())
        design = np.eye(3) * ridge
        cross = np.zeros((3, 3))
        for rows in groups.values():
            n = sum(rows.values())
            x = np.array([[float(mask & 1 != 0), float(mask & 2 != 0), float(mask & 4 != 0)] for mask in rows])
            weights = np.array(list(rows.values()))
            mean = weights @ x / n
            covariance = (x-mean).T @ ((x-mean) * weights[:, None])
            design += p**2 * covariance + np.diag(p*(1-p)*n*mean)
            cross += p * covariance
        for target in range(3):
            visible = [i for i in range(3) if i != target]
            expected = np.linalg.solve(design[np.ix_(visible, visible)], cross[visible, target])
            np.testing.assert_allclose(fitted[0].coefficients[visible, target], expected)
            self.assertEqual(fitted[0].coefficients[target, target], 0)
        self.assertFalse(np.allclose(fitted[0].intercept, fitted[1].intercept))

    def test_holdout_never_creates_training_vocabulary_support(self):
        cells = {2023: Counter({(0, 3): 100}), 2024: Counter({(0, 3): 60, (0, 5): 60}),
                 2025: Counter({(0, 7): 90})}
        first, second = skill_model.evaluate(cells, 3)
        self.assertEqual(first["train_years"], [2023])
        self.assertEqual(first["eligible_skills"], 2)
        self.assertAlmostEqual(first["results"]["pooled"]["methods"]["joint"]["hits_at_3"], .5)
        self.assertEqual(first["unseen_combinations"]["pooled"]["n"], 60)
        self.assertEqual(second["train_years"], [2023, 2024])

    def test_guard_preserves_candidate_set_and_uses_learned_order(self):
        model = skill_model.Model(
            coefficients=np.array([[0, .1, .3, .4, .8]] + [[0]*5]*4),
            intercept=np.zeros(5), prior=np.ones(5)*.2,
            pairs=np.array([[1, .8, .7, .6, .5]]*5), support=np.ones(5)*10,
            blend_weight=.7, total=300,
        )
        scores = model.scores(np.array([[1, 0, 0, 0, 0]]), np.array([False, True, True, True, True]))
        ranked = sorted(range(1, 5), key=lambda j: -scores["released"][0, j])
        self.assertEqual(ranked[:3], [3, 2, 1])
        self.assertNotIn(4, ranked[:3])

    def test_original_scope_and_family_context(self):
        market = fixture()["market"]
        market["partial_years"] = [2024]
        market["facts"] = [[2023, 0, 1, 1, 1, 3, 1, 0, 100],
                           [2023, 1, 3, 1, 1, 7, 1, 0, 50],
                           [2023, 0, 2, 1, 1, 3, 1, 0, 60],
                           [2024, 0, 1, 1, 1, 7, 1, 0, 200]]
        scope = {"start_year": 2023, "end_year": 2024, "source": "listed", "family": 0}
        cells, family, _ = skill_model.training_cells(market, scope)
        self.assertEqual(family, 0)
        self.assertEqual(cells, {2023: {(0, 3): 100, (1, 7): 50}})
        mentions = job_mentions(market, "必须掌握 Python。不要求 Java。")
        result = skill_model.predict(market, scope, mentions)
        self.assertEqual((result["n"], result["mode"]), (150, "role"))
        self.assertEqual([s["id"] for s in result["suggestions"]], ["cpp"])
        self.assertEqual([a["id"] for a in result["suggestions"][0]["anchors"]], ["python"])
        self.assertEqual(skill_model.predict(market, scope, job_mentions(market, "不要求 Java"))["status"], "no_anchor")

    def test_nodejs_does_not_create_an_extra_js_anchor(self):
        hits = job_mentions(fixture()["market"], "需要 Node.js 和 TypeScript")
        self.assertEqual({x["id"] for x in hits}, {"node", "typescript"})
