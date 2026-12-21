CREATE TABLE IF NOT EXISTS app_skill_feedback (
    owner_id text NOT NULL,
    role text NOT NULL CHECK (role IN ('school', 'enterprise')),
    space text NOT NULL,
    document text NOT NULL,
    review_key text NOT NULL,
    anchors text[] NOT NULL,
    candidates text[] NOT NULL,
    preferred text NOT NULL,
    other text NOT NULL,
    shared boolean NOT NULL DEFAULT false,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, role, space, document),
    UNIQUE (owner_id, role, review_key),
    CHECK (preferred <> other AND preferred = ANY(candidates) AND other = ANY(candidates))
);
CREATE INDEX IF NOT EXISTS app_skill_feedback_shared ON app_skill_feedback(space, owner_id, role, updated_at DESC) WHERE shared;
