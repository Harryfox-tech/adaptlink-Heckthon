from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Parameter(Contract):
    value: float
    origin: Literal["data", "assumption"]
    source: str = Field(min_length=2, max_length=1000)


class Skill(Contract):
    id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=160)
    aliases: list[str] = Field(default_factory=list, max_length=30)
    description: str = Field(default="", max_length=2000)
    target_hours: Parameter


class Direction(Contract):
    id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=160)
    job_families: list[str] = Field(min_length=1, max_length=30)
    current_intake: int = Field(ge=0, le=100000)
    minimum: int = Field(ge=0, le=100000)
    maximum: int = Field(ge=0, le=100000)
    annual_openings: Parameter
    local_capture_rate: Parameter
    source: str = Field(min_length=2, max_length=1000)

    @model_validator(mode="after")
    def bounds(self):
        if self.minimum > self.maximum or self.annual_openings.value < 0:
            raise ValueError("方向人数上下限或需求数量无效")
        if not 0 <= self.local_capture_rate.value <= 1:
            raise ValueError("本专业可获得需求份额须在 0—1 之间")
        return self


class Resource(Contract):
    id: str = Field(min_length=1, max_length=100)
    capacity: float = Field(ge=0)
    unit: str = Field(min_length=1, max_length=80)
    source: str = Field(min_length=2, max_length=1000)


class ResourceUse(Contract):
    resource_id: str
    per_hour: float = Field(ge=0)
    mode: Literal["per_offering", "per_student"]


class CourseChoice(Contract):
    hours: float = Field(ge=0, le=10000)
    credits: float = Field(ge=0, le=500)
    change_cost: float = Field(ge=0)


class CourseRule(Contract):
    course_id: str = Field(min_length=1, max_length=160)
    direction_id: str | None = None
    mandatory: bool
    semester: int = Field(ge=1, le=20)
    reach: Parameter
    maximum_students: int = Field(ge=1, le=100000)
    choices: list[CourseChoice] = Field(min_length=1, max_length=12)
    prerequisites: list[str] = Field(default_factory=list, max_length=50)
    resource_use: list[ResourceUse] = Field(min_length=1, max_length=20)
    source: str = Field(min_length=2, max_length=1000)


class Scenario(Contract):
    id: Literal["pessimistic", "baseline", "optimistic"]
    demand_growth: Parameter
    salary_growth: Parameter
    implementation_rate: Parameter
    employment_response: Parameter
    salary_response: Parameter

    @model_validator(mode="after")
    def rates(self):
        if not -0.9 <= self.demand_growth.value <= 1 or not -0.9 <= self.salary_growth.value <= 1:
            raise ValueError("情景年度增长率须在 -0.9—1 之间")
        if not 0 <= self.implementation_rate.value <= 1:
            raise ValueError("实施比例须在 0—1 之间")
        if not 0 <= self.employment_response.value <= 1 or not 0 <= self.salary_response.value <= 1:
            raise ValueError("改革响应参数须在 0—1 之间")
        return self


class AdmissionFeedback(Contract):
    employment_reference: Parameter
    adjustment_gain: Parameter

    @model_validator(mode="after")
    def rates(self):
        if not 0 < self.employment_reference.value <= 1 or not 0 <= self.adjustment_gain.value <= 1:
            raise ValueError("就业反馈目标须在 0—1 之间且非零，反馈增益须在 0—1 之间")
        return self


