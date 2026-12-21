from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import defaultdict

from .contracts import AnalysisConfig


ENGINE_VERSION = "decision-engine-1.0"


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def text(value) -> str:
    return unicodedata.normalize("NFKC", str(value or "")).strip()


def source_text(value) -> str:
    """Keep source typography intact so a validated quotation remains verbatim."""
    return str(value or "").strip()


def normalize(snapshot: dict) -> tuple[dict[str, list[dict]], list[dict]]:
    rows = defaultdict(list)
    index = {}
    duplicates = []
    for dataset in snapshot.get("datasets", []):
        if dataset.get("scope_signature") != snapshot["scope_signature"]:
            continue
        for ordinal, original in enumerate(dataset.get("rows", []), 2):
            row = {key: source_text(value) if isinstance(value, str) else value for key, value in original.items()}
            kind = dataset["kind"]
            key = kind + ":" + digest(row)[:24]
            reference = {"dataset_id": dataset["id"], "source": dataset["source_name"], "filename": dataset["filename"], "line": ordinal}
            if key in index:
                index[key]["sources"].append(reference)
                duplicates.append({"record_id": key, "reference": reference})
                continue
            item = {"record_id": key, "kind": kind, "fields": row, "sources": [reference]}
            index[key] = item
            rows[kind].append(item)
    return dict(rows), duplicates


def document(record: dict) -> str:
    fields = record["fields"]
    keys = {"jobs": ("job_title", "job_family", "skills", "description", "tasks"),
            "curriculum": ("course_name", "learning_outcomes", "assessment"),
            "policy": ("title", "content")}.get(record["kind"], ())
    return "\n".join(source_text(fields.get(key)) for key in keys if fields.get(key))


def course_record(rule_id: str, records: dict[str, list[dict]]) -> dict | None:
    matches = [r for r in records.get("curriculum", []) if text(r["fields"].get("course_id") or r["fields"].get("course_name")) == rule_id]
    return matches[0] if len(matches) == 1 else None


