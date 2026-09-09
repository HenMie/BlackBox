CREATE TABLE model_catalog_snapshots (
    source_hash varchar(64) PRIMARY KEY,
    source_url text NOT NULL,
    schema_version text NOT NULL,
    raw jsonb NOT NULL,
    imported_at timestamptz NOT NULL DEFAULT NOW()
);

-- Existing rows remain unversioned until the next validated catalog import.
ALTER TABLE model_catalog_models ADD COLUMN metadata jsonb;

ALTER TABLE model_presets
    ALTER COLUMN model_name TYPE varchar(200),
    ADD COLUMN catalog_metadata jsonb,
    ADD COLUMN metadata_overrides jsonb NOT NULL DEFAULT '{}'::jsonb;

-- Existing values are administrator-owned; their original catalog source is unknown.
UPDATE model_presets SET metadata_overrides = jsonb_build_object(
    'capabilities', capabilities,
    'limit', jsonb_build_object('output', max_output_tokens),
    'cost', jsonb_build_object(
        'input', input_price_per_million,
        'output', output_price_per_million,
        'cache_read', cache_read_input_price_per_million,
        'cache_write', cache_write_input_price_per_million
    )
);

INSERT INTO model_catalog_sync_state (scope, source_url, status)
VALUES ('global', 'https://models.dev/catalog.json', 'never')
ON CONFLICT (scope) DO NOTHING;

ALTER TABLE model_provider_configs DROP CONSTRAINT IF EXISTS ck_model_provider_configs_adapter_kind;
ALTER TABLE model_provider_configs ADD CONSTRAINT ck_model_provider_configs_adapter_kind CHECK (
    adapter_kind IN ('openai', 'openai_responses', 'openai_compat', 'openai_compat_litellm', 'gemini', 'claude', 'novelai')
);

ALTER TABLE token_usage_ledger ADD COLUMN effective_config jsonb NOT NULL DEFAULT '{}'::jsonb;

ALTER TABLE conversations
    ADD COLUMN top_k integer,
    ADD COLUMN reasoning_budget integer,
    ADD COLUMN reasoning_enabled boolean,
    ADD COLUMN response_format jsonb,
    ADD COLUMN parallel_tool_calls boolean;

ALTER TABLE user_model_profiles
    ADD COLUMN top_k integer,
    ADD COLUMN reasoning_budget integer,
    ADD COLUMN reasoning_enabled boolean,
    ADD COLUMN response_format jsonb,
    ADD COLUMN parallel_tool_calls boolean;
