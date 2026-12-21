from fastapi import APIRouter, Depends, Query, HTTPException

from app.api.deps.platform_auth import require_enterprise_user, require_platform_user
from app.schemas.auth import AuthUser

from app.schemas.demand import (
    DemandPublishRequest,
    DemandPublishResponse,
    DemandDetailResponse,
    DemandIntentionRequest,
    DemandIntentionResponse,
    ParticipationCreateRequest,
    ParticipationCreateResponse,
    StudentParticipationsResponse,
)
from app.services import demand_service as demand_svc
from app.services import participation_service as participation_svc

router = APIRouter()


# ── Demands ─────────────────────────────────────────────────────────────────

@router.get("", response_model=dict)
def list_demands(
    domain: str | None = Query(default=None),
    cooperation_mode: str | None = Query(default=None),
    budget_range: str | None = Query(default=None),
    search: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
):
    """
    GET /demands
    Query params mirror frontend DemandFilterBar state.
    Returns {demands: [...], total: N}
    """
    demands = demand_svc.list_demands(
        domain=domain,
        cooperation_mode=cooperation_mode,
        budget_range=budget_range,
        search=search,
        keyword=keyword,
    )
    return {"demands": demands, "total": len(demands)}


@router.get("/stats", response_model=dict)
def demand_stats():
    return demand_svc.get_demand_stats()


@router.post("", response_model=DemandPublishResponse)
def publish_demand(payload: DemandPublishRequest, user: AuthUser = Depends(require_enterprise_user)):
    data = {**payload.model_dump(), "creatorId": user.id, "creatorRole": user.role}
    demand = demand_svc.create_demand(data)
    return DemandPublishResponse(
        demand_id=demand["id"],
        title=demand["title"],
        saved=True,
        created_at=demand["createdAt"],
    )


@router.get("/{demand_id}", response_model=DemandDetailResponse)
def demand_detail(demand_id: str):
    demand = demand_svc.get_demand(demand_id)
    if not demand:
        raise HTTPException(status_code=404, detail="Demand not found")
    return DemandDetailResponse(
        demand=demand,
        match_count=demand.get("matchCount", 0),
    )


# ── Intentions ───────────────────────────────────────────────────────────────

@router.post("/intentions", response_model=DemandIntentionResponse)
def create_intention(payload: DemandIntentionRequest, user: AuthUser = Depends(require_platform_user)):
    if not demand_svc.get_demand(payload.demandId):
        raise HTTPException(status_code=404, detail="Demand not found")
    intention = demand_svc.create_intention({
        **payload.model_dump(), "applicantId": user.id, "applicantRole": user.role,
    })
    return DemandIntentionResponse(
        intention_id=intention["id"],
        demand_id=intention["demandId"],
        saved=True,
        created_at=intention["createdAt"],
    )


# ── Participations ──────────────────────────────────────────────────────────

@router.get("/participations/student/{student_id}", response_model=StudentParticipationsResponse)
def student_participations(student_id: str, user: AuthUser = Depends(require_platform_user)):
    if user.role != "student" or user.id != student_id:
        raise HTTPException(status_code=403, detail="无权访问其他学生的参与记录")
    parts = participation_svc.list_participations(student_id=student_id)
    return StudentParticipationsResponse(participations=parts, total=len(parts))


@router.post("/participations", response_model=ParticipationCreateResponse)
def create_participation(payload: ParticipationCreateRequest, user: AuthUser = Depends(require_platform_user)):
    if user.role != "student":
        raise HTTPException(status_code=403, detail="仅学生账号可参与验证任务")
    if not demand_svc.get_demand(payload.demandId):
        raise HTTPException(status_code=404, detail="Demand not found")
    part = participation_svc.create_participation({**payload.model_dump(), "studentId": user.id})
    return ParticipationCreateResponse(
        participation_id=part["id"],
        saved=True,
        created_at=part["createdAt"],
    )


@router.put("/participations/{participation_id}/status", response_model=dict)
def update_participation_status(participation_id: str, status: str = Query(...), user: AuthUser = Depends(require_platform_user)):
    if status not in {"accepted", "rejected"}:
        raise HTTPException(status_code=400, detail="无效的参与状态")
    existing = participation_svc.get_participation(participation_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Participation not found")
    demand = demand_svc.get_demand(existing["demandId"])
    if not demand or user.id != demand["creatorId"]:
        raise HTTPException(status_code=403, detail="仅需求发布者可处理参与申请")
    part = participation_svc.update_participation_status(participation_id, status)
    return {"participation_id": part["id"], "status": part["status"], "updated": part["updatedAt"]}
