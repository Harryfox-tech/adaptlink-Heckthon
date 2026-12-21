from __future__ import annotations

import math

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from .contracts import AnalysisConfig
from .metrics import admission_controller, audit_plan, calculate, target_intakes


class LinearModel:
    def __init__(self):
        self.cost, self.lower, self.upper, self.integer = [], [], [], []
        self.rows, self.lo, self.hi = [], [], []

    def variable(self, lower=0, upper=np.inf, integer=False, cost=0):
        index = len(self.cost)
        self.cost.append(float(cost)); self.lower.append(lower); self.upper.append(upper); self.integer.append(int(integer))
        return index

    def constraint(self, values, lower=-np.inf, upper=np.inf):
        self.rows.append({k: float(v) for k, v in values.items() if v}); self.lo.append(lower); self.hi.append(upper)

    def solve(self, seconds):
        rr, cc, vv = [], [], []
        for row, items in enumerate(self.rows):
            for col, value in items.items(): rr.append(row); cc.append(col); vv.append(value)
        matrix = coo_matrix((vv, (rr, cc)), shape=(len(self.rows), len(self.cost))).tocsc()
        return milp(np.asarray(self.cost), integrality=np.asarray(self.integer), bounds=Bounds(self.lower, self.upper),
                    constraints=LinearConstraint(matrix, self.lo, self.hi),
                    options={"time_limit": seconds, "mip_rel_gap": 0.001})


