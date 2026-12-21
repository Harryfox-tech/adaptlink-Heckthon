import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services import school_service as service
from app.schemas.school import SchoolCurriculumOptimizeRequest


class CurriculumEvidenceTests(unittest.TestCase):
    def request(self):
        return SchoolCurriculumOptimizeRequest(major="验收专业", objective="整理真实课程依据", current_rows=[{"course": "验收课程", "ability": "核验依据", "contribution": "", "market": ""}])

    def test_disabled_and_failed_models_never_generate_template_grades_or_save(self):
        with patch.object(service, "should_try_real_llm", return_value=False), patch.object(service, "_save_curriculum_plan") as save:
            with self.assertRaises(ValueError): service.optimize_school_curriculum(self.request(), owner_id="school-a")
            save.assert_not_called()
        with patch.object(service, "should_try_real_llm", return_value=True), patch.object(service, "llm_generate_json", return_value=(None, "failure")), patch.object(service, "_save_curriculum_plan") as save:
            with self.assertRaises(ValueError): service.optimize_school_curriculum(self.request(), owner_id="school-a")
            save.assert_not_called()

    def test_generated_advice_cannot_rewrite_original_course_evidence(self):
        generated = {"map_rows": [{"course": "编造的课程", "contribution": "高", "market": "匹配"}], "optimize_suggestions": ["补充课程大纲后核对覆盖。"]}
        with patch.object(service, "should_try_real_llm", return_value=True), patch.object(service, "llm_generate_json", return_value=(generated, None)), patch.object(service, "_save_curriculum_plan", return_value=True) as save:
            result = service.optimize_school_curriculum(self.request(), owner_id="school-a")
        self.assertEqual(result.map_rows[0].course, "验收课程")
        self.assertEqual(result.map_rows[0].contribution, "")
        self.assertEqual(save.call_args.kwargs["owner_id"], "school-a")

    def test_readback_query_is_scoped_to_authenticated_school(self):
        connection = MagicMock()
        connection.execute.return_value.fetchone.return_value = ("plan-1", "验收专业", "目标", json.dumps([]), json.dumps(["待复核"]), datetime.now(timezone.utc), "原约束")
        with patch.object(service, "get_psycopg_conninfo", return_value="unit-test-not-used"), patch.object(service.psycopg, "connect") as connect:
            connect.return_value.__enter__.return_value = connection
            result = service.get_school_curriculum("school-a")
        sql, args = connection.execute.call_args.args
        self.assertIn("WHERE owner_id = %s", sql)
        self.assertEqual(args, ("school-a",))
        self.assertEqual(result.plan_id, "plan-1")
        self.assertEqual(result.context_note, "原约束")


if __name__ == "__main__": unittest.main()
