CREATE TABLE IF NOT EXISTS app_skill_shared_state (
    space text PRIMARY KEY,
    revision bigint NOT NULL DEFAULT 0,
    assessed_revision bigint,
    training_id text,
    checked_at timestamptz,
    metrics jsonb,
    release jsonb
);
CREATE INDEX IF NOT EXISTS app_skill_feedback_shared_document ON app_skill_feedback(space, document) WHERE shared;

CREATE OR REPLACE FUNCTION app_track_shared_skill_review()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    affected_space text;
    invalidate boolean := false;
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF NOT OLD.shared THEN RETURN NULL; END IF;
        affected_space := OLD.space;
        invalidate := true;
    ELSIF TG_OP = 'INSERT' THEN
        IF NOT NEW.shared THEN RETURN NULL; END IF;
        affected_space := NEW.space;
    ELSE
        IF NOT (OLD.shared OR NEW.shared) THEN RETURN NULL; END IF;
        affected_space := NEW.space;
        invalidate := OLD.shared;
    END IF;
    INSERT INTO app_skill_shared_state AS s (space, revision) VALUES (affected_space, 1)
    ON CONFLICT (space) DO UPDATE SET revision = s.revision + 1,
        release = CASE WHEN invalidate THEN NULL ELSE s.release END;
    RETURN NULL;
END;
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid='app_skill_feedback'::regclass
        AND tgname='app_shared_skill_review_change') THEN
        CREATE TRIGGER app_shared_skill_review_change AFTER INSERT OR UPDATE OR DELETE ON app_skill_feedback
            FOR EACH ROW EXECUTE FUNCTION app_track_shared_skill_review();
    END IF;
END;
$$;

INSERT INTO app_skill_shared_state (space, revision)
SELECT DISTINCT space, 1 FROM app_skill_feedback WHERE shared
ON CONFLICT (space) DO NOTHING;
