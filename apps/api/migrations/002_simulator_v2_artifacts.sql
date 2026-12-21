CREATE TABLE IF NOT EXISTS sim_v2_artifacts (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sim_v2_sessions(id),
    owner_student_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    content BYTEA,
    extracted JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(session_id,content_hash)
);
CREATE INDEX IF NOT EXISTS sim_v2_artifacts_owner ON sim_v2_artifacts(owner_student_id,session_id);
INSERT INTO sim_v2_schema_versions(version) VALUES (2) ON CONFLICT DO NOTHING;
