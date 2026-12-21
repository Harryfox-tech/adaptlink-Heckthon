from __future__ import annotations

from typing import Literal

from app.schemas.simulations import SimulationAggregate, SimulationHistoryResponse, SimulationStartRequest
from app.services.agent_llm_service import run_llm_simulation, should_try_real_llm
from app.services.simulation_persistence_service import simulation_persistence_service
from app.services.simulation_provenance import current_actor


class SimulationEvaluationUnavailable(RuntimeError):
    """The submitted answer could not be scored."""


def run_simulation_and_persist(payload: SimulationStartRequest) -> tuple[SimulationAggregate, str, str | None]:
    if not any(message.role == "user" and message.content.strip() for message in payload.messages):
        raise SimulationEvaluationUnavailable("请先完成作答，再生成评估。")
    aggregate = None
    if should_try_real_llm():
        aggregate, _ = run_llm_simulation(payload)
    if aggregate is None:
        raise SimulationEvaluationUnavailable("本次评估暂未完成，请保留作答并稍后重试。")
    aggregate.result_origin = "legacy" if current_actor() == "human" else "synthetic"
    aggregate.capability_eligible = False
    if aggregate.result_origin != "legacy":
        return aggregate, "openai", None
    persistence = simulation_persistence_service.save_simulation(payload, aggregate)
    return aggregate, "openai", None if persistence.saved else persistence.reason


def get_latest_simulation(student_id: str, simulation_type: Literal["growth", "job"]) -> SimulationAggregate | None:
    return simulation_persistence_service.get_latest_simulation(student_id=student_id, simulation_type=simulation_type)


def get_simulation_history(student_id: str, limit: int = 20) -> SimulationHistoryResponse:
    persisted = simulation_persistence_service.get_simulation_history(student_id=student_id, limit=limit)
    if persisted is not None and persisted.items:
        return persisted

    return SimulationHistoryResponse(
        student_id=student_id,
        items=[],
    )
