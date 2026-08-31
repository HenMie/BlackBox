-- Diary Hindsight memory sync state machine, mirroring calendar_anniversaries.
-- Retain/recall failures no longer fail diary generation: the entry row is kept
-- with memory_sync_status='failed' (plus a public-safe error) and can be retried
-- via POST /api/v1/diary/{entry_id}/memory-sync.
ALTER TABLE ai_diary_entries
    ADD COLUMN memory_sync_status varchar(20) NOT NULL DEFAULT 'pending',
    ADD COLUMN memory_operation_id uuid,
    ADD COLUMN memory_sync_error text,
    ADD CONSTRAINT ck_ai_diary_entries_memory_sync_status
        CHECK (memory_sync_status IN ('pending', 'processing', 'completed', 'failed'));

-- Pre-existing rows were retained synchronously inline: a retain failure meant
-- the row was never inserted, so every existing row is already synced.
UPDATE ai_diary_entries SET memory_sync_status = 'completed';
