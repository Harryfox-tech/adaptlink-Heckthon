from __future__ import annotations

import logging
import re
import unicodedata

import psycopg
from app.core.config import get_settings
from app.services import job_ranker
from app.services.growth_model import growth
from app.services.simulator_v2_repository import repository, StoreError

from app.core.db import get_psycopg_conninfo
from app.schemas.recommendations import RecommendationItem, RecommendationResponse
from app.services.application_service import get_resume_draft

logger = logging.getLogger(__name__)


def _resume_covers(text: str, skill: str) -> bool:
    term = unicodedata.normalize("NFKC", skill).strip().casefold()
    if not term:
        return False
    if term.isascii():
        return bool(re.search(r"(?<![a-z0-9_])" + re.escape(term) + r"(?![a-z0-9_])", text))
    return term in text


def new_opportunities(conn, owner, *, dict_rows=False):
    """Exact shared requirements in the same 50-job window as the discovery page."""
    rows = conn.execute("""
        WITH target AS (
            SELECT p.updated_at, j.required_skills
            FROM app_student_job_preferences p JOIN app_enterprise_jobs j USING(job_id)
            WHERE p.owner_id=%s AND p.preference='follow' AND j.status='open'
            ORDER BY p.updated_at DESC, p.job_id LIMIT 1
        ), recent AS (
            SELECT job_id, required_skills, created_at FROM app_enterprise_jobs WHERE status='open'
            ORDER BY created_at DESC, job_id DESC LIMIT 50
        )
        SELECT j.job_id, min(trim(s.skill)) AS shared FROM recent j CROSS JOIN target t
        CROSS JOIN LATERAL jsonb_array_elements_text(j.required_skills) AS s(skill)
        WHERE j.created_at > t.updated_at AND j.created_at >= NOW() - INTERVAL '7 days'
          AND trim(s.skill) <> '' AND EXISTS (
            SELECT 1 FROM jsonb_array_elements_text(t.required_skills) AS a(skill)
            WHERE lower(trim(a.skill))=lower(trim(s.skill)))
          AND NOT EXISTS (SELECT 1 FROM app_student_job_preferences p
                          WHERE p.owner_id=%s AND p.job_id=j.job_id)
        GROUP BY j.job_id""", (owner, owner)).fetchall()
    return {r["job_id"]: r["shared"] for r in rows} if dict_rows else dict(rows)


def get_job_recommendations(student_id: str) -> RecommendationResponse:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return RecommendationResponse(student_id=student_id, status="empty", items=[])
    try:
        with psycopg.connect(conninfo) as conn:
            prefs = {}
            available = isinstance(conn.execute("SELECT to_regclass('app_student_job_preferences')").fetchone()[0], str)
            if available:
                prefs = dict(conn.execute(
                    """SELECT p.job_id, p.preference FROM app_student_job_preferences p
                       JOIN app_enterprise_jobs j ON p.job_id=j.job_id AND j.status='open'
                       WHERE p.owner_id=%s ORDER BY p.updated_at DESC, p.job_id LIMIT 100""",
                    (student_id,)).fetchall())
            fresh = new_opportunities(conn, student_id) if "follow" in prefs.values() else {}
            rows = conn.execute(
                """WITH recent AS (
                       SELECT job_id FROM app_enterprise_jobs WHERE status='open'
                       ORDER BY created_at DESC, job_id DESC LIMIT 50
                   )
                   SELECT j.job_id, j.title, COALESCE(c.name, j.company_id), j.required_skills
                   FROM app_enterprise_jobs j
                   LEFT JOIN app_enterprise_companies c ON c.company_id = j.company_id
                   WHERE j.status = 'open' AND (j.job_id IN (SELECT job_id FROM recent)
                                               OR j.job_id=ANY(%s::text[]))
                   ORDER BY j.created_at DESC, j.job_id DESC""", (list(prefs),)
            ).fetchall()
    except psycopg.errors.UndefinedTable:
        return RecommendationResponse(student_id=student_id, status="empty", items=[])
    except psycopg.Error:
        logger.warning("Could not read live student job recommendations", exc_info=True)
        return RecommendationResponse(student_id=student_id, status="unavailable", items=[])
    if not rows:
        return RecommendationResponse(student_id=student_id, status="empty", items=[])

    try:
        draft = get_resume_draft(student_id)
    except ValueError:
        draft = None
    resume = unicodedata.normalize("NFKC", draft.resume_text).casefold() if draft else ""
    items = []
    for job_id, title, company, raw_skills in rows:
        skills = list(dict.fromkeys(s.strip() for s in raw_skills if isinstance(s, str) and s.strip())) if isinstance(raw_skills, list) else []
        matches = [skill for skill in skills if _resume_covers(resume, skill)]
        if resume and skills:
            score = round(100 * len(matches) / len(skills), 1)
            reasons = [f"简历提到 {len(matches)} / {len(skills)} 项岗位技能"]
            if matches:
                reasons.append("已提及：" + "、".join(matches[:4]))
        else:
            score = None
            reasons = []
        if skills:
            reasons.append("岗位要求：" + "、".join(skills[:5]))
        items.append(RecommendationItem(job_id=job_id, title=title, company=company,
                                        match_score=score, reasons=reasons, skills=skills, preference=prefs.get(job_id),
                                        new_shared_skill=fresh.get(job_id)))
    items.sort(key=lambda item: -item.match_score if item.match_score is not None else float("inf"))
    for index, item in enumerate(items):
        item.baseline_index = index
    # Newest followed role is the private desktop target. Keep coverage sort independently available.
    recency = {key: i for i, key in enumerate(prefs)}
    items.sort(key=lambda item: recency.get(item.job_id, len(prefs)))
    tracks = []
    rubric_labels = {a["label"] for a in job_ranker.ABILITIES.values()}
    if get_settings().simulator_v2_enabled and any(s in rubric_labels for j in items for s in j.skills):
        try:
            tracks = growth(repository.growth_rows(student_id))["tracks"]
        except StoreError:
            logger.warning("Growth evidence unavailable for job ordering")
    ranked, mode, skill_kernel = job_ranker.rank(items, tracks)
    return RecommendationResponse(student_id=student_id, status="available", items=ranked,
                                  preferences_available=available, model=job_ranker.VERSION,
                                  mode=mode, skill_kernel=skill_kernel)
