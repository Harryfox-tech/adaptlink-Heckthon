"""Account-scoped preparation for industry/education analysis. No fabricated results."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import uuid
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import urlsplit

import psycopg
from psycopg.types.json import Jsonb

from app.core.db import get_psycopg_conninfo
from app.schemas.adaptation import (
    AdaptationWorkspace, AnalysisConstraints, AnalysisScope, DatasetSchema, DatasetSummary,
    ProcessStage, ReadinessCheck, WorkspaceSaveRequest,
)

MAX_IMPORT_BYTES = 10 * 1024 * 1024
MAX_IMPORT_ROWS = 20000
SCHEMAS = {
    "jobs": ("岗位需求", "岗位职责与技能要求，保留原始表述。", {"job_title": "岗位名称", "skills": "技能要求"}, {"company": "企业名称", "region": "地区", "industry": "行业", "posted_at": "发布日期", "headcount": "招聘人数", "job_family": "岗位族", "description": "岗位描述", "tasks": "岗位任务", "skill_support": "技能证据标注"}),
    "curriculum": ("课程与大纲", "课程目标、教学内容或考核要求；课程名称本身不作为覆盖证据。", {"course_name": "课程名称", "learning_outcomes": "学习目标"}, {"credits": "学分", "hours": "学时", "course_type": "课程类型", "semester": "学期", "course_id": "课程编号", "assessment": "考核要求", "skill_support": "技能证据标注"}),
    "employment": ("专业就业汇总", "按专业和毕业届别汇总；就业率使用 0—1 小数或带百分号的值。", {"major": "专业", "graduation_year": "毕业年份", "employment_rate": "就业率"}, {"graduates": "毕业人数", "starting_salary": "起薪", "salary_definition": "薪资口径", "alignment_rate": "对口率"}),
    "enrollment": ("招生与毕业规模", "按专业和年度记录实际人数。", {"major": "专业", "year": "年份", "enrollment": "招生人数"}, {"graduates": "毕业人数", "direction": "培养方向"}),
    "policy": ("政策与产业资料", "登记政策正文与来源，不将政策表述当作岗位数量。", {"title": "政策标题", "content": "正文"}, {"issuer": "发文机关", "published_at": "发布日期", "source_url": "来源链接", "skill_support": "技能证据标注"}),
    "resources": ("师资与资源", "记录资源容量并明确单位。", {"resource_name": "资源名称", "capacity": "可用容量", "unit": "单位"}, {"notes": "备注"}),
}
SCOPE_REQUIRED = {"organization": "分析单位", "major": "目标专业", "region": "目标地区", "period": "数据时段", "objective": "分析目标"}
STAGES = [
    ("demand", "需求梳理", ["jobs"]),
    ("gap", "培养差距", ["jobs", "curriculum"]),
    ("design", "调整方案", ["curriculum", "enrollment", "resources"]),
    ("verify", "效果复核", ["jobs", "curriculum", "employment", "enrollment"]),
    ("action", "协同落实", []),
]
CREATE_SQL = """
CREATE TABLE IF NOT EXISTS app_adaptation_workspaces (
    owner_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('school', 'enterprise')),
    revision INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (owner_id, role)
)
"""


class WorkspaceConflict(ValueError):
    pass


class WorkspaceStorageError(ValueError):
    pass


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def dataset_schemas() -> list[DatasetSchema]:
    return [DatasetSchema(kind=kind, label=spec[0], description=spec[1], required_fields=list(spec[2]), optional_fields=list(spec[3]), field_labels={**spec[2], **spec[3]}) for kind, spec in SCHEMAS.items()]


def scope_signature(scope: dict) -> str:
    normalized = AnalysisScope.model_validate(scope).model_dump()
    # An objective/constraint edit does not change which raw records were imported.
    normalized.pop("objective", None)
    return hashlib.sha256(json.dumps(normalized, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _blank_payload() -> dict:
    return {"scope": AnalysisScope().model_dump(), "constraints": AnalysisConstraints().model_dump(), "datasets": [], "events": []}


def present_workspace(owner_id: str, role: str, revision: int, payload: dict, *, updated_at: str | None = None, storage_status: str = "available", storage_message: str = "") -> AdaptationWorkspace:
    scope = AnalysisScope.model_validate(payload.get("scope", {}))
    constraints = AnalysisConstraints.model_validate(payload.get("constraints", {}))
    signature = scope_signature(scope.model_dump())
    datasets = [DatasetSummary(**{k: d[k] for k in ("id", "kind", "label", "filename", "source_name", "source_url", "row_count", "sha256", "imported_at")}, scope_matches=d.get("scope_signature") == signature) for d in payload.get("datasets", [])]
    missing_scope = [label for key, label in SCOPE_REQUIRED.items() if not getattr(scope, key)]
    checks = [ReadinessCheck(key="scope", label="分析范围", status="missing" if missing_scope else "ready", detail="待填写：" + "、".join(missing_scope) if missing_scope else "分析单位、专业、地区、时段和目标已填写；这不等同于学校归属认证。")]
    available = {d.kind for d in datasets if d.scope_matches and d.row_count > 0}
    for kind, spec in SCHEMAS.items():
        matching = [d for d in datasets if d.kind == kind and d.scope_matches]
        stale = any(d.kind == kind and not d.scope_matches for d in datasets)
        count = sum(d.row_count for d in matching)
        checks.append(ReadinessCheck(key=kind, label=spec[0], status="ready" if count else "needs_review" if stale else "missing", detail=f"当前范围已导入 {count} 条记录；尚未完成专业分析。" if count else "分析范围已改变，请核对原资料并重新导入。" if stale else "尚未导入真实资料。"))
    curriculum = [row for d in payload.get("datasets", []) if d.get("kind") == "curriculum" and d.get("scope_signature") == signature for row in d.get("rows", [])]
    credits = [row["credits"] for row in curriculum if row.get("credits") is not None]
    if credits:
        total = round(sum(credits), 4)
        over = constraints.credit_limit is not None and total > constraints.credit_limit
        checks.append(ReadinessCheck(key="credits", label="课程学分检查", status="conflict" if over else "warning" if len(credits) < len(curriculum) else "ready", detail=f"已提供学分的课程合计 {total:g} 学分" + (f"，超过设定上限 {constraints.credit_limit:g}。" if over else f"；{len(curriculum) - len(credits)} 门课程缺少学分，未计入合计。" if len(credits) < len(curriculum) else "。该合计不等同于学生实际修读学分。")))
    stages = [ProcessStage(id=key, label=label, status="action_available" if key == "action" else "needs_scope" if missing_scope else "needs_data" if set(required) - available else "inputs_ready", required_datasets=required, missing_labels=[SCHEMAS[k][0] for k in required if k not in available]) for key, label, required in STAGES]
    return AdaptationWorkspace(owner_id=owner_id, role=role, revision=revision, scope=scope, constraints=constraints, datasets=datasets, checks=checks, stages=stages, events=payload.get("events", [])[-30:], updated_at=updated_at, checked_at=payload.get("checked_at"), storage_status=storage_status, storage_message=storage_message)


def get_workspace(owner_id: str, role: str) -> AdaptationWorkspace:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return present_workspace(owner_id, role, 0, _blank_payload(), storage_status="unavailable", storage_message="工作区存储尚未配置，范围编辑与资料导入暂不可用。空白模板仍可下载。")
    try:
        with psycopg.connect(conninfo, connect_timeout=5) as conn:
            row = conn.execute("SELECT revision, payload, updated_at FROM app_adaptation_workspaces WHERE owner_id = %s AND role = %s", (owner_id, role)).fetchone()
        if not row:
            return present_workspace(owner_id, role, 0, _blank_payload(), storage_status="new")
        return present_workspace(owner_id, role, row[0], row[1], updated_at=row[2].isoformat())
    except psycopg.errors.UndefinedTable:
        return present_workspace(owner_id, role, 0, _blank_payload(), storage_status="new", storage_message="首次保存会建立当前账号的准备工作区。")
    except psycopg.Error as exc:
        raise WorkspaceStorageError("工作区读取失败，请稍后重试。请勿用空白配置覆盖已有记录。") from exc


def get_curriculum_records(owner_id: str, role: str) -> list[dict]:
    """Only the authenticated account's current-scope curriculum is returned."""
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return []
    try:
        with psycopg.connect(conninfo, connect_timeout=5) as conn:
            row = conn.execute("SELECT payload FROM app_adaptation_workspaces WHERE owner_id = %s AND role = %s", (owner_id, role)).fetchone()
        if not row:
            return []
        payload = row[0]
        signature = scope_signature(payload.get("scope", {}))
        return [{**record, "source_name": dataset["source_name"], "dataset_id": dataset["id"]} for dataset in payload.get("datasets", []) if dataset.get("kind") == "curriculum" and dataset.get("scope_signature") == signature for record in dataset.get("rows", [])]
    except psycopg.errors.UndefinedTable:
        return []
    except psycopg.Error as exc:
        raise WorkspaceStorageError("课程资料读取失败，请重试。") from exc


