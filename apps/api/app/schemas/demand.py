from __future__ import annotations

from pydantic import BaseModel, Field


class DemandItem(BaseModel):
    id: str
    creatorId: str
    creatorRole: str
    title: str
    description: str
    domain: str
    cooperationMode: str
    budgetRange: str | None = None
    urgencyLevel: str
    technicalRequirements: str | None = None
    requiredAbilities: list[str]
    targetTrl: int | None = None
    enterpriseName: str
    enterpriseScale: str | None = None
    industrySector: str | None = None
    verificationTasks: list[str]
    achievementAttribution: str | None = None
    contactName: str
    contactEmail: str
    contactPhone: str | None = None
    status: str
    matchCount: int
    createdAt: str
    updatedAt: str


class DemandPublishRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(..., min_length=10)
    domain: str = Field(..., min_length=1)
    cooperationMode: str = Field(..., min_length=1)
    budgetRange: str | None = None
    urgencyLevel: str = "中期"
    technicalRequirements: str | None = None
    requiredAbilities: list[str] = Field(default_factory=list)
    targetTrl: int | None = Field(default=None, ge=1, le=9)
    enterpriseName: str = Field(..., min_length=1)
    enterpriseScale: str | None = None
    industrySector: str | None = None
    verificationTasks: list[str] = Field(default_factory=list)
    achievementAttribution: str | None = None
    contactName: str = Field(..., min_length=1)
    contactEmail: str = Field(..., min_length=3)
    contactPhone: str | None = None


class DemandPublishResponse(BaseModel):
    demand_id: str
    title: str
    saved: bool
    created_at: str


class DemandDetailResponse(BaseModel):
    demand: DemandItem
    match_count: int


class DemandIntentionRequest(BaseModel):
    demandId: str
    message: str | None = None
    abilities: list[str] = Field(default_factory=list)


class DemandIntentionResponse(BaseModel):
    intention_id: str
    demand_id: str
    saved: bool
    created_at: str


class ParticipationCreateRequest(BaseModel):
    demandId: str
    message: str | None = None


class ParticipationCreateResponse(BaseModel):
    participation_id: str
    saved: bool
    created_at: str


class ParticipationItem(BaseModel):
    id: str
    demandId: str
    studentId: str
    status: str
    message: str | None = None
    createdAt: str
    updatedAt: str


class StudentParticipationsResponse(BaseModel):
    participations: list[ParticipationItem]
    total: int
