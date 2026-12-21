from __future__ import annotations

from .contracts import AnalysisConfig
from .data import ENGINE_VERSION, digest, inspect_inputs, normalize
from .evidence import obtain_evidence
from .forecast import scenarios
from .metrics import admission_controller, audit_plan, calculate, context
from .optimize import alternatives


def run(snapshot: dict, configuration: dict, *, generate=None, cached=None, save=None, progress=None, model_id="") -> dict:
    config = AnalysisConfig.model_validate(configuration)
    readiness = inspect_inputs(snapshot, config)
    if not readiness["ready"]:
        raise ValueError("；".join(b["detail"] for b in readiness["blockers"]))
    notify = progress or (lambda phase, done, total: None)
    records, duplicates = normalize(snapshot)
    notify("evidence", 0, sum(len(records.get(k, [])) for k in ("jobs", "curriculum", "policy")))
    ledger = obtain_evidence(records, config, generate=generate, cached=cached, save=save,
                             progress=lambda done, total: notify("evidence", done, total), model_id=model_id)
    ctx = context(records, config, ledger,snapshot["scope"]["major"])
    intake = {d.id: d.current_intake for d in config.directions}
    baseline = calculate(config, ctx, ctx["baseline"], intake)
    baseline_audit = audit_plan(config, ctx["baseline"], intake)
    notify("optimization", 0, 3)
    plans = alternatives(config, ctx)
    notify("simulation", 0, 1)
    for plan in plans:
        if plan["status"] in ("optimal", "feasible"):
            plan["forecast"] = scenarios(records, snapshot["scope"], config, ctx, plan)
    feasible = [i for i, p in enumerate(plans) if p["status"] in ("optimal", "feasible")]
    # Balanced objective, with explicit fallback if its solver returned no feasible incumbent.
    selected = 1 if 1 in feasible else (feasible[0] if feasible else None)
    risks = []
    def risk(id, trigger, impact, action, owner, evidence):
        risks.append({"id": id, "trigger": trigger, "impact": impact, "action": action, "owner": owner, "evidence": evidence})
    chosen = plans[selected] if selected is not None else None
    if chosen:
        for r in chosen["audit"]["resources"]:
            risk("resource:"+r["resource_id"], f"{r['resource_id']} 使用 {r['used']:g}/{r['capacity']:g} {r['unit']}", "师资或场地余量不足时，方案可能无法按期实施。", "教务与企业导师复核可用时段，锁定资源；超过容量时重新求解，不能沿用旧方案。", "教务/资源负责人", r["source"])
        risk("student_adaptation", f"涉及 {len(chosen['changes'])} 门课程调整", "课程更换与先修顺序可能增加适应成本。", "按入学届别过渡，先小范围试行，登记学习负担与修读反馈后再推广。", "专业负责人/学生工作负责人", "课程调整清单与先修约束复核")
    risk("demand_shift", "需求总量、可获得份额或方向结构偏离登记参数", "招生与培养结构可能再次偏离市场。", "每年更新真实需求与就业汇总，按同一指标重跑三情景；调整幅度仍受登记边界约束。", "高校就业部门/企业需求负责人", "需求参数来源及三情景对照")
    risk("validation", f"{len(ctx['jobs_without_skill_evidence'])} 条岗位没有词表内技能证据；年度历史有限", "词表遗漏或短期波动可能导致不稳定结论。", "使用独立标注评测集审查抽取与映射，按时间回测；保留不可判定样本，不能用模拟增益冒充真实验证。", "数据与评测负责人", "证据台账与时间回测明细")
    warnings = list(readiness["warnings"])
    if not baseline_audit["feasible"]: warnings.append("现状方案未满足登记的新边界，详见独立约束复核。")
    if selected is None: warnings.append("当前边界没有返回可行方案；未生成效果推演，请调整有依据的边界后重算。")
    if ctx["jobs_without_skill_evidence"]: warnings.append("存在未匹配岗位，需要复核词表覆盖。")
    status = "needs_review" if selected is None or config.evidence_mode != "provided" or ctx["jobs_without_skill_evidence"] else "completed"
    return {"engine_version": ENGINE_VERSION, "status": status, "input_digest": digest({"snapshot": snapshot, "configuration": configuration}),
            "readiness": readiness, "baseline": baseline, "baseline_audit": baseline_audit, "admission_controller":admission_controller(config,ctx), "plans": plans, "selected_plan": selected,
            "risks": risks, "warnings": warnings, "evidence": ledger, "duplicates": duplicates,
            "records": records, "method": {"optimization": "SciPy / HiGHS mixed-integer linear programming", "evidence_mode": config.evidence_mode,
            "forecast": "年度前向回测选择最后值/漂移基线；分届别、三情景、四年同条件对照", "model_id": model_id, "causal_effect_identified": False}}
