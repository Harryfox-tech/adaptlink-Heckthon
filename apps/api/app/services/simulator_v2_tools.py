"""Deterministic evidence tools. No model calls or user-code execution."""
from decimal import Decimal, InvalidOperation
from hashlib import sha256


def calculate_metrics(base_count, base_total, current_count, current_total) -> dict:
    try:
        a, b, c, d = (Decimal(str(v)) for v in (base_count, base_total, current_count, current_total))
    except (InvalidOperation, ValueError):
        raise ValueError("指标必须是有限数值") from None
    if not all(v.is_finite() for v in (a,b,c,d)):
        raise ValueError("指标必须是有限数值")
    if min(a,c) < 0 or min(b,d) <= 0 or a > b or c > d:
        raise ValueError("转化人数须介于零和总人数之间，总人数必须大于零")
    before, after = a/b, c/d
    return {
        "base_rate_percent": float(before*100),
        "current_rate_percent": float(after*100),
        "absolute_percentage_points": float((after-before)*100),
        "relative_change_percent": float((after-before)/before*100) if before else None,
        "limits": "基期为零，相对变化未定义" if not before else "数值变化不证明个人因果贡献",
    }


def check_plan_constraints(tasks: list[dict], capacity_hours: float) -> dict:
    if not tasks or len(tasks) > 100:
        raise ValueError("任务数量须为1至100")
    capacity = Decimal(str(capacity_hours))
    if not capacity.is_finite() or capacity < 0:
        raise ValueError("容量须为非负有限数值")
    by_id = {t["id"]: t for t in tasks}
    if len(by_id) != len(tasks):
        raise ValueError("任务标识不能重复")
    visiting, visited = set(), set()
    def visit(tid):
        if tid not in by_id:
            raise ValueError("前置任务不存在")
        if tid in visiting:
            raise ValueError("任务依赖存在循环")
        if tid in visited:
            return
        visiting.add(tid)
        for parent in by_id[tid].get("depends_on", []):
            visit(parent)
        visiting.remove(tid)
        visited.add(tid)
    hours = Decimal(0)
    for task in tasks:
        value = Decimal(str(task["hours"]))
        if not value.is_finite() or value < 0:
            raise ValueError("工时须为非负有限数值")
        hours += value
        visit(task["id"])
    return {
        "required_hours": float(hours), "capacity_hours": float(capacity),
        "shortfall_hours": float(max(Decimal(0), hours-capacity)),
        "capacity_satisfied": hours <= capacity,
        "schedule_verified": False,
        "limits": "仅验证总量与依赖图；仍需个人可用时段、交接时间才能确认排期",
    }


def resolve_quotes(quotes, sources: dict[str, str]) -> list[dict]:
    resolved = []
    for ref in quotes:
        text = sources.get(ref.source_id)
        if text is None or ref.quote not in text:
            raise ValueError("评价引用不存在或与原文不一致")
        start = text.index(ref.quote)
        item = {
            "source_id": ref.source_id, "version": 1,
            "quote": ref.quote,
            "locator": {"start": start, "end": start+len(ref.quote)},
            "content_hash": sha256(text.encode("utf-8")).hexdigest(),
        }
        if item not in resolved:
            resolved.append(item)
    return resolved
