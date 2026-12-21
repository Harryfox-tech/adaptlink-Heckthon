from __future__ import annotations

import uuid
from datetime import datetime, timezone
from threading import Lock

from app.services import collaboration_store


# Local-only fallback for development without DATABASE_URL.
_demands_store: dict[str, dict] = {}
_intentions_store: dict[str, dict] = {}
_lock = Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def list_demands(
    domain: str | None = None,
    cooperation_mode: str | None = None,
    budget_range: str | None = None,
    search: str | None = None,
    keyword: str | None = None,
) -> list[dict]:
    if collaboration_store.enabled():
        demands = [item for item in collaboration_store.list_records("demand") if item["status"] == "active"]
    else:
        with _lock:
            demands = [dict(item) for item in _demands_store.values() if item["status"] == "active"]
    query = (keyword or search or "").strip().casefold()
    return sorted(
        [item for item in demands if
         (not domain or item["domain"] == domain)
         and (not cooperation_mode or item["cooperationMode"] == cooperation_mode)
         and (not budget_range or item["budgetRange"] == budget_range)
         and (not query or any(query in str(value).casefold() for value in (
             item["title"], item["description"], item["domain"], item["enterpriseName"],
             *item["requiredAbilities"],
         )))],
        key=lambda item: item["createdAt"],
        reverse=True,
    )


def get_demand(demand_id: str) -> dict | None:
    if collaboration_store.enabled():
        return collaboration_store.get_record("demand", demand_id)
    with _lock:
        item = _demands_store.get(demand_id)
        return dict(item) if item else None


def create_demand(payload: dict) -> dict:
    now = _now()
    item = {
        **payload,
        "id": f"dem-{uuid.uuid4().hex[:12]}",
        "status": "active",
        "matchCount": 0,
        "createdAt": now,
        "updatedAt": now,
    }
    if collaboration_store.enabled():
        if not collaboration_store.insert_record("demand", item):
            raise RuntimeError("Could not save demand")
    else:
        with _lock:
            _demands_store[item["id"]] = item
    return dict(item)


def get_demand_stats() -> dict:
    if collaboration_store.enabled():
        active = [item for item in collaboration_store.list_records("demand") if item["status"] == "active"]
    else:
        with _lock:
            active = [dict(item) for item in _demands_store.values() if item["status"] == "active"]
    return {"total": len(active), "by_domain": [
        {"domain": domain, "count": sum(1 for item in active if item["domain"] == domain)}
        for domain in sorted({item["domain"] for item in active})
    ]}


def create_intention(payload: dict) -> dict:
    now = _now()
    item = {
        **payload,
        "id": f"int-{uuid.uuid4().hex[:12]}",
        "status": "pending",
        "createdAt": now,
        "updatedAt": now,
    }
    if collaboration_store.enabled():
        if not collaboration_store.insert_record("demand_intention", item):
            raise RuntimeError("Could not save demand intention")
    else:
        with _lock:
            _intentions_store[item["id"]] = item
    return dict(item)
