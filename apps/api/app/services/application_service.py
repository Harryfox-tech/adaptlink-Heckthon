from __future__ import annotations

import json
import hashlib
from datetime import datetime, timezone
from io import BytesIO
from uuid import uuid4

import psycopg

from app.core.db import get_psycopg_conninfo
from app.schemas.students import (
    ApplicationPackage,
    ApplicationSubmitRequest,
    ApplicationSubmitResponse,
    OpenJobForApplication,
    AssessmentGenerateRequest,
    AssessmentGenerateResponse,
    AssessmentQuestion,
    AssessmentResult,
    AssessmentSubmitRequest,
    ResumeAnalysisRequest,
    ResumeAnalysisResponse,
    ResumeDraftResponse,
    ResumeAnalysisResult,
    ResumeExtractResponse,
    ResumeExtractedInfo,
    ResumeSnapshot,
    SimulationDigestItem,
    StudentApplicationItem,
)
from app.services.agent_llm_service import llm_generate_json, should_try_real_llm

RESUME_ANALYSIS_STORE: dict[str, list[ResumeAnalysisResponse]] = {}
RESUME_SOURCE_STORE: dict[str, str] = {}
ASSESSMENT_STORE: dict[str, AssessmentGenerateResponse] = {}
APPLICATION_PACKAGE_STORE: dict[str, list[ApplicationPackage]] = {}

try:
    from pypdf import PdfReader
except Exception:  # noqa: BLE001
    PdfReader = None

try:
    from docx import Document
except Exception:  # noqa: BLE001
    Document = None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _conninfo() -> str | None:
    return get_psycopg_conninfo()


