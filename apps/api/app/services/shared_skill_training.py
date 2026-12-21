"""Periodically publish a shared feedback model using the current authorization set."""
import asyncio
import logging

from psycopg.types.json import Jsonb

from app.competition import skill_feedback as learning, skill_pretrained as release
from app.competition.market_profiles import PROFILES
from app.services.skill_feedback_service import cohort, shared_examples, storage

log = logging.getLogger(__name__)
INTERVAL_SECONDS = 3600


def train_and_publish():
    changed = {}
    with storage() as conn:
        if not conn.execute("SELECT pg_try_advisory_lock(674023120)").fetchone()[0]:
            return changed
        conn.commit()
        for profile in ("digital", *PROFILES):
            market = release.standard_market(profile)
            fitted = release.seed(profile).fitted
            for family in (None, *range(len(market["families"]))):
                space, _ = cohort(market, profile, {"family": family})
                updated = _refresh(conn, space, market, fitted)
                conn.commit()
                if updated is not None:
                    changed[space] = updated
    return changed


def _refresh(conn, space, market, fitted):
    state = conn.execute("""SELECT revision, assessed_revision, training_id, release
                            FROM app_skill_shared_state WHERE space=%s""", (space,)).fetchone()
    if state is None or (state[0] == state[1] and fitted.training_id == state[2]):
        return None
    revision, _, old_base, record = state
    rows = shared_examples(conn, space, market, fitted)
    candidate = learning.train(rows)
    incumbent = learning.restore(record) if record and old_base == fitted.training_id else None
    chosen = candidate if candidate.metrics["status"] == "active" else None
    holdout = [row for row in rows if learning.holdout(row.document)]
    metrics = dict(candidate.metrics)
    if incumbent and len(holdout) >= learning.MIN_VALIDATION:
        raw = learning.Reranker({}, {"status": "baseline"})
        wins, losses = learning.comparison(incumbent, raw, holdout)
        incumbent_passed, _ = learning.promotion_test(wins, losses, len(holdout))
        if incumbent_passed:
            improved, worsened = learning.comparison(chosen, incumbent, holdout) if chosen else (0, 0)
            replace, p = learning.promotion_test(improved, worsened, len(holdout))
            metrics.update(incumbent_wins=improved, incumbent_losses=worsened, incumbent_p=p)
            if not replace:
                chosen = incumbent
    if chosen is candidate:
        candidate.metrics.update(published=True, release_revision=revision)
    # Revocation increments the revision in the same transaction as the review.
    updated = conn.execute("""UPDATE app_skill_shared_state SET
        assessed_revision=%s, training_id=%s, checked_at=now(), metrics=%s, release=%s
        WHERE space=%s AND revision=%s""",
        (revision, fitted.training_id, Jsonb(metrics), Jsonb(learning.snapshot(chosen)) if chosen else None,
         space, revision)).rowcount
    return (chosen.metrics["model_id"] if chosen else metrics["status"]) if updated else None


async def run_periodically():
    while True:
        try:
            result = await asyncio.to_thread(train_and_publish)
            if result:
                log.info("Revalidated shared skill models for %s cohorts", len(result))
        except Exception:
            log.exception("Shared skill model training failed")
        await asyncio.sleep(INTERVAL_SECONDS)
