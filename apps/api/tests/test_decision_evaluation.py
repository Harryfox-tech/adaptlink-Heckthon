import importlib.util
import unittest
from pathlib import Path

from app.analysis.export import csv_bytes

spec=importlib.util.spec_from_file_location("adaptation_evaluation",Path(__file__).parents[1]/"scripts"/"evaluate_adaptation.py")
evaluation=importlib.util.module_from_spec(spec);spec.loader.exec_module(evaluation)


class DecisionEvaluationTest(unittest.TestCase):
    def test_perfect_three_class_evaluation(self):
        rows=[{"pair_id":str(i),"group_id":"test-"+str(i),"split":"test","actual":label,"predicted":label} for i,label in enumerate((0,.5,1))]
        result=evaluation.evaluate(rows)
        self.assertEqual(result["macro_f1"],1);self.assertEqual(result["test_count"],3)

    def test_same_source_training_test_overlap_is_rejected(self):
        rows=[{"pair_id":str(i),"group_id":"same-course","split":split,"actual":1,"predicted":1} for i,split in enumerate(("train","test"))]
        with self.assertRaisesRegex(ValueError,"同源组"):evaluation.evaluate(rows)

    def test_export_prevents_spreadsheet_formulas(self):
        out=csv_bytes([{"course":"=SUM(1,2)","hours":40}]).decode("utf-8-sig")
        self.assertIn("'=SUM",out);self.assertIn("40",out)
