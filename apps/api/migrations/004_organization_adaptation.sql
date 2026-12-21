-- Preparation records are isolated by authenticated account and role.
-- No sample records or inferred employment/ability results are inserted.
CREATE TABLE IF NOT EXISTS app_adaptation_workspaces (
    owner_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('school', 'enterprise')),
    revision INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (owner_id, role)
);
