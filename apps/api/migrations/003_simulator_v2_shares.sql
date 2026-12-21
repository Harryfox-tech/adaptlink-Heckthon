CREATE TABLE IF NOT EXISTS sim_v2_shares (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sim_v2_sessions(id),
    owner_student_id TEXT NOT NULL,
    report_id TEXT NOT NULL,
    recipient_kind TEXT NOT NULL CHECK (recipient_kind IN ('enterprise', 'school')),
    recipient_id TEXT NOT NULL,
    recipient_name TEXT NOT NULL,
    snapshot JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'preview' CHECK (status IN ('preview', 'active', 'revoked')),
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    confirmed_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS sim_v2_shares_owner ON sim_v2_shares(owner_student_id, created_at DESC);
CREATE INDEX IF NOT EXISTS sim_v2_shares_recipient ON sim_v2_shares(recipient_kind, recipient_id, status);
INSERT INTO sim_v2_schema_versions(version) VALUES (3) ON CONFLICT DO NOTHING;
