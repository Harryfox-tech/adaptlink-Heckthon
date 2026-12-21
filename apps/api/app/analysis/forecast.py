"""Cohort-aware conditional scenarios. No causal identification is claimed."""
from __future__ import annotations

from .contracts import AnalysisConfig
from .metrics import calculate


def prediction(history: list[tuple[int, float]], year: int, method: str) -> float:
    if method == "last_value" or len(history) < 2:
        return history[-1][1]
    elapsed = history[-1][0] - history[0][0]
    return history[-1][1] + (history[-1][1] - history[0][1]) / max(1, elapsed) * (year - history[-1][0])


def calibrate(history: list[tuple[int, float]], rate: bool) -> dict:
    def bounded(value): return min(1, max(0, value)) if rate else max(0, value)
    candidates = []
    for method in ("last_value", "drift"):
        tests = []
        for i in range(2, len(history)):
            value = bounded(prediction(history[:i], history[i][0], method))
            tests.append({"train_through": history[i-1][0], "test_year": history[i][0], "actual": history[i][1], "prediction": value, "absolute_error": abs(value-history[i][1])})
        candidates.append({"method": method, "mae": sum(t["absolute_error"] for t in tests) / len(tests) if tests else None, "folds": tests})
    winner = min(candidates, key=lambda c: c["mae"] if c["mae"] is not None else float("inf"))
    return {"method": winner["method"], "candidates": candidates, "history": [list(item) for item in history],
            "limitation": "仅使用测试年份之前的数据；少量一年期回测不能验证四年外推精度。"}


def scenarios(records: dict, scope: dict, config: AnalysisConfig, ctx: dict, plan: dict) -> dict:
    employment = sorted([r["fields"] for r in records["employment"] if r["fields"]["major"] == scope["major"]], key=lambda r: int(r["graduation_year"]))
    employment_fit = calibrate([(int(r["graduation_year"]), float(r["employment_rate"])) for r in employment], True)
    salary_fit = calibrate([(int(r["graduation_year"]), float(r["starting_salary"])) for r in employment], False)
    intakes = {}
    for row in records["enrollment"]:
        f = row["fields"]
        if f["major"] == scope["major"]: intakes[int(f["year"])] = intakes.get(int(f["year"]), 0) + int(f["enrollment"])
    baseline_intake = {d.id: d.current_intake for d in config.directions}
    baseline_match = 1 - calculate(config, ctx, ctx["baseline"], baseline_intake)["skill_gap"]
    rows = []
    for scenario in config.scenarios:
        for delta in range(1, 5):
            year = config.base_year + delta
            entry = year - config.program_years
            # Admissions are changed only after the last observed baseline year.
            new_cohort = entry > config.base_year
            base_students = intakes.get(entry, sum(baseline_intake.values()))
            plan_students = sum(plan["intake"].values()) if new_cohort else base_students
            completed_semesters = max(0, (config.base_year - entry + 1) * 2)
            hybrid = {c.course_id: plan["choices"][c.course_id] if c.semester > completed_semesters else ctx["baseline"][c.course_id] for c in config.courses}
            proposed_match = 1 - calculate(config, ctx, hybrid, plan["intake"] if new_cohort else baseline_intake)["skill_gap"]
            match = baseline_match + (proposed_match - baseline_match) * scenario.implementation_rate.value
            effect = match - baseline_match
            growth = (1 + scenario.demand_growth.value) ** delta
            demand = sum(d.annual_openings.value * d.local_capture_rate.value for d in config.directions) * growth
            base_demand = sum(d.annual_openings.value * d.local_capture_rate.value for d in config.directions)
            base_graduates = sum(baseline_intake.values()) * config.graduation_rate.value
            historic_pressure = min(1, base_demand / max(1, base_graduates))
            historical_rate = min(1, max(0, prediction(employment_fit["history"], year, employment_fit["method"])))
            salary = max(0, prediction(salary_fit["history"], year, salary_fit["method"])) * (1 + scenario.salary_growth.value) ** delta
            for variant, students, skill_match in (("status_quo", base_students, baseline_match), ("plan", plan_students, match)):
                graduates = students * config.graduation_rate.value
                pressure = min(1, demand / max(1, graduates))
                rate = min(1, max(0, historical_rate * pressure / max(1e-9, historic_pressure)))
                projected_salary = salary
                if variant == "plan":
                    rate = min(1, max(0, rate + effect * scenario.employment_response.value))
                    projected_salary = max(0, salary * (1 + effect * scenario.salary_response.value))
                rows.append({"scenario": scenario.id, "year": year, "entry_year": entry, "variant": variant,
                             "expected_graduates": graduates, "employment_rate": rate, "starting_salary": projected_salary,
                             "planned_skill_match": skill_match, "accessible_openings": demand, "admissions_change_effective": new_cohort})
    ranges = []
    for year in range(config.base_year+1, config.base_year+5):
        for variant in ("status_quo", "plan"):
            subset = [r for r in rows if r["year"] == year and r["variant"] == variant]
            ranges.append({"year": year, "variant": variant, **{metric: {"minimum": min(r[metric] for r in subset), "maximum": max(r[metric] for r in subset)} for metric in ("employment_rate", "starting_salary", "planned_skill_match")}})
    return {"rows": rows, "scenario_ranges": ranges, "backtests": {"employment_rate": employment_fit, "starting_salary": salary_fit},
            "salary_unit": config.salary_unit, "first_new_admissions_graduation_year": config.base_year + config.program_years + 1,
            "interpretation": "条件情景推演，三情景范围不是统计置信区间。技能匹配使用计划教学支持代理指标；招生自基准年之后调整，已入学届别人数不被追溯改写。响应参数不等于因果效应。"}
