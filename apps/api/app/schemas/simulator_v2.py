from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CustomTraining(StrictModel):
    title: str = Field(default="我的定制训练", max_length=80)
    brief: str = Field(default="", max_length=3000)
    material: str = Field(default="", max_length=8000)
    constraints: str = Field(default="", max_length=1000)
    audience: str = Field(default="", max_length=80)
    focus: list[Literal["C-REASON", "C-EVIDENCE", "C-PLAN", "C-COMM", "C-COLLAB", "C-REFLECT"]] = Field(min_length=1, max_length=3)
    format: Literal["case", "dialogue", "plan"] = "case"
    difficulty: Literal["foundation", "applied", "stretch"] = "applied"
    action_limit: Literal[4, 6, 8] = 6

    @model_validator(mode="after")
    def unique_focus(self):
        if len(self.focus) != len(set(self.focus)): raise ValueError("能力点不能重复")
        return self


class SessionCreate(StrictModel):
    mode: Literal["diagnosis", "training", "evidence_defense"] = "diagnosis"
    scenario_id: Literal["job-project-defense", "academic-team-plan", "custom-challenge"] = "job-project-defense"
    goal: str = Field(default="", max_length=1000)
    idempotency_key: str = Field(min_length=8, max_length=128)
    source_session_id: str | None = Field(default=None,max_length=128)
    practice_job_id: str | None = Field(default=None, min_length=1, max_length=128)
    custom_training: CustomTraining | None = None

    @model_validator(mode="after")
    def custom_contract(self):
        if self.scenario_id == "custom-challenge":
            if self.custom_training is None or not self.goal.strip(): raise ValueError("定制训练需要目标和任务配置")
        elif self.custom_training is not None:
            raise ValueError("固定教学任务不接受定制配置")
        return self


class PlanWindow(StrictModel):
    person: Literal["P1", "P2", "P3"]
    day: int = Field(ge=0, le=4)
    start: float = Field(ge=0, lt=24, allow_inf_nan=False)
    end: float = Field(gt=0, le=24, allow_inf_nan=False)

    @model_validator(mode="after")
    def positive_duration(self):
        if self.end <= self.start: raise ValueError("结束时间须晚于开始时间")
        return self


class PlanBlock(PlanWindow):
    task: Literal["A", "B", "C", "D"]


class AcademicPlan(StrictModel):
    reduced_scope: bool = False
    tradeoff: str = Field(default="", max_length=1000)
    availability: list[PlanWindow] = Field(default_factory=list, max_length=30)
    blocks: list[PlanBlock] = Field(default_factory=list, max_length=40)

    @model_validator(mode="after")
    def explain_reduction(self):
        if self.reduced_scope and not self.tradeoff.strip(): raise ValueError("缩小范围时请说明取舍代价")
        return self


class StudentAction(StrictModel):
    type: Literal["submit_answer", "ask_question", "request_hint", "skip", "finish", "transfer_retest", "request_review", "submit_plan"]
    text: str = Field(default="", max_length=12000)
    observation_id: str | None = Field(default=None, max_length=128)
    plan: AcademicPlan | None = None

    @model_validator(mode="after")
    def require_text(self):
        if self.type in {"submit_answer", "ask_question", "request_review"} and not self.text.strip():
            raise ValueError("请填写回答或问题")
        if self.type == "request_review" and not self.observation_id:
            raise ValueError("请选择需要复核的观察")
        if self.type != "request_review" and self.observation_id:
            raise ValueError("当前动作不接受复核对象")
        if (self.type == "submit_plan") != (self.plan is not None):
            raise ValueError("结构化计划仅用于提交计划动作，且不能为空")
        return self


class ActionRequest(StrictModel):
    expected_version: int = Field(ge=1)
    idempotency_key: str = Field(min_length=8, max_length=128)
    task_id: str = Field(min_length=1, max_length=128)
    action: StudentAction


class Quote(StrictModel):
    source_id: str
    quote: str = Field(min_length=1, max_length=2000)


class CandidateObservation(StrictModel):
    criterion_id: str
    level: Literal[1, 2, 3] | None
    observation: str = Field(min_length=1, max_length=1500)
    evidence: list[Quote] = Field(default_factory=list, max_length=6)
    limits: str = Field(default="", max_length=1000)


class CandidateClaim(StrictModel):
    statement: str = Field(min_length=1, max_length=1000)
    support_status: Literal["supported", "partial", "missing", "conflicting", "unverifiable"]
    evidence: list[Quote] = Field(default_factory=list, max_length=6)
    limits: str = Field(default="", max_length=1000)


class Evaluation(StrictModel):
    observations: list[CandidateObservation] = Field(default_factory=list, max_length=3)
    claims: list[CandidateClaim] = Field(default_factory=list, max_length=5)


class Plan(StrictModel):
    next_action: Literal["ask_clarification", "request_evidence", "run_microtask", "introduce_constraint", "summarize"]
    criterion_id: str
    reason_summary: str = Field(min_length=1, max_length=500)
    reply: str = Field(min_length=1, max_length=2500)
    next_steps: list[str] = Field(default_factory=list, max_length=3)


class CoachReply(StrictModel):
    reply: str = Field(min_length=1, max_length=2000)


class AuditVerdict(StrictModel):
    index: int = Field(ge=0, le=7)
    supported: bool
    reason: str = Field(min_length=1, max_length=600)


class EvaluationAudit(StrictModel):
    verdicts: list[AuditVerdict] = Field(max_length=8)
