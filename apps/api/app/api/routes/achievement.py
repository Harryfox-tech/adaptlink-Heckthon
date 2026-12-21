from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg import Error as DatabaseError

from app.api.deps.platform_auth import require_platform_user
from app.schemas.auth import AuthUser

from app.schemas.achievement import (
    AchievementDetailResponse,
    AchievementItem,
    AchievementPublishRequest,
    AchievementPublishResponse,
    AchievementsResponse,
    AchievementStageUpdateRequest,
    AchievementStatsResponse,
)
from app.services import achievement_service as svc

router = APIRouter()

def require_school(user: AuthUser = Depends(require_platform_user)):
    if user.role != "school":
        raise HTTPException(status_code=403, detail="仅高校账号可管理成果")
    return user


def stored(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except (DatabaseError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="成果库暂时不可用，请稍后重试") from exc


@router.get("", response_model=AchievementsResponse)
def list_achievements(
    achievement_type: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    ip_status: str | None = Query(default=None),
    trl_min: int | None = Query(default=None, ge=1, le=9),
    trl_max: int | None = Query(default=None, ge=1, le=9),
):
    achievements = stored(svc.list_achievements,
        achievement_type=achievement_type,
        domain=domain,
        ip_status=ip_status,
        trl_min=trl_min,
        trl_max=trl_max,
    )
    return AchievementsResponse(
        achievements=[AchievementItem(**item) for item in achievements],
        total=len(achievements),
    )


@router.get("/stats", response_model=AchievementStatsResponse)
def achievement_stats():
    return stored(svc.get_achievement_stats)


@router.post("", response_model=AchievementPublishResponse)
def publish_achievement(payload: AchievementPublishRequest, user: AuthUser = Depends(require_school)):
    achievement = stored(svc.create_achievement, payload.model_dump(), user.id)
    return AchievementPublishResponse(
        achievement_id=achievement["id"],
        title=achievement["title"],
        saved=True,
        created_at=achievement["createdAt"],
    )


@router.get("/{achievement_id}", response_model=AchievementDetailResponse)
def achievement_detail(achievement_id: str):
    achievement = stored(svc.get_achievement, achievement_id, record_view=True)
    if not achievement:
        raise HTTPException(status_code=404, detail="Achievement not found")
    return AchievementDetailResponse(
        achievement=AchievementItem(**achievement),
        application_count=0,
    )


@router.put("/{achievement_id}/stage", response_model=AchievementItem)
def update_achievement_stage(
    achievement_id: str,
    payload: AchievementStageUpdateRequest,
    user: AuthUser = Depends(require_school),
):
    achievement = stored(svc.update_achievement_stage, achievement_id, payload.stage, user.id)
    if not achievement:
        raise HTTPException(status_code=404, detail="Achievement not found")
    return AchievementItem(**achievement)