class AnalysisConfig(Contract):
    version: Literal[1] = 1
    base_year: int = Field(ge=2000, le=2100)
    program_years: int = Field(ge=1, le=10)
    salary_unit: str = Field(min_length=3, max_length=80)
    evidence_mode: Literal["model", "lexical_baseline", "provided"] = "model"
    skills: list[Skill] = Field(min_length=1, max_length=200)
    directions: list[Direction] = Field(min_length=1, max_length=20)
    courses: list[CourseRule] = Field(min_length=1, max_length=300)
    resources: list[Resource] = Field(min_length=1, max_length=100)
    credit_minimum: float = Field(ge=0, le=500)
    credit_maximum: float = Field(gt=0, le=500)
    intake_change_percent: float = Field(ge=0, le=100)
    graduation_rate: Parameter
    admission_feedback: AdmissionFeedback
    scenarios: list[Scenario] = Field(min_length=3, max_length=3)
    assumptions_reviewed: bool = False
    solver_seconds: int = Field(default=20, ge=1, le=60)
    skill_weight: float = Field(default=1, gt=0, le=100)
    direction_weight: float = Field(default=1, gt=0, le=100)
    scale_weight: float = Field(default=1, gt=0, le=100)
    change_weight: float = Field(default=0.2, gt=0, le=100)

    @model_validator(mode="after")
    def consistent(self):
        for field in ("skills", "directions", "courses", "resources"):
            values = getattr(self, field)
            ids = [v.course_id if field == "courses" else v.id for v in values]
            if len(ids) != len(set(ids)):
                raise ValueError(f"{field} 中的编号不能重复")
        if self.credit_minimum > self.credit_maximum:
            raise ValueError("学分下限不能超过上限")
        if not 0 < self.graduation_rate.value <= 1:
            raise ValueError("毕业比例须在 0—1 之间且不能为零")
        if any(s.target_hours.value <= 0 for s in self.skills):
            raise ValueError("技能教学支持所需学时须为正数，并注明这是建模口径")
        directions = {d.id for d in self.directions}
        resources = {r.id for r in self.resources}
        courses = {c.course_id: c for c in self.courses}
        if sum(d.current_intake for d in self.directions) <= 0:
            raise ValueError("现状年度招生总数须大于零")
        if sum(d.annual_openings.value * d.local_capture_rate.value for d in self.directions) <= 0:
            raise ValueError("市场年度需求合计须大于零")
        if {s.id for s in self.scenarios} != {"pessimistic", "baseline", "optimistic"}:
            raise ValueError("须分别提供悲观、基准、乐观三个情景")
        for c in self.courses:
            if c.semester > self.program_years * 2:
                raise ValueError("课程学期不能超过学制")
            if any((o.hours == 0) != (o.credits == 0) for o in c.choices):
                raise ValueError("停开选项须同时为零学时和零学分")
            if c.direction_id and c.direction_id not in directions:
                raise ValueError(f"课程 {c.course_id} 的方向不存在")
            if not 0 < c.reach.value <= 1:
                raise ValueError(f"课程 {c.course_id} 的修读比例须在 0—1 之间且不能为零")
            if any(u.resource_id not in resources for u in c.resource_use):
                raise ValueError(f"课程 {c.course_id} 的资源编号不存在")
            if len({(o.hours, o.credits) for o in c.choices}) != len(c.choices):
                raise ValueError(f"课程 {c.course_id} 的调整选项不能重复")
            if c.mandatory and all(o.hours == 0 for o in c.choices):
                raise ValueError(f"必修课程 {c.course_id} 没有可开设选项")
            for pre in c.prerequisites:
                if pre not in courses or courses[pre].semester >= c.semester:
                    raise ValueError(f"课程 {c.course_id} 的先修课程不存在或学期顺序无效")
                if courses[pre].direction_id not in (None, c.direction_id):
                    raise ValueError(f"课程 {c.course_id} 的先修不能属于其他方向")
        return self


class Evidence(Contract):
    record_id: str
    skill_id: str
    support: Literal[0.0, 0.5, 1.0]
    quote: str = Field(min_length=1, max_length=4000)
    method: str


def configuration_template() -> dict:
    """No business examples or assumed effectiveness values in the product."""
    return {"version": 1, "base_year": None, "program_years": None, "salary_unit": "", "evidence_mode": "model",
            "skills": [], "directions": [], "courses": [], "resources": [],
            "credit_minimum": None, "credit_maximum": None, "intake_change_percent": None,
            "graduation_rate": {"value": None, "origin": "data", "source": ""},
            "admission_feedback": {"employment_reference": {"value": None, "origin": "data", "source": ""}, "adjustment_gain": {"value": None, "origin": "assumption", "source": ""}},
            "scenarios": [{"id": label, **{key: {"value": None, "origin": "assumption", "source": ""} for key in ("demand_growth", "salary_growth", "implementation_rate", "employment_response", "salary_response")}} for label in ("pessimistic", "baseline", "optimistic")],
            "assumptions_reviewed": False}
