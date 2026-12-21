ALTER TABLE app_skill_feedback ADD COLUMN IF NOT EXISTS observed text[];
ALTER TABLE app_skill_feedback ADD COLUMN IF NOT EXISTS excluded text[];
