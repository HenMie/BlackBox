ALTER TABLE ai_diary_entries DROP CONSTRAINT ck_ai_diary_entries_memory_sync_status;
ALTER TABLE ai_diary_entries ADD CONSTRAINT ck_ai_diary_entries_memory_sync_status
    CHECK (memory_sync_status IN ('pending','processing','completed','failed','disabled','unconfirmed'));

ALTER TABLE ai_moments
    ADD COLUMN memory_sync_status VARCHAR(20) NOT NULL DEFAULT 'unconfirmed',
    ADD COLUMN memory_operation_id UUID,
    ADD COLUMN memory_sync_error TEXT,
    ADD CONSTRAINT ck_ai_moments_memory_sync_status
        CHECK (memory_sync_status IN ('pending','processing','completed','failed','disabled','unconfirmed'));

CREATE TABLE social_memory_jobs (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    character_id UUID NOT NULL REFERENCES ai_characters(id) ON DELETE CASCADE,
    diary_entry_id UUID UNIQUE REFERENCES ai_diary_entries(id) ON DELETE CASCADE,
    moment_id UUID UNIQUE REFERENCES ai_moments(id) ON DELETE CASCADE,
    bank_name TEXT NOT NULL,
    request JSONB NOT NULL,
    operation_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending','processing','completed','failed','disabled')),
    phase TEXT NOT NULL DEFAULT 'retain' CHECK (phase IN ('retain','poll','retry','retry_sent')),
    error_message TEXT,
    claim_token UUID,
    lease_expires_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CHECK ((diary_entry_id IS NOT NULL)::int + (moment_id IS NOT NULL)::int = 1),
    CHECK ((claim_token IS NULL) = (lease_expires_at IS NULL))
);
CREATE INDEX ix_social_memory_jobs_available ON social_memory_jobs(available_at)
    WHERE status IN ('pending','processing');
