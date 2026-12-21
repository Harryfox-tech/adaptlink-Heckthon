from typing import Literal
from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field

from app.services.job_path import current_target, plan_for_job, set_preference
from app.services.simulator_v2_repository import StoreError

from app.api.deps.student_auth import assert_student_access, require_student
from app.schemas.auth import AuthUser
from app.schemas.recommendations import RecommendationResponse
from app.services.recommendation_service import get_job_recommendations

router = APIRouter()


@router.get("/jobs", response_model=RecommendationResponse)
def recommendations(
    student_id: str = Query(..., description="Student id"),
    user: AuthUser = Depends(require_student),
):
    assert_student_access(user, student_id)
    return get_job_recommendations(student_id)


class Preference(BaseModel):
    student_id: str
    job_id: str = Field(min_length=1, max_length=128)
    value: Literal["follow", "less", "clear"]


@router.put("/preference")
def preference(body: Preference, user: AuthUser = Depends(require_student)):
    assert_student_access(user, body.student_id)
    try:
        return set_preference(user.id, body.job_id, body.value)
    except StoreError as exc:
        raise HTTPException(503, "暂时无法保存偏好，请稍后再试") from exc


@router.get("/target")
def target(student_id: str, user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    try:
        return current_target(user.id)
    except StoreError as exc:
        raise HTTPException(503, "目标岗位暂时无法读取") from exc


@router.get("/practice")
def practice(student_id: str, job_id: str = Query(min_length=1, max_length=128),
             user: AuthUser = Depends(require_student)):
    assert_student_access(user, student_id)
    try:
        return plan_for_job(user.id, job_id)
    except StoreError as exc:
        raise HTTPException(503, "岗位练习暂时无法读取") from exc
