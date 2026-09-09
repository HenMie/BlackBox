CREATE TABLE social_schedule_occurrences (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    character_id UUID NOT NULL REFERENCES ai_characters(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('diary', 'moment')),
    occurrence_key TEXT NOT NULL,
    local_date DATE NOT NULL,
    rule JSONB NOT NULL,
    random_value DOUBLE PRECISION CHECK (random_value >= 0 AND random_value < 1),
    decision TEXT NOT NULL CHECK (decision IN ('created', 'not_selected', 'quota_reached')),
    job_id UUID REFERENCES async_jobs(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (user_id, character_id, kind, occurrence_key)
);

CREATE TABLE social_schedule_state (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    character_id UUID NOT NULL REFERENCES ai_characters(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('diary', 'moment')),
    decision TEXT NOT NULL,
    job_id UUID REFERENCES async_jobs(id) ON DELETE SET NULL,
    error_code TEXT,
    error_message TEXT,
    checked_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (user_id, character_id, kind)
);
