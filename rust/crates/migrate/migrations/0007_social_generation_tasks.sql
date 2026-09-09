-- async_jobs remains the common task index; social ownership and execution
-- metadata are separate so export/restore status semantics do not change.
ALTER TABLE async_jobs ADD COLUMN social_character_id UUID
    REFERENCES ai_characters(id) ON DELETE CASCADE;

CREATE TABLE social_generation_tasks (
    job_id UUID PRIMARY KEY REFERENCES async_jobs(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    character_id UUID NOT NULL REFERENCES ai_characters(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('diary', 'moment', 'moment_reply')),
    business_key TEXT NOT NULL,
    target_date DATE,
    source_interaction_id UUID REFERENCES ai_moment_interactions(id) ON DELETE CASCADE,
    input_snapshot JSONB NOT NULL,
    phase TEXT NOT NULL DEFAULT 'preparing'
        CHECK (phase IN ('preparing', 'provider_started', 'result_saved')),
    claim_token UUID,
    lease_expires_at TIMESTAMPTZ,
    result_id UUID,
    error_code TEXT,
    retryable BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (user_id, kind, business_key),
    CHECK ((kind = 'diary') = (target_date IS NOT NULL)),
    CHECK ((kind = 'moment_reply') = (source_interaction_id IS NOT NULL)),
    CHECK ((claim_token IS NULL) = (lease_expires_at IS NULL))
);

CREATE TABLE social_generation_requests (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('diary', 'moment', 'moment_reply')),
    idempotency_key VARCHAR(255) NOT NULL,
    request_hash TEXT NOT NULL,
    job_id UUID NOT NULL REFERENCES social_generation_tasks(job_id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, kind, idempotency_key)
);

-- Published records remain until a worker claims the task. This permits
-- re-dispatch after a lost Redis notification without replaying model work.
CREATE TABLE social_generation_outbox (
    job_id UUID PRIMARY KEY REFERENCES social_generation_tasks(job_id) ON DELETE CASCADE,
    available_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_published_at TIMESTAMPTZ,
    delivery_attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT
);

CREATE TABLE social_generation_attempts (
    job_id UUID NOT NULL REFERENCES social_generation_tasks(job_id) ON DELETE CASCADE,
    attempt INTEGER NOT NULL CHECK (attempt > 0),
    claim_token UUID NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    outcome TEXT CHECK (outcome IN ('completed', 'failed', 'skipped', 'uncertain', 'interrupted')),
    error_code TEXT,
    PRIMARY KEY (job_id, attempt)
);

CREATE INDEX ix_social_generation_character ON social_generation_tasks(user_id, character_id, kind);
CREATE INDEX ix_social_generation_lease ON social_generation_tasks(lease_expires_at)
    WHERE claim_token IS NOT NULL;
CREATE INDEX ix_social_generation_outbox_due ON social_generation_outbox(available_at);
