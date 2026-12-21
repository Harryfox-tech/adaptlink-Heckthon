from __future__ import annotations

import json
import hashlib
import uuid
from datetime import datetime, timezone

import psycopg

from app.core.db import get_psycopg_conninfo
from app.schemas.school import (
    GovernanceRuleItem,
    RolePermissionItem,
    SchoolCurriculumOptimizeRequest,
    SchoolCurriculumOptimizeResponse,
    SchoolCurriculumResponse,
    SchoolProjectItem,
    SchoolProjectPublishRequest,
    SchoolProjectPublishResponse,
    SchoolProjectQuestionGenerateRequest,
    SchoolProjectQuestionGenerateResponse,
    SchoolProjectsResponse,
    SchoolSettingsResponse,
    SchoolSettingsUpdateRequest,
    SchoolSettingsUpdateResponse,
    SchoolStudentDetailResponse,
    StudentSummary,
)
from app.services.agent_llm_service import llm_generate_json, should_try_real_llm


def list_school_students(risk_level: str | None, min_score: float | None) -> list[StudentSummary]:
    # School accounts are not linked to a student roster. Global simulation
    # records cannot be presented as this school's students.
    return []


def get_school_student_detail(student_id: str) -> SchoolStudentDetailResponse:
    raise ValueError("高校账号尚未绑定学生名册；请查看学生主动分享的授权训练摘要")


def _optimize_curriculum(payload: SchoolCurriculumOptimizeRequest) -> tuple[list[dict], list[str], str]:
    if not payload.major.strip() or not payload.objective.strip() or any(not row.course.strip() or not row.ability.strip() for row in payload.current_rows):
        raise ValueError("请填写真实专业、培养目标以及课程与能力信息")
    if not should_try_real_llm():
        raise ValueError("课程建议服务尚未启用，本次未生成结果。填写内容可以保留，不能用模板替代真实分析。")
    current_rows = [row.model_dump() for row in payload.current_rows]
    llm_json, _ = llm_generate_json(
        system_prompt="你是高校课程讨论助手。仅依据用户提供的材料提出待复核建议，返回 JSON optimize_suggestions 字符串数组。不能编造学校事实、贡献等级、就业统计或市场匹配结论。材料不足时说明需要补充什么。",
        user_prompt=json.dumps({"major": payload.major, "objective": payload.objective, "constraints": payload.context_note, "user_provided_courses": current_rows}, ensure_ascii=False),
        temperature=0.2,
    )
    raw = llm_json.get("optimize_suggestions", []) if isinstance(llm_json, dict) else []
    suggestions = [item.strip() for item in raw if isinstance(item, str) and item.strip()] if isinstance(raw, list) else []
    if not suggestions:
        raise ValueError("课程建议未完成，原始课程内容已保留，请稍后重试。")
    # Generative advice cannot rewrite user evidence or invent contribution levels.
    return current_rows, suggestions[:12], "openai"


def get_school_curriculum(owner_id: str) -> SchoolCurriculumResponse:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return SchoolCurriculumResponse(map_rows=[], optimize_suggestions=[])
    try:
        with psycopg.connect(conninfo, connect_timeout=5) as conn:
            row = conn.execute("SELECT plan_id, major, objective, map_rows_json, optimize_suggestions_json, created_at, context_note FROM app_school_curriculum_plans WHERE owner_id = %s ORDER BY created_at DESC LIMIT 1", (owner_id,)).fetchone()
        if not row:
            return SchoolCurriculumResponse(map_rows=[], optimize_suggestions=[])
        return SchoolCurriculumResponse(plan_id=row[0], major=row[1], objective=row[2], map_rows=json.loads(row[3]), optimize_suggestions=json.loads(row[4]), created_at=row[5].isoformat(), context_note=row[6] or "")
    except (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedColumn):
        # Historical plans without an owner are never exposed to other accounts.
        return SchoolCurriculumResponse(map_rows=[], optimize_suggestions=[])
    except psycopg.Error as exc:
        raise ValueError("课程记录读取失败，请稍后重试，避免覆盖已有内容。") from exc


