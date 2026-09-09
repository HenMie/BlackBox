CREATE TABLE model_provider_configs (
    id uuid PRIMARY KEY,
    provider_key varchar(50) NOT NULL,
    display_name varchar(100) NOT NULL,
    adapter_kind varchar(32) NOT NULL,
    base_url text,
    encrypted_api_key text NOT NULL,
    key_hint varchar(20),
    is_enabled boolean NOT NULL DEFAULT TRUE,
    is_valid boolean NOT NULL DEFAULT FALSE,
    catalog_provider_id varchar(100),
    created_at timestamptz NOT NULL DEFAULT NOW(),
    updated_at timestamptz NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_model_provider_configs_provider_key CHECK (length(btrim(provider_key)) > 0),
    CONSTRAINT ck_model_provider_configs_display_name CHECK (length(btrim(display_name)) > 0),
    CONSTRAINT ck_model_provider_configs_adapter_kind CHECK (
        adapter_kind IN ('openai', 'openai_compat', 'openai_compat_litellm', 'gemini', 'claude', 'novelai')
    )
);

CREATE INDEX ix_model_provider_configs_provider_key
    ON model_provider_configs(provider_key);

ALTER TABLE model_presets
    ADD COLUMN provider_config_id uuid;

ALTER TABLE model_presets
    ADD CONSTRAINT fk_model_presets_provider_config
    FOREIGN KEY (provider_config_id) REFERENCES model_provider_configs(id) ON DELETE RESTRICT;

CREATE INDEX ix_model_presets_provider_config_id
    ON model_presets(provider_config_id);
