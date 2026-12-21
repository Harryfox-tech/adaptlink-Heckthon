from __future__ import annotations

from collections import defaultdict

from .contracts import AnalysisConfig
from .data import course_record


def context(records: dict, config: AnalysisConfig, ledger: list[dict], major: str) -> dict:
    evidence = {e["record_id"]: e for e in ledger}
    demand = {d.id: defaultdict(float) for d in config.directions}
    counts = defaultdict(int)
    unknown_skills = []
    for row in records["jobs"]:
        item = evidence.get(row["record_id"])
        if not item or item.get("direction_id") not in demand:
            raise ValueError("岗位证据或方向映射缺失，不能计算方向分布")
        direction = item["direction_id"]
        counts[direction] += 1
        for value in item["skills"]:
            demand[direction][value["skill_id"]] += value["support"]
        if not any(v["support"] > 0 for v in item["skills"]):
            unknown_skills.append(row["record_id"])
    for direction in config.directions:
        if not counts[direction.id] or not sum(demand[direction.id].values()):
            raise ValueError(f"方向 {direction.label} 没有可用岗位技能证据，请补充当前范围资料或词表")
    supports = {}
    baseline = {}
    for rule in config.courses:
        row = course_record(rule.course_id, records)
        if not row:
            raise ValueError("课程与配置无法唯一对应")
        item = evidence.get(row["record_id"])
        if item is None:
            raise ValueError("课程证据缺失")
        supports[rule.course_id] = {v["skill_id"]: v["support"] for v in item["skills"]}
        baseline[rule.course_id] = {"hours": float(row["fields"]["hours"]), "credits": float(row["fields"]["credits"])}
    history=[r["fields"] for r in records["employment"] if r["fields"]["major"]==major]
    latest=max(history,key=lambda r:int(r["graduation_year"]))
    return {"observed_employment_rate":float(latest["employment_rate"]), "employment_year":int(latest["graduation_year"]), "demand": {k: dict(v) for k, v in demand.items()}, "postings": dict(counts),
            "supports": supports, "baseline": baseline, "jobs_without_skill_evidence": unknown_skills}


def target_intakes(config: AnalysisConfig) -> dict[str, float]:
    return {d.id: d.annual_openings.value * d.local_capture_rate.value / config.graduation_rate.value for d in config.directions}


def admission_controller(config: AnalysisConfig, ctx: dict) -> dict:
    target=config.admission_feedback.employment_reference.value
    observed=ctx["observed_employment_rate"]
    deficit=max(0,(target-observed)/target)
    multiplier=1-config.admission_feedback.adjustment_gain.value*deficit
    desired={key:value*multiplier for key,value in target_intakes(config).items()}
    return {"observed_employment_rate":observed,"observed_year":ctx["employment_year"],"reference_rate":target,
            "feedback_gain":config.admission_feedback.adjustment_gain.value,"multiplier":multiplier,"desired_intake":desired,
            "rule":"每年更新就业汇总与需求。未达登记就业目标时，按反馈增益下调市场建议规模；最终人数由课程、资源与年度调整边界共同约束。就业高于目标不自动扩招。"}


