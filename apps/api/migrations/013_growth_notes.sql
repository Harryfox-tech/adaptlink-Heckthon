-- Private reminders. Never an assessment source or a shared training corpus.
CREATE TABLE IF NOT EXISTS app_growth_notes (
    owner_id TEXT NOT NULL,
    id UUID NOT NULL,
    body TEXT NOT NULL CHECK (length(body) BETWEEN 1 AND 600),
    follow_up DATE,
    agent_visible BOOLEAN NOT NULL DEFAULT FALSE,
    done BOOLEAN NOT NULL DEFAULT FALSE,
    revision INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (owner_id, id)
);
CREATE INDEX IF NOT EXISTS growth_notes_owner_due ON app_growth_notes(owner_id,done,follow_up,updated_at DESC);
