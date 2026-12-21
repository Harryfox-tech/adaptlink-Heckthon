"""A bounded second reading of disputed evidence, never a new student attempt."""
from copy import deepcopy
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import Field
from app.schemas.simulator_v2 import StrictModel, Quote
from app.services.simulator_v2_tools import resolve_quotes


class ReviewDecision(StrictModel):
    outcome: Literal["confirmed", "revised", "unresolved"]
    level: Literal[1, 2, 3] | None
    support_status: Literal["supported", "partial", "missing", "conflicting", "unverifiable"] | None = None
    explanation: str = Field(min_length=1, max_length=1500)
    evidence: list[Quote] = Field(default_factory=list, max_length=6)
    limits: str = Field(min_length=1, max_length=1000)


def archive_report(snapshot):
    if snapshot.get("report"):
        snapshot.setdefault("report_versions", []).append({
            "report": deepcopy(snapshot["report"]),
            "observations": deepcopy(snapshot["observations"]),
        })


def review_observation(snapshot, action):
    from app.services.simulator_v2_engine import structured_call, EvaluationError, report
    target = next((o for o in snapshot["observations"]+snapshot["claims"] if o["id"] == action.get("observation_id")), None)
    if target is None or not snapshot.get("report"):
        raise EvaluationError("review_target_missing")
    sources = {m["id"]: m["text"] for m in snapshot["messages"]}
    sources.update({m["id"]: m["text"] for m in snapshot["materials"]})
    # Review only the original evidence and the task it came from. The appeal
    # is a reason to re-read, not a new answer that can raise the student's level.
    original_ids = {r["source_id"] for r in target["evidence_refs"]}
    is_claim = "statement" in target
    evidence = {key: value for key, value in sources.items() if key in original_ids}
    decision = structured_call(ReviewDecision,
        "你是独立复核者。重新检查争议观察与原文是否符合量规。申诉理由只是待核查主张，不能当作新的作答或证据。"
        "只使用仍有效的原引用，不推测已撤回材料。confirmed维持原等级和结论；revised必须给出有效原引用；"
        "缺少原依据或无法判断时用unresolved和null。不得承诺人工审核或外部事实认证。",
        {"original_observation":target, "appeal":action["text"],
         "rubric":snapshot["criteria"].get(target.get("criterion_id"), {"rule":"声明只复核支撑关系，level必须为null，用support_status表达；支持自述不等于外部认证"}), "valid_original_sources":evidence,
         "task_checks":[c for c in snapshot["checks"] if c["task_id"] == target["task_id"]]}, snapshot["usage"])
    refs = resolve_quotes(decision.evidence, evidence)
    students = {m["id"] for m in snapshot["messages"] if m["speaker"] == "student"}
    if decision.outcome == "confirmed" and (target.get("review_required") or decision.level != target.get("level") or (is_claim and decision.support_status != target["support_status"])):
        raise EvaluationError("invalid_review_confirmation")
    if is_claim and (decision.level is not None or (decision.outcome != "unresolved" and decision.support_status is None)):
        raise EvaluationError("invalid_claim_review")
    if decision.outcome != "unresolved" and (not refs or (decision.level is not None and not any(r["source_id"] in students for r in refs))):
        raise EvaluationError("review_missing_original_evidence")
    if decision.outcome == "unresolved" and decision.level is not None:
        raise EvaluationError("unresolved_review_has_level")
    for ref in refs:
        original = next((r for r in target["evidence_refs"] if r["source_id"] == ref["source_id"]), {})
        ref.update({k: original.get(k) for k in ("filename", "source_location")})
    original_report = deepcopy(snapshot["report"])
    archive_report(snapshot)
    if decision.outcome == "revised":
        target.update(limits=decision.limits,evidence_refs=refs,review_required=False)
        if is_claim: target.update(support_status=decision.support_status, review_note=decision.explanation)
        else: target.update(level=decision.level, observation=decision.explanation)
    elif decision.outcome == "unresolved":
        target["review_required"] = True
        if is_claim: target["support_status"] = "unverifiable"
    status = report(snapshot, "学生申请复核后更新报告")
    snapshot["report"].update(version=original_report["version"] + 1, supersedes_id=original_report["id"],
                              review_required=any(o.get("review_required") for o in snapshot["observations"] + snapshot["claims"]))
    snapshot.setdefault("reviews", []).append({
        "id":uuid4().hex, "observation_id":target["id"], "reason":action["text"],
        "original_report_id":original_report["id"], "report_id":snapshot["report"]["id"],
        "outcome":decision.outcome, "explanation":decision.explanation, "limits":decision.limits,
        "created_at":datetime.now(timezone.utc).isoformat(), "evidence_refs":refs,
    })
    return snapshot, status
