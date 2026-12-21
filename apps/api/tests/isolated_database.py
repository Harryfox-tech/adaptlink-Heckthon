"""Fail closed before legacy opt-in integration tests open a connection."""
from psycopg.conninfo import conninfo_to_dict


def require_isolated_conninfo(value):
    args = conninfo_to_dict(value or "")
    if (args.get("host") not in ("127.0.0.1", "localhost")
            or args.get("hostaddr") not in (None, "127.0.0.1", "::1")
            or args.get("user") != "adaptation_test"):
        raise RuntimeError("Database integration tests require an explicit localhost DATABASE_URL with the dedicated adaptation_test user; no connection was opened")
    return value