def _mutate(owner_id: str, role: str, revision: int, change: Callable[[dict], tuple[str, str]]) -> AdaptationWorkspace:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        raise WorkspaceStorageError("工作区存储尚未配置，本次内容未保存。可先导出准备记录。")
    try:
        with psycopg.connect(conninfo, connect_timeout=5) as conn:
            conn.execute(CREATE_SQL)
            conn.execute("INSERT INTO app_adaptation_workspaces (owner_id, role, payload) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", (owner_id, role, Jsonb(_blank_payload())))
            current = conn.execute("SELECT revision, payload FROM app_adaptation_workspaces WHERE owner_id = %s AND role = %s FOR UPDATE", (owner_id, role)).fetchone()
            if current is None or current[0] != revision:
                raise WorkspaceConflict("工作区已在其他页面更新。本次输入已保留，请先导出草稿，再重新读取。")
            payload = current[1]
            action, detail = change(payload)
            payload["events"] = [*payload.get("events", []), {"id": uuid.uuid4().hex, "action": action, "detail": detail, "created_at": now_iso()}][-30:]
            row = conn.execute("UPDATE app_adaptation_workspaces SET revision = revision + 1, payload = %s, updated_at = NOW() WHERE owner_id = %s AND role = %s RETURNING revision, updated_at", (Jsonb(payload), owner_id, role)).fetchone()
        return present_workspace(owner_id, role, row[0], payload, updated_at=row[1].isoformat())
    except (WorkspaceConflict, WorkspaceStorageError, ValueError):
        raise
    except psycopg.Error as exc:
        raise WorkspaceStorageError("工作区保存失败，原记录未被替换。请保留输入并稍后重试。") from exc


