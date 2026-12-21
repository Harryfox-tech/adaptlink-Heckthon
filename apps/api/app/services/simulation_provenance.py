"""Server-owned provenance; client labels never grant assessment eligibility."""
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Provenance(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    actor_origin: Literal["human", "agent", "demonstration"] = "human"
    engine_origin: Literal["real", "mock", "legacy"] = "legacy"
    assistance: Literal["none", "hint", "partial_example", "generated_answer"] = "none"
    protocol_version: Literal["legacy", "v2"] = "legacy"

    @property
    def eligibility(self) -> str:
        if self.actor_origin != "human" or self.engine_origin == "mock":
            return "synthetic_only"
        if self.protocol_version != "v2" or self.engine_origin != "real":
            return "legacy_only"
        if self.assistance != "none":
            return "assisted_observation"
        return "independent_observation"


_actor: ContextVar[str] = ContextVar("simulation_actor", default="human")


def current_actor() -> str:
    return _actor.get()


@contextmanager
def synthetic_simulation():
    token = _actor.set("agent")
    try:
        yield
    finally:
        _actor.reset(token)
