"""Own notes only. Agent has a separate opt-in read projection, no write tool."""
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps.student_auth import require_student
from app.schemas.auth import AuthUser
from app.services.simulator_v2_repository import repository, StoreError

router = APIRouter()
FIELDS = "id, body, follow_up, agent_visible, done, revision, updated_at"


class Note(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=600)
    follow_up: date | None = None
    agent_visible: bool = False
    done: bool = False
    revision: int = Field(ge=0)


def query(sql, args):
    try:
        with repository.connection() as conn:
            return conn.execute(sql, args).fetchall()
    except StoreError as exc:
        raise HTTPException(503, "成长记忆暂时无法读写，请稍后重试") from exc


def current_student(user: AuthUser = Depends(require_student),
                    x_adaptlink_account: str | None = Header(default=None)):
    if x_adaptlink_account is not None and x_adaptlink_account != user.id:
        raise HTTPException(409, "账号已切换，请刷新")
    return user


@router.get("")
def notes(user: AuthUser = Depends(current_student)):
    return {"items": query(f"""SELECT {FIELDS} FROM app_growth_notes WHERE owner_id=%s
        ORDER BY done, follow_up NULLS LAST, updated_at DESC""", (user.id,))}


@router.get("/agent")
def agent_notes(user: AuthUser = Depends(current_student)):
    return {"items": query("""SELECT body, follow_up FROM app_growth_notes
        WHERE owner_id=%s AND agent_visible AND NOT done
        ORDER BY follow_up NULLS LAST, updated_at DESC LIMIT 5""", (user.id,))}


@router.put("/{note_id}")
def save(note_id: UUID, note: Note, user: AuthUser = Depends(current_student)):
    values = (note.body, note.follow_up, note.agent_visible, note.done, user.id, note_id)
    if note.revision == 0:
        rows = query(f"""INSERT INTO app_growth_notes(body,follow_up,agent_visible,done,owner_id,id)
            VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING {FIELDS}""", values)
    else:
        rows = query(f"""UPDATE app_growth_notes SET body=%s,follow_up=%s,agent_visible=%s,done=%s,
            revision=revision+1,updated_at=NOW() WHERE owner_id=%s AND id=%s AND revision=%s
            RETURNING {FIELDS}""", values + (note.revision,))
    if not rows:
        raise HTTPException(409, "记录已变动，请刷新后核对")
    return rows[0]


@router.delete("/{note_id}")
def remove(note_id: UUID, revision: int, user: AuthUser = Depends(current_student)):
    if not query("DELETE FROM app_growth_notes WHERE owner_id=%s AND id=%s AND revision=%s RETURNING id",
                 (user.id, note_id, revision)):
        raise HTTPException(409, "记录已变动，请刷新后核对")
    return {"deleted": True}
