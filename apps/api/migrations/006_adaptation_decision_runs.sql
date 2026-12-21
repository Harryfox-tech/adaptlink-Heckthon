-- No sample data. Run snapshots and evidence are isolated by authenticated account AND role.
CREATE TABLE IF NOT EXISTS app_adaptation_runs (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('school', 'enterprise')),
    request_key TEXT NOT NULL,
    input_digest TEXT NOT NULL,
    snapshot JSONB NOT NULL,
    configuration JSONB NOT NULL,
    status TEXT NOT NULL,
    phase TEXT NOT NULL DEFAULT 'queued',
    progress JSONB NOT NULL DEFAULT '{}'::jsonb,
    result JSONB,
    error TEXT,
    lease_token TEXT,
    lease_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(owner_id, role, request_key)
);
CREATE INDEX IF NOT EXISTS app_adaptation_runs_owner ON app_adaptation_runs(owner_id, role, created_at DESC);
CREATE TABLE IF NOT EXISTS app_adaptation_evidence (
    owner_id TEXT NOT NULL,
    role TEXT NOT NULL,
    cache_key TEXT NOT NULL,
    value JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY(owner_id, role, cache_key)
);