def save_workspace(owner_id: str, role: str, request: WorkspaceSaveRequest) -> AdaptationWorkspace:
    def change(payload: dict) -> tuple[str, str]:
        payload["scope"] = request.scope.model_dump()
        payload["constraints"] = request.constraints.model_dump()
        payload.pop("checked_at", None)
        return "保存分析范围", "已保存范围与现实约束；尚未执行能力匹配或效果预测。"
    return _mutate(owner_id, role, request.revision, change)


def _number(value: object, name: str, *, integer: bool = False, rate: bool = False) -> float | int:
    text = str(value).strip()
    percent = text.endswith("%")
    try:
        number = float(text[:-1] if percent else text)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{name}须为数值") from exc
    if rate and percent:
        number /= 100
    if not math.isfinite(number) or number < 0 or (rate and number > 1) or (integer and not number.is_integer()) or (percent and not rate):
        raise ValueError(f"{name}须为非负整数" if integer else f"{name}须为 0—1 小数或带百分号的值" if rate else f"{name}须为有限的非负数值")
    return int(number) if integer else number


def parse_dataset(kind: str, filename: str, content: bytes) -> list[dict]:
    if kind not in SCHEMAS:
        raise ValueError("不支持的资料类型")
    if len(content) > MAX_IMPORT_BYTES:
        raise ValueError("文件超过 10 MB，请按范围拆分后导入")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("请将文件另存为 UTF-8 编码的 CSV 或 JSON") from exc
    spec = SCHEMAS[kind]
    labels = {**spec[2], **spec[3]}
    aliases = {**{key: key for key in labels}, **{label: key for key, label in labels.items()}}
    if filename.lower().endswith(".json"):
        try:
            raw = json.loads(text)
        except (ValueError, RecursionError) as exc:
            raise ValueError("JSON 格式无效，请上传由对象组成的数组") from exc
        if not isinstance(raw, list):
            raise ValueError("JSON 须为记录数组")
    elif filename.lower().endswith(".csv"):
        try:
            reader = csv.DictReader(io.StringIO(text, newline=""))
            if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
                raise ValueError("CSV 须有不重复的表头")
            raw = []
            for record in reader:
                if None in record:
                    raise ValueError("CSV 的数据列数与表头不一致")
                if any(value and value.strip() for value in record.values()):
                    raw.append(record)
                if len(raw) > MAX_IMPORT_ROWS:
                    raise ValueError("单份资料最多 20,000 条，请拆分导入")
        except csv.Error as exc:
            raise ValueError("CSV 格式无效，请检查引号与分隔符") from exc
    else:
        raise ValueError("当前支持 UTF-8 CSV 和 JSON；请先将原始资料整理为对应字段")
    if not raw:
        raise ValueError("文件只有表头或没有有效记录；空模板不会被标记为已导入")
    if len(raw) > MAX_IMPORT_ROWS:
        raise ValueError("单份资料最多 20,000 条，请拆分导入")
    rows = []
    for index, record in enumerate(raw, 2):
        if not isinstance(record, dict):
            raise ValueError(f"第 {index} 行须为字段对象")
        row = {}
        for key, value in record.items():
            canonical = aliases.get(str(key).strip())
            if canonical:
                if canonical in row:
                    raise ValueError(f"第 {index} 行存在重复字段：{labels[canonical]}")
                if isinstance(value, (dict, list, bool)):
                    raise ValueError(f"第 {index} 行的{labels[canonical]}须为文本或数值")
                row[canonical] = str(value).strip() if value is not None else ""
        missing = [labels[key] for key in spec[2] if not row.get(key)]
        if missing:
            raise ValueError(f"第 {index} 行缺少：" + "、".join(missing))
        if any(len(str(value)) > 50000 for value in row.values()):
            raise ValueError(f"第 {index} 行单字段超过 50,000 字，请拆分原文")
        for key in ("credits", "hours", "capacity", "starting_salary", "headcount", "graduates", "enrollment", "graduation_year", "year", "employment_rate", "alignment_rate"):
            if row.get(key):
                try:
                    row[key] = _number(row[key], labels[key], integer=key in {"headcount", "graduates", "enrollment", "graduation_year", "year"}, rate=key.endswith("_rate"))
                except ValueError as exc:
                    raise ValueError(f"第 {index} 行：{exc}") from exc
            elif key in row:
                row[key] = None
        rows.append(row)
    return rows