def calculate(config: AnalysisConfig, ctx: dict, choices: dict[str, dict], intake: dict[str, int]) -> dict:
    total = sum(intake.values())
    targets = target_intakes(config)
    target_total = sum(targets.values())
    skills, directions = [], []
    portfolio_gap = 0.0
    for direction in config.directions:
        demand = ctx["demand"][direction.id]
        demand_sum = sum(demand.values())
        weighted_gap = 0.0
        for skill in config.skills:
            required = demand.get(skill.id, 0)
            if not required:
                continue
            hours = sum(choices[c.course_id]["hours"] * c.reach.value * ctx["supports"][c.course_id].get(skill.id, 0)
                        for c in config.courses if c.direction_id in (None, direction.id))
            coverage = min(1.0, hours / skill.target_hours.value)
            weight = required / demand_sum
            weighted_gap += weight * (1 - coverage)
            skills.append({"direction_id": direction.id, "skill_id": skill.id, "skill": skill.label,
                           "posting_support_count": required, "demand_weight": weight, "support_hours": hours,
                           "required_hours": skill.target_hours.value, "planned_coverage": coverage,
                           "gap": 1 - coverage, "unit": "计划教学支持比例（不是掌握率）"})
        target_share = targets[direction.id] / target_total if target_total else 0
        current_share = intake.get(direction.id, 0) / total if total else 0
        portfolio_gap += target_share * weighted_gap
        directions.append({"direction_id": direction.id, "direction": direction.label,
                           "intake": intake.get(direction.id, 0), "postings": ctx["postings"].get(direction.id, 0),
                           "intake_share": current_share, "target_share": target_share,
                           "share_gap": current_share - target_share, "skill_gap": weighted_gap,
                           "annual_accessible_openings": direction.annual_openings.value * direction.local_capture_rate.value,
                           "target_intake": targets[direction.id]})
    direction_distance = 0.5 * sum(abs(d["share_gap"]) for d in directions)
    graduates = total * config.graduation_rate.value
    openings = sum(d.annual_openings.value * d.local_capture_rate.value for d in config.directions)
    return {"skill_gap": portfolio_gap, "direction_gap": direction_distance,
            "scale": {"intake": total, "expected_graduates": graduates, "accessible_openings": openings,
                      "surplus": graduates - openings, "pressure_ratio": graduates / openings if openings > 0 else None,
                      "unit": "人/年，需求使用已登记的总量与本专业份额，非招聘样本条数"},
            "skills": skills, "directions": directions}


def audit_plan(config: AnalysisConfig, choices: dict[str, dict], intake: dict[str, int]) -> dict:
    issues, usage, credits = [], defaultdict(float), {}
    total = sum(intake.values())
    base = sum(d.current_intake for d in config.directions)
    tolerance = 1e-5
    if total < max(1, base * (1 - config.intake_change_percent / 100)) - tolerance or total > base * (1 + config.intake_change_percent / 100) + tolerance:
        issues.append("年度招生调整超出登记边界")
    for d in config.directions:
        n = intake.get(d.id, 0)
        if n < d.minimum or n > d.maximum or int(n) != n:
            issues.append("方向人数上下限或整数约束不满足：" + d.label)
        amount = sum(choices[c.course_id]["credits"] for c in config.courses if c.direction_id in (None, d.id))
        credits[d.id] = amount
        if amount < config.credit_minimum - tolerance or amount > config.credit_maximum + tolerance:
            issues.append("方向学分超出边界：" + d.label)
    for c in config.courses:
        selected = choices[c.course_id]
        active = selected["hours"] > 0
        if c.mandatory and not active:
            issues.append("必修课程被移除：" + c.course_id)
        if not any(abs(o.hours - selected["hours"]) < tolerance and abs(o.credits - selected["credits"]) < tolerance for o in c.choices):
            issues.append("课程调整不在提供的选项中：" + c.course_id)
        students = (intake[c.direction_id] if c.direction_id else total) * c.reach.value if active else 0
        if students > c.maximum_students + tolerance:
            issues.append("课程修读人数超过容量：" + c.course_id)
        if active and any(choices[p]["hours"] <= 0 for p in c.prerequisites):
            issues.append("先修课程被移除：" + c.course_id)
        for use in c.resource_use:
            usage[use.resource_id] += selected["hours"] * use.per_hour * (students if use.mode == "per_student" else 1)
    resources = []
    for r in config.resources:
        value = usage[r.id]
        if value > r.capacity + tolerance:
            issues.append("资源容量超限：" + r.id)
        resources.append({"resource_id": r.id, "used": value, "capacity": r.capacity, "unit": r.unit,
                          "utilization": value / r.capacity if r.capacity else (None if value else 0), "source": r.source})
    return {"feasible": not issues, "violations": issues, "credits_by_direction": credits, "resources": resources}
