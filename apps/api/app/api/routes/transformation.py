from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps.platform_auth import require_platform_user
from app.schemas.auth import AuthUser

from app.schemas.transformation import (
    TransformationApplyRequest,
    TransformationApplyResponse,
    TransformationApplicationItem,
    TransformationApplicationsResponse,
    TransformationDashboardResponse,
    TransformationProjectDetailResponse,
    TransformationProjectItem,
    TransformationProjectsResponse,
    TransformationPublishRequest,
    TransformationPublishResponse,
    TransformationStatsResponse,
)
from app.services import transformation_service as svc

router = APIRouter()


@router.get("/stats", response_model=TransformationStatsResponse)
def transformation_stats():
    return svc.get_transformation_stats()


@router.get("/projects", response_model=TransformationProjectsResponse)
def transformation_projects(
    creator_role: str | None = Query(default=None),
    project_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    domain: str | None = Query(default=None),
):
    projects = svc.list_transformation_projects(
        creator_role=creator_role,
        project_type=project_type,
        status=status,
        domain=domain,
    )
    items = [TransformationProjectItem(**p) for p in projects]
    return TransformationProjectsResponse(projects=items, total=len(items))


@router.post("/projects", response_model=TransformationPublishResponse)
def transformation_publish(payload: TransformationPublishRequest, user: AuthUser = Depends(require_platform_user)):
    if user.role not in {"enterprise", "school"}:
        raise HTTPException(status_code=403, detail="仅企业或高校账号可发布项目")
    project = svc.create_transformation_project({
        **payload.model_dump(), "creatorId": user.id, "creatorRole": user.role,
    })
    return TransformationPublishResponse(
        project_id=project["id"],
        title=project["title"],
        saved=True,
        created_at=project["createdAt"],
    )


@router.get("/projects/{project_id}", response_model=TransformationProjectDetailResponse)
def transformation_project_detail(project_id: str):
    project = svc.get_transformation_project(project_id)
    if not project:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Project not found")
    apps = svc.list_project_applications(project_id)
    return TransformationProjectDetailResponse(
        project=TransformationProjectItem(**project),
        application_count=len(apps),
        accepted_count=sum(1 for a in apps if a["status"] == "accepted"),
    )


@router.get("/projects/{project_id}/applications", response_model=TransformationApplicationsResponse)
def transformation_project_applications(project_id: str, user: AuthUser = Depends(require_platform_user)):
    project = svc.get_transformation_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project["creatorId"] != user.id:
        raise HTTPException(status_code=403, detail="仅项目发布者可查看申请")
    apps = svc.list_project_applications(project_id)
    items = [TransformationApplicationItem(**a) for a in apps]
    return TransformationApplicationsResponse(applications=items)


@router.post("/applications", response_model=TransformationApplyResponse)
def transformation_apply(payload: TransformationApplyRequest, user: AuthUser = Depends(require_platform_user)):
    project = svc.get_transformation_project(payload.projectId)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project["status"] != "open":
        raise HTTPException(status_code=409, detail="项目当前不接受申请")
    if project["creatorId"] == user.id:
        raise HTTPException(status_code=403, detail="不能申请自己发布的项目")
    # Check existing
    existing = svc.check_existing_application(payload.projectId, user.id)
    if existing:
        return TransformationApplyResponse(
            application_id=existing["id"],
            project_id=existing["projectId"],
            status=existing["status"],
            saved=True,
            created_at=existing["createdAt"],
        )
    app = svc.create_transformation_application({
        **payload.model_dump(), "applicantId": user.id, "applicantRole": user.role,
    })
    return TransformationApplyResponse(
        application_id=app["id"],
        project_id=app["projectId"],
        status=app["status"],
        saved=True,
        created_at=app["createdAt"],
    )


@router.get("/applications/check/{project_id}/{applicant_id}", response_model=TransformationApplicationItem | None)
def transformation_check_application(project_id: str, applicant_id: str, user: AuthUser = Depends(require_platform_user)):
    if applicant_id != user.id:
        raise HTTPException(status_code=403, detail="无权查看其他用户的申请")
    app = svc.check_existing_application(project_id, applicant_id)
    if not app:
        return None
    return TransformationApplicationItem(**app)


@router.put("/applications/{app_id}/status", response_model=TransformationApplicationItem)
def transformation_update_status(app_id: str, status: str = Query(...), user: AuthUser = Depends(require_platform_user)):
    if status not in {"accepted", "rejected"}:
        raise HTTPException(status_code=400, detail="无效的申请状态")
    existing = svc.get_transformation_application(app_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Application not found")
    project = svc.get_transformation_project(existing["projectId"])
    if not project or project["creatorId"] != user.id:
        raise HTTPException(status_code=403, detail="仅项目发布者可处理申请")
    app = svc.update_application_status(app_id, status)
    return TransformationApplicationItem(**app)


@router.get("/dashboard/{user_id}/{user_role}", response_model=TransformationDashboardResponse)
def transformation_dashboard(user_id: str, user_role: str, user: AuthUser = Depends(require_platform_user)):
    if user.id != user_id or user.role != user_role:
        raise HTTPException(status_code=403, detail="无权查看其他用户的项目看板")
    projects = svc.get_user_dashboard_projects(user_id, user_role)
    items = [TransformationProjectItem(**p) for p in projects]
    apps = svc.get_user_applications(user_id)
    metrics = [
        {"title": "发布项目", "value": str(len([p for p in projects if p.get("creatorId") == user_id])), "delta": "", "hint": ""},
        {"title": "参与合作", "value": str(len([p for p in projects if p.get("creatorId") != user_id])), "delta": "", "hint": ""},
        {"title": "收到申请", "value": str(sum(1 for a in apps if a.get("projectId") in [p["id"] for p in projects if p.get("creatorId") == user_id])), "delta": "", "hint": ""},
        {"title": "对接成功", "value": str(sum(1 for a in apps if a["status"] == "accepted" and a.get("projectId") in [p["id"] for p in projects if p.get("creatorId") == user_id])), "delta": "", "hint": ""},
    ]
    return TransformationDashboardResponse(metrics=metrics, projects=items)
