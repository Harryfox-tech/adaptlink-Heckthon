from functools import lru_cache

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("apps/api/.env", ".env"), extra="ignore")

    app_name: str = "Talent Platform API"
    api_prefix: str = "/api/v1"
    debug: bool = True
    database_url: str | None = None
    cors_origins: list[AnyHttpUrl] = []

    # Model-backed services require both the provider and a server-side key.
    ai_provider: str = "mock"  # mock | openai
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    openai_model: str = "gpt-4.1-mini"
    llm_timeout_seconds: int = 30
    research_planning_timeout_seconds: int = 120
    simulator_v2_enabled: bool = False
    skill_shared_training_enabled: bool = False

    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, origins: list[AnyHttpUrl]) -> list[AnyHttpUrl]:
        for url in origins:
            if (
                "*" in str(url)
                or url.username is not None
                or url.password is not None
                or url.path != "/"
                or url.query is not None
                or url.fragment is not None
            ):
                raise ValueError("CORS_ORIGINS requires exact HTTP(S) origins without paths or credentials")
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
