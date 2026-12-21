"""Explicit, ordered additive migrations shared by CLI and isolated tests."""
from pathlib import Path

REQUIRED_VERSION = 3


def migrate(conn):
    directory = Path(__file__).resolve().parents[2] / "migrations"
    for path in sorted(directory.glob("[0-9][0-9][0-9]_*.sql")):
        conn.execute(path.read_text(encoding="utf-8"))


def ready(conn):
    def first(row):
        return next(iter(row.values())) if isinstance(row,dict) else row[0]
    if not first(conn.execute("SELECT to_regclass('sim_v2_schema_versions')").fetchone()):
        return False
    return first(conn.execute("SELECT COUNT(*) FROM sim_v2_schema_versions WHERE version BETWEEN 1 AND %s", (REQUIRED_VERSION,)).fetchone()) == REQUIRED_VERSION
