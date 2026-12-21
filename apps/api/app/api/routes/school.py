from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.deps.platform_auth import require_platform_user
from app.schemas.auth import AuthUser
from app.schemas.school import (
    SchoolAnalyticsResponse,
    SchoolAnalyticsExportRequest,
    SchoolAnalyticsExportResponse,
    SchoolCurriculumOptimizeRequest,
    SchoolCurriculumOptimizeResponse,
    SchoolCurriculumResponse,
    SchoolDashboardResponse,
    SchoolEmploymentResponse,
    SchoolInterventionsResponse,
    SchoolPartnershipsResponse,
    SchoolProjectsResponse,
    SchoolProjectPublishRequest,
    SchoolProjectPublishResponse,
    SchoolProjectQuestionGenerateRequest,
    SchoolProjectQuestionGenerateResponse,
    SchoolSettingsResponse,
    SchoolSettingsUpdateRequest,
    SchoolSettingsUpdateResponse,
    SchoolStudentDetailResponse,
    StudentSummary,
)
from app.services.school_service import (
    generate_school_project_questions,
    optimize_school_curriculum,
    get_school_curriculum,
    get_school_projects,
    publish_school_project,
    save_school_settings,
    get_school_settings,
    get_school_student_detail,
    list_school_students,
)

def _require_school(user: AuthUser = Depends(require_platform_user)) -> AuthUser:
    if user.role != "school":
        raise HTTPException(status_code=403, detail="仅高校账号可访问高校数据")
    return user


router = APIRouter(dependencies=[Depends(_require_school)])


@router.get("/students", response_model=list[StudentSummary])
def school_students(
    risk_level: str | None = Query(default=None),
    min_score: float | None = Query(default=None),
    _user: AuthUser = Depends(_require_school),
):
    return list_school_students(risk_level=risk_level, min_score=min_score)


@router.get("/students/{student_id}", response_model=SchoolStudentDetailResponse)
def school_student_detail(student_id: str, _user: AuthUser = Depends(_require_school)):
    try:
        return get_school_student_detail(student_id)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from None


@router.get("/dashboard", response_model=SchoolDashboardResponse)
def school_dashboard():
    return SchoolDashboardResponse(metrics=[], major_gaps=[])


@router.get("/curriculum", response_model=SchoolCurriculumResponse)
def school_curriculum(user: AuthUser = Depends(_require_school)):
    try:
        return get_school_curriculum(owner_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.post("/curriculum/optimize", response_model=SchoolCurriculumOptimizeResponse)
def school_curriculum_optimize(payload: SchoolCurriculumOptimizeRequest, user: AuthUser = Depends(_require_school)):
    try:
        return optimize_school_curriculum(payload, owner_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.get("/projects", response_model=SchoolProjectsResponse)
def school_projects(user: AuthUser = Depends(_require_school)):
    try:
        return get_school_projects(user.id)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.post("/projects/publish", response_model=SchoolProjectPublishResponse)
def school_projects_publish(payload: SchoolProjectPublishRequest, user: AuthUser = Depends(_require_school)):
    try:
        return publish_school_project(payload, created_by=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.post("/projects/generate-questions", response_model=SchoolProjectQuestionGenerateResponse)
def school_projects_generate_questions(payload: SchoolProjectQuestionGenerateRequest, _user: AuthUser = Depends(_require_school)):
    try:
        return generate_school_project_questions(payload)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.get("/employment", response_model=SchoolEmploymentResponse)
def school_employment():
    return SchoolEmploymentResponse(major_rows=[])


@router.get("/interventions", response_model=SchoolInterventionsResponse)
def school_interventions():
    return SchoolInterventionsResponse(strategies=[], rules=[])


@router.get("/partnerships", response_model=SchoolPartnershipsResponse)
def school_partnerships():
    return SchoolPartnershipsResponse(partners=[], feedback_rows=[])


@router.get("/analytics", response_model=SchoolAnalyticsResponse)
def school_analytics():
    return SchoolAnalyticsResponse(report_rows=[])


@router.post("/analytics/export", response_model=SchoolAnalyticsExportResponse)
def school_analytics_export(payload: SchoolAnalyticsExportRequest):
    raise HTTPException(status_code=501, detail="尚未接入真实报告文件生成，当前无法导出")


@router.get("/settings", response_model=SchoolSettingsResponse)
def school_settings(user: AuthUser = Depends(_require_school)):
    return get_school_settings(owner_id=user.id)


@router.post("/settings", response_model=SchoolSettingsUpdateResponse)
def school_settings_save(payload: SchoolSettingsUpdateRequest, user: AuthUser = Depends(_require_school)):
    result = save_school_settings(payload, owner_id=user.id)
    if not result.saved:
        raise HTTPException(status_code=503, detail="高校设置未能保存，请稍后重试")
    return result
