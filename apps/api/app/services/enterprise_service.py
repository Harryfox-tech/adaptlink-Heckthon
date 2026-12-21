from __future__ import annotations

import json
import hashlib
import uuid
from datetime import datetime

import psycopg

from app.core.db import get_psycopg_conninfo
from app.schemas.enterprise import (
    CandidateDetailResponse,
    EnterpriseJobModelActionResponse,
    EnterpriseJobModelGenerateRequest,
    EnterpriseJobModelSaveRequest,
    EnterpriseRecruitmentResponse,
    EnterpriseRecruitmentFeedbackRequest,
    EnterpriseRecruitmentFeedbackResponse,
    EnterpriseSettingsResponse,
    EnterpriseSettingsUpdateRequest,
    EnterpriseSettingsUpdateResponse,
    GovernanceRuleItem,
    InterviewTemplateItem,
    Job,
    RecruitmentFlowItem,
    RolePermissionItem,
    TalentPoolResponse,
)
from app.services.agent_llm_service import llm_generate_json, should_try_real_llm
from app.services.application_service import get_enterprise_application_packages


def _ensure_catalog_tables(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_enterprise_companies (
                company_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_enterprise_jobs (
                job_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                title TEXT NOT NULL,
                location TEXT NOT NULL,
                required_skills JSONB NOT NULL,
                description TEXT,
                status TEXT NOT NULL DEFAULT 'open',
                created_by TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
        cur.execute("CREATE INDEX IF NOT EXISTS idx_enterprise_jobs_company ON app_enterprise_jobs(company_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_enterprise_jobs_status ON app_enterprise_jobs(status);")
    conn.commit()


def list_jobs(company_id: str | None = None) -> list[Job]:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return []

    try:
        with psycopg.connect(conninfo) as conn:
            _ensure_catalog_tables(conn)
            with conn.cursor() as cur:
                if company_id:
                    cur.execute(
                        """
                        SELECT job_id, company_id, title, location, required_skills, description
                        FROM app_enterprise_jobs
                        WHERE company_id = %s AND status = 'open'
                        ORDER BY created_at DESC
                        """,
                        (company_id,),
                    )
                else:
                    cur.execute(
                        """
                        SELECT job_id, company_id, title, location, required_skills, description
                        FROM app_enterprise_jobs
                        WHERE status = 'open'
                        ORDER BY created_at DESC
                        """
                    )
                rows = cur.fetchall()
        items: list[Job] = []
        for job_id, cid, title, location, required_skills, description in rows:
            skills: list[str]
            if isinstance(required_skills, list):
                skills = [str(x) for x in required_skills]
            else:
                try:
                    skills = [str(x) for x in json.loads(required_skills or "[]")]
                except Exception:  # noqa: BLE001
                    skills = []
            items.append(
                Job(
                    job_id=str(job_id),
                    company_id=str(cid),
                    title=str(title),
                    location=str(location),
                    required_skills=skills,
                    description=str(description) if description is not None else None,
                )
            )
        return items
    except Exception:  # noqa: BLE001
        return []


def create_job(company_id: str, created_by: str | None, payload: dict) -> Job:
    key = payload.get("idempotency_key")
    job_id = (
        f"job_agent_{hashlib.sha256(f'{company_id}:{key}'.encode()).hexdigest()[:20]}"
        if key else f"job_{uuid.uuid4().hex[:8]}"
    )
    title = str(payload.get("title") or "").strip()
    location = str(payload.get("location") or "").strip()
    required_skills = payload.get("required_skills") or []
    description = payload.get("description")
    if not title or not location:
        raise ValueError("title/location 不能为空")

    conninfo = get_psycopg_conninfo()
    if not conninfo:
        raise RuntimeError("数据库未配置，岗位未创建")

    with psycopg.connect(conninfo) as conn:
        _ensure_catalog_tables(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO app_enterprise_jobs (job_id, company_id, title, location, required_skills, description, status, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, 'open', %s)
                ON CONFLICT (job_id) DO NOTHING
                RETURNING job_id
                """,
                (
                    job_id,
                    company_id,
                    title,
                    location,
                    json.dumps(required_skills, ensure_ascii=False),
                    description,
                    created_by,
                ),
            )
            inserted = cur.fetchone()
            if not inserted:
                cur.execute(
                    "SELECT company_id, title, location, required_skills, description FROM app_enterprise_jobs WHERE job_id = %s",
                    (job_id,),
                )
                existing = cur.fetchone()
                if not existing or existing[0] != company_id:
                    raise ValueError("岗位幂等键冲突，请重试")
                skills = existing[3] if isinstance(existing[3], list) else json.loads(existing[3] or "[]")
                return Job(
                    job_id=job_id, company_id=company_id, title=existing[1],
                    location=existing[2], required_skills=skills, description=existing[4],
                )
        conn.commit()

    return Job(
        job_id=job_id,
        company_id=company_id,
        title=title,
        location=location,
        required_skills=[str(x) for x in required_skills],
        description=str(description) if description else None,
    )


def list_talent_pool(keyword: str | None, risk_level: str | None, min_score: float | None) -> TalentPoolResponse:
    # A platform-wide simulation history is not an opt-in enterprise talent
    # pool. Recruitment applications remain available under /applications.
    return TalentPoolResponse(items=[])


def get_candidate_detail(student_id: str, company_id: str | None = None) -> CandidateDetailResponse:
    if not company_id:
        raise ValueError("候选人资料不存在")
    packages = get_enterprise_application_packages(student_id, company_id=company_id)
    if not packages:
        raise ValueError("候选人资料不存在")
    latest = packages[0]
    from app.services.auth_service import get_student_display_name
    from app.services.career_card_service import get_shared_card
    return CandidateDetailResponse(
        student_id=student_id,
        name=get_student_display_name(student_id) or f"候选人·{student_id[-4:]}",
        major="",
        grade="",
        overall_score=None,
        strengths=latest.resume_analysis.analysis.highlights,
        risk_flags=latest.resume_analysis.analysis.risks,
        latest_simulations=[],
        ability_snapshot=[],
        recommendations=[],
        application_packages=packages,
        career_card=get_shared_card(student_id),
    )


def _normalize_weights(weight_map: dict[str, float]) -> dict[str, float]:
    cleaned: dict[str, float] = {}
    for key, value in weight_map.items():
        label = str(key).strip()
        if not label:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if 0 < number < float("inf"):
            cleaned[label] = number

    if not cleaned:
        raise ValueError("请至少填写一项能力及其有效权重。")

    total = sum(cleaned.values())
    return {k: round(v / total, 2) for k, v in cleaned.items()}


def _generate_job_model(payload: EnterpriseJobModelGenerateRequest) -> tuple[dict[str, float], list[str], str, list[str], str]:
    if should_try_real_llm():
        system_prompt = (
            "你是企业招聘建模顾问。请输出严格 JSON，不要输出 Markdown。"
            "weights 的值为数字；required_skills 和 interview_questions 为字符串数组。"
        )
        user_prompt = (
            f"岗位名称: {payload.job_name}\n"
            f"部门: {payload.department}\n"
            f"职级: {payload.level}\n"
            f"工作方式: {payload.work_mode}\n"
            f"已有必备能力: {json.dumps(payload.required_skills, ensure_ascii=False)}\n"
            f"已有权重提示: {json.dumps(payload.weight_hints, ensure_ascii=False)}\n"
            f"岗位描述: {payload.description}\n\n"
            "返回 JSON:\n"
            "{\n"
            '  "weights": {"能力A": 0.3, "能力B": 0.2},\n'
            '  "required_skills": ["能力A", "能力B"],\n'
            '  "summary": "string",\n'
            '  "interview_questions": ["string", "string", "string"]\n'
            "}"
        )
        raw, _ = llm_generate_json(system_prompt=system_prompt, user_prompt=user_prompt, temperature=0.2)
        if isinstance(raw, dict):
            weights = raw.get("weights")
            skills = raw.get("required_skills")
            questions = raw.get("interview_questions")
            summary = raw.get("summary")
            if (isinstance(weights, dict) and weights
                    and all(isinstance(k, str) and k.strip() and type(v) in (int, float) and 0 < v < float("inf")
                            for k, v in weights.items())
                    and isinstance(skills, list) and skills and all(isinstance(item, str) and item.strip() for item in skills)
                    and isinstance(questions, list) and questions and all(isinstance(item, str) and item.strip() for item in questions)
                    and isinstance(summary, str) and summary.strip()):
                return _normalize_weights(weights), skills, summary.strip(), questions[:5], "openai"
    raise ValueError("岗位能力模型暂未生成，可保留岗位信息后重试。")


def _save_job_model(
    model_id: str,
    job_name: str,
    department: str,
    level: str,
    work_mode: str,
    required_skills: list[str],
    weights: dict[str, float],
    summary: str,
    interview_questions: list[str],
    engine: str,
) -> bool:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return False

    try:
        with psycopg.connect(conninfo) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS app_enterprise_job_models (
                        model_id TEXT PRIMARY KEY,
                        job_name TEXT NOT NULL,
                        department TEXT NOT NULL,
                        level TEXT NOT NULL,
                        work_mode TEXT NOT NULL,
                        required_skills_json TEXT NOT NULL,
                        weights_json TEXT NOT NULL,
                        summary TEXT NOT NULL,
                        interview_questions_json TEXT NOT NULL,
                        engine TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute(
                    """
                    INSERT INTO app_enterprise_job_models (
                        model_id, job_name, department, level, work_mode,
                        required_skills_json, weights_json, summary, interview_questions_json, engine
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        model_id,
                        job_name,
                        department,
                        level,
                        work_mode,
                        json.dumps(required_skills, ensure_ascii=False),
                        json.dumps(weights, ensure_ascii=False),
                        summary,
                        json.dumps(interview_questions, ensure_ascii=False),
                        engine,
                    ),
                )
            conn.commit()
        return True
    except Exception:  # noqa: BLE001
        return False


def generate_enterprise_job_model(payload: EnterpriseJobModelGenerateRequest) -> EnterpriseJobModelActionResponse:
    normalized, required, summary, interview_questions, engine = _generate_job_model(payload)
    model_id = f"job_model_{uuid.uuid4().hex[:12]}"
    saved = _save_job_model(
        model_id=model_id,
        job_name=payload.job_name.strip() or "未命名岗位",
        department=payload.department.strip() or "未分配部门",
        level=payload.level.strip() or "未定义",
        work_mode=payload.work_mode.strip() or "未定义",
        required_skills=required,
        weights=normalized,
        summary=summary,
        interview_questions=interview_questions,
        engine=engine,
    )
    return EnterpriseJobModelActionResponse(
        model_id=model_id,
        job_name=payload.job_name.strip() or "未命名岗位",
        department=payload.department.strip() or "未分配部门",
        level=payload.level.strip() or "未定义",
        work_mode=payload.work_mode.strip() or "未定义",
        required_skills=required,
        weights=normalized,
        summary=summary,
        interview_questions=interview_questions,
        engine=engine,
        saved=saved,
        created_at=datetime.utcnow().isoformat(),
    )


def save_enterprise_job_model(payload: EnterpriseJobModelSaveRequest) -> EnterpriseJobModelActionResponse:
    normalized = _normalize_weights(payload.weights)
    required = [item.strip() for item in payload.required_skills if item.strip()] or list(normalized.keys())[:3]
    interview_questions = [item.strip() for item in payload.interview_questions if item.strip()][:5]
    summary = payload.summary.strip() or "已保存岗位模型。"
    model_id = f"job_model_{uuid.uuid4().hex[:12]}"
    saved = _save_job_model(
        model_id=model_id,
        job_name=payload.job_name.strip() or "未命名岗位",
        department=payload.department.strip() or "未分配部门",
        level=payload.level.strip() or "未定义",
        work_mode=payload.work_mode.strip() or "未定义",
        required_skills=required,
        weights=normalized,
        summary=summary,
        interview_questions=interview_questions,
        engine="manual",
    )
    return EnterpriseJobModelActionResponse(
        model_id=model_id,
        job_name=payload.job_name.strip() or "未命名岗位",
        department=payload.department.strip() or "未分配部门",
        level=payload.level.strip() or "未定义",
        work_mode=payload.work_mode.strip() or "未定义",
        required_skills=required,
        weights=normalized,
        summary=summary,
        interview_questions=interview_questions,
        engine="manual",
        saved=saved,
        created_at=datetime.utcnow().isoformat(),
    )


def get_enterprise_recruitment(company_id: str) -> EnterpriseRecruitmentResponse:
    from app.services.application_service import list_enterprise_applications

    applications: list[dict] = []
    while True:
        page = list_enterprise_applications(company_id, limit=500, offset=len(applications))
        applications.extend(page)
        if len(page) < 500:
            break
    interviewing = sum(1 for item in applications if item["status"] in {"面试中", "已约面试", "interviewing"})
    offered = sum(1 for item in applications if item["status"] in {"已录用", "offer", "offered"})
    return EnterpriseRecruitmentResponse(
        flow=[
            RecruitmentFlowItem(stage="收到投递", count=len(applications), owner="本企业", sla="—"),
            RecruitmentFlowItem(stage="面试中", count=interviewing, owner="本企业", sla="—"),
            RecruitmentFlowItem(stage="已录用", count=offered, owner="本企业", sla="—"),
        ],
        templates=[
            InterviewTemplateItem(stage="一面", ability="项目经历", question="请分享一个最能体现你能力的真实项目。"),
            InterviewTemplateItem(stage="二面", ability="协作沟通", question="面对跨团队分歧，你如何推进决策？"),
            InterviewTemplateItem(stage="终面", ability="复盘改进", question="请复盘一次失败经历与后续改进。"),
        ],
    )


def save_recruitment_feedback(payload: EnterpriseRecruitmentFeedbackRequest, company_id: str) -> EnterpriseRecruitmentFeedbackResponse:
    from app.services.application_service import get_enterprise_application_packages

    candidate_id = payload.candidate_id.strip()
    job_id = payload.job_id.strip()
    if not candidate_id or not job_id:
        raise ValueError("请填写有效候选人与岗位 ID")
    packages = get_enterprise_application_packages(candidate_id, company_id)
    if not any(package.job_id == job_id for package in packages):
        raise ValueError("该企业没有此候选人在该岗位的投递记录")
    feedback_id = f"fb_{uuid.uuid4().hex[:12]}"
    conninfo = get_psycopg_conninfo()
    saved = False

    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS app_enterprise_recruitment_feedback (
                            feedback_id TEXT PRIMARY KEY,
                            candidate_id TEXT NOT NULL,
                            company_id TEXT,
                            job_id TEXT NOT NULL,
                            business_score DOUBLE PRECISION NOT NULL,
                            communication_score DOUBLE PRECISION NOT NULL,
                            problem_solving_score DOUBLE PRECISION NOT NULL,
                            conclusion TEXT NOT NULL,
                            draft BOOLEAN NOT NULL,
                            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                        )
                        """
                    )
                    cur.execute("ALTER TABLE app_enterprise_recruitment_feedback ADD COLUMN IF NOT EXISTS company_id TEXT")
                    cur.execute(
                        """
                        INSERT INTO app_enterprise_recruitment_feedback (
                            feedback_id, candidate_id, company_id, job_id, business_score, communication_score, problem_solving_score, conclusion, draft
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            feedback_id,
                            candidate_id,
                            company_id,
                            job_id,
                            float(payload.business_score),
                            float(payload.communication_score),
                            float(payload.problem_solving_score),
                            payload.conclusion,
                            payload.draft,
                        ),
                    )
                conn.commit()
            saved = True
        except Exception:  # noqa: BLE001
            saved = False

    return EnterpriseRecruitmentFeedbackResponse(
        feedback_id=feedback_id,
        saved=saved,
        draft=payload.draft,
        created_at=datetime.utcnow().isoformat(),
    )


def get_enterprise_settings(company_id: str) -> EnterpriseSettingsResponse:
    conninfo = get_psycopg_conninfo()
    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS app_enterprise_settings_configs (
                            id BIGSERIAL PRIMARY KEY,
                            company_id TEXT,
                            role_rows_json TEXT NOT NULL,
                            governance_rows_json TEXT NOT NULL,
                            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                        )
                        """
                    )
                    cur.execute("ALTER TABLE app_enterprise_settings_configs ADD COLUMN IF NOT EXISTS company_id TEXT")
                    cur.execute(
                        """
                        SELECT role_rows_json, governance_rows_json
                        FROM app_enterprise_settings_configs
                        WHERE company_id = %s
                        ORDER BY created_at DESC
                        LIMIT 1
                        """,
                        (company_id,),
                    )
                    row = cur.fetchone()
            if row:
                role_rows_raw = json.loads(row[0]) if row[0] else []
                governance_rows_raw = json.loads(row[1]) if row[1] else []
                return EnterpriseSettingsResponse(
                    role_rows=[RolePermissionItem.model_validate(item) for item in role_rows_raw],
                    governance_rows=[GovernanceRuleItem.model_validate(item) for item in governance_rows_raw],
                )
        except Exception:  # noqa: BLE001
            pass

    return EnterpriseSettingsResponse(
        role_rows=[
            RolePermissionItem(role="超级管理员", perms="组织配置/模板管理/成员权限/数据导出", scope="全量"),
            RolePermissionItem(role="HR", perms="建岗/筛选/流程推进/人才库管理", scope="招聘域"),
            RolePermissionItem(role="业务面试官", perms="面试评价/能力打分/反馈补充", scope="面试域"),
            RolePermissionItem(role="校招负责人", perms="院校协同/活动排期/合作复盘", scope="校招域"),
        ],
        governance_rows=[
            GovernanceRuleItem(item="最小必要展示", rule="跨端查看默认脱敏，按角色放开字段"),
            GovernanceRuleItem(item="匿名聚合", rule="报告默认按群体输出，不展示个体隐私"),
            GovernanceRuleItem(item="导出审计", rule="所有导出记录责任人、时间与用途"),
            GovernanceRuleItem(item="回流留痕", rule="面试评分回流保留版本与变更记录"),
        ],
    )


def save_enterprise_settings(payload: EnterpriseSettingsUpdateRequest, company_id: str) -> EnterpriseSettingsUpdateResponse:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return EnterpriseSettingsUpdateResponse(saved=False, updated_at=datetime.utcnow().isoformat())

    try:
        with psycopg.connect(conninfo) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS app_enterprise_settings_configs (
                        id BIGSERIAL PRIMARY KEY,
                        company_id TEXT,
                        role_rows_json TEXT NOT NULL,
                        governance_rows_json TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cur.execute("ALTER TABLE app_enterprise_settings_configs ADD COLUMN IF NOT EXISTS company_id TEXT")
                cur.execute(
                    """
                    INSERT INTO app_enterprise_settings_configs (company_id, role_rows_json, governance_rows_json)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        company_id,
                        json.dumps([item.model_dump() for item in payload.role_rows], ensure_ascii=False),
                        json.dumps([item.model_dump() for item in payload.governance_rows], ensure_ascii=False),
                    ),
                )
            conn.commit()
        return EnterpriseSettingsUpdateResponse(saved=True, updated_at=datetime.utcnow().isoformat())
    except Exception:  # noqa: BLE001
        return EnterpriseSettingsUpdateResponse(saved=False, updated_at=datetime.utcnow().isoformat())
