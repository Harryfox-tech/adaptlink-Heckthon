from unittest import TestCase
from unittest.mock import patch

from app.competition import skill_model, skill_pretrained
from app.competition.skill_decisions import job_mentions
from app.services import research_service
from test_competition_research import fixture


def patterned_market(*, holdout_target="docker", holdout_count=100):
    market = fixture()["market"]
    market.update(start_year=2024, end_year=2026, date_range=["2024-01-01", "2025-12-31"], partial_years=[2026])
    positions = {s["id"]: s["bit"] for s in market["skills"]}
    anchors = ("python", "java", "javascript", "cpp", "go", "linux", "mysql", "node", "react",
               "postgres", "git", "testing")
    patterns = [(2024, "docker", 100), (2025, holdout_target, holdout_count)]
    market["facts"] = [[y, 0, 1, 1, 1, positions[target] | positions[anchor], 1, 0, n]
                       for y, target, n in patterns for anchor in anchors]
    n = sum(row[-1] for row in market["facts"])
    market["counts"].update(unique_ads=n, eligible_before_dedup=n, city_window_raw=n, exact_duplicates=0)
    return market


class PretrainedModelTest(TestCase):
    def test_empty_account_uses_parameters_for_each_profile_without_fitting(self):
        with patch.object(research_service, "load", side_effect=AssertionError("must not load a catalog")), \
             patch.object(skill_model, "fit", side_effect=AssertionError("must not refit the base")):
            for profile, description in (("digital", "Python"), ("materials", "复合材料及热处理"), ("physical", "光电激光")):
                result = research_service.job_skills("empty", "school", None, profile, description)
                inferred = result["inference"]
                self.assertEqual(inferred["source"], "pretrained")
                self.assertEqual(inferred["status"], "trained")
                self.assertGreater(len(inferred["suggestions"]), 0)
                self.assertGreater(inferred["seed_assessment"]["year"], max(inferred["years"]))

    def test_account_model_is_used_only_when_the_exact_weights_win_on_later_ads(self):
        market = patterned_market()
        baseline = skill_pretrained.seed("digital")
        current = skill_pretrained.choose("digital", market, {})
        self.assertEqual(current.source, "adapted")
        self.assertEqual(current.adaptation["holdout_year"], 2025)
        self.assertEqual(current.adaptation["train_years"], [2024])
        self.assertEqual(max(current.fitted.years), 2024)
        mentions = job_mentions(market, "Python")
        self.assertNotEqual(skill_model.predict_fitted(market, baseline.fitted, mentions)["suggestions"][0]["id"], "docker")
        self.assertEqual(skill_model.predict_fitted(market, current.fitted, mentions)["suggestions"][0]["id"], "docker")
        self.assertEqual(skill_pretrained.choose("digital", patterned_market(holdout_target="communication"), {}).source, "pretrained")
        self.assertEqual(skill_pretrained.choose("digital", patterned_market(holdout_count=1), {}).adaptation["status"],
                         "insufficient_holdout")
        self.assertEqual(skill_pretrained.choose("digital", market, {"end_year": 2024}).adaptation["status"], "needs_later_year")
        self.assertEqual(skill_pretrained.choose("digital", market, {"end_year": 2026}).adaptation["holdout_year"], 2025)
