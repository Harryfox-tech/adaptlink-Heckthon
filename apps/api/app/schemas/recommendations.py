from typing import Literal

from pydantic import BaseModel, Field


class TrainingLink(BaseModel):
    label: str
    count: int
    url: str
    difficulty: str


class RecommendationItem(BaseModel):
    job_id: str
    title: str
    company: str
    match_score: float | None = Field(default=None, ge=0, le=100)
    reasons: list[str]
    skills: list[str] = Field(default_factory=list)
    preference: Literal["follow", "less"] | None = None
    baseline_index: int = 0
    preference_effect: Literal["up", "down"] | None = None
    new_shared_skill: str | None = None
    exploration: bool = False
    evidence: TrainingLink | None = None


class RecommendationResponse(BaseModel):
    student_id: str
    items: list[RecommendationItem]
    preferences_available: bool = False
    model: str | None = None
    mode: str = "cold"
    skill_kernel: bool = False
    status: Literal["available", "empty", "unavailable"] = "available"
