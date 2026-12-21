-- Additive v2 storage. Apply explicitly with scripts/migrate_simulator_v2.py.
CREATE TABLE IF NOT EXISTS sim_v2_schema_versions (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS sim_v2_sessions (
    id TEXT PRIMARY KEY,
    owner_student_id TEXT NOT NULL,
    create_key TEXT NOT NULL,
    create_hash TEXT NOT NULL,
    state_version INTEGER NOT NULL CHECK (state_version > 0),
    status TEXT NOT NULL,
    snapshot JSONB NOT NULL,
    active_run_id TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (owner_student_id, create_key)
);
CREATE INDEX IF NOT EXISTS sim_v2_sessions_owner ON sim_v2_sessions(owner_student_id, updated_at DESC);
CREATE TABLE IF NOT EXISTS sim_v2_runs (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sim_v2_sessions(id),
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    input_version INTEGER NOT NULL,
    status TEXT NOT NULL,
    request JSONB NOT NULL,
    error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    UNIQUE (session_id, idempotency_key)
);
CREATE TABLE IF NOT EXISTS sim_v2_events (
    sequence BIGSERIAL PRIMARY KEY,
    event_id TEXT NOT NULL UNIQUE,
    session_id TEXT NOT NULL REFERENCES sim_v2_sessions(id),
    run_id TEXT,
    event_type TEXT NOT NULL,
    state_version INTEGER NOT NULL,
    data JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS sim_v2_events_session ON sim_v2_events(session_id, sequence);
INSERT INTO sim_v2_schema_versions(version) VALUES (1) ON CONFLICT DO NOTHING;