def _ensure_tables(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_resume_analyses (
                analysis_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                payload JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_assessment_results (
                assessment_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                payload JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_application_packages (
                application_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                payload JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
        # Backward-compatible schema evolution
        cur.execute("ALTER TABLE app_application_packages ADD COLUMN IF NOT EXISTS job_id TEXT;")
        cur.execute("ALTER TABLE app_application_packages ADD COLUMN IF NOT EXISTS company_id TEXT;")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_app_packages_company ON app_application_packages(company_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_app_packages_job ON app_application_packages(job_id);")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_student_applications (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                job_title TEXT NOT NULL,
                company TEXT NOT NULL,
                status TEXT NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                resume_name TEXT,
                resume_fit_score DOUBLE PRECISION,
                assessment_score DOUBLE PRECISION,
                has_assessment BOOLEAN NOT NULL DEFAULT FALSE
            );
            """
        )
        cur.execute("ALTER TABLE app_student_applications ADD COLUMN IF NOT EXISTS job_id TEXT;")
        cur.execute("ALTER TABLE app_student_applications ADD COLUMN IF NOT EXISTS company_id TEXT;")
        cur.execute("ALTER TABLE app_student_applications ADD COLUMN IF NOT EXISTS resume_name TEXT;")
        cur.execute("ALTER TABLE app_student_applications ADD COLUMN IF NOT EXISTS resume_fit_score DOUBLE PRECISION;")
        cur.execute("ALTER TABLE app_student_applications ADD COLUMN IF NOT EXISTS assessment_score DOUBLE PRECISION;")
        cur.execute("ALTER TABLE app_student_applications ADD COLUMN IF NOT EXISTS has_assessment BOOLEAN NOT NULL DEFAULT FALSE;")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_student_apps_company ON app_student_applications(company_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_student_apps_job ON app_student_applications(job_id);")
    conn.commit()


def _pick_lines(text: str, limit: int = 5) -> list[str]:
    rows = [line.strip(" -\t") for line in text.splitlines() if line.strip()]
    return rows[:limit]


def extract_resume_text(file_name: str, file_bytes: bytes, content_type: str | None) -> ResumeExtractResponse:
    lower = (file_name or "").lower()
    text = ""
    file_type = "unknown"

    if lower.endswith(".txt") or lower.endswith(".md") or (content_type and "text/plain" in content_type):
        file_type = "txt"
        text = file_bytes.decode("utf-8", errors="ignore")
    elif lower.endswith(".pdf") or (content_type and "pdf" in content_type):
        file_type = "pdf"
        if PdfReader is None:
            raise ValueError("PDF extraction dependency missing: pypdf")
        reader = PdfReader(BytesIO(file_bytes))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    elif lower.endswith(".docx") or (content_type and "wordprocessingml.document" in content_type):
        file_type = "docx"
        if Document is None:
            raise ValueError("DOCX extraction dependency missing: python-docx")
        doc = Document(BytesIO(file_bytes))
        text = "\n".join(paragraph.text for paragraph in doc.paragraphs if paragraph.text)
    else:
        raise ValueError("Unsupported file type. Use TXT/PDF/DOCX")

    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Failed to extract readable text from file")

    return ResumeExtractResponse(
        resume_name=file_name,
        extracted_text=cleaned,
        file_type=file_type,
        char_count=len(cleaned),
    )


def _extract_resume_info(payload: ResumeAnalysisRequest) -> ResumeExtractedInfo:
    rows = _pick_lines(payload.resume_text, limit=30)
    lower_rows = [r.lower() for r in rows]
    skills = [rows[i] for i, r in enumerate(lower_rows) if any(k in r for k in ("python", "sql", "excel", "java", "tableau", "figma", "powerbi"))][:6]
    projects = [rows[i] for i, r in enumerate(lower_rows) if any(k in r for k in ("project", "项目", "课题", "实践"))][:4]
    internships = [rows[i] for i, r in enumerate(lower_rows) if any(k in r for k in ("intern", "实习", "兼职", "工作经历"))][:4]
    education = [rows[i] for i, r in enumerate(lower_rows) if any(k in r for k in ("university", "college", "学校", "学院", "major", "专业"))][:3]
    candidate_name = rows[0] if rows else "候选人"

    return ResumeExtractedInfo(
        candidate_name=candidate_name[:24],
        education=education,
        skills=skills,
        projects=projects,
        internship_experience=internships,
    )


def _save_resume_analysis(item: ResumeAnalysisResponse, resume_text: str) -> None:
    conninfo = _conninfo()
    if not conninfo:
        return
    try:
        with psycopg.connect(conninfo) as conn:
            _ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO app_resume_analyses (analysis_id, student_id, payload)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (analysis_id) DO UPDATE SET payload = EXCLUDED.payload
                    """,
                    (item.analysis_id, item.student_id, json.dumps({**item.model_dump(mode="json"), "resume_text": resume_text}, ensure_ascii=False)),
                )
            conn.commit()
    except Exception:  # noqa: BLE001
        return


def _save_assessment(student_id: str, item: AssessmentResult) -> None:
    conninfo = _conninfo()
    if not conninfo:
        return
    try:
        with psycopg.connect(conninfo) as conn:
            _ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO app_assessment_results (assessment_id, student_id, payload)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (assessment_id) DO UPDATE SET payload = EXCLUDED.payload
                    """,
                    (item.assessment_id, student_id, json.dumps(item.model_dump(mode="json"), ensure_ascii=False)),
                )
            conn.commit()
    except Exception:  # noqa: BLE001
        return


def analyze_resume(student_id: str, payload: ResumeAnalysisRequest) -> ResumeAnalysisResponse:
    if not should_try_real_llm():
        raise ValueError("简历分析暂时不可用，原文可保留并稍后重试。")
    prompt = f"""目标岗位：{payload.target_job}
简历文本：
{payload.resume_text[:6000]}
以简历原文为依据评估与目标岗位的相关程度。缺少的信息标记待补充。
返回 JSON，包含 fit_score（0—100）、fit_summary、highlights、risks、suggestions。
"""
    raw, _ = llm_generate_json(system_prompt="你是简历分析助手。只依据输入材料，返回 JSON。",
                               user_prompt=prompt, temperature=0.2)
    try:
        analysis = ResumeAnalysisResult.model_validate(raw)
        if not 0 <= analysis.fit_score <= 100 or not analysis.fit_summary.strip():
            raise ValueError("简历分析缺少明确依据")
    except ValueError:
        raise ValueError("简历分析暂未完成，原文可保留并稍后重试。") from None
    extracted = _extract_resume_info(payload)

    result = ResumeAnalysisResponse(
        analysis_id=f"ra_{uuid4().hex[:10]}",
        student_id=student_id,
        resume_name=payload.resume_name,
        target_job=payload.target_job,
        extracted=extracted,
        analysis=analysis,
        created_at=_now_iso(),
    )
    RESUME_ANALYSIS_STORE.setdefault(student_id, []).insert(0, result)
    RESUME_SOURCE_STORE[result.analysis_id] = payload.resume_text
    _save_resume_analysis(result, payload.resume_text)
    return result


def get_resume_draft(student_id: str) -> ResumeDraftResponse | None:
    conninfo = _conninfo()
    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                row = conn.execute(
                    "SELECT payload FROM app_resume_analyses WHERE student_id=%s AND payload ? 'resume_text' ORDER BY created_at DESC LIMIT 1",
                    (student_id,),
                ).fetchone()
            if row and isinstance(row[0], dict) and row[0].get("resume_text"):
                return ResumeDraftResponse(resume_text=row[0]["resume_text"], analysis=ResumeAnalysisResponse.model_validate(row[0]))
            return None
        except psycopg.errors.UndefinedTable:
            return None
        except Exception as exc:
            raise ValueError("暂时无法读取已保存的简历，请稍后重试") from exc
    for analysis in RESUME_ANALYSIS_STORE.get(student_id, []):
        text = RESUME_SOURCE_STORE.get(analysis.analysis_id)
        if text:
            return ResumeDraftResponse(resume_text=text, analysis=analysis)
    return None


def get_open_job_for_application(job_id: str) -> OpenJobForApplication | None:
    conninfo = _conninfo()
    if not conninfo:
        return None
    try:
        with psycopg.connect(conninfo) as conn:
            row = conn.execute(
                """SELECT j.job_id,j.title,COALESCE(c.name,j.company_id),j.company_id,j.location,j.required_skills,j.description
                   FROM app_enterprise_jobs j LEFT JOIN app_enterprise_companies c ON c.company_id=j.company_id
                   WHERE j.job_id=%s AND j.status='open'""",
                (job_id,),
            ).fetchone()
        if not row:
            return None
        skills = row[5] if isinstance(row[5], list) else json.loads(row[5] or "[]")
        return OpenJobForApplication(job_id=row[0], title=row[1], company=row[2], company_id=row[3], location=row[4], required_skills=skills, description=row[6])
    except psycopg.errors.UndefinedTable:
        return None
    except Exception as exc:
        raise ValueError("暂时无法核对岗位，请稍后重试") from exc


def _job_tailored_questions(target_job: str) -> list[AssessmentQuestion]:
    lower = target_job.lower()
    questions = [
        AssessmentQuestion(
            question_id="story_1",
            section="行为事件",
            prompt="请描述你最近一次推动复杂任务达成的过程，并说明你的关键动作。",
            input_type="text",
            rubric="关注目标拆解、行动闭环与结果量化。",
        ),
        AssessmentQuestion(
            question_id="story_2",
            section="行为事件",
            prompt="请复盘一次失败经历，你如何定位原因并完成迭代？",
            input_type="text",
            rubric="关注复盘深度、反思逻辑与改进有效性。",
        ),
    ]

    if any(tok in lower for tok in ("engineer", "developer", "python", "java", "算法", "开发", "后端", "前端")):
        questions.append(
            AssessmentQuestion(
                question_id="interview_code",
                section="技术实现",
                prompt="请提交一段你认为最能体现工程能力的代码并说明设计取舍。",
                input_type="code",
                rubric="关注代码质量、可维护性、边界处理与解释能力。",
            )
        )
    elif any(tok in lower for tok in ("运营", "产品", "市场", "分析", "project", "analyst")):
        questions.append(
            AssessmentQuestion(
                question_id="interview_artifact",
                section="产出物",
                prompt="请提交与你目标岗位最相关的一份产出物，并说明你的方法论。",
                input_type="artifact",
                rubric="关注问题定义、方法路径、结论可信度与复盘。",
            )
        )
    else:
        questions.append(
            AssessmentQuestion(
                question_id="interview_general",
                section="综合判断",
                prompt="请说明你为什么适合该岗位，并给出三个可验证证据。",
                input_type="text",
                rubric="关注证据质量、岗位理解与表达完整性。",
            )
        )

    return questions


def generate_assessment(student_id: str, payload: AssessmentGenerateRequest) -> AssessmentGenerateResponse:
    assessment = AssessmentGenerateResponse(
        assessment_id=f"asmt_{uuid4().hex[:10]}",
        student_id=student_id,
        target_job=payload.target_job,
        target_profile=payload.target_profile,
        questions=_job_tailored_questions(payload.target_job),
        warmup_storyline=[
            f"围绕目标岗位 {payload.target_job} 构建评估任务链。",
            "通过多轮追问验证稳定性与迁移能力。",
            "输出可直接用于投递决策的结构化结果。",
        ],
        created_at=_now_iso(),
    )
    ASSESSMENT_STORE[assessment.assessment_id] = assessment
    return assessment


def submit_assessment(student_id: str, payload: AssessmentSubmitRequest) -> AssessmentResult:
    assessment=ASSESSMENT_STORE.get(payload.assessment_id)
    if assessment is None or assessment.student_id != student_id:
        raise ValueError("练习不存在或已过期，请重新生成")
    result = AssessmentResult(
        assessment_id=payload.assessment_id,
        overall_score=None,result_origin="unassessed",
        summary="已接收练习回答，尚未生成有证据的能力评估。回答长度不作为评分依据。",
        dimensions=[],
        recommendations=["进入能力训练室，用具体任务和原文依据观察独立表现。"],
        created_at=_now_iso(),
    )
    _save_assessment(student_id, result)
    return result


def _simulation_digest(student_id: str) -> list[SimulationDigestItem]:
    # Training history is private. A future explicit share grant must select a
    # server-owned report; submitting a resume does not grant all history.
    return []


def _save_application(student_id: str, package: ApplicationPackage, app_item: StudentApplicationItem) -> None:
    conninfo = _conninfo()
    if not conninfo:
        raise ValueError("数据库未配置，投递未保存")
    try:
        with psycopg.connect(conninfo) as conn:
            _ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO app_application_packages (application_id, student_id, job_id, company_id, payload)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (application_id) DO NOTHING
                    """,
                    (
                        package.application_id,
                        student_id,
                        package.job_id,
                        package.company_id,
                        json.dumps(package.model_dump(mode="json"), ensure_ascii=False),
                    ),
                )
                cur.execute(
                    """
                    INSERT INTO app_student_applications (
                        id, student_id, job_id, company_id, job_title, company, status, applied_at,
                        resume_name, resume_fit_score, assessment_score, has_assessment
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                    """,
                    (
                        app_item.id,
                        student_id,
                        app_item.job_id,
                        app_item.company_id,
                        app_item.job,
                        app_item.company,
                        app_item.status,
                        app_item.resume_name,
                        app_item.resume_fit_score,
                        app_item.assessment_score,
                        app_item.has_assessment,
                    ),
                )
            conn.commit()
    except Exception:  # noqa: BLE001
        raise ValueError("投递未保存，请稍后重试") from None


def submit_application(student_id: str, payload: ApplicationSubmitRequest) -> ApplicationSubmitResponse:
    # Client-side episode averages and supplied dimensions are not assessed
    # capability. Never publish them as authenticated server scores.
    payload=payload.model_copy(update={"assessment_result":AssessmentResult(
        assessment_id=payload.assessment_result.assessment_id,overall_score=None,result_origin="unassessed",
        summary="本次投递未附经授权的能力训练报告；不提供能力分数。",
        dimensions=[],recommendations=[],created_at=_now_iso())})
    application_id = (
        f"A-agent-{hashlib.sha256(f'{student_id}:{payload.idempotency_key}'.encode()).hexdigest()[:20]}"
        if payload.idempotency_key else f"A-{datetime.now().strftime('%m%d')}-{uuid4().hex[:4].upper()}"
    )
    submitted_at = _now_iso()
    status = "已投递"

    company_id: str | None = None
    canonical_job_title = payload.job_title
    canonical_company_name = payload.company
    conninfo = _conninfo()
    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                _ensure_tables(conn)
                with conn.cursor() as cur:
                    # Ensure enterprise catalog tables exist for validation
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
                    cur.execute(
                        """
                        SELECT j.company_id, j.title, c.name
                        FROM app_enterprise_jobs j
                        LEFT JOIN app_enterprise_companies c ON c.company_id = j.company_id
                        WHERE j.job_id = %s AND j.status = 'open'
                        """,
                        (payload.job_id,),
                    )
                    row = cur.fetchone()
                    if not row:
                        raise ValueError("岗位不存在或已下架，请从岗位推荐/岗位列表重新选择后投递")
                    company_id = str(row[0]) if row[0] else None
                    canonical_job_title = str(row[1]) if row[1] else canonical_job_title
                    canonical_company_name = str(row[2]) if row[2] else company_id or canonical_company_name
        except ValueError:
            raise
        except Exception:  # noqa: BLE001
            raise ValueError("暂时无法核对岗位，投递未提交，请稍后重试") from None

    if payload.training_share_id:
        from app.services.simulator_v2_shares import shares
        from app.services.simulator_v2_repository import StoreError
        from app.core.config import get_settings
        if not get_settings().simulator_v2_enabled:
            raise ValueError("训练报告分享尚未启用")
        try:
            shares.validate_application(payload.training_share_id, student_id, company_id)
        except StoreError as exc:
            raise ValueError(exc.message) from None

    app_item = StudentApplicationItem(
        id=application_id,
        job_id=payload.job_id,
        company_id=company_id,
        job=canonical_job_title,
        company=canonical_company_name,
        status=status,
        date=submitted_at[:10],
        resume_name=payload.resume_name,
        resume_fit_score=payload.resume_analysis.analysis.fit_score,
        assessment_score=payload.assessment_result.overall_score,
        has_assessment=False,
    )
    package = ApplicationPackage(
        training_share_id=payload.training_share_id,
        application_id=application_id,
        student_id=student_id,
        job_id=payload.job_id,
        company_id=company_id,
        job_title=canonical_job_title,
        company=canonical_company_name,
        status=status,
        submitted_at=submitted_at,
        resume_name=payload.resume_name,
        resume_text=payload.resume_text,
        resume_analysis=payload.resume_analysis,
        assessment_result=payload.assessment_result,
        simulation_digest=_simulation_digest(student_id),
    )

    _save_application(student_id, package, app_item)
    cached = APPLICATION_PACKAGE_STORE.setdefault(student_id, [])
    if not any(item.application_id == application_id for item in cached):
        cached.insert(0, package)
    return ApplicationSubmitResponse(student_id=student_id, application=app_item, package=package)


def get_student_application_items(student_id: str) -> list[StudentApplicationItem]:
    conninfo = _conninfo()
    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                _ensure_tables(conn)
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT id, job_id, company_id, job_title, company, status, applied_at,
                               resume_name, resume_fit_score, assessment_score, has_assessment
                        FROM app_student_applications
                        WHERE student_id = %s
                        ORDER BY applied_at DESC
                        """,
                        (student_id,),
                    )
                    rows = cur.fetchall()

            if rows:
                return [
                    StudentApplicationItem(
                        id=row[0],
                        job_id=(str(row[1]) if row[1] is not None else None),
                        company_id=(str(row[2]) if row[2] is not None else None),
                        job=row[3],
                        company=row[4],
                        status=row[5],
                        date=(row[6].strftime("%Y-%m-%d") if isinstance(row[6], datetime) else str(row[6])[:10]),
                        resume_name=row[7],
                        resume_fit_score=(float(row[8]) if row[8] is not None else None),
                        assessment_score=(float(row[9]) if row[9] is not None else None),
                        has_assessment=bool(row[10]),
                    )
                    for row in rows
                ]
        except Exception:  # noqa: BLE001
            pass

    packages = APPLICATION_PACKAGE_STORE.get(student_id, [])
    return [
        StudentApplicationItem(
            id=item.application_id,
            job_id=item.job_id,
            company_id=item.company_id,
            job=item.job_title,
            company=item.company,
            status=item.status,
            date=item.submitted_at[:10],
            resume_name=item.resume_name,
            resume_fit_score=item.resume_analysis.analysis.fit_score,
            assessment_score=item.assessment_result.overall_score,
            has_assessment=item.assessment_result.overall_score is not None,
        )
        for item in packages
    ]


def get_latest_resume_snapshot(student_id: str) -> ResumeSnapshot | None:
    conninfo = _conninfo()
    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                _ensure_tables(conn)
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT payload
                        FROM app_resume_analyses
                        WHERE student_id = %s
                        ORDER BY created_at DESC
                        LIMIT 1
                        """,
                        (student_id,),
                    )
                    row = cur.fetchone()
            if row:
                payload = row[0] if isinstance(row[0], dict) else json.loads(row[0])
                latest = ResumeAnalysisResponse.model_validate(payload)
                return ResumeSnapshot(
                    resume_name=latest.resume_name,
                    target_job=latest.target_job,
                    fit_score=latest.analysis.fit_score,
                    fit_summary=latest.analysis.fit_summary,
                    created_at=latest.created_at,
                )
        except Exception:  # noqa: BLE001
            pass

    items = RESUME_ANALYSIS_STORE.get(student_id, [])
    if not items:
        return None
    latest = items[0]
    return ResumeSnapshot(
        resume_name=latest.resume_name,
        target_job=latest.target_job,
        fit_score=latest.analysis.fit_score,
        fit_summary=latest.analysis.fit_summary,
        created_at=latest.created_at,
    )


def get_enterprise_application_packages(student_id: str, company_id: str | None = None) -> list[ApplicationPackage]:
    if not company_id:
        return []
    conninfo = _conninfo()
    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                _ensure_tables(conn)
                with conn.cursor() as cur:
                    if company_id:
                        cur.execute(
                            """
                            SELECT payload
                            FROM app_application_packages
                            WHERE student_id = %s AND company_id = %s
                            ORDER BY created_at DESC
                            """,
                            (student_id, company_id),
                        )
                    else:
                        cur.execute(
                            """
                            SELECT payload
                            FROM app_application_packages
                            WHERE student_id = %s
                            ORDER BY created_at DESC
                            """,
                            (student_id,),
                        )
                    rows = cur.fetchall()

            if rows:
                packages: list[ApplicationPackage] = []
                for (payload,) in rows:
                    parsed = payload if isinstance(payload, dict) else json.loads(payload)
                    packages.append(ApplicationPackage.model_validate(parsed))
                return packages
        except Exception:  # noqa: BLE001
            pass

    packs = APPLICATION_PACKAGE_STORE.get(student_id, [])
    if not company_id:
        return packs
    return [p for p in packs if p.company_id == company_id]


APPLICATION_STATUS_ALIASES = {
    "已投递": ["已投递", "submitted", "applied"],
    "面试中": ["面试中", "已约面试", "interviewing"],
    "已录用": ["已录用", "offer", "offered"],
    "未录用": ["未录用", "已拒绝", "已拒", "rejected"],
}


def canonical_application_status(value: str) -> str:
    return next((key for key, aliases in APPLICATION_STATUS_ALIASES.items() if value in aliases), value)


def list_enterprise_applications(
    company_id: str,
    job_id: str | None = None,
    status: str | None = None,
    keyword: str | None = None,
    limit: int = 50,
    offset: int = 0,
    sort: str = "latest",
) -> list[dict]:
    conninfo = _conninfo()
    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                _ensure_tables(conn)
                with conn.cursor() as cur:
                    where = ["a.company_id = %s"]
                    params: list[object] = [company_id]
                    if job_id:
                        where.append("a.job_id = %s")
                        params.append(job_id)
                    if status:
                        where.append("a.status = ANY(%s)")
                        params.append(APPLICATION_STATUS_ALIASES.get(status, [status]))
                    if keyword:
                        where.append("(a.student_id ILIKE %s OR a.job_title ILIKE %s OR a.company ILIKE %s OR s.display_name ILIKE %s)")
                        kw = f"%{keyword}%"
                        params.extend([kw, kw, kw, kw])
                    where_sql = " AND ".join(where)
                    cur.execute(
                        f"""
                        SELECT a.id, a.student_id, a.job_id, a.company_id, a.job_title, a.company, a.status, a.applied_at,
                               a.resume_name, a.resume_fit_score, a.assessment_score, s.display_name
                        FROM app_student_applications a
                        LEFT JOIN app_auth_students s ON s.id = a.student_id
                        WHERE {where_sql}
                        ORDER BY {"a.resume_fit_score DESC NULLS LAST, a.applied_at DESC" if sort == "fit" else "a.applied_at DESC"}
                        LIMIT %s OFFSET %s
                        """,
                        (*params, limit, offset),
                    )
                    rows = cur.fetchall()
            items: list[dict] = []
            for row in rows:
                applied_at = row[7]
                items.append(
                    {
                        "application_id": str(row[0]),
                        "student_id": str(row[1]),
                        "student_name": row[11],
                        "job_id": (str(row[2]) if row[2] is not None else None),
                        "company_id": (str(row[3]) if row[3] is not None else None),
                        "job_title": str(row[4]),
                        "company": str(row[5]),
                        "status": canonical_application_status(str(row[6])),
                        "applied_at": (applied_at.isoformat() if isinstance(applied_at, datetime) else str(applied_at)),
                        "resume_name": (str(row[8]) if row[8] is not None else None),
                        "resume_fit_score": (float(row[9]) if row[9] is not None else None),
                        "assessment_score": (float(row[10]) if row[10] is not None else None),
                    }
                )
            return items
        except Exception:  # noqa: BLE001
            return []

    # no DB: best-effort scan in-memory packages
    items: list[dict] = []
    for _sid, packs in APPLICATION_PACKAGE_STORE.items():
        from app.services.auth_service import get_student_display_name
        student_name = get_student_display_name(_sid)
        for p in packs:
            if p.company_id != company_id:
                continue
            if job_id and p.job_id != job_id:
                continue
            if status and canonical_application_status(p.status) != status:
                continue
            if keyword and keyword.lower() not in (p.student_id + p.job_title + p.company + (student_name or "")).lower():
                continue
            items.append(
                {
                    "application_id": p.application_id,
                    "student_id": p.student_id,
                    "student_name": student_name,
                    "job_id": p.job_id,
                    "company_id": p.company_id,
                    "job_title": p.job_title,
                    "company": p.company,
                    "status": canonical_application_status(p.status),
                    "applied_at": p.submitted_at,
                    "resume_name": p.resume_name,
                    "resume_fit_score": p.resume_analysis.analysis.fit_score,
                    "assessment_score": p.assessment_result.overall_score,
                }
            )
    items.sort(key=lambda item: (item.get("resume_fit_score") if item.get("resume_fit_score") is not None else -1, item["applied_at"]) if sort == "fit" else (item["applied_at"],), reverse=True)
    return items[offset : offset + limit]


def enterprise_job_application_counts(company_id: str) -> dict:
    conninfo = _conninfo()
    if conninfo:
        with psycopg.connect(conninfo) as conn:
            _ensure_tables(conn)
            rows = conn.execute("SELECT job_id, COUNT(*), MAX(applied_at) FROM app_student_applications WHERE company_id = %s GROUP BY job_id", (company_id,)).fetchall()
        return {str(r[0]): {"count": int(r[1]), "latest_at": r[2].isoformat() if isinstance(r[2], datetime) else str(r[2])} for r in rows if r[0]}
    result = {}
    for item in list_enterprise_applications(company_id, limit=1000000):
        key = item.get("job_id")
        if not key:
            continue
        old = result.setdefault(key, {"count": 0, "latest_at": ""})
        old["count"] += 1
        old["latest_at"] = max(old["latest_at"], item["applied_at"])
    return result


def enterprise_application_counts(company_id: str, job_id: str | None = None, keyword: str | None = None) -> dict[str, int]:
    conninfo = _conninfo()
    if conninfo:
        with psycopg.connect(conninfo) as conn:
            _ensure_tables(conn)
            where, params = ["a.company_id = %s"], [company_id]
            if job_id:
                where.append("a.job_id = %s")
                params.append(job_id)
            if keyword:
                where.append("(a.student_id ILIKE %s OR a.job_title ILIKE %s OR a.company ILIKE %s OR s.display_name ILIKE %s)")
                params.extend([f"%{keyword}%"] * 4)
            with conn.cursor() as cur:
                cur.execute(f"SELECT a.status, COUNT(*) FROM app_student_applications a LEFT JOIN app_auth_students s ON s.id = a.student_id WHERE {' AND '.join(where)} GROUP BY a.status", params)
                counts = {}
                for row in cur.fetchall():
                    key = canonical_application_status(str(row[0]))
                    counts[key] = counts.get(key, 0) + int(row[1])
                return counts
    counts: dict[str, int] = {}
    for item in list_enterprise_applications(company_id, job_id=job_id, keyword=keyword, limit=1000000):
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return counts


def get_application_package_by_id(application_id: str) -> ApplicationPackage | None:
    conninfo = _conninfo()
    if conninfo:
        try:
            with psycopg.connect(conninfo) as conn:
                _ensure_tables(conn)
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT payload
                        FROM app_application_packages
                        WHERE application_id = %s
                        LIMIT 1
                        """,
                        (application_id,),
                    )
                    row = cur.fetchone()
            if row:
                payload = row[0] if isinstance(row[0], dict) else json.loads(row[0])
                return ApplicationPackage.model_validate(payload)
        except Exception:  # noqa: BLE001
            return None

    for packs in APPLICATION_PACKAGE_STORE.values():
        for p in packs:
            if p.application_id == application_id:
                return p
    return None
