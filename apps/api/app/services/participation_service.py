from __future__ import annotations

import uuid
from datetime import datetime, timezone
from threading import Lock

from app.services import collaboration_store


_participations_store: dict[str, dict] = {}
_lock = Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def list_participations(student_id: str) -> list[dict]:
    if collaboration_store.enabled():
        return [item for item in collaboration_store.list_records("demand_participation") if item["studentId"] == student_id]
    with _lock:
        return [dict(item) for item in _participations_store.values() if item["studentId"] == student_id]


def get_participation(participation_id: str) -> dict | None:
    if collaboration_store.enabled():
        return collaboration_store.get_record("demand_participation", participation_id)
    with _lock:
        item = _participations_store.get(participation_id)
        return dict(item) if item else None


def create_participation(payload: dict) -> dict:
    existing = next((item for item in list_participations(payload["studentId"]) if item["demandId"] == payload["demandId"]), None)
    if existing:
        return existing
    now = _now()
    item = {
        "id": f"part-{uuid.uuid4().hex[:12]}",
        "demandId": payload["demandId"],
        "studentId": payload["studentId"],
        "message": payload.get("message"),
        "status": "pending",
        "createdAt": now,
        "updatedAt": now,
    }
    if collaboration_store.enabled():
        if not collaboration_store.insert_record("demand_participation", item):
            return next(
                existing for existing in list_participations(payload["studentId"])
                if existing["demandId"] == payload["demandId"]
            )
    else:
        with _lock:
            _participations_store[item["id"]] = item
    return dict(item)


def update_participation_status(participation_id: str, status: str) -> dict | None:
    if collaboration_store.enabled():
        return collaboration_store.update_record(
            "demand_participation", participation_id, {"status": status, "updatedAt": _now()}
        )
    with _lock:
        item = _participations_store.get(participation_id)
        if item is None:
            return None
        item["status"] = status
        item["updatedAt"] = _now()
        return dict(item)