def import_dataset(owner_id: str, role: str, revision: int, kind: str, filename: str, content: bytes, source_name: str, source_url: str) -> AdaptationWorkspace:
    source_name = source_name.strip()
    source_url = source_url.strip()
    if not source_name or len(source_name) > 200 or len(source_url) > 2000:
        raise ValueError("请填写 1—200 字的资料来源，来源链接不超过 2,000 字")
    if source_url and (urlsplit(source_url).scheme not in {"http", "https"} or not urlsplit(source_url).netloc):
        raise ValueError("来源链接须为 http 或 https 地址；不会自动访问该链接")
    rows = parse_dataset(kind, filename, content)
    digest = hashlib.sha256(content).hexdigest()
    normalized_records = sorted(json.dumps({key: value for key, value in row.items() if value not in (None, "")}, sort_keys=True, ensure_ascii=False) for row in rows)
    record_digest = hashlib.sha256("\n".join(normalized_records).encode()).hexdigest()
    def change(payload: dict) -> tuple[str, str]:
        scope = AnalysisScope.model_validate(payload.get("scope", {}))
        if any(not getattr(scope, key) for key in SCOPE_REQUIRED):
            raise ValueError("请先填写并保存完整分析范围，再导入资料")
        signature = scope_signature(scope.model_dump())
        if any((d.get("sha256") == digest or d.get("record_digest") == record_digest) and d.get("kind") == kind and d.get("scope_signature") == signature for d in payload.get("datasets", [])):
            raise ValueError("同一范围已导入此文件，请勿重复计入样本")
        if len(payload.get("datasets", [])) >= 30:
            raise ValueError("当前工作区最多保留 30 份资料，请先移除不再使用的版本")
        if sum(d.get("byte_count", 0) for d in payload.get("datasets", [])) + len(content) > 40 * 1024 * 1024:
            raise ValueError("当前工作区资料累计超过 40 MB，请移除不再使用的版本或缩小分析范围")
        payload.setdefault("datasets", []).append({"id": uuid.uuid4().hex, "kind": kind, "label": SCHEMAS[kind][0], "filename": filename.replace("\\", "/").rsplit("/", 1)[-1][:200], "source_name": source_name, "source_url": source_url, "row_count": len(rows), "sha256": digest, "record_digest": record_digest, "byte_count": len(content), "imported_at": now_iso(), "scope_signature": signature, "rows": rows})
        payload.pop("checked_at", None)
        return "导入" + SCHEMAS[kind][0], f"已验证 {len(rows)} 条记录的字段与格式；不等同于已完成专业分析。"
    return _mutate(owner_id, role, revision, change)


def remove_dataset(owner_id: str, role: str, revision: int, dataset_id: str) -> AdaptationWorkspace:
    def change(payload: dict) -> tuple[str, str]:
        existing = payload.get("datasets", [])
        selected = next((d for d in existing if d["id"] == dataset_id), None)
        if not selected:
            raise ValueError("该资料不在当前账号工作区中")
        payload["datasets"] = [d for d in existing if d["id"] != dataset_id]
        payload.pop("checked_at", None)
        return "移除资料", "已移除：" + selected["filename"]
    return _mutate(owner_id, role, revision, change)


def check_workspace(owner_id: str, role: str, revision: int) -> AdaptationWorkspace:
    def change(payload: dict) -> tuple[str, str]:
        payload["checked_at"] = now_iso()
        return "检查准备情况", "已检查分析范围、资料字段与可计算的学分边界；能力匹配及效果推演尚未执行。"
    return _mutate(owner_id, role, revision, change)