def inspect_inputs(snapshot: dict, config: AnalysisConfig | None) -> dict:
    records, duplicates = normalize(snapshot)
    blockers, warnings = [], []
    def missing(key, detail): blockers.append({"key": key, "detail": detail})
    scope = snapshot.get("scope", {})
    labels={"organization":"分析单位","major":"目标专业","region":"地区","period":"分析时段","objective":"分析目标","jobs":"岗位需求","curriculum":"课程与大纲","employment":"专业就业汇总","enrollment":"招生与毕业规模","policy":"政策与产业资料","resources":"师资与资源"}
    for key in ("organization", "major", "region", "period", "objective"):
        if not scope.get(key): missing("scope." + key, "分析范围缺少" + labels[key])
    for kind in ("jobs", "curriculum", "employment", "enrollment", "policy", "resources"):
        if not records.get(kind): missing("datasets." + kind, "当前范围缺少" + labels[kind]+"资料")
    if config is None:
        missing("configuration", "尚未提供通过校验的分析口径、课程调整边界与三个情景参数")
        return {"ready": False, "blockers": blockers, "warnings": warnings, "counts": {k: len(v) for k, v in records.items()}, "duplicate_count": len(duplicates)}
    if not config.assumptions_reviewed:
        missing("assumptions_reviewed", "请核对参数数值、来源与假设标记后确认口径")
    for rule in config.courses:
        record = course_record(rule.course_id, records)
        if record is None:
            missing("curriculum." + rule.course_id, "课程编号/名称缺失或对应多条记录，不能确定当前课程版本")
            continue
        fields = record["fields"]
        if fields.get("hours") is None or fields.get("credits") is None:
            missing("curriculum." + rule.course_id + ".hours_credits", "课程缺少现状学时或学分（候选新课程须明确填 0）")
        elif not any(abs(o.hours - float(fields["hours"])) < 1e-6 and abs(o.credits - float(fields["credits"])) < 1e-6 for o in rule.choices):
            missing("courses." + rule.course_id + ".choices", "调整选项必须包含导入的现状学时/学分，便于同口径对照")
    configured = {c.course_id for c in config.courses}
    unconfigured = [r for r in records.get("curriculum", []) if text(r["fields"].get("course_id") or r["fields"].get("course_name")) not in configured]
    if unconfigured:
        missing("courses.unconfigured", f"{len(unconfigured)} 门导入课程尚未配置边界；不能漏掉课程再宣称总学分可行")
    resources = {text(r["fields"].get("resource_name")): r["fields"] for r in records.get("resources", [])}
    if len(resources)!=len(records.get("resources",[])):
        missing("resources.duplicate", "同名资源存在多个版本，请先统一容量与单位，不能选择其中一份作为现实约束")
    for resource in config.resources:
        actual = resources.get(resource.id)
        if actual is None:
            missing("resources." + resource.id, "资源编号须与资源资料中的资源名称一致")
        elif text(actual.get("unit")) != resource.unit or abs(float(actual.get("capacity", -1)) - resource.capacity) > 1e-6:
            missing("resources." + resource.id + ".capacity", "资源数量或单位与导入资料不一致")
    employment = [r for r in records.get("employment", []) if text(r["fields"].get("major")) == scope.get("major")]
    enrollment = [r for r in records.get("enrollment", []) if text(r["fields"].get("major")) == scope.get("major")]
    for kind, selected, year_key in (("employment", employment, "graduation_year"), ("enrollment", enrollment, "year")):
        if not selected:
            missing(kind + ".major", "缺少与目标专业名称一致的 " + kind + " 记录")
        if any(int(r["fields"][year_key]) > config.base_year for r in selected):
            missing(kind + ".future", "历史校准数据包含分析基准年之后的记录，请修正时段，防止未来信息泄漏")
    years = [int(r["fields"]["graduation_year"]) for r in employment]
    if len(years) != len(set(years)):
        missing("employment.duplicate_year", "目标专业同一年度出现多种就业汇总，须先统一统计口径，不能平均重复计算")
    if len(set(years)) < 3:
        missing("employment.history", "需要至少三个年度的目标专业就业汇总才能校准并保留最低限度的时间回测")
    for row in employment:
        if row["fields"].get("starting_salary") is None or not text(row["fields"].get("salary_definition")):
            missing("employment.salary", "就业汇总缺少起薪或薪资统计口径；须统一为配置的 " + config.salary_unit)
            break
        if text(row["fields"].get("salary_definition")) != config.salary_unit:
            missing("employment.salary_unit", "历史起薪口径与配置不一致，请先统一单位和统计定义，不能直接混算")
            break
    # Direction rows represent the same intake year, not extra independent cohorts.
    if enrollment:
        by_year = defaultdict(list)
        for row in enrollment: by_year[int(row["fields"]["year"])].append(row["fields"])
        for year, values in by_year.items():
            directions = [text(r.get("direction")) for r in values]
            if len(directions) != len(set(directions)) or ("" in directions and len(directions) > 1):
                missing("enrollment.granularity", f"{year} 年存在重复方向或总计与明细混算")
        needed = set(range(config.base_year + 1 - config.program_years, config.base_year + 1))
        if needed - set(by_year):
            missing("enrollment.cohorts", "缺少在校届别的入学人数年份：" + "、".join(str(y) for y in sorted(needed - set(by_year))))
        if config.base_year not in by_year:
            missing("enrollment.base_year", "缺少基准年度招生记录")
        latest = max(int(r["fields"]["year"]) for r in enrollment)
        current_rows = [r["fields"] for r in enrollment if int(r["fields"]["year"]) == latest]
        whole = [r for r in current_rows if not r.get("direction")]
        by_direction = [r for r in current_rows if r.get("direction")]
        if len(whole) > 1 or (whole and by_direction):
            missing("enrollment.granularity", "同年度混有专业总计与方向明细或重复总计，须明确一种招生口径")
        actual = sum(int(r["enrollment"]) for r in (whole or by_direction))
        if actual != sum(d.current_intake for d in config.directions):
            missing("directions.current_intake", "方向现状人数合计与最近年度招生数不一致")
        if by_direction:
            expected={d.id:d.current_intake for d in config.directions}
            observed={}
            for row in by_direction:
                match=[d.id for d in config.directions if text(row["direction"]) in (d.id,d.label)]
                if len(match)!=1 or match[0] in observed:
                    missing("enrollment.direction", "招生方向无法唯一对应参数中的方向编号或名称")
                else: observed[match[0]]=int(row["enrollment"])
            if observed!=expected: missing("enrollment.direction_counts", "最近年度各方向实际人数与参数不一致，请逐方向核对，不能仅核对合计")
    if len(set(years)) < 6:
        warnings.append("年度历史较短：回测只支持有限的基准检查，不能证明四年预测精度或改革因果效果。")
    if config.evidence_mode == "lexical_baseline":
        warnings.append("使用词表基线，只用于方法对照；不能标记为已经验证的语义对齐结论。")
    warnings.append("课程支持指标衡量计划教学暴露，不等同于学生实际掌握率；情景差异是条件推演。")
    return {"ready": not blockers, "blockers": blockers, "warnings": warnings, "counts": {k: len(v) for k, v in records.items()}, "duplicate_count": len(duplicates)}
