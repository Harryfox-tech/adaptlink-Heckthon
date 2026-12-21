-- Only explicit, revocable signals. Never store a resume, grade or company data here.
CREATE TABLE IF NOT EXISTS app_student_job_preferences (
    owner_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    preference TEXT NOT NULL CHECK (preference IN ('follow', 'less')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (owner_id, job_id)
);
CREATE INDEX IF NOT EXISTS student_job_preferences_recent
    ON app_student_job_preferences (owner_id, updated_at DESC);
