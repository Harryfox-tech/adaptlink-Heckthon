CREATE TABLE IF NOT EXISTS app_curriculum_imports (
    id text PRIMARY KEY,
    owner_id text NOT NULL,
    role text NOT NULL CHECK (role IN ('school','enterprise')),
    filename text NOT NULL,
    source_sha256 text NOT NULL,
    model_id text NOT NULL,
    content bytea NOT NULL,
    pages jsonb NOT NULL,
    extractions jsonb NOT NULL DEFAULT '[]'::jsonb,
    status text NOT NULL,
    draft jsonb,
    error text,
    catalog_digest text,
    lease_token text,
    lease_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT NOW(),
    updated_at timestamptz NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS app_curriculum_import_owner ON app_curriculum_imports(owner_id,role,created_at DESC);
