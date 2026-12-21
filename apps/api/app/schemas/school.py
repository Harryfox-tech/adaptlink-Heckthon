from pydantic import BaseModel


from pydantic import Field


class School(BaseModel):
    school_id: str
    name: str
    province: str


class StudentSummary(BaseModel):
    user_id: str
    name: str
    major: str
    risk_level: str
    overall_score: float
    latest_simulation_type: str


class SchoolStudentAbilitySnapshot(BaseModel):
    ability_key: str
    ability_label: str
    score: float
    trend: str


class SchoolStudentSimulation(BaseModel):
    session_id: str
    simulation_type: str
    overall_score: float
    summary: str
    created_at: str


class SchoolInterventionItem(BaseModel):
    title: str
    priority: str
    owner: str
    due_date: str


class SchoolStudentDetailResponse(BaseModel):
    student_id: str
    name: str
    major: str
    grade: str
    risk_level: str
    overall_score: float
    focus_areas: list[str]
    latest_simulations: list[SchoolStudentSimulation]
    ability_snapshot: list[SchoolStudentAbilitySnapshot]
    interventions: list[SchoolInterventionItem]


class SchoolMetricItem(BaseModel):
    title: str
    value: str
    delta: str
    hint: str


class MajorGapItem(BaseModel):
    major: str
    gap: str
    level: str


class SchoolDashboardResponse(BaseModel):
    metrics: list[SchoolMetricItem]
    major_gaps: list[MajorGapItem]


class CurriculumMapItem(BaseModel):
    credits: float | None = Field(default=None, ge=0, le=500)
    semester: str = Field(default="", max_length=120)
    source: str = Field(default="手动录入", max_length=300)
    course: str = Field(min_length=1, max_length=160)
    ability: str = Field(min_length=1, max_length=2000)
    contribution: str = Field(max_length=500)
    market: str = Field(max_length=2000)


class SchoolCurriculumResponse(BaseModel):
    map_rows: list[CurriculumMapItem]
    optimize_suggestions: list[str]
    plan_id: str = ""
    major: str = ""
    objective: str = ""
    context_note: str = ""
    created_at: str = ""


class SchoolCurriculumOptimizeRequest(BaseModel):
    major: str = Field(min_length=1, max_length=160)
    objective: str = Field(min_length=1, max_length=2000)
    context_note: str = Field(default="", max_length=8000)
    current_rows: list[CurriculumMapItem] = Field(min_length=1, max_length=100)


class SchoolCurriculumOptimizeResponse(BaseModel):
    plan_id: str
    major: str
    objective: str
    map_rows: list[CurriculumMapItem]
    optimize_suggestions: list[str]
    engine: str
    saved: bool
    created_at: str


class SchoolProjectItem(BaseModel):
    project_id: str
    name: str
    need: str
    slots: int
    status: str
    created_at: str


class SchoolProjectsResponse(BaseModel):
    projects: list[SchoolProjectItem]


class EmploymentMajorItem(BaseModel):
    major: str
    target: str
    match: str
    quality: str


class SchoolEmploymentResponse(BaseModel):
    major_rows: list[EmploymentMajorItem]


class InterventionStrategyItem(BaseModel):
    level: str
    strategy: str
    owner: str


class SchoolInterventionsResponse(BaseModel):
    strategies: list[InterventionStrategyItem]
    rules: list[str]


class SchoolPartnerItem(BaseModel):
    company: str
    focus: str
    status: str


class SchoolFeedbackItem(BaseModel):
    company: str
    praise: str
    gap: str
    priority: str


class SchoolPartnershipsResponse(BaseModel):
    partners: list[SchoolPartnerItem]
    feedback_rows: list[SchoolFeedbackItem]


class ReportTemplateItem(BaseModel):
    type: str
    focus: str
    output: str


class SchoolAnalyticsResponse(BaseModel):
    report_rows: list[ReportTemplateItem]


class RolePermissionItem(BaseModel):
    role: str
    perms: str
    scope: str


class GovernanceRuleItem(BaseModel):
    item: str
    rule: str


class SchoolSettingsResponse(BaseModel):
    role_rows: list[RolePermissionItem]
    governance_rows: list[GovernanceRuleItem]


class SchoolProjectPublishRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    need: str = Field(min_length=2, max_length=2000)
    slots: int = Field(ge=1, le=100)
    status: str = "招募中"
    idempotency_key: str | None = Field(default=None, max_length=128)


class SchoolProjectPublishResponse(BaseModel):
    project_id: str
    name: str
    need: str
    slots: int
    status: str
    saved: bool
    created_at: str


class SchoolProjectQuestionGenerateRequest(BaseModel):
    name: str
    need: str


class SchoolProjectQuestionGenerateResponse(BaseModel):
    questions: list[str]
    engine: str


class SchoolAnalyticsExportRequest(BaseModel):
    time_range: str = ""
    school: str = ""
    major: str = ""
    version: str = ""
    export_type: str


class SchoolAnalyticsExportResponse(BaseModel):
    export_id: str
    export_type: str
    saved: bool
    created_at: str


class SchoolSettingsUpdateRequest(BaseModel):
    role_rows: list[RolePermissionItem]
    governance_rows: list[GovernanceRuleItem]


class SchoolSettingsUpdateResponse(BaseModel):
    saved: bool
    updated_at: str
