CREATE TABLE IF NOT EXISTS app_research_planning_runs (
    id text PRIMARY KEY,
    owner_id text NOT NULL,
    role text NOT NULL CHECK (role IN ('school','enterprise')),
    request_key text NOT NULL,
    catalog_digest text NOT NULL,
    input_digest text NOT NULL,
    context jsonb NOT NULL,
    status text NOT NULL CHECK (status IN ('queued','running','failed','review_required','needs_revision')),
    phase text NOT NULL DEFAULT 'queued',
    progress jsonb NOT NULL DEFAULT '{"done":0,"total":1}',
    iterations jsonb NOT NULL DEFAULT '[]',
    result jsonb,
    error text,
    lease_token text,
    lease_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT NOW(),
    updated_at timestamptz NOT NULL DEFAULT NOW(),
    UNIQUE (owner_id,role,request_key),
    FOREIGN KEY (owner_id,role,catalog_digest) REFERENCES app_research_catalogs(owner_id,role,digest)
);
CREATE INDEX IF NOT EXISTS app_research_planning_owner ON app_research_planning_runs(owner_id,role,created_at DESC);
