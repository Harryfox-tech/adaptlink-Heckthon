"""Durable conversation state for the three platform-agent roles."""

import json
import uuid
from typing import Any

import psycopg

from app.core.db import get_psycopg_conninfo


def _ensure_table(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS app_platform_agent_tasks (
            task_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            role TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            messages_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_platform_agent_tasks_owner
        ON app_platform_agent_tasks (user_id, role, updated_at DESC)
        """
    )
    conn.execute("ALTER TABLE app_platform_agent_tasks ADD COLUMN IF NOT EXISTS goal TEXT NOT NULL DEFAULT ''")
    conn.execute("ALTER TABLE app_platform_agent_tasks ADD COLUMN IF NOT EXISTS plan_json JSONB NOT NULL DEFAULT '[]'::jsonb")
    conn.execute("ALTER TABLE app_platform_agent_tasks ADD COLUMN IF NOT EXISTS phase TEXT NOT NULL DEFAULT 'idle'")
    conn.execute("ALTER TABLE app_platform_agent_tasks ADD COLUMN IF NOT EXISTS revision INTEGER NOT NULL DEFAULT 0")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS app_platform_agent_actions (
            task_id TEXT NOT NULL REFERENCES app_platform_agent_tasks(task_id),
            action_key TEXT NOT NULL,
            tool_name TEXT NOT NULL,
            revision INTEGER NOT NULL,
            step_index INTEGER,
            status TEXT NOT NULL DEFAULT 'started',
            result_json JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            PRIMARY KEY (task_id, action_key)
        )"""
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_platform_agent_actions_task ON app_platform_agent_actions (task_id, updated_at DESC)")


def _conninfo() -> str:
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        raise RuntimeError("数据库未配置，无法保存链仔任务")
    return conninfo


_TASK_COLUMNS = "task_id, status, updated_at, messages_json, goal, plan_json, phase, revision"


def _json(raw: Any) -> Any:
    return raw if isinstance(raw, (dict, list)) or raw is None else json.loads(raw)


def _actions(conn: psycopg.Connection, task_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT action_key, tool_name, status, result_json, step_index, updated_at, revision FROM app_platform_agent_actions WHERE task_id = %s ORDER BY updated_at DESC LIMIT 30",
        (task_id,),
    ).fetchall()
    return [{"action_key": row[0], "tool_name": row[1], "status": row[2], "result": _json(row[3]),
             "step_index": row[4], "updated_at": row[5].isoformat(), "revision": row[6]} for row in rows]


def _task(row: tuple[Any, ...], actions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    raw = row[3]
    return {
        "task_id": str(row[0]),
        "status": str(row[1]),
        "updated_at": row[2].isoformat(),
        "messages": raw if isinstance(raw, list) else json.loads(raw),
        "goal": str(row[4]),
        "plan": _json(row[5]),
        "phase": str(row[6]),
        "revision": int(row[7]),
        "actions": actions or [],
    }


def get_current_task(user_id: str, role: str) -> dict[str, Any] | None:
    with psycopg.connect(_conninfo()) as conn:
        _ensure_table(conn)
        row = conn.execute(
            """
            SELECT task_id, status, updated_at, messages_json, goal, plan_json, phase, revision
            FROM app_platform_agent_tasks
            WHERE user_id = %s AND role = %s AND status = 'active'
            ORDER BY updated_at DESC LIMIT 1
            """,
            (user_id, role),
        ).fetchone()
        return _task(row, _actions(conn, row[0])) if row else None


def get_task(task_id: str, user_id: str, role: str) -> dict[str, Any] | None:
    with psycopg.connect(_conninfo()) as conn:
        _ensure_table(conn)
        row = conn.execute(
            f"SELECT {_TASK_COLUMNS} FROM app_platform_agent_tasks WHERE task_id = %s AND user_id = %s AND role = %s AND status = 'active'",
            (task_id, user_id, role),
        ).fetchone()
        return _task(row, _actions(conn, task_id)) if row else None


def create_task(user_id: str, role: str, replace: bool = False) -> dict[str, Any]:
    task_id = f"task_{uuid.uuid4().hex}"
    with psycopg.connect(_conninfo()) as conn:
        _ensure_table(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"{user_id}:{role}",))
            cur.execute(
                """
                SELECT task_id, status, updated_at, messages_json, goal, plan_json, phase, revision
                FROM app_platform_agent_tasks
                WHERE user_id = %s AND role = %s AND status = 'active'
                ORDER BY updated_at DESC LIMIT 1
                """,
                (user_id, role),
            )
            existing = cur.fetchone()
            if existing and not replace:
                return _task(existing, _actions(conn, existing[0]))
            cur.execute(
                "UPDATE app_platform_agent_tasks SET status = 'completed', updated_at = NOW() WHERE user_id = %s AND role = %s AND status = 'active'",
                (user_id, role),
            )
            cur.execute(
                """
                INSERT INTO app_platform_agent_tasks (task_id, user_id, role)
                VALUES (%s, %s, %s)
                RETURNING task_id, status, updated_at, messages_json, goal, plan_json, phase, revision
                """,
                (task_id, user_id, role),
            )
            row = cur.fetchone()
    return _task(row)


def save_task_messages(task_id: str, user_id: str, role: str, messages: list[dict[str, Any]]) -> dict[str, Any]:
    with psycopg.connect(_conninfo()) as conn:
        _ensure_table(conn)
        row = conn.execute(
            """
            UPDATE app_platform_agent_tasks
            SET messages_json = %s::jsonb, updated_at = NOW()
            WHERE task_id = %s AND user_id = %s AND role = %s AND status = 'active'
            RETURNING task_id, status, updated_at, messages_json, goal, plan_json, phase, revision
            """,
            (json.dumps(messages, ensure_ascii=False), task_id, user_id, role),
        ).fetchone()
    if not row:
        raise ValueError("链仔任务不存在或不属于当前账号")
    return _task(row)


def set_plan(task_id: str, user_id: str, role: str, goal: str, steps: list[str]) -> dict[str, Any]:
    plan = [{"title": title, "status": "pending", "detail": ""} for title in steps]
    with psycopg.connect(_conninfo()) as conn:
        _ensure_table(conn)
        previous = conn.execute(
            f"SELECT {_TASK_COLUMNS} FROM app_platform_agent_tasks WHERE task_id = %s AND user_id = %s AND role = %s AND status = 'active' FOR UPDATE",
            (task_id, user_id, role),
        ).fetchone()
        if not previous or previous[6] == "paused":
            raise ValueError("链仔任务不存在或已暂停")
        if previous[4] == goal and [item.get("title") for item in _json(previous[5])] == steps:
            return _task(previous, _actions(conn, task_id))
        row = conn.execute(
            f"""UPDATE app_platform_agent_tasks SET goal = %s, plan_json = %s::jsonb, phase = 'running', updated_at = NOW()
                WHERE task_id = %s AND user_id = %s AND role = %s AND status = 'active' AND phase <> 'paused'
                RETURNING {_TASK_COLUMNS}""",
            (goal, json.dumps(plan, ensure_ascii=False), task_id, user_id, role),
        ).fetchone()
    if not row:
        raise ValueError("链仔任务不存在或已暂停")
    return _task(row)


def control_task(task_id: str, user_id: str, role: str, action: str, goal: str | None = None) -> dict[str, Any]:
    if action not in {"pause", "resume", "change_goal"}:
        raise ValueError("无效的任务操作")
    if action == "change_goal" and not (goal or "").strip():
        raise ValueError("请填写新的目标")
    with psycopg.connect(_conninfo()) as conn:
        _ensure_table(conn)
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT {_TASK_COLUMNS} FROM app_platform_agent_tasks WHERE task_id = %s AND user_id = %s AND role = %s AND status = 'active' FOR UPDATE",
                (task_id, user_id, role),
            )
            previous = cur.fetchone()
            if not previous:
                raise ValueError("链仔任务不存在或不属于当前账号")
            if action == "pause":
                phase, new_goal, new_plan, revision = "paused", previous[4], _json(previous[5]), previous[7]
            elif action == "resume":
                phase = "ready" if previous[6] == "paused" else previous[6]
                new_goal, new_plan, revision = previous[4], _json(previous[5]), previous[7]
            else:
                phase, new_goal, new_plan, revision = "ready", goal.strip(), [], previous[7] + 1
            cur.execute(
                f"""UPDATE app_platform_agent_tasks SET goal = %s, plan_json = %s::jsonb, phase = %s,
                    revision = %s, updated_at = NOW() WHERE task_id = %s RETURNING {_TASK_COLUMNS}""",
                (new_goal, json.dumps(new_plan, ensure_ascii=False), phase, revision, task_id),
            )
            row = cur.fetchone()
        return _task(row, _actions(conn, task_id))


def begin_action(task_id: str, user_id: str, role: str, key: str, tool: str, revision: int, step_index: int | None) -> dict[str, Any]:
    with psycopg.connect(_conninfo()) as conn:
        _ensure_table(conn)
        with conn.cursor() as cur:
            cur.execute(
                "SELECT revision, phase FROM app_platform_agent_tasks WHERE task_id = %s AND user_id = %s AND role = %s AND status = 'active' FOR UPDATE",
                (task_id, user_id, role),
            )
            task = cur.fetchone()
            if not task:
                raise ValueError("链仔任务不存在或不属于当前账号")
            if task[1] == "paused":
                raise ValueError("链仔任务已暂停")
            if task[0] != revision:
                raise ValueError("目标已改变，请重新读取任务")
            cur.execute(
                "SELECT tool_name, status, result_json FROM app_platform_agent_actions WHERE task_id = %s AND action_key = %s FOR UPDATE",
                (task_id, key),
            )
            existing = cur.fetchone()
            if existing and existing[0] != tool:
                raise ValueError("操作键已用于其他工具")
            if existing and existing[1] == "succeeded":
                return {"replay": True, "result": _json(existing[2])}
            if existing:
                cur.execute(
                    "UPDATE app_platform_agent_actions SET status = 'started', updated_at = NOW() WHERE task_id = %s AND action_key = %s",
                    (task_id, key),
                )
            else:
                cur.execute(
                    """INSERT INTO app_platform_agent_actions (task_id, action_key, tool_name, revision, step_index)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (task_id, key, tool, revision, step_index),
                )
            cur.execute("UPDATE app_platform_agent_tasks SET phase = 'running', updated_at = NOW() WHERE task_id = %s", (task_id,))
    return {"replay": False, "result": None}


def finish_action(task_id: str, user_id: str, role: str, key: str, result: dict[str, Any]) -> dict[str, Any]:
    if not result.get("ok"):
        status, step_status, phase = "failed", "failed", "needs_review"
    elif result.get("action") in {"wait_for_resume_upload", "wait_for_student_answer"}:
        status, step_status, phase = "waiting", "waiting", "waiting"
    elif str(result.get("action", "")).endswith("_unverified"):
        status, step_status, phase = "needs_review", "needs_review", "needs_review"
    else:
        status, step_status, phase = "succeeded", "completed", "running"
    with psycopg.connect(_conninfo()) as conn:
        _ensure_table(conn)
        with conn.cursor() as cur:
            cur.execute(
                "SELECT revision, phase, plan_json FROM app_platform_agent_tasks WHERE task_id = %s AND user_id = %s AND role = %s AND status = 'active' FOR UPDATE",
                (task_id, user_id, role),
            )
            task = cur.fetchone()
            if not task:
                raise ValueError("链仔任务不存在或不属于当前账号")
            cur.execute(
                """UPDATE app_platform_agent_actions SET status = %s, result_json = %s::jsonb, updated_at = NOW()
                   WHERE task_id = %s AND action_key = %s AND revision = %s RETURNING step_index""",
                (status, json.dumps(result, ensure_ascii=False), task_id, key, task[0]),
            )
            updated = cur.fetchone()
            if not updated:
                raise ValueError("操作不存在或目标已改变")
            plan = _json(task[2])
            index = updated[0]
            if index is not None and 0 <= index < len(plan):
                plan[index] = {**plan[index], "status": step_status, "detail": str(result.get("message") or result.get("error") or "")[:240]}
            if task[1] == "paused":
                phase = "paused"
            elif phase == "running" and plan and all(step["status"] == "completed" for step in plan):
                phase = "done"
            cur.execute(
                "UPDATE app_platform_agent_tasks SET plan_json = %s::jsonb, phase = %s, updated_at = NOW() WHERE task_id = %s",
                (json.dumps(plan, ensure_ascii=False), phase, task_id),
            )
    return {"status": status, "phase": phase}
