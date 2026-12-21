from __future__ import annotations

import json
from contextlib import contextmanager
from threading import Lock
from typing import Iterator

import psycopg
from psycopg_pool import ConnectionPool

from app.core.db import get_psycopg_conninfo


KINDS = {
    "achievement", "demand", "demand_intention", "demand_participation",
    "transformation_project", "transformation_application",
}
LEGACY_SAMPLE_IDS = {
    "achievement": [f"ach-{i}" for i in range(1, 7)],
    "demand": [f"dem-{i}" for i in range(1, 6)],
    "transformation_project": [f"demo-{i}" for i in range(1, 7)],
}
_schema_lock = Lock()
_schema_ready = False
_pool_lock = Lock()
_pool: ConnectionPool | None = None
_pool_conninfo: str | None = None


def enabled() -> bool:
    return get_psycopg_conninfo() is not None


def _get_pool(conninfo: str) -> ConnectionPool:
    global _pool, _pool_conninfo, _schema_ready
    if _pool is None or _pool_conninfo != conninfo:
        with _pool_lock:
            if _pool is None or _pool_conninfo != conninfo:
                if _pool is not None:
                    _pool.close()
                _pool = ConnectionPool(
                    conninfo=conninfo, min_size=0, max_size=4,
                    kwargs={"connect_timeout": 10}, timeout=20, open=True,
                )
                _pool_conninfo = conninfo
                _schema_ready = False
    return _pool


@contextmanager
def _connection() -> Iterator[psycopg.Connection]:
    global _schema_ready
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        raise RuntimeError("DATABASE_URL is not configured")
    with _get_pool(conninfo).connection() as conn:
        if not _schema_ready:
            with _schema_lock:
                if not _schema_ready:
                    with conn.cursor() as cur:
                        cur.execute("""
                CREATE TABLE IF NOT EXISTS app_collaboration_records (
                    kind TEXT NOT NULL,
                    id TEXT NOT NULL,
                    payload JSONB NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (kind, id)
                )
                        """)
                        cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_collaboration_kind_created
                ON app_collaboration_records (kind, created_at DESC)
                        """)
                        cur.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_collaboration_pending_application
                ON app_collaboration_records ((payload->>'projectId'), (payload->>'applicantId'))
                WHERE kind = 'transformation_application' AND payload->>'status' = 'pending'
                        """)
                        cur.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_collaboration_student_participation
                ON app_collaboration_records ((payload->>'demandId'), (payload->>'studentId'))
                WHERE kind = 'demand_participation'
                        """)
                    conn.commit()
                    _schema_ready = True
        yield conn


def _kind(value: str) -> str:
    if value not in KINDS:
        raise ValueError(f"Unknown collaboration record kind: {value}")
    return value


def list_records(kind: str) -> list[dict]:
    with _connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT payload FROM app_collaboration_records WHERE kind = %s
                   AND NOT (id = ANY(%s)) AND left(coalesce(payload->>'title', ''), 6) <> '【本地示例】'
                   ORDER BY created_at DESC""",
                (_kind(kind), LEGACY_SAMPLE_IDS.get(kind, [])),
            )
            return [row[0] for row in cur.fetchall()]


def get_record(kind: str, record_id: str) -> dict | None:
    with _connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT payload FROM app_collaboration_records WHERE kind = %s AND id = %s
                   AND NOT (id = ANY(%s)) AND left(coalesce(payload->>'title', ''), 6) <> '【本地示例】'""",
                (_kind(kind), record_id, LEGACY_SAMPLE_IDS.get(kind, [])),
            )
            row = cur.fetchone()
            return row[0] if row else None


def insert_record(kind: str, record: dict) -> bool:
    with _connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO app_collaboration_records (kind, id, payload)
                   VALUES (%s, %s, %s::jsonb) ON CONFLICT DO NOTHING RETURNING id""",
                (_kind(kind), record["id"], json.dumps(record, ensure_ascii=False)),
            )
            return cur.fetchone() is not None


def increment_achievement_views(record_id: str) -> dict | None:
    with _connection() as conn:
        row = conn.execute("""UPDATE app_collaboration_records SET payload = jsonb_set(
            payload, '{viewCount}', to_jsonb(coalesce((payload->>'viewCount')::bigint, 0) + 1))
            WHERE kind = 'achievement' AND id = %s RETURNING payload""", (record_id,)).fetchone()
        return row[0] if row else None


def update_record(kind: str, record_id: str, changes: dict) -> dict | None:
    with _connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """UPDATE app_collaboration_records
                   SET payload = payload || %s::jsonb
                   WHERE kind = %s AND id = %s RETURNING payload""",
                (json.dumps(changes, ensure_ascii=False), _kind(kind), record_id),
            )
            row = cur.fetchone()
            return row[0] if row else None
