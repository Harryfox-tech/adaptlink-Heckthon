import copy
import io
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from app.competition import catalog
from app.competition.skill_decisions import job_mentions, market_signals, review_portfolio
from app.services.research_service import export_bundle
from test_competition_research import fixture


class DecisionTests(unittest.TestCase):
    skills = [{"id": "a"}, {"id": "b"}]

    def test_family_composition_does_not_create_an_adjusted_association(self):
        # One family always names both terms, another never does. Within each,
        # the observed joint count equals the independent-marginals expectation.
        cells = {(2023, 0, 3): 50, (2023, 1, 0): 50}
        self.assertEqual(market_signals(cells, self.skills, [], 2023)["pairs"], [])
        cells = {(2023, 0, 3): 50, (2023, 0, 0): 50}
        pair, = market_signals(cells, self.skills, [], 2023)["pairs"]
        self.assertEqual((pair["count"], pair["expected"], pair["lift"]), (50, 25, 2))

    def test_forward_selection_and_observation_window(self):
        cells = {}
        for year, count in enumerate((14, 16, 19, 23, 28), 2021):
            cells[year, 0, 1] = count
            cells[year, 0, 0] = 100 - count
        value = market_signals(cells, self.skills, [], 2025)["forecast"]
        self.assertEqual(value["folds"][0]["chosen"], "last")
        for fold in value["folds"]:
            year = fold["year"]
            earlier = {k:n for k, n in cells.items() if k[0] < year}
            # Recalculate the target without supplying its data at fit time.
            if year == 2023:
                continue
            prior = market_signals(earlier, self.skills, [], year-1)["forecast"]
            self.assertEqual(prior["method"], fold["chosen"])
            self.assertAlmostEqual(abs(prior["predictions"][0]["share"]-cells[year, 0, 1]/100)/2, fold["mae"])
        partial = market_signals({**cells,(2026, 0, 2): 10000}, self.skills, [2026], 2026)["forecast"]
        self.assertEqual(partial, value)
        sparse = {**cells, (2025, 0, 1): 1, (2025, 0, 0): 1}
        self.assertIsNone(market_signals(sparse, self.skills, [], 2025)["forecast"]["target_year"])
        self.assertIsNone(market_signals(cells, self.skills, [2024], 2025)["forecast"]["target_year"])

    def test_overlapping_records_are_only_covered_once(self):
        result = review_portfolio({3: 100, 4: 60}, [("a", 1), ("b", 2), ("c", 4)], budget=2)
        self.assertEqual(result["chosen"], [{"id":"a","additional":100},{"id":"c","additional":60}])
        self.assertEqual((result["covered"], result["baseline_covered"]), (160,100))

    def test_curriculum_identity_and_syllabus_page(self):
        pack = fixture()
        plan = pack["campus"]["plans"][0]
        plan["source_id"] = "a"*24
        other = copy.deepcopy(plan)
        other.update(source_id="b"*24, major="计算机科学与技术")
        other["courses"][0].update(course_id="CS1", name="程序设计", source_id=other["source_id"])
        pack["campus"]["comparison_plans"] = [other]
        pack["campus"]["syllabi"] = [{"source_id":"SYL","codes":["CS1"]}]
        pack["corpus"].append({"source_id":"SYL","page":2,"text":"Python 与算法","kind":"case_syllabus"})
        a = catalog.query(pack, {})["decision"]["course_priorities"][0]
        b = catalog.query(pack, {"curriculum_source_id":other["source_id"]})["decision"]["course_priorities"][0]
        self.assertEqual((a["title_count"], a["syllabus"]), (1, []))
        self.assertEqual((b["title_count"], b["syllabus"][0]["page"]), (0, 2))
        with self.assertRaises(ValueError):
            catalog.query(pack, {"curriculum_source_id":"unknown"})

    def test_jd_retains_context_and_unknown_terms(self):
        market = fixture()["market"]
        hits = job_mentions(market, "Python 必备，Java 优先。不要求掌握 Docker。")
        self.assertEqual({h["id"]:h["status"] for h in hits}, {"python":"必备","java":"偏好","docker":"非硬性要求"})
        self.assertEqual(job_mentions(market, "独立统筹展厅布置"), [])
        self.assertEqual(job_mentions(market, "Python必备。Python优先。")[0]["status"], "待判读")

    def test_saved_old_and_new_briefs_replay_without_dependencies(self):
        pack = fixture()
        for flag in (False, True):
            result = catalog.brief(pack, {}, decisions=flag)
            with tempfile.TemporaryDirectory() as folder:
                with zipfile.ZipFile(io.BytesIO(export_bundle(pack, {}, result))) as z:
                    z.extractall(folder)
                subprocess.run([sys.executable, "-S", str(Path(folder)/"run.py")], check=True, capture_output=True)
