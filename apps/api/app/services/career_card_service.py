import psycopg
from psycopg.types.json import Jsonb

from app.core.db import get_psycopg_conninfo
from app.schemas.career_card import CareerCard, TrainingEvidence
from app.core.config import get_settings
from app.services.growth_model import growth
from app.services.simulator_v2_repository import repository, StoreError
from app.services.application_service import get_resume_draft


def _ensure_table(conn: psycopg.Connection) -> None:
    conn.execute("""CREATE TABLE IF NOT EXISTS app_student_career_cards (
        student_id TEXT PRIMARY KEY, content JSONB NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )""")


def resolve_training(student_id: str, card: CareerCard, *, saving=False) -> CareerCard:
    """Only current, owner-scoped, independently assessed evidence may be published."""
    if not card.training_evidence:
        return card
    try:
        rows = repository.growth_rows(student_id) if get_settings().simulator_v2_enabled else []
    except StoreError as exc:
        if saving:
            raise ValueError("暂时无法核对训练记录，请稍后再保存") from exc
        rows = []
    selected = {item.key for item in card.training_evidence}
    verified = []
    for track in growth(rows)["tracks"]:
        for entry in (track["estimate"] or {}).get("timeline", []):
            if entry["key"] in selected:
                verified.append(TrainingEvidence(key=entry["key"], label=track["label"],
                    difficulty=track["difficulty"], date=entry["date"], level=entry["level"]))
    if saving and len(verified) != len(card.training_evidence):
        raise ValueError("所选训练记录已变动，请重新选择")
    return card.model_copy(update={"training_evidence": verified})


def _stored_card(student_id: str) -> CareerCard | None:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        return None
    with psycopg.connect(conninfo) as conn:
        _ensure_table(conn)
        row = conn.execute("SELECT content FROM app_student_career_cards WHERE student_id = %s", (student_id,)).fetchone()
    return resolve_training(student_id, CareerCard.model_validate(row[0])) if row else None


def get_own_card(student_id: str) -> CareerCard:
    card = _stored_card(student_id)
    if card:
        return card
    draft = get_resume_draft(student_id)
    if not draft:
        return CareerCard()
    text = draft.resume_text.casefold()
    skills = [skill for skill in draft.analysis.extracted.skills if 0 < len(skill.strip()) <= 32 and skill.strip().casefold() in text]
    return CareerCard(target_role=draft.analysis.target_job[:100], skills=skills[:12])


def save_own_card(student_id: str, card: CareerCard) -> CareerCard:
    card = resolve_training(student_id, card, saving=True)
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        raise ValueError("名片存储暂不可用，请稍后重试。")
    with psycopg.connect(conninfo) as conn:
        _ensure_table(conn)
        conn.execute(
            """INSERT INTO app_student_career_cards (student_id, content) VALUES (%s, %s)
               ON CONFLICT (student_id) DO UPDATE SET content = EXCLUDED.content, updated_at = NOW()""",
            (student_id, Jsonb(card.model_dump())),
        )
    return card


def get_shared_card(student_id: str) -> CareerCard | None:
    """Only called after the company-specific application check succeeds."""
    card = _stored_card(student_id)
    return card if card and card.share_with_application_companies else None
