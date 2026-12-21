from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


DatasetKind = Literal["jobs", "curriculum", "employment", "enrollment", "policy", "resources"]


class AnalysisScope(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    organization: str = Field(default="", max_length=160)
    major: str = Field(default="", max_length=160)
    region: str = Field(default="", max_length=120)
    industry: str = Field(default="", max_length=160)
    period: str = Field(default="", max_length=80)
    curriculum_version: str = Field(default="", max_length=120)
    objective: str = Field(default="", max_length=2000)


class AnalysisConstraints(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    credit_limit: float | None = Field(default=None, gt=0, le=500)
    enrollment_change_limit: float | None = Field(default=None, ge=0, le=100)
    faculty: str = Field(default="", max_length=2000)
    prerequisites: str = Field(default="", max_length=2000)
    resources: str = Field(default="", max_length=2000)
    direction_rules: str = Field(default="", max_length=2000)

    @field_validator("credit_limit", "enrollment_change_limit")
    @classmethod
    def finite_number(cls, value: float | None) -> float | None:
        import math
        if value is not None and not math.isfinite(value):
            raise ValueError("请输入有限数值")
        return value


class WorkspaceSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=0)
    scope: AnalysisScope
    constraints: AnalysisConstraints = Field(default_factory=AnalysisConstraints)


class WorkspaceRevisionRequest(BaseModel):
    revision: int = Field(ge=0)


class DatasetSchema(BaseModel):
    kind: DatasetKind
    label: str
    description: str
    required_fields: list[str]
    optional_fields: list[str]
    field_labels: dict[str, str]


class DatasetSummary(BaseModel):
    id: str
    kind: DatasetKind
    label: str
    filename: str
    source_name: str
    source_url: str
    row_count: int
    sha256: str
    imported_at: str
    scope_matches: bool


class ReadinessCheck(BaseModel):
    key: str
    label: str
    status: Literal["ready", "missing", "needs_review", "warning", "conflict"]
    detail: str


class ProcessStage(BaseModel):
    id: str
    label: str
    status: Literal["needs_scope", "needs_data", "inputs_ready", "action_available"]
    required_datasets: list[DatasetKind]
    missing_labels: list[str]


class WorkspaceEvent(BaseModel):
    id: str
    action: str
    detail: str
    created_at: str


class AdaptationWorkspace(BaseModel):
    owner_id: str
    role: Literal["school", "enterprise"]
    revision: int
    scope: AnalysisScope
    constraints: AnalysisConstraints
    datasets: list[DatasetSummary]
    checks: list[ReadinessCheck]
    stages: list[ProcessStage]
    events: list[WorkspaceEvent]
    updated_at: str | None = None
    checked_at: str | None = None
    storage_status: Literal["available", "new", "unavailable"]
    storage_message: str = ""
    analysis_status: Literal["not_started"] = "not_started"
