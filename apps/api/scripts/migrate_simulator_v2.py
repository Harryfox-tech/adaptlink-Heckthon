"""Explicit additive migration; no application import-time DDL."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import psycopg
from app.core.db import get_psycopg_conninfo
from app.services.simulator_v2_migrations import migrate, ready, REQUIRED_VERSION


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Read migration readiness without writes")
    args = parser.parse_args()
    conninfo = get_psycopg_conninfo()
    if not conninfo:
        raise SystemExit("DATABASE_URL not configured")
    try:
        with psycopg.connect(conninfo,connect_timeout=5) as conn:
            if args.check:
                print("ready" if ready(conn) else "migration required")
            else:
                migrate(conn)
                print(f"Applied additive simulator v2 migrations through {REQUIRED_VERSION:03d}")
    except psycopg.Error as exc:
        raise SystemExit("Migration failed: "+type(exc).__name__) from None