def _save_curriculum_plan(
    plan_id: str,
    major: str,
    objective: str,
    map_rows: list[dict],
    optimize_suggestions: list[str],
    engine: str,
    owner_id: str,
    context_note: str,
) -> bool:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return False

    try:
        with psycopg.connect(conninfo) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS app_school_curriculum_plans (
                        plan_id TEXT PRIMARY KEY,
                        major TEXT NOT NULL,
                        objective TEXT NOT NULL,
                        map_rows_json TEXT NOT NULL,
                        optimize_suggestions_json TEXT NOT NULL,
                        engine TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute("ALTER TABLE app_school_curriculum_plans ADD COLUMN IF NOT EXISTS owner_id TEXT")
                cur.execute("ALTER TABLE app_school_curriculum_plans ADD COLUMN IF NOT EXISTS context_note TEXT NOT NULL DEFAULT ''")
                cur.execute(
                    """
                    INSERT INTO app_school_curriculum_plans (
                        plan_id, major, objective, map_rows_json, optimize_suggestions_json, engine, owner_id, context_note
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        plan_id,
                        major,
                        objective,
                        json.dumps(map_rows, ensure_ascii=False),
                        json.dumps(optimize_suggestions, ensure_ascii=False),
                        engine,
                        owner_id,
                        context_note,
                    ),
                )
            conn.commit()
        return True
    except Exception:  # noqa: BLE001
        return False


def optimize_school_curriculum(payload: SchoolCurriculumOptimizeRequest, *, owner_id: str) -> SchoolCurriculumOptimizeResponse:
    map_rows, optimize_suggestions, engine = _optimize_curriculum(payload)
    plan_id = f"curr_plan_{uuid.uuid4().hex[:12]}"
    saved = _save_curriculum_plan(
        plan_id=plan_id,
        major=payload.major.strip() or "未命名专业",
        objective=payload.objective.strip() or "未设置目标",
        map_rows=map_rows,
        optimize_suggestions=optimize_suggestions,
        engine=engine,
        owner_id=owner_id,
        context_note=payload.context_note,
    )
    return SchoolCurriculumOptimizeResponse(
        plan_id=plan_id,
        major=payload.major.strip() or "未命名专业",
        objective=payload.objective.strip() or "未设置目标",
        map_rows=map_rows,
        optimize_suggestions=optimize_suggestions,
        engine=engine,
        saved=saved,
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def get_school_projects(owner: str) -> SchoolProjectsResponse:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        raise ValueError("数据库未配置，无法读取已发布项目")
    try:
        with psycopg.connect(conninfo) as conn:
            rows = conn.execute(
                """SELECT project_id, name, need, slots, status, created_at FROM app_school_projects
                   WHERE created_by = %s AND left(name, 6) <> '【本地示例】'
                   ORDER BY created_at DESC, project_id DESC""", (owner,),
            ).fetchall()
    except (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedColumn):
        rows = []
    except Exception as exc:
        raise ValueError("暂时无法读取已发布项目") from exc
    return SchoolProjectsResponse(projects=[
        SchoolProjectItem(
            project_id=str(row[0]), name=str(row[1]), need=str(row[2]),
            slots=int(row[3]), status=str(row[4]), created_at=row[5].isoformat(),
        ) for row in rows
    ])


def publish_school_project(payload: SchoolProjectPublishRequest, created_by: str) -> SchoolProjectPublishResponse:
    name, need = payload.name.strip(), payload.need.strip()
    if not name or not need or payload.status != "招募中":
        raise ValueError("请填写有效项目名称和方向；新发布项目状态须为招募中")
    project_id = (
        f"proj_{hashlib.sha256(f'{created_by}:{payload.idempotency_key}'.encode()).hexdigest()[:20]}"
        if payload.idempotency_key else f"proj_{uuid.uuid4().hex[:12]}"
    )
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        raise ValueError("数据库未配置，项目未发布")
    try:
        with psycopg.connect(conninfo) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS app_school_projects (
                        project_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        need TEXT NOT NULL,
                        slots INTEGER NOT NULL,
                        status TEXT NOT NULL,
                        created_by TEXT,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute("ALTER TABLE app_school_projects ADD COLUMN IF NOT EXISTS created_by TEXT")
                cur.execute(
                    """
                    INSERT INTO app_school_projects (project_id, name, need, slots, status, created_by)
                    VALUES (%s, %s, %s, %s, '招募中', %s)
                    ON CONFLICT (project_id) DO NOTHING
                    RETURNING created_at
                    """,
                    (project_id, name, need, int(payload.slots), created_by),
                )
                inserted = cur.fetchone()
                if inserted:
                    created_at = inserted[0]
                else:
                    cur.execute(
                        "SELECT name, need, slots, status, created_by, created_at FROM app_school_projects WHERE project_id = %s",
                        (project_id,),
                    )
                    existing = cur.fetchone()
                    if not existing or existing[4] != created_by:
                        raise ValueError("项目幂等键冲突，请重试")
                    name, need, slots, status, _owner, created_at = existing
                    return SchoolProjectPublishResponse(
                        project_id=project_id, name=name, need=need, slots=slots,
                        status=status, saved=True, created_at=created_at.isoformat(),
                    )
            conn.commit()
    except Exception as exc:
        raise ValueError("项目未保存，请稍后重试") from exc

    return SchoolProjectPublishResponse(
        project_id=project_id,
        name=name,
        need=need,
        slots=int(payload.slots),
        status="招募中",
        saved=True,
        created_at=created_at.isoformat(),
    )


def generate_school_project_questions(payload: SchoolProjectQuestionGenerateRequest) -> SchoolProjectQuestionGenerateResponse:
    if should_try_real_llm():
        system_prompt = "你是高校项目导师，请输出严格 JSON，不要 Markdown。"
        user_prompt = (
            f"项目名称: {payload.name}\n"
            f"能力要求: {payload.need}\n"
            "请生成 5 条结构化面试问题。输出 JSON: {\"questions\": [\"...\"]}"
        )
        llm_json, _ = llm_generate_json(system_prompt=system_prompt, user_prompt=user_prompt, temperature=0.2)
        if isinstance(llm_json, dict):
            questions = [str(item).strip() for item in llm_json.get("questions", []) if str(item).strip()]
            if questions:
                return SchoolProjectQuestionGenerateResponse(questions=questions[:5], engine="openai")

    raise ValueError("项目题目暂未生成，请稍后重试。")


def get_school_settings(owner_id: str) -> SchoolSettingsResponse:
    conninfo = get_psycopg_conninfo()
    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS app_school_settings_configs (
                            id BIGSERIAL PRIMARY KEY,
                            owner_id TEXT,
                            role_rows_json TEXT NOT NULL,
                            governance_rows_json TEXT NOT NULL,
                            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                        )
                        """
                    )
                    cur.execute("ALTER TABLE app_school_settings_configs ADD COLUMN IF NOT EXISTS owner_id TEXT")
                    cur.execute(
                        """
                        SELECT role_rows_json, governance_rows_json
                        FROM app_school_settings_configs
                        WHERE owner_id = %s
                        ORDER BY created_at DESC
                        LIMIT 1
                        """,
                        (owner_id,),
                    )
                    row = cur.fetchone()
            if row:
                role_rows_raw = json.loads(row[0]) if row[0] else []
                governance_rows_raw = json.loads(row[1]) if row[1] else []
                return SchoolSettingsResponse(
                    role_rows=[RolePermissionItem.model_validate(item) for item in role_rows_raw],
                    governance_rows=[GovernanceRuleItem.model_validate(item) for item in governance_rows_raw],
                )
        except Exception:  # noqa: BLE001
            pass

    return SchoolSettingsResponse(
        role_rows=[
            RolePermissionItem(role="校级管理员", perms="全校数据/专业比较/校企全局配置", scope="校级"),
            RolePermissionItem(role="学院管理员", perms="学院学生/课程/报告管理", scope="院级"),
            RolePermissionItem(role="教师/导师", perms="课程映射/项目发布/授权查看", scope="课程与项目"),
            RolePermissionItem(role="就业老师", perms="岗位适配/去向分析/企业协同", scope="就业域"),
        ],
        governance_rows=[
            GovernanceRuleItem(item="学生隐私保护", rule="跨组织查看默认匿名，不显示敏感身份字段"),
            GovernanceRuleItem(item="报告口径统一", rule="校级/院级/专业级模板统一指标定义"),
            GovernanceRuleItem(item="反馈回流机制", rule="企业反馈入库后自动映射课程改进项"),
            GovernanceRuleItem(item="权限可追踪", rule="关键操作记录操作者与审批链"),
        ],
    )


def save_school_settings(payload: SchoolSettingsUpdateRequest, owner_id: str) -> SchoolSettingsUpdateResponse:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return SchoolSettingsUpdateResponse(saved=False, updated_at=datetime.now(timezone.utc).isoformat())

    try:
        with psycopg.connect(conninfo) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS app_school_settings_configs (
                        id BIGSERIAL PRIMARY KEY,
                        owner_id TEXT,
                        role_rows_json TEXT NOT NULL,
                        governance_rows_json TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute("ALTER TABLE app_school_settings_configs ADD COLUMN IF NOT EXISTS owner_id TEXT")
                cur.execute(
                    """
                    INSERT INTO app_school_settings_configs (owner_id, role_rows_json, governance_rows_json)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        owner_id,
                        json.dumps([item.model_dump() for item in payload.role_rows], ensure_ascii=False),
                        json.dumps([item.model_dump() for item in payload.governance_rows], ensure_ascii=False),
                    ),
                )
            conn.commit()
        return SchoolSettingsUpdateResponse(saved=True, updated_at=datetime.now(timezone.utc).isoformat())
    except Exception:  # noqa: BLE001
        return SchoolSettingsUpdateResponse(saved=False, updated_at=datetime.now(timezone.utc).isoformat())
