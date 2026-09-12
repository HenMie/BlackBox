-- 0014_generation_sampling_columns
-- The conversation API already reads and writes sampling controls that were
-- never added to the schema (POST /conversations returned 500 with
-- "column presence_penalty of relation conversations does not exist").
-- This migration adds the missing columns to the two relations that the
-- conversation SQL touches: `conversations` (persisted per-conversation
-- overrides) and `user_model_profiles` (per-task defaults read on create).

ALTER TABLE conversations
    ADD COLUMN presence_penalty double precision,
    ADD COLUMN frequency_penalty double precision,
    ADD COLUMN seed bigint,
    ADD CONSTRAINT ck_conversations_generation_presence_penalty
        CHECK (presence_penalty IS NULL OR (presence_penalty >= -2.0 AND presence_penalty <= 2.0)),
    ADD CONSTRAINT ck_conversations_generation_frequency_penalty
        CHECK (frequency_penalty IS NULL OR (frequency_penalty >= -2.0 AND frequency_penalty <= 2.0)),
    ADD CONSTRAINT ck_conversations_generation_seed
        CHECK (seed IS NULL OR seed >= 0);

ALTER TABLE user_model_profiles
    ADD COLUMN presence_penalty double precision,
    ADD COLUMN frequency_penalty double precision,
    ADD COLUMN seed bigint,
    ADD CONSTRAINT ck_user_model_profiles_generation_presence_penalty
        CHECK (presence_penalty IS NULL OR (presence_penalty >= -2.0 AND presence_penalty <= 2.0)),
    ADD CONSTRAINT ck_user_model_profiles_generation_frequency_penalty
        CHECK (frequency_penalty IS NULL OR (frequency_penalty >= -2.0 AND frequency_penalty <= 2.0)),
    ADD CONSTRAINT ck_user_model_profiles_generation_seed
        CHECK (seed IS NULL OR seed >= 0);
