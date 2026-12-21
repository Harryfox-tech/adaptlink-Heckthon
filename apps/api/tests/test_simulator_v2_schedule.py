import sys
import unittest
from copy import deepcopy
from pathlib import Path
from pydantic import ValidationError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.schemas.simulator_v2 import AcademicPlan, StudentAction
from app.services.simulator_v2_schedule import check_schedule


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        rows=[("A","P1",0,9,12),("B","P2",1,9,15),("C","P1",2,9,12),("C","P3",2,12,13),("D","P3",3,9,14)]
        self.plan={"reduced_scope":True,"tradeoff":"放弃细分分析，只做总量；前一任务完成后即时交接。",
                   "blocks":[dict(zip(("task","person","day","start","end"),r)) for r in rows],
                   "availability":[dict(zip(("person","day","start","end"),r[1:])) for r in rows]}

    def test_capacity_dependencies_and_confirmed_windows_can_all_pass(self):
        checked=check_schedule(AcademicPlan.model_validate(self.plan).model_dump())
        self.assertTrue(checked["schedule_verified"])
        self.assertEqual(checked["assigned_hours"],{"P1":6,"P2":6,"P3":6})
        self.assertEqual(checked["required_hours"],18)

    def test_total_hours_alone_never_confirms_schedule(self):
        self.plan["availability"]=[]
        checked=check_schedule(self.plan)
        self.assertFalse(checked["schedule_verified"])
        self.assertIn("尚未填写个人可用时段",checked["conflicts"])

    def test_dependency_overlap_and_person_capacity_fail(self):
        self.plan["blocks"][-1].update(person="P1",day=0,start=10,end=15)
        checked=check_schedule(self.plan)
        self.assertFalse(checked["schedule_verified"])
        self.assertTrue(any("前置" in issue for issue in checked["conflicts"]))
        self.assertTrue(any("重叠" in issue for issue in checked["conflicts"]))
        self.assertTrue(any("上限" in issue for issue in checked["conflicts"]))

    def test_new_task_cannot_use_old_people_tasks_or_hours(self):
        checked=check_schedule(self.plan,transfer=True)
        self.assertFalse(checked["schedule_verified"])
        self.assertTrue(any("以外" in issue for issue in checked["conflicts"]))

    def test_invalid_time_or_unexplained_scope_change_rejected(self):
        for updates in [{"end":9},{"start":float("nan")},{"day":5}]:
            invalid=deepcopy(self.plan)
            invalid["blocks"][0].update(updates)
            with self.assertRaises(ValidationError): AcademicPlan.model_validate(invalid)
        self.plan["tradeoff"]=" "
        with self.assertRaises(ValidationError):AcademicPlan.model_validate(self.plan)
        with self.assertRaises(ValidationError):StudentAction(type="submit_plan")