def solve_plan(config: AnalysisConfig, ctx: dict, change_factor: float) -> dict:
    model = LinearModel()
    base = sum(d.current_intake for d in config.directions)
    max_total = math.floor(base * (1 + config.intake_change_percent / 100))
    ns = {d.id: model.variable(d.minimum, min(d.maximum, max_total), True) for d in config.directions}
    model.constraint({n: 1 for n in ns.values()}, max(1, math.ceil(base * (1 - config.intake_change_percent / 100))), max_total)
    targets = admission_controller(config,ctx)["desired_intake"]
    target_total = sum(targets.values())
    options, exposed, direction_exposed = {}, {}, {}
    for c in config.courses:
        xs = []
        for i, option in enumerate(c.choices):
            x = model.variable(0, 0 if c.mandatory and option.hours == 0 else 1, True,
                               config.change_weight * change_factor * option.change_cost / max(1, len(config.courses)))
            options[c.course_id, i] = x; xs.append(x)
            # Exact linearization of students * selected option (binary), not a rounded relaxed solution.
            t = model.variable(0, max_total)
            exposed[c.course_id, i] = t
            selected_n = [ns[c.direction_id]] if c.direction_id else list(ns.values())
            model.constraint({t: 1, x: -max_total}, upper=0)
            model.constraint({t: 1, **{n: -1 for n in selected_n}}, upper=0)
            model.constraint({t: 1, x: -max_total, **{n: -1 for n in selected_n}}, lower=-max_total)
            for direction in config.directions:
                if c.direction_id not in (None, direction.id): continue
                if c.direction_id:
                    direction_exposed[c.course_id,i,direction.id]=t
                else:
                    td=model.variable(0,max_total)
                    n=ns[direction.id]
                    direction_exposed[c.course_id,i,direction.id]=td
                    model.constraint({td:1,x:-max_total},upper=0)
                    model.constraint({td:1,n:-1},upper=0)
                    model.constraint({td:1,x:-max_total,n:-1},lower=-max_total)
        model.constraint({x: 1 for x in xs}, 1, 1)
        active = {options[c.course_id, i]: 1 for i, o in enumerate(c.choices) if o.hours > 0}
        # An offered course must fit expected take-up; inactive zero-hour options have no exposure.
        model.constraint({**{exposed[c.course_id, i]: c.reach.value for i, o in enumerate(c.choices) if o.hours > 0},
                          **{x: -c.maximum_students for x in active}}, upper=0)
    for c in config.courses:
        active = {options[c.course_id, i]: 1 for i, o in enumerate(c.choices) if o.hours > 0}
        for pre in c.prerequisites:
            constraint = dict(active)
            for i, option in enumerate(next(r for r in config.courses if r.course_id == pre).choices):
                if option.hours > 0: constraint[options[pre, i]] = -1
            model.constraint(constraint, upper=0)
    for d in config.directions:
        credits = {options[c.course_id, i]: o.credits for c in config.courses if c.direction_id in (None, d.id) for i, o in enumerate(c.choices)}
        model.constraint(credits, config.credit_minimum, config.credit_maximum)
    for r in config.resources:
        usage = {}
        for c in config.courses:
            for use in c.resource_use:
                if use.resource_id != r.id: continue
                for i, o in enumerate(c.choices):
                    variable = exposed[c.course_id, i] if use.mode == "per_student" else options[c.course_id, i]
                    coefficient = o.hours * use.per_hour * (c.reach.value if use.mode == "per_student" else 1)
                    usage[variable] = usage.get(variable, 0) + coefficient
        model.constraint(usage, upper=r.capacity)
    for d in config.directions:
        target_share = targets[d.id] / target_total if target_total else 0
        deviation = model.variable(cost=config.direction_weight / base)
        expression = {n: -target_share for n in ns.values()}; expression[ns[d.id]] += 1
        model.constraint({deviation: 1, **{k: -v for k, v in expression.items()}}, lower=0)
        model.constraint({deviation: 1, **expression}, lower=0)
        demand = ctx["demand"][d.id]
        demand_sum = sum(demand.values())
        for skill in config.skills:
            if not demand.get(skill.id): continue
            covered = model.variable()
            model.constraint({covered: 1, ns[d.id]: -1}, upper=0)
            capacity = {covered: 1}
            for c in config.courses:
                if c.direction_id not in (None, d.id): continue
                support = ctx["supports"][c.course_id].get(skill.id, 0)
                for i, o in enumerate(c.choices):
                    capacity[direction_exposed[c.course_id, i,d.id]] = -o.hours * c.reach.value * support / skill.target_hours.value
            model.constraint(capacity, upper=0)
            gap = model.variable(cost=config.skill_weight * demand[skill.id] / demand_sum / base)
            model.constraint({gap: 1, covered: 1}, lower=target_share * base)
    scale = model.variable(cost=config.scale_weight / base)
    model.constraint({scale: 1, **{n: -1 for n in ns.values()}}, lower=-target_total)
    model.constraint({scale: 1, **{n: 1 for n in ns.values()}}, lower=target_total)
    result = model.solve(config.solver_seconds)
    if result.x is None:
        return {"status": "infeasible" if result.status == 2 else "not_solved", "solver_status": int(result.status),
                "message": "提供的学分、先修、招生或资源边界没有可行解" if result.status == 2 else "求解未完成，未返回可核验方案",
                "variables": len(model.cost), "constraints": len(model.rows)}
    if any(abs(result.x[i] - round(result.x[i])) > 1e-5 for i, flag in enumerate(model.integer) if flag):
        raise ValueError("求解器没有返回整数可行解，不能四舍五入生成方案")
    choices, changes = {}, []
    for c in config.courses:
        selected = max(range(len(c.choices)), key=lambda i: result.x[options[c.course_id, i]])
        option = c.choices[selected]
        choices[c.course_id] = {"hours": option.hours, "credits": option.credits}
        before = ctx["baseline"][c.course_id]
        if before != choices[c.course_id]:
            changes.append({"course_id": c.course_id, "before": before, "after": choices[c.course_id],
                            "reason": "在登记的课程选项和资源边界内，平衡教学支持缺口与调整成本；依据见技能与约束明细。", "source": c.source})
    intake = {key: int(round(result.x[var])) for key, var in ns.items()}
    audit = audit_plan(config, choices, intake)
    if not audit["feasible"]:
        raise ValueError("求解结果未通过独立约束复核，不作为可行方案返回：" + "；".join(audit["violations"]))
    return {"status": "optimal" if result.status == 0 else "feasible", "solver_status": int(result.status),
            "objective": float(result.fun), "relative_gap": float(result.mip_gap) if result.mip_gap is not None else None,
            "choices": choices, "intake": intake, "changes": changes, "audit": audit,
            "metrics": calculate(config, ctx, choices, intake), "change_factor": change_factor,
            "variables": len(model.cost), "constraints": len(model.rows)}


def alternatives(config: AnalysisConfig, ctx: dict) -> list[dict]:
    plans = []
    for label, factor in (("保守调整", 4), ("均衡调整", 1), ("积极调整", 0.25)):
        plan = solve_plan(config, ctx, factor)
        plan["label"] = label
        plan["identical_to"] = next((i for i, p in enumerate(plans) if plan.get("choices") and p.get("choices") == plan.get("choices") and p.get("intake") == plan.get("intake")), None)
        plans.append(plan)
    return plans
