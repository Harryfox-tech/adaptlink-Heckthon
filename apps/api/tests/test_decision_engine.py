"""Synthetic, isolated numerical fixtures; never loaded into product workspaces."""
import copy
import json
import unittest

from app.analysis.contracts import AnalysisConfig
from app.analysis.data import inspect_inputs, normalize
from app.analysis.engine import run
from app.analysis.evidence import obtain_evidence
from app.analysis.forecast import calibrate
from app.analysis.metrics import audit_plan


def fixture():
    def parameter(value): return {"value": value, "origin": "assumption", "source": "isolated test assumption"}
    config = {"version": 1, "base_year": 2026, "program_years": 4, "salary_unit": "monthly median CNY",
        "evidence_mode": "provided", "skills": [{"id": "s", "label": "analysis", "target_hours": parameter(40)}],
        "directions": [{"id": "d", "label": "direction", "job_families": ["test job"], "current_intake": 100, "minimum": 80, "maximum": 120, "annual_openings": parameter(120), "local_capture_rate": parameter(1), "source": "test"}],
        "resources": [{"id": "teacher", "capacity": 80, "unit": "hours", "source": "test"}],
        "courses": [{"course_id": "c", "mandatory": True, "semester": 7, "reach": parameter(1), "maximum_students": 120,
            "choices": [{"hours": 20, "credits": 1, "change_cost": 0}, {"hours": 40, "credits": 2, "change_cost": 0.1}],
            "resource_use": [{"resource_id": "teacher", "per_hour": 1, "mode": "per_offering"}], "source": "test"}],
        "credit_minimum": 1, "credit_maximum": 2, "intake_change_percent": 20, "graduation_rate": parameter(1),"admission_feedback":{"employment_reference":parameter(.8),"adjustment_gain":parameter(.5)},
        "scenarios": [{"id": key, "demand_growth": parameter(g), "salary_growth": parameter(g), "implementation_rate": parameter(1), "employment_response": parameter(0.1), "salary_response": parameter(0.1)} for key,g in (("pessimistic",-.02),("baseline",0),("optimistic",.02))], "assumptions_reviewed": True}
    rows = {"jobs": [{"job_title": "test job", "skills": "analysis", "skill_support": json.dumps([{"skill_id":"s","support":1,"quote":"analysis"}])}],
        "curriculum": [{"course_name":"c","learning_outcomes":"analysis","hours":20,"credits":1,"skill_support":json.dumps([{"skill_id":"s","support":1,"quote":"analysis"}])}],
        "policy":[{"title":"policy","content":"analysis","skill_support":"[]"}],
        "resources":[{"resource_name":"teacher","capacity":80,"unit":"hours"}],
        "employment":[{"major":"test major","graduation_year": y,"employment_rate":.8,"starting_salary":5000,"salary_definition":"monthly median CNY"} for y in (2024,2025,2026)],
        "enrollment":[{"major":"test major","year":y,"enrollment":100} for y in range(2023,2027)]}
    snapshot = {"scope_signature":"test", "scope":{"organization":"test","major":"test major","region":"test","period":"2026","objective":"test"},"constraints":{},
        "datasets":[{"kind":kind,"id":kind,"filename":kind+".json","source_name":"isolated test","scope_signature":"test","rows":data} for kind,data in rows.items()]}
    return snapshot, config


