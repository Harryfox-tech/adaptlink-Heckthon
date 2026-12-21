CREATE TABLE IF NOT EXISTS app_research_catalogs (
    owner_id text NOT NULL,
    role text NOT NULL CHECK (role IN ('school','enterprise')),
    digest text NOT NULL,
    metadata jsonb NOT NULL,
    payload bytea NOT NULL,
    activated_at timestamptz NOT NULL DEFAULT NOW(),
    PRIMARY KEY (owner_id,role,digest)
);
CREATE TABLE IF NOT EXISTS app_research_briefs (
    id text PRIMARY KEY,
    owner_id text NOT NULL,
    role text NOT NULL CHECK (role IN ('school','enterprise')),
    catalog_digest text NOT NULL,
    scope jsonb NOT NULL,
    result jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT NOW(),
    FOREIGN KEY (owner_id,role,catalog_digest) REFERENCES app_research_catalogs(owner_id,role,digest)
);
CREATE INDEX IF NOT EXISTS app_research_catalog_owner ON app_research_catalogs(owner_id,role,activated_at DESC);
CREATE INDEX IF NOT EXISTS app_research_brief_owner ON app_research_briefs(owner_id,role,created_at DESC);
