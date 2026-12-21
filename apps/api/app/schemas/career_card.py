from typing import Annotated
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, StringConstraints, field_validator


Skill = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]


class CareerProject(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    contribution: str = Field(min_length=1, max_length=480)
    url: str = Field(default="", max_length=600)

    @field_validator("title", "contribution", "url", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("url")
    @classmethod
    def allow_web_links(cls, value: str) -> str:
        if value:
            parsed = urlsplit(value)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError("作品网址须为可访问的 HTTP 或 HTTPS 链接")
            if any(ch.isspace() or ch == "\\" for ch in value):
                raise ValueError("作品网址含无效字符")
        return value


class TrainingEvidence(BaseModel):
    key: str = Field(pattern=r"^[0-9a-f]{64}$")
    label: str = Field(max_length=80)
    date: str = Field(max_length=10)
    level: int = Field(ge=1, le=3)
    difficulty: str = Field(max_length=20)


class CareerCard(BaseModel):
    training_evidence: list[TrainingEvidence] = Field(default_factory=list, max_length=3)
    target_role: str = Field(default="", max_length=100)
    school: str = Field(default="", max_length=80)
    major: str = Field(default="", max_length=80)
    introduction: str = Field(default="", max_length=480)
    skills: list[Skill] = Field(default_factory=list, max_length=12)
    projects: list[CareerProject] = Field(default_factory=list, max_length=3)
    share_with_application_companies: bool = False

    @field_validator("target_role", "school", "major", "introduction", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("skills")
    @classmethod
    def distinct_skills(cls, values: list[str]) -> list[str]:
        return list({value.casefold(): value for value in values}.values())
