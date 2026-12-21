"""Local QA only: isolated PostgreSQL schema and a synthetic in-memory login.

Never expose this preview server outside localhost. It uses the configured
model, but cannot read/write existing students or assessments.
"""
import sys
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import psycopg
import uvicorn
from app.core.config import get_settings
from app.core.db import get_psycopg_conninfo
from app.services.simulator_v2_repository import repository
from app.services.simulator_v2_migrations import migrate
from app.services import auth_service
from app.main import app


if __name__ == "__main__":
    configured = get_psycopg_conninfo()
    if not configured:
        raise SystemExit("Preview requires configured PostgreSQL")
    parts = urlsplit(configured)
    # Never send a session-level search_path to the transaction pooler: pooled
    # server connections can retain it after the preview exits.
    direct_host = parts.netloc.replace("-pooler.", ".")
    conninfo = urlunsplit((parts.scheme, direct_host, parts.path, parts.query, parts.fragment))
    schema = "sim_v2_preview_" + uuid4().hex
    with psycopg.connect(conninfo, connect_timeout=5) as conn:
        conn.execute(psycopg.sql.SQL("CREATE SCHEMA {}").format(psycopg.sql.Identifier(schema)))
    try:
        with psycopg.connect(conninfo, connect_timeout=5) as conn:
            conn.execute(psycopg.sql.SQL("SET LOCAL search_path TO {}").format(psycopg.sql.Identifier(schema)))
            migrate(conn)
        repository.conninfo, repository.schema = conninfo, schema
        query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True) if key != "options"]
        query.append(("options", f"-c search_path={schema}"))
        get_settings().database_url = urlunsplit((parts.scheme, direct_host, parts.path, urlencode(query, quote_via=quote), parts.fragment))
        print("Isolated preview schema:", schema, flush=True)
        get_settings().simulator_v2_enabled = True
        student = auth_service.register("student", "preview@example.test", "SimulatorPreview123!", "训练室测试学生")
        assert student.ok
        company = auth_service.register_company("合成验收企业")
        assert company.ok and company.company_id
        print("Synthetic preview company:", company.company_id, flush=True)
        enterprise = auth_service.register("enterprise", "enterprise@example.test", "SimulatorPreview123!", "合成验收招聘员", company_id=company.company_id)
        assert enterprise.ok
        school = auth_service.register("school", "teacher@example.test", "SimulatorPreview123!", "合成验收教师")
        assert school.ok
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000))
        def shutdown_preview():
            server.should_exit = True
            return {"stopping": True}
        app.add_api_route("/__preview__/shutdown", shutdown_preview, methods=["POST"], include_in_schema=False)
        server.run()
    finally:
        repository.close()
        assert schema.startswith("sim_v2_preview_") and len(schema) == 47
        with psycopg.connect(conninfo, connect_timeout=5) as conn:
            conn.execute(psycopg.sql.SQL("DROP SCHEMA {} CASCADE").format(psycopg.sql.Identifier(schema)))
        print("Isolated preview schema removed",flush=True)
