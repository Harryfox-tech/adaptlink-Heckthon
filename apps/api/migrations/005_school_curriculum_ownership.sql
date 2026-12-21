-- Pre-existing unowned plans remain unowned and are excluded from account reads.
DO $$
BEGIN
    IF to_regclass('public.app_school_curriculum_plans') IS NOT NULL THEN
        ALTER TABLE app_school_curriculum_plans ADD COLUMN IF NOT EXISTS owner_id TEXT;
        ALTER TABLE app_school_curriculum_plans ADD COLUMN IF NOT EXISTS context_note TEXT NOT NULL DEFAULT '';
        CREATE INDEX IF NOT EXISTS idx_school_curriculum_owner ON app_school_curriculum_plans(owner_id, created_at DESC);
    END IF;
END $$;
