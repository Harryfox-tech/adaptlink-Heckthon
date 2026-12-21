"""Published research achievements backed by the collaboration store."""
import uuid
from datetime import datetime, timezone

from app.services import collaboration_store


def list_achievements(
    achievement_type: str | None = None,
    domain: str | None = None,
    ip_status: str | None = None,
    trl_min: int | None = None,
    trl_max: int | None = None,
    status: str = "active",
) -> list[dict]:
    results = collaboration_store.list_records("achievement")
    if status:
        results = [r for r in results if r["status"] == status]
    if achievement_type:
        results = [r for r in results if r["achievementType"] == achievement_type]
    if domain:
        results = [r for r in results if r["domain"] == domain]
    if ip_status:
        results = [r for r in results if r["ipStatus"] == ip_status]
    if trl_min is not None:
        results = [r for r in results if r.get("trlLevel") is not None and r["trlLevel"] >= trl_min]
    if trl_max is not None:
        results = [r for r in results if r.get("trlLevel") is not None and r["trlLevel"] <= trl_max]
    return sorted(results, key=lambda x: x["createdAt"], reverse=True)


def get_achievement(achievement_id: str, *, record_view=False) -> dict | None:
    item = collaboration_store.get_record("achievement", achievement_id)
    if item and record_view:
        return collaboration_store.increment_achievement_views(achievement_id)
    return item


def create_achievement(payload: dict, owner: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    item = {
        **payload,
        "ownerId": owner,
        "creatorId": owner,
        "creatorRole": "school",
        "id": f"ach-{uuid.uuid4().hex[:8]}",
        "status": "active",
        "viewCount": 0,
        "transformationStage": payload.get("transformationStage", "published"),
        "createdAt": now,
        "updatedAt": now,
    }
    if not collaboration_store.insert_record("achievement", item):
        raise RuntimeError("成果保存失败")
    return item


def update_achievement_stage(achievement_id: str, stage: str, owner: str) -> dict | None:
    item = get_achievement(achievement_id)
    if not item or item.get("ownerId") != owner:
        return None
    return collaboration_store.update_record("achievement", achievement_id, {
        "transformationStage": stage, "updatedAt": datetime.now(timezone.utc).isoformat(),
    })


def get_achievement_stats() -> dict:
    items = list_achievements()

    def _count_by(key: str) -> list[dict]:
        counts: dict[str, int] = {}
        for it in items:
            val = it.get(key)
            if val is not None:
                counts[str(val)] = counts.get(str(val), 0) + 1
        return [{"label": k, "count": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]

    trl_counts: dict[int, int] = {}
    for it in items:
        trl = it.get("trlLevel")
        if trl is not None:
            trl_counts[trl] = trl_counts.get(trl, 0) + 1

    return {
        "total": len(items),
        "by_type": _count_by("achievementType"),
        "by_domain": _count_by("domain"),
        "by_trl": [{"trl": k, "count": v} for k, v in sorted(trl_counts.items())],
        "by_stage": _count_by("transformationStage"),
        "by_ip_status": _count_by("ipStatus"),
    }