class DecisionEngineTest(unittest.TestCase):
    def test_sponsor_national_employment_series_does_not_require_school_outcomes(self):
        snapshot, config = fixture()
        snapshot["scope"]["organization"] = "case institution without outcome history"
        dataset = next(d for d in snapshot["datasets"] if d["kind"] == "employment")
        dataset["source_name"] = "sponsor national same-major aggregate; external reference"
        self.assertTrue(inspect_inputs(snapshot, AnalysisConfig.model_validate(config))["ready"])
        result = run(snapshot, config)
        self.assertIsNotNone(result["selected_plan"])

    def test_complete_numeric_pipeline_and_cohort_lag(self):
        snapshot, config = fixture()
        result = run(snapshot, config)
        self.assertEqual(result["status"], "completed")
        self.assertAlmostEqual(result["baseline"]["skill_gap"], .5)
        plan = result["plans"][result["selected_plan"]]
        self.assertEqual(plan["choices"]["c"]["hours"], 40)
        self.assertTrue(plan["audit"]["feasible"])
        self.assertEqual(len(plan["forecast"]["rows"]),24)
        self.assertFalse(any(r["admissions_change_effective"] for r in plan["forecast"]["rows"]))
        self.assertEqual(plan["forecast"]["first_new_admissions_graduation_year"],2031)
        for metric in ("employment_rate","planned_skill_match"):
            self.assertTrue(all(0 <= r[metric] <= 1 for r in plan["forecast"]["rows"]))
        self.assertGreaterEqual(len(result["risks"]),3)

    def test_missing_data_stops_before_model(self):
        snapshot, config = fixture(); snapshot["datasets"] = []
        with self.assertRaisesRegex(ValueError,"缺少"):
            run(snapshot, config, generate=lambda *_: self.fail("must not call model"))

    def test_exact_dedup_and_stale_scope(self):
        snapshot, _ = fixture(); duplicate = copy.deepcopy(snapshot["datasets"][0]); snapshot["datasets"].append(duplicate)
        rows, duplicates = normalize(snapshot); self.assertEqual(len(rows["jobs"]),1); self.assertEqual(len(duplicates),1)
        duplicate["scope_signature"]="stale"; _, duplicates=normalize(snapshot); self.assertEqual(duplicates,[])

    def test_future_leakage_and_missing_cohort_rejected(self):
        snapshot, config=fixture(); snapshot["datasets"][-1]["rows"].pop(0)
        snapshot["datasets"][-2]["rows"][0]["graduation_year"]=2027
        check=inspect_inputs(snapshot,AnalysisConfig.model_validate(config))
        self.assertIn("enrollment.cohorts",[b["key"] for b in check["blockers"]])
        self.assertIn("employment.future",[b["key"] for b in check["blockers"]])

    def test_infeasible_does_not_invent_forecast(self):
        snapshot, config=fixture(); config["resources"][0]["capacity"]=10
        snapshot["datasets"][3]["rows"][0]["capacity"]=10
        result=run(snapshot,config)
        self.assertIsNone(result["selected_plan"])
        self.assertTrue(all(p["status"]=="infeasible" and "forecast" not in p for p in result["plans"]))

    def test_quotes_must_exist(self):
        snapshot, config=fixture(); snapshot["datasets"][0]["rows"][0]["skill_support"]='[{"skill_id":"s","support":1,"quote":"invented"}]'
        with self.assertRaisesRegex(ValueError,"引用"):
            run(snapshot,config)

    def test_source_typography_is_preserved_for_verbatim_citations(self):
        snapshot,config=fixture()
        row=snapshot["datasets"][1]["rows"][0]
        row["learning_outcomes"]="ＡＩ analysis"
        row["skill_support"]=json.dumps([{"skill_id":"s","support":1,"quote":"ＡＩ analysis"}],ensure_ascii=False)
        result=run(snapshot,config)
        evidence=next(e for e in result["evidence"] if e["record_id"].startswith("curriculum:"))
        self.assertEqual(evidence["skills"][0]["quote"],"ＡＩ analysis")

    def test_unavailable_model_never_falls_back(self):
        snapshot, config=fixture(); config["evidence_mode"]="model"
        with self.assertRaisesRegex(ValueError,"模型连接"):
            run(snapshot,config)

    def test_model_evidence_validates_and_reuses_frozen_cache(self):
        snapshot,config=fixture();config["evidence_mode"]="model";cache={};calls=[]
        def generate(system,user):
            batch=json.loads(user)["records"];calls.append(batch)
            return {"records":[{"record_id":r["record_id"],"direction_id":"d" if r["kind"]=="jobs" else None,"skills":[{"skill_id":"s","support":1,"quote":"analysis"}]} for r in batch]}
        first=run(snapshot,config,generate=generate,save=lambda key,item:cache.update({key:item}),model_id="isolated-model-contract")
        self.assertTrue(calls)
        second=run(snapshot,config,cached=cache.get,generate=lambda *_:self.fail("cached records must not call model"),model_id="isolated-model-contract")
        self.assertEqual(first,second)

    def test_lexical_is_review_required(self):
        snapshot, config=fixture(); config["evidence_mode"]="lexical_baseline"
        self.assertEqual(run(snapshot,config)["status"],"needs_review")

    def test_resource_constraint_and_independent_audit(self):
        _, config=fixture(); cfg=AnalysisConfig.model_validate(config)
        audit=audit_plan(cfg,{"c":{"hours":40,"credits":2}},{"d":121})
        self.assertFalse(audit["feasible"])

    def test_temporal_backtest_never_trains_on_test_year(self):
        fit=calibrate([(2024,.7),(2025,.8),(2026,.9)],True)
        for candidate in fit["candidates"]:
            self.assertTrue(all(f["train_through"]<f["test_year"] for f in candidate["folds"]))

    def test_config_nan_and_zero_accessible_demand(self):
        _, config=fixture(); config["directions"][0]["local_capture_rate"]["value"]=0
        with self.assertRaises(ValueError): AnalysisConfig.model_validate(config)

    def test_shared_course_support_is_not_multiplied_by_other_directions(self):
        snapshot,config=fixture()
        direction=copy.deepcopy(config["directions"][0]);direction.update(id="d2",label="second",job_families=["second job"])
        config["directions"].append(direction)
        config["courses"][0]["maximum_students"]=240
        job=copy.deepcopy(snapshot["datasets"][0]["rows"][0]);job["job_title"]="second job"
        snapshot["datasets"][0]["rows"].append(job)
        for row in snapshot["datasets"][-1]["rows"]:row["enrollment"]=200
        result=run(snapshot,config)
        self.assertEqual(result["plans"][1]["choices"]["c"]["hours"],40)
        self.assertAlmostEqual(result["plans"][1]["metrics"]["skill_gap"],0)

    def test_employment_feedback_reduces_target_without_rewriting_observations(self):
        snapshot,config=fixture();config["admission_feedback"]["employment_reference"]["value"]=1
        result=run(snapshot,config)
        self.assertAlmostEqual(result["admission_controller"]["multiplier"],.9)
        self.assertEqual(result["admission_controller"]["observed_employment_rate"],.8)

    def test_course_title_does_not_certify_support(self):
        snapshot,config=fixture();config["evidence_mode"]="lexical_baseline"
        row=snapshot["datasets"][1]["rows"][0];row.update(course_id="c",course_name="analysis",learning_outcomes="unrelated")
        result=run(snapshot,config)
        self.assertEqual(result["baseline"]["skill_gap"],1)

    def test_prerequisites_do_not_depend_on_configuration_order(self):
        snapshot,config=fixture()
        pre=copy.deepcopy(config["courses"][0]);pre.update(course_id="pre",semester=1,choices=[{"hours":10,"credits":1,"change_cost":0}])
        config["courses"][0]["prerequisites"]=["pre"];config["courses"].append(pre)
        config["credit_maximum"]=3
        row=copy.deepcopy(snapshot["datasets"][1]["rows"][0]);row.update(course_name="pre",hours=10)
        snapshot["datasets"][1]["rows"].append(row)
        self.assertTrue(run(snapshot,config)["plans"][1]["audit"]["feasible"])


if __name__ == "__main__": unittest.main()
