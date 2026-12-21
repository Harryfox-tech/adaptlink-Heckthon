from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app.api.deps.student_auth import assert_student_access, require_student
from app.schemas.auth import AuthUser
from app.schemas.career_card import CareerCard
from app.schemas.resume_optimizer import ResumeOptimizeRequest, ResumeOptimizeResponse
from app.schemas.students import (
    ApplicationSubmitRequest,
    ApplicationSubmitResponse,
    OpenJobForApplication,
    AssessmentGenerateRequest,
    AssessmentGenerateResponse,
    AssessmentResult,
    AssessmentSubmitRequest,
    ResumeAnalysisRequest,
    ResumeAnalysisResponse,
    ResumeDraftResponse,
    ResumeExtractResponse,
    StudentAbilityTrendResponse,
    StudentApplicationsResponse,
    StudentDashboardResponse,
    StudentOverviewResponse,
)
from app.services.application_service import (
    analyze_resume,
    extract_resume_text,
    generate_assessment,
    get_open_job_for_application,
    get_resume_draft,
    submit_application,
    submit_assessment,
)
from app.services.resume_optimizer_agent_service import optimize_resume_agent_stream, optimize_resume_with_agent
from app.services.career_card_service import get_own_card, save_own_card
from app.services.resume_optimizer_service import optimize_resume
from app.services.simulator_v2_engine import EvaluationError
from app.services.student_service import (
    get_student_ability_trend,
    get_student_applications,
    get_student_dashboard,
    get_student_overview,
)

router = APIRouter()


@router.get("/me/career-card", response_model=CareerCard)
def student_career_card(user: AuthUser = Depends(require_student)):
    return get_own_card(user.id)


@router.put("/me/career-card", response_model=CareerCard)
def student_save_career_card(payload: CareerCard, user: AuthUser = Depends(require_student)):
    try:
        return save_own_card(user.id, payload)
    except ValueError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/{student_id}/overview", response_model=StudentOverviewResponse)
def student_overview(student_id: str, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    return get_student_overview(student_id)


@router.get("/{student_id}/dashboard", response_model=StudentDashboardResponse)
def student_dashboard(student_id: str, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    return get_student_dashboard(student_id)


@router.get("/{student_id}/applications", response_model=StudentApplicationsResponse)
def student_applications(student_id: str, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    return get_student_applications(student_id)


@router.get("/{student_id}/resume-draft", response_model=ResumeDraftResponse)
def student_resume_draft(student_id: str, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    try:
        draft = get_resume_draft(student_id)
    except ValueError as exc:
        raise HTTPException(503, str(exc)) from None
    if draft is None:
        raise HTTPException(404, "尚无可复用的简历原文，请上传简历")
    return draft


@router.get("/{student_id}/jobs/{job_id}", response_model=OpenJobForApplication)
def student_open_job(student_id: str, job_id: str, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    try:
        job = get_open_job_for_application(job_id)
    except ValueError as exc:
        raise HTTPException(503, str(exc)) from None
    if job is None:
        raise HTTPException(404, "该岗位不在平台企业发布的在招目录中，无法通过平台完成真实投递")
    return job


@router.get("/{student_id}/ability-trend", response_model=StudentAbilityTrendResponse)
def student_ability_trend(student_id: str, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    return get_student_ability_trend(student_id)


@router.post("/{student_id}/resume-analysis", response_model=ResumeAnalysisResponse)
def student_resume_analysis(student_id: str, payload: ResumeAnalysisRequest, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    try:
        return analyze_resume(student_id=student_id, payload=payload)
    except ValueError as exc:
        raise HTTPException(503, str(exc)) from None


def _resume_optimizer_use_langgraph() -> bool:
    import os

    return os.environ.get("RESUME_OPTIMIZER_ENGINE", "langgraph").lower() != "legacy"


@router.post("/{student_id}/resume-optimize", response_model=ResumeOptimizeResponse)
def student_resume_optimize(student_id: str, payload: ResumeOptimizeRequest, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    body = payload.model_copy(update={"student_id": student_id})
    try:
        if _resume_optimizer_use_langgraph():
            return optimize_resume_with_agent(body)
        return optimize_resume(body)
    except EvaluationError:
        raise HTTPException(503,"本次简历核对未完成，原文未修改，请稍后重试。") from None
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None


@router.post("/{student_id}/resume-optimize/stream")
def student_resume_optimize_stream(student_id: str, payload: ResumeOptimizeRequest, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    body = payload.model_copy(update={"student_id": student_id})
    return StreamingResponse(
        optimize_resume_agent_stream(body),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@router.post("/{student_id}/resume-extract", response_model=ResumeExtractResponse)
async def student_resume_extract(student_id: str, file: UploadFile = File(...), user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    file_bytes = await file.read()
    try:
        return extract_resume_text(file_name=file.filename or "resume", file_bytes=file_bytes, content_type=file.content_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{student_id}/assessment/generate", response_model=AssessmentGenerateResponse)
def student_assessment_generate(student_id: str, payload: AssessmentGenerateRequest, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    return generate_assessment(student_id=student_id, payload=payload)


@router.post("/{student_id}/assessment/submit", response_model=AssessmentResult)
def student_assessment_submit(student_id: str, payload: AssessmentSubmitRequest, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    try:
        return submit_assessment(student_id=student_id, payload=payload)
    except ValueError as exc:
        raise HTTPException(404,str(exc)) from None


@router.post("/{student_id}/applications/submit", response_model=ApplicationSubmitResponse)
def student_application_submit(student_id: str, payload: ApplicationSubmitRequest, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    try:
        return submit_application(student_id=student_id, payload=payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
