import copy
import unittest

from app.competition.case_comparison import compare_routes, implementation_markdown


class ImplementationValidationTest(unittest.TestCase):
    def inputs(self):
        return [{"major":"软件工程","course_id":"TEST","before":{"credits":2,"hours":32,"theory_hours":32,"experiment_hours":0,"practice_hours":0},
                 "after":{"credits":2,"hours":32,"theory_hours":16,"experiment_hours":16,"practice_hours":0}}]

    def test_zero_delivery_exposes_lost_teaching_instead_of_claiming_conservation(self):
        value=compare_routes(self.inputs());rows=value["implementation_validation"]["rows"]
        adverse=next(x for x in rows if x["route"]=="balanced_practice" and x["scenario"]=="pessimistic")
        self.assertEqual(adverse["delivered_hours_if_no_recovery"],16)
        self.assertEqual(adverse["undelivered_hours_if_no_recovery"],16)
        self.assertEqual(adverse["practical_hour_delta"],0)
        middle=next(x for x in rows if x["route"]=="balanced_practice" and x["scenario"]=="baseline")
        self.assertEqual(middle["practical_hour_delta"],8)
        self.assertEqual(middle["undelivered_hours_if_no_recovery"],8)
        best=next(x for x in rows if x["route"]=="balanced_practice" and x["scenario"]=="optimistic")
        self.assertEqual(best["practical_hour_delta"],16)
        self.assertEqual(best["undelivered_hours_if_no_recovery"],0)
        self.assertTrue(all(x["learning_gain"] is None and x["employment_gain"] is None and x["starting_salary_gain"] is None for x in rows))
        self.assertIn("压力条件",'\n'.join(implementation_markdown(value)))

    def test_unchanged_structure_has_no_invented_gain_and_old_export_version_survives(self):
        items=self.inputs();items[0]["after"]=copy.deepcopy(items[0]["before"])
        result=compare_routes(items)
        self.assertTrue(all(x["practical_hour_delta"]==0 and x["undelivered_hours_if_no_recovery"]==0 for x in result["implementation_validation"]["rows"]))
        old=compare_routes(items,validation_version=1)
        self.assertEqual({k:v for k,v in result.items() if k!="implementation_validation"},old)
        self.assertEqual(implementation_markdown(old),[])

    def test_additional_lab_budget_is_per_course_not_net_aggregate(self):
        items=self.inputs();other=copy.deepcopy(items[0]);other["course_id"]="OTHER"
        other["before"].update(theory_hours=16,experiment_hours=16)
        other["after"].update(theory_hours=32,experiment_hours=0)
        items.append(other)
        result=compare_routes(items);row=result["rows"][-1]
        self.assertEqual(row["after"]["experiment_hours"],row["baseline"]["experiment_hours"])
        self.assertEqual(row["extra_experiment_hours_if_all_offered_once"],16)
        self.assertFalse(next(x for x in result["resource_stress"] if x["route"]=="balanced_practice" and x["additional_experiment_hours_available"]==8)["hour_budget_feasible"])
