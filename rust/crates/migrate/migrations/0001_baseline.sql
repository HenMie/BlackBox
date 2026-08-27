CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS vector;
--
-- PostgreSQL database dump
--


-- Dumped from database version 16.13 (Debian 16.13-1.pgdg12+1)
-- Dumped by pg_dump version 16.13 (Debian 16.13-1.pgdg12+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: public; Type: SCHEMA; Schema: -; Owner: -
--



SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: admin_audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_audit_logs (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    admin_id uuid,
    action character varying(50) NOT NULL,
    target_type character varying(50),
    target_id character varying(100),
    detail json,
    ip_address character varying(45),
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: admin_model_task_defaults; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_model_task_defaults (
    id uuid NOT NULL,
    task_type character varying(30) NOT NULL,
    model_preset_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_admin_model_task_defaults_task_type_current CHECK (((task_type)::text = ANY ((ARRAY['main_chat'::character varying, 'diary'::character varying, 'moment'::character varying, 'image_generation'::character varying, 'vision'::character varying])::text[])))
);


--
-- Name: ai_characters; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_characters (
    user_id uuid NOT NULL,
    name character varying(100) NOT NULL,
    avatar_url character varying(500),
    is_default boolean NOT NULL,
    prompt_template_id uuid,
    diary_template_id uuid,
    moment_template_id uuid,
    chat_scheme_id uuid,
    diary_scheme_id uuid,
    moment_scheme_id uuid,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    diary_enabled boolean DEFAULT true NOT NULL,
    moment_enabled boolean DEFAULT true NOT NULL,
    festivals_enabled boolean DEFAULT true NOT NULL,
    moment_auto_rule jsonb DEFAULT '{"mode": "fixed_time", "fixed_time": {"time": "20:00"}, "probability": {"probability": 0.3, "interval_minutes": 60}, "random_window": {"end_time": "22:00", "start_time": "09:00", "posts_per_day": 1}, "daily_max_posts": 1}'::jsonb NOT NULL,
    diary_auto_rule jsonb DEFAULT '{"time": "23:00"}'::jsonb NOT NULL,
    memory_enabled boolean DEFAULT true NOT NULL
);


--
-- Name: ai_diary_entries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_diary_entries (
    user_id uuid NOT NULL,
    character_id uuid NOT NULL,
    entry_date date NOT NULL,
    content text NOT NULL,
    scope character varying(20) NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: ai_moment_interactions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_moment_interactions (
    moment_id uuid NOT NULL,
    user_id uuid NOT NULL,
    interaction_type character varying(20) NOT NULL,
    content text,
    actor_type character varying(10) NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: ai_moment_media; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_moment_media (
    moment_id uuid NOT NULL,
    media_asset_id uuid NOT NULL,
    display_order integer NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: ai_moments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_moments (
    user_id uuid NOT NULL,
    character_id uuid NOT NULL,
    content text NOT NULL,
    trigger_type character varying(20) NOT NULL,
    published_at timestamp with time zone DEFAULT now() NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: async_jobs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.async_jobs (
    user_id uuid NOT NULL,
    job_type character varying(50) NOT NULL,
    status character varying(20) NOT NULL,
    payload jsonb,
    result jsonb,
    attempts integer NOT NULL,
    max_attempts integer NOT NULL,
    error_message character varying(500),
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: calendar_anniversaries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.calendar_anniversaries (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    character_id uuid NOT NULL,
    title character varying(200) NOT NULL,
    event_date date NOT NULL,
    note text,
    memory_sync_status character varying(20) DEFAULT 'pending'::character varying NOT NULL,
    memory_operation_id uuid,
    memory_sync_error text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_calendar_anniversaries_memory_sync_status CHECK (((memory_sync_status)::text = ANY ((ARRAY['pending'::character varying, 'processing'::character varying, 'completed'::character varying, 'failed'::character varying])::text[])))
);


--
-- Name: calendar_festival_preferences; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.calendar_festival_preferences (
    user_id uuid NOT NULL,
    character_id uuid NOT NULL,
    festival_code character varying(50) NOT NULL,
    enabled boolean NOT NULL,
    title_override character varying(200),
    note text,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: chat_message_assets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.chat_message_assets (
    message_id uuid NOT NULL,
    media_asset_id uuid NOT NULL,
    part_index integer NOT NULL,
    display_order integer NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: chat_messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.chat_messages (
    conversation_id uuid NOT NULL,
    parent_id uuid,
    role character varying(20) NOT NULL,
    parts jsonb NOT NULL,
    metadata jsonb DEFAULT '{}'::jsonb NOT NULL,
    status character varying(20) DEFAULT 'complete'::character varying NOT NULL,
    format_version integer DEFAULT 1 NOT NULL,
    deleted_at timestamp with time zone,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_chat_messages_parts_array CHECK ((jsonb_typeof(parts) = 'array'::text)),
    CONSTRAINT ck_chat_messages_role CHECK (((role)::text = ANY ((ARRAY['user'::character varying, 'assistant'::character varying, 'system'::character varying])::text[]))),
    CONSTRAINT ck_chat_messages_status CHECK (((status)::text = ANY ((ARRAY['complete'::character varying, 'running'::character varying, 'cancelled'::character varying, 'error'::character varying, 'incomplete'::character varying])::text[])))
);


--
-- Name: conversations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.conversations (
    user_id uuid NOT NULL,
    character_id uuid NOT NULL,
    title character varying(200),
    status character varying(20) NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    user_profile_id uuid NOT NULL,
    active_message_id uuid,
    model_preset_id uuid,
    temperature double precision,
    top_p double precision,
    max_tokens integer DEFAULT 65535 NOT NULL,
    reasoning_effort character varying(32),
    thinking_mode character varying(16) DEFAULT 'auto'::character varying NOT NULL,
    model_configuration_invalidated_at timestamp with time zone,
    CONSTRAINT ck_conversations_generation_max_tokens CHECK ((max_tokens > 0)),
    CONSTRAINT ck_conversations_generation_temperature CHECK (((temperature IS NULL) OR ((temperature >= (0)::double precision) AND (temperature <= (2)::double precision)))),
    CONSTRAINT ck_conversations_generation_top_p CHECK (((top_p IS NULL) OR ((top_p >= (0)::double precision) AND (top_p <= (1)::double precision)))),
    CONSTRAINT ck_conversations_thinking_mode CHECK (((thinking_mode)::text = ANY ((ARRAY['auto'::character varying, 'enabled'::character varying, 'disabled'::character varying])::text[])))
);


--
-- Name: error_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.error_logs (
    id uuid NOT NULL,
    level character varying(20) NOT NULL,
    source character varying(20) DEFAULT 'backend'::character varying NOT NULL,
    message text NOT NULL,
    stack_trace text,
    request_id character varying(36),
    path character varying(500),
    method character varying(10),
    status_code integer,
    user_id uuid,
    ip_address character varying(45),
    user_agent character varying(500),
    context json,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: external_data_sources; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.external_data_sources (
    user_id uuid NOT NULL,
    source_type character varying(50) NOT NULL,
    config jsonb,
    is_enabled boolean NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: media_assets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.media_assets (
    user_id uuid NOT NULL,
    filename character varying(255) NOT NULL,
    storage_key character varying(500) NOT NULL,
    mime_type character varying(100) NOT NULL,
    file_size bigint NOT NULL,
    checksum character varying(64) NOT NULL,
    artifact_status character varying(20) DEFAULT 'ready'::character varying NOT NULL,
    width integer,
    height integer,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_media_assets_artifact_status CHECK (artifact_status::text = ANY (ARRAY['pending', 'ready', 'quarantined', 'deleted']::text[]))
);


--
-- Name: model_catalog_models; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.model_catalog_models (
    provider_id character varying(100) NOT NULL,
    model_id character varying(200) NOT NULL,
    name character varying(300) NOT NULL,
    family character varying(150),
    capabilities jsonb NOT NULL,
    modalities jsonb NOT NULL,
    context_window integer,
    max_output_tokens integer,
    pricing jsonb NOT NULL,
    raw jsonb NOT NULL,
    available boolean DEFAULT true NOT NULL,
    last_seen_at timestamp with time zone NOT NULL
);


--
-- Name: model_catalog_providers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.model_catalog_providers (
    provider_id character varying(100) NOT NULL,
    name character varying(200) NOT NULL,
    api_url text,
    metadata jsonb NOT NULL,
    available boolean DEFAULT true NOT NULL,
    last_seen_at timestamp with time zone NOT NULL
);


--
-- Name: model_catalog_sync_state; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.model_catalog_sync_state (
    scope character varying(32) NOT NULL,
    source_url text NOT NULL,
    status character varying(24) NOT NULL,
    source_hash character varying(64),
    last_attempt_at timestamp with time zone,
    last_success_at timestamp with time zone,
    error text,
    provider_count integer DEFAULT 0 NOT NULL,
    model_count integer DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_model_catalog_sync_state_status CHECK (((status)::text = ANY ((ARRAY['never'::character varying, 'syncing'::character varying, 'current'::character varying, 'stale'::character varying, 'failed'::character varying])::text[])))
);


--
-- Name: model_configuration_migration_audit; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.model_configuration_migration_audit (
    revision character varying(64) NOT NULL,
    conversations_snapshotted integer NOT NULL,
    conversations_unconfigured integer NOT NULL,
    deleted_user_profiles integer NOT NULL,
    deleted_private_presets integer NOT NULL,
    deleted_credentials integer NOT NULL,
    recorded_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: model_presets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.model_presets (
    user_id uuid,
    name character varying(100) NOT NULL,
    provider character varying(50) NOT NULL,
    base_url text,
    encrypted_key text NOT NULL,
    key_hint character varying(20),
    model_name character varying(100) NOT NULL,
    preset_type character varying(30) DEFAULT 'text'::character varying NOT NULL,
    is_valid boolean NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    input_price_per_million double precision DEFAULT '0'::double precision NOT NULL,
    cache_read_input_price_per_million double precision DEFAULT '0'::double precision NOT NULL,
    output_price_per_million double precision DEFAULT '0'::double precision NOT NULL,
    cache_write_input_price_per_million double precision DEFAULT '0'::double precision NOT NULL,
    catalog_provider_id character varying(100),
    catalog_model_id character varying(200),
    max_output_tokens integer DEFAULT 65535 NOT NULL,
    capabilities jsonb DEFAULT '{}'::jsonb NOT NULL,
    is_enabled boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_model_presets_admin_owned CHECK ((user_id IS NULL)),
    CONSTRAINT ck_model_presets_max_output_tokens_positive CHECK ((max_output_tokens > 0)),
    CONSTRAINT ck_model_presets_preset_type_current CHECK (((preset_type)::text = ANY ((ARRAY['text'::character varying, 'image_generation'::character varying])::text[])))
);


--
-- Name: prompt_blocks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.prompt_blocks (
    template_id uuid NOT NULL,
    role character varying(20) NOT NULL,
    title character varying(100) NOT NULL,
    content text NOT NULL,
    enabled boolean NOT NULL,
    order_no integer NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    priority integer DEFAULT 0 NOT NULL
);


--
-- Name: prompt_schemes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.prompt_schemes (
    user_id uuid NOT NULL,
    name character varying(100) NOT NULL,
    scope character varying(20) NOT NULL,
    template_id uuid,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    is_default boolean DEFAULT false NOT NULL
);


--
-- Name: prompt_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.prompt_templates (
    user_id uuid NOT NULL,
    character_id uuid,
    name character varying(100) NOT NULL,
    scope character varying(20) NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    is_default boolean DEFAULT false NOT NULL
);


--
-- Name: sticker_packs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sticker_packs (
    user_id uuid NOT NULL,
    name character varying(100) NOT NULL,
    cover_url character varying(500),
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: stickers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.stickers (
    pack_id uuid NOT NULL,
    media_asset_id uuid NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    tags character varying(1000) DEFAULT ''::character varying NOT NULL
);


--
-- Name: system_settings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.system_settings (
    scope character varying(32) NOT NULL,
    allow_public_registration boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    model_catalog_sync_interval_hours integer DEFAULT 24 NOT NULL,
    CONSTRAINT ck_system_settings_model_catalog_sync_interval CHECK ((model_catalog_sync_interval_hours >= 0))
);


--
-- Name: token_usage_daily; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.token_usage_daily (
    user_id uuid NOT NULL,
    usage_date date NOT NULL,
    task_type character varying(30) NOT NULL,
    total_prompt_tokens bigint NOT NULL,
    total_completion_tokens bigint NOT NULL,
    total_tokens bigint NOT NULL,
    total_cost double precision NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    total_cache_read_prompt_tokens bigint DEFAULT '0'::bigint NOT NULL,
    total_cache_write_prompt_tokens bigint DEFAULT '0'::bigint NOT NULL
);


--
-- Name: token_usage_ledger; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.token_usage_ledger (
    user_id uuid NOT NULL,
    conversation_id uuid,
    provider character varying(50) NOT NULL,
    model character varying(100) NOT NULL,
    task_type character varying(30) NOT NULL,
    prompt_tokens integer NOT NULL,
    completion_tokens integer NOT NULL,
    total_tokens integer NOT NULL,
    estimated_cost double precision NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    model_preset_id uuid,
    cache_read_prompt_tokens integer DEFAULT 0 NOT NULL,
    cache_write_prompt_tokens integer DEFAULT 0 NOT NULL,
    has_split_cache_tokens boolean DEFAULT true NOT NULL
);


--
-- Name: user_model_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_model_profiles (
    user_id uuid NOT NULL,
    task_type character varying(30) NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    model_preset_id uuid,
    temperature double precision,
    top_p double precision,
    max_tokens integer DEFAULT 65535 NOT NULL,
    reasoning_effort character varying(32),
    thinking_mode character varying(16) DEFAULT 'auto'::character varying NOT NULL,
    selection_invalidated_at timestamp with time zone,
    CONSTRAINT ck_user_model_profiles_generation_max_tokens CHECK ((max_tokens > 0)),
    CONSTRAINT ck_user_model_profiles_generation_temperature CHECK (((temperature IS NULL) OR ((temperature >= (0)::double precision) AND (temperature <= (2)::double precision)))),
    CONSTRAINT ck_user_model_profiles_generation_top_p CHECK (((top_p IS NULL) OR ((top_p >= (0)::double precision) AND (top_p <= (1)::double precision)))),
    CONSTRAINT ck_user_model_profiles_task_type_current CHECK (((task_type)::text = ANY ((ARRAY['main_chat'::character varying, 'diary'::character varying, 'moment'::character varying, 'image_generation'::character varying, 'vision'::character varying])::text[]))),
    CONSTRAINT ck_user_model_profiles_thinking_mode CHECK (((thinking_mode)::text = ANY ((ARRAY['auto'::character varying, 'enabled'::character varying, 'disabled'::character varying])::text[])))
);


--
-- Name: user_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_profiles (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    user_id uuid NOT NULL,
    username character varying(100) NOT NULL,
    avatar_url character varying(500),
    persona text,
    signature character varying(500),
    birthday date,
    is_default boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


--
-- Name: user_provider_credentials; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_provider_credentials (
    user_id uuid NOT NULL,
    provider character varying(50) NOT NULL,
    encrypted_key text NOT NULL,
    key_hint character varying(20),
    is_valid boolean NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    email character varying(255) NOT NULL,
    password_hash character varying(255) NOT NULL,
    display_name character varying(100),
    timezone character varying(50) NOT NULL,
    status character varying(20) NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    username character varying(100) NOT NULL,
    role character varying(20) DEFAULT 'user'::character varying NOT NULL,
    last_online_at timestamp with time zone,
    display_settings json DEFAULT '{"font_scale":"md","chat_timestamp_format":"time_only"}'::json NOT NULL
);


--
-- Name: admin_audit_logs admin_audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_audit_logs
    ADD CONSTRAINT admin_audit_logs_pkey PRIMARY KEY (id);


--
-- Name: admin_model_task_defaults admin_model_task_defaults_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_model_task_defaults
    ADD CONSTRAINT admin_model_task_defaults_pkey PRIMARY KEY (id);


--
-- Name: ai_characters ai_characters_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_characters
    ADD CONSTRAINT ai_characters_pkey PRIMARY KEY (id);


--
-- Name: ai_diary_entries ai_diary_entries_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_diary_entries
    ADD CONSTRAINT ai_diary_entries_pkey PRIMARY KEY (id);


--
-- Name: ai_moment_interactions ai_moment_interactions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_moment_interactions
    ADD CONSTRAINT ai_moment_interactions_pkey PRIMARY KEY (id);


--
-- Name: ai_moment_media ai_moment_media_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_moment_media
    ADD CONSTRAINT ai_moment_media_pkey PRIMARY KEY (id);


--
-- Name: ai_moments ai_moments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_moments
    ADD CONSTRAINT ai_moments_pkey PRIMARY KEY (id);


--
-- Name: async_jobs async_jobs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.async_jobs
    ADD CONSTRAINT async_jobs_pkey PRIMARY KEY (id);


--
-- Name: calendar_anniversaries calendar_anniversaries_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendar_anniversaries
    ADD CONSTRAINT calendar_anniversaries_pkey PRIMARY KEY (id);


--
-- Name: calendar_festival_preferences calendar_festival_preferences_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendar_festival_preferences
    ADD CONSTRAINT calendar_festival_preferences_pkey PRIMARY KEY (id);


--
-- Name: chat_message_assets chat_message_assets_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_message_assets
    ADD CONSTRAINT chat_message_assets_pkey PRIMARY KEY (id);


--
-- Name: chat_messages chat_messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_pkey PRIMARY KEY (id);


--
-- Name: conversations conversations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_pkey PRIMARY KEY (id);


--
-- Name: error_logs error_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.error_logs
    ADD CONSTRAINT error_logs_pkey PRIMARY KEY (id);


--
-- Name: external_data_sources external_data_sources_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.external_data_sources
    ADD CONSTRAINT external_data_sources_pkey PRIMARY KEY (id);


--
-- Name: media_assets media_assets_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.media_assets
    ADD CONSTRAINT media_assets_pkey PRIMARY KEY (id);


--
-- Name: model_catalog_models model_catalog_models_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.model_catalog_models
    ADD CONSTRAINT model_catalog_models_pkey PRIMARY KEY (provider_id, model_id);


--
-- Name: model_catalog_providers model_catalog_providers_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.model_catalog_providers
    ADD CONSTRAINT model_catalog_providers_pkey PRIMARY KEY (provider_id);


--
-- Name: model_catalog_sync_state model_catalog_sync_state_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.model_catalog_sync_state
    ADD CONSTRAINT model_catalog_sync_state_pkey PRIMARY KEY (scope);


--
-- Name: model_configuration_migration_audit model_configuration_migration_audit_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.model_configuration_migration_audit
    ADD CONSTRAINT model_configuration_migration_audit_pkey PRIMARY KEY (revision);


--
-- Name: model_presets model_presets_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.model_presets
    ADD CONSTRAINT model_presets_pkey PRIMARY KEY (id);


--
-- Name: prompt_blocks prompt_blocks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prompt_blocks
    ADD CONSTRAINT prompt_blocks_pkey PRIMARY KEY (id);


--
-- Name: prompt_schemes prompt_schemes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prompt_schemes
    ADD CONSTRAINT prompt_schemes_pkey PRIMARY KEY (id);


--
-- Name: prompt_templates prompt_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prompt_templates
    ADD CONSTRAINT prompt_templates_pkey PRIMARY KEY (id);


--
-- Name: sticker_packs sticker_packs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sticker_packs
    ADD CONSTRAINT sticker_packs_pkey PRIMARY KEY (id);


--
-- Name: stickers stickers_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.stickers
    ADD CONSTRAINT stickers_pkey PRIMARY KEY (id);


--
-- Name: system_settings system_settings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.system_settings
    ADD CONSTRAINT system_settings_pkey PRIMARY KEY (scope);


--
-- Name: token_usage_daily token_usage_daily_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.token_usage_daily
    ADD CONSTRAINT token_usage_daily_pkey PRIMARY KEY (id);


--
-- Name: token_usage_ledger token_usage_ledger_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.token_usage_ledger
    ADD CONSTRAINT token_usage_ledger_pkey PRIMARY KEY (id);


--
-- Name: admin_model_task_defaults uix_admin_model_task_defaults_task_type; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_model_task_defaults
    ADD CONSTRAINT uix_admin_model_task_defaults_task_type UNIQUE (task_type);


--
-- Name: calendar_festival_preferences uq_calendar_festival_user_char_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendar_festival_preferences
    ADD CONSTRAINT uq_calendar_festival_user_char_code UNIQUE (user_id, character_id, festival_code);


--
-- Name: chat_message_assets uq_chat_message_assets_order; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_message_assets
    ADD CONSTRAINT uq_chat_message_assets_order UNIQUE (message_id, media_asset_id, display_order);


--
-- Name: ai_diary_entries uq_diary_user_char_date; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_diary_entries
    ADD CONSTRAINT uq_diary_user_char_date UNIQUE (user_id, character_id, entry_date);


--
-- Name: user_model_profiles uq_user_model_profiles_user_task; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_model_profiles
    ADD CONSTRAINT uq_user_model_profiles_user_task UNIQUE (user_id, task_type);


--
-- Name: user_model_profiles user_model_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_model_profiles
    ADD CONSTRAINT user_model_profiles_pkey PRIMARY KEY (id);


--
-- Name: user_profiles user_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT user_profiles_pkey PRIMARY KEY (id);


--
-- Name: user_provider_credentials user_provider_credentials_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_provider_credentials
    ADD CONSTRAINT user_provider_credentials_pkey PRIMARY KEY (id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: ix_admin_audit_logs_action; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_audit_logs_action ON public.admin_audit_logs USING btree (action);


--
-- Name: ix_admin_audit_logs_admin_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_audit_logs_admin_id ON public.admin_audit_logs USING btree (admin_id);


--
-- Name: ix_admin_audit_logs_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_audit_logs_created_at ON public.admin_audit_logs USING btree (created_at);


--
-- Name: ix_admin_model_task_defaults_model_preset_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_model_task_defaults_model_preset_id ON public.admin_model_task_defaults USING btree (model_preset_id);


--
-- Name: ix_ai_characters_chat_scheme_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_characters_chat_scheme_id ON public.ai_characters USING btree (chat_scheme_id);


--
-- Name: ix_ai_characters_diary_scheme_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_characters_diary_scheme_id ON public.ai_characters USING btree (diary_scheme_id);


--
-- Name: ix_ai_characters_diary_template_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_characters_diary_template_id ON public.ai_characters USING btree (diary_template_id);


--
-- Name: ix_ai_characters_moment_scheme_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_characters_moment_scheme_id ON public.ai_characters USING btree (moment_scheme_id);


--
-- Name: ix_ai_characters_moment_template_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_characters_moment_template_id ON public.ai_characters USING btree (moment_template_id);


--
-- Name: ix_ai_characters_prompt_template_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_characters_prompt_template_id ON public.ai_characters USING btree (prompt_template_id);


--
-- Name: ix_ai_characters_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_characters_user_id ON public.ai_characters USING btree (user_id);


--
-- Name: ix_ai_diary_entries_character_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_diary_entries_character_id ON public.ai_diary_entries USING btree (character_id);


--
-- Name: ix_ai_diary_entries_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_diary_entries_user_id ON public.ai_diary_entries USING btree (user_id);


--
-- Name: ix_ai_moment_interactions_moment_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_moment_interactions_moment_id ON public.ai_moment_interactions USING btree (moment_id);


--
-- Name: ix_ai_moment_media_moment_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_moment_media_moment_id ON public.ai_moment_media USING btree (moment_id);


--
-- Name: ix_ai_moments_character_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_moments_character_id ON public.ai_moments USING btree (character_id);


--
-- Name: ix_ai_moments_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_moments_user_id ON public.ai_moments USING btree (user_id);


--
-- Name: ix_async_jobs_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_async_jobs_user_id ON public.async_jobs USING btree (user_id);


--
-- Name: ix_calendar_anniversaries_user_character_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_calendar_anniversaries_user_character_date ON public.calendar_anniversaries USING btree (user_id, character_id, event_date);


--
-- Name: ix_calendar_festival_preferences_character_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_calendar_festival_preferences_character_id ON public.calendar_festival_preferences USING btree (character_id);


--
-- Name: ix_calendar_festival_preferences_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_calendar_festival_preferences_user_id ON public.calendar_festival_preferences USING btree (user_id);


--
-- Name: ix_chat_message_assets_message_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_chat_message_assets_message_id ON public.chat_message_assets USING btree (message_id);


--
-- Name: ix_chat_messages_conversation_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_chat_messages_conversation_id ON public.chat_messages USING btree (conversation_id);


--
-- Name: ix_chat_messages_deleted_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_chat_messages_deleted_at ON public.chat_messages USING btree (deleted_at);


--
-- Name: ix_chat_messages_parent_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_chat_messages_parent_id ON public.chat_messages USING btree (parent_id);


--
-- Name: ix_conversations_active_message_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_conversations_active_message_id ON public.conversations USING btree (active_message_id);


--
-- Name: ix_conversations_character_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_conversations_character_id ON public.conversations USING btree (character_id);


--
-- Name: ix_conversations_model_preset_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_conversations_model_preset_id ON public.conversations USING btree (model_preset_id);


--
-- Name: ix_conversations_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_conversations_user_id ON public.conversations USING btree (user_id);


--
-- Name: ix_conversations_user_profile_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_conversations_user_profile_id ON public.conversations USING btree (user_profile_id);


--
-- Name: ix_error_logs_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_error_logs_created_at ON public.error_logs USING btree (created_at);


--
-- Name: ix_error_logs_level; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_error_logs_level ON public.error_logs USING btree (level);


--
-- Name: ix_error_logs_path; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_error_logs_path ON public.error_logs USING btree (path);


--
-- Name: ix_error_logs_request_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_error_logs_request_id ON public.error_logs USING btree (request_id);


--
-- Name: ix_error_logs_source; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_error_logs_source ON public.error_logs USING btree (source);


--
-- Name: ix_error_logs_status_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_error_logs_status_code ON public.error_logs USING btree (status_code);


--
-- Name: ix_error_logs_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_error_logs_user_id ON public.error_logs USING btree (user_id);


--
-- Name: ix_external_data_sources_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_external_data_sources_user_id ON public.external_data_sources USING btree (user_id);


--
-- Name: ix_media_assets_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_media_assets_user_id ON public.media_assets USING btree (user_id);


--
-- Name: ix_model_catalog_models_available; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_model_catalog_models_available ON public.model_catalog_models USING btree (available);


--
-- Name: ix_model_presets_catalog_identity; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_model_presets_catalog_identity ON public.model_presets USING btree (catalog_provider_id, catalog_model_id);


--
-- Name: ix_model_presets_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_model_presets_user_id ON public.model_presets USING btree (user_id);


--
-- Name: ix_prompt_blocks_template_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_prompt_blocks_template_id ON public.prompt_blocks USING btree (template_id);


--
-- Name: ix_prompt_schemes_template_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_prompt_schemes_template_id ON public.prompt_schemes USING btree (template_id);


--
-- Name: ix_prompt_schemes_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_prompt_schemes_user_id ON public.prompt_schemes USING btree (user_id);


--
-- Name: ix_prompt_templates_character_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_prompt_templates_character_id ON public.prompt_templates USING btree (character_id);


--
-- Name: ix_prompt_templates_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_prompt_templates_user_id ON public.prompt_templates USING btree (user_id);


--
-- Name: ix_sticker_packs_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_sticker_packs_user_id ON public.sticker_packs USING btree (user_id);


--
-- Name: ix_stickers_pack_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_stickers_pack_id ON public.stickers USING btree (pack_id);


--
-- Name: ix_token_usage_daily_usage_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_token_usage_daily_usage_date ON public.token_usage_daily USING btree (usage_date);


--
-- Name: ix_token_usage_daily_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_token_usage_daily_user_id ON public.token_usage_daily USING btree (user_id);


--
-- Name: ix_token_usage_ledger_model_preset_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_token_usage_ledger_model_preset_id ON public.token_usage_ledger USING btree (model_preset_id);


--
-- Name: ix_token_usage_ledger_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_token_usage_ledger_user_id ON public.token_usage_ledger USING btree (user_id);


--
-- Name: ix_user_model_profiles_model_preset_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_model_profiles_model_preset_id ON public.user_model_profiles USING btree (model_preset_id);


--
-- Name: ix_user_model_profiles_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_model_profiles_user_id ON public.user_model_profiles USING btree (user_id);


--
-- Name: ix_user_profiles_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_profiles_user_id ON public.user_profiles USING btree (user_id);


--
-- Name: ix_user_provider_credentials_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_provider_credentials_user_id ON public.user_provider_credentials USING btree (user_id);


--
-- Name: ix_users_email; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_users_email ON public.users USING btree (email);


--
-- Name: ix_users_role; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_users_role ON public.users USING btree (role);


--
-- Name: uix_prompt_scheme_default; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uix_prompt_scheme_default ON public.prompt_schemes USING btree (user_id, scope) WHERE (is_default = true);


--
-- Name: uix_prompt_template_default; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uix_prompt_template_default ON public.prompt_templates USING btree (user_id, scope) WHERE (is_default = true);


--
-- Name: uq_user_profiles_default; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_user_profiles_default ON public.user_profiles USING btree (user_id) WHERE (is_default = true);


--
-- Name: admin_audit_logs admin_audit_logs_admin_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_audit_logs
    ADD CONSTRAINT admin_audit_logs_admin_id_fkey FOREIGN KEY (admin_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: admin_model_task_defaults admin_model_task_defaults_model_preset_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_model_task_defaults
    ADD CONSTRAINT admin_model_task_defaults_model_preset_id_fkey FOREIGN KEY (model_preset_id) REFERENCES public.model_presets(id) ON DELETE RESTRICT;


--
-- Name: ai_characters ai_characters_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_characters
    ADD CONSTRAINT ai_characters_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: ai_diary_entries ai_diary_entries_character_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_diary_entries
    ADD CONSTRAINT ai_diary_entries_character_id_fkey FOREIGN KEY (character_id) REFERENCES public.ai_characters(id) ON DELETE CASCADE;


--
-- Name: ai_diary_entries ai_diary_entries_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_diary_entries
    ADD CONSTRAINT ai_diary_entries_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: ai_moment_interactions ai_moment_interactions_moment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_moment_interactions
    ADD CONSTRAINT ai_moment_interactions_moment_id_fkey FOREIGN KEY (moment_id) REFERENCES public.ai_moments(id) ON DELETE CASCADE;


--
-- Name: ai_moment_interactions ai_moment_interactions_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_moment_interactions
    ADD CONSTRAINT ai_moment_interactions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: ai_moment_media ai_moment_media_media_asset_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_moment_media
    ADD CONSTRAINT ai_moment_media_media_asset_id_fkey FOREIGN KEY (media_asset_id) REFERENCES public.media_assets(id) ON DELETE CASCADE;


--
-- Name: ai_moment_media ai_moment_media_moment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_moment_media
    ADD CONSTRAINT ai_moment_media_moment_id_fkey FOREIGN KEY (moment_id) REFERENCES public.ai_moments(id) ON DELETE CASCADE;


--
-- Name: ai_moments ai_moments_character_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_moments
    ADD CONSTRAINT ai_moments_character_id_fkey FOREIGN KEY (character_id) REFERENCES public.ai_characters(id) ON DELETE CASCADE;


--
-- Name: ai_moments ai_moments_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_moments
    ADD CONSTRAINT ai_moments_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: async_jobs async_jobs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.async_jobs
    ADD CONSTRAINT async_jobs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: calendar_anniversaries calendar_anniversaries_character_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendar_anniversaries
    ADD CONSTRAINT calendar_anniversaries_character_id_fkey FOREIGN KEY (character_id) REFERENCES public.ai_characters(id) ON DELETE CASCADE;


--
-- Name: calendar_anniversaries calendar_anniversaries_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendar_anniversaries
    ADD CONSTRAINT calendar_anniversaries_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: calendar_festival_preferences calendar_festival_preferences_character_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendar_festival_preferences
    ADD CONSTRAINT calendar_festival_preferences_character_id_fkey FOREIGN KEY (character_id) REFERENCES public.ai_characters(id) ON DELETE CASCADE;


--
-- Name: calendar_festival_preferences calendar_festival_preferences_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendar_festival_preferences
    ADD CONSTRAINT calendar_festival_preferences_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: chat_message_assets chat_message_assets_media_asset_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_message_assets
    ADD CONSTRAINT chat_message_assets_media_asset_id_fkey FOREIGN KEY (media_asset_id) REFERENCES public.media_assets(id) ON DELETE CASCADE;


--
-- Name: chat_message_assets chat_message_assets_message_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_message_assets
    ADD CONSTRAINT chat_message_assets_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.chat_messages(id) ON DELETE CASCADE;


--
-- Name: chat_messages chat_messages_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;


--
-- Name: chat_messages chat_messages_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.chat_messages(id) ON DELETE SET NULL;


--
-- Name: conversations conversations_character_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_character_id_fkey FOREIGN KEY (character_id) REFERENCES public.ai_characters(id) ON DELETE CASCADE;


--
-- Name: conversations conversations_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: conversations conversations_user_profile_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_user_profile_id_fkey FOREIGN KEY (user_profile_id) REFERENCES public.user_profiles(id) ON DELETE RESTRICT;


--
-- Name: external_data_sources external_data_sources_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.external_data_sources
    ADD CONSTRAINT external_data_sources_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: ai_characters fk_ai_char_chat_scheme; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_characters
    ADD CONSTRAINT fk_ai_char_chat_scheme FOREIGN KEY (chat_scheme_id) REFERENCES public.prompt_schemes(id) ON DELETE SET NULL;


--
-- Name: ai_characters fk_ai_char_diary_scheme; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_characters
    ADD CONSTRAINT fk_ai_char_diary_scheme FOREIGN KEY (diary_scheme_id) REFERENCES public.prompt_schemes(id) ON DELETE SET NULL;


--
-- Name: ai_characters fk_ai_char_diary_tpl; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_characters
    ADD CONSTRAINT fk_ai_char_diary_tpl FOREIGN KEY (diary_template_id) REFERENCES public.prompt_templates(id) ON DELETE SET NULL;


--
-- Name: ai_characters fk_ai_char_moment_scheme; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_characters
    ADD CONSTRAINT fk_ai_char_moment_scheme FOREIGN KEY (moment_scheme_id) REFERENCES public.prompt_schemes(id) ON DELETE SET NULL;


--
-- Name: ai_characters fk_ai_char_moment_tpl; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_characters
    ADD CONSTRAINT fk_ai_char_moment_tpl FOREIGN KEY (moment_template_id) REFERENCES public.prompt_templates(id) ON DELETE SET NULL;


--
-- Name: ai_characters fk_ai_char_prompt_tpl; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_characters
    ADD CONSTRAINT fk_ai_char_prompt_tpl FOREIGN KEY (prompt_template_id) REFERENCES public.prompt_templates(id) ON DELETE SET NULL;


--
-- Name: conversations fk_conversations_active_message_id_chat_messages; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT fk_conversations_active_message_id_chat_messages FOREIGN KEY (active_message_id) REFERENCES public.chat_messages(id) ON DELETE SET NULL;


--
-- Name: conversations fk_conversations_model_preset_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT fk_conversations_model_preset_id FOREIGN KEY (model_preset_id) REFERENCES public.model_presets(id) ON DELETE SET NULL;


--
-- Name: model_presets fk_model_presets_catalog_identity; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.model_presets
    ADD CONSTRAINT fk_model_presets_catalog_identity FOREIGN KEY (catalog_provider_id, catalog_model_id) REFERENCES public.model_catalog_models(provider_id, model_id) ON DELETE SET NULL;


--
-- Name: token_usage_ledger fk_token_usage_ledger_model_preset_id_model_presets; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.token_usage_ledger
    ADD CONSTRAINT fk_token_usage_ledger_model_preset_id_model_presets FOREIGN KEY (model_preset_id) REFERENCES public.model_presets(id) ON DELETE SET NULL;


--
-- Name: user_model_profiles fk_user_model_profiles_model_preset_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_model_profiles
    ADD CONSTRAINT fk_user_model_profiles_model_preset_id FOREIGN KEY (model_preset_id) REFERENCES public.model_presets(id) ON DELETE SET NULL;


--
-- Name: media_assets media_assets_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.media_assets
    ADD CONSTRAINT media_assets_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: model_catalog_models model_catalog_models_provider_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.model_catalog_models
    ADD CONSTRAINT model_catalog_models_provider_id_fkey FOREIGN KEY (provider_id) REFERENCES public.model_catalog_providers(provider_id) ON DELETE CASCADE;


--
-- Name: model_presets model_presets_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.model_presets
    ADD CONSTRAINT model_presets_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: prompt_blocks prompt_blocks_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prompt_blocks
    ADD CONSTRAINT prompt_blocks_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.prompt_templates(id) ON DELETE CASCADE;


--
-- Name: prompt_schemes prompt_schemes_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prompt_schemes
    ADD CONSTRAINT prompt_schemes_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.prompt_templates(id) ON DELETE SET NULL;


--
-- Name: prompt_schemes prompt_schemes_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prompt_schemes
    ADD CONSTRAINT prompt_schemes_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: prompt_templates prompt_templates_character_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prompt_templates
    ADD CONSTRAINT prompt_templates_character_id_fkey FOREIGN KEY (character_id) REFERENCES public.ai_characters(id) ON DELETE CASCADE;


--
-- Name: prompt_templates prompt_templates_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prompt_templates
    ADD CONSTRAINT prompt_templates_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: sticker_packs sticker_packs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sticker_packs
    ADD CONSTRAINT sticker_packs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: stickers stickers_media_asset_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.stickers
    ADD CONSTRAINT stickers_media_asset_id_fkey FOREIGN KEY (media_asset_id) REFERENCES public.media_assets(id) ON DELETE CASCADE;


--
-- Name: stickers stickers_pack_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.stickers
    ADD CONSTRAINT stickers_pack_id_fkey FOREIGN KEY (pack_id) REFERENCES public.sticker_packs(id) ON DELETE CASCADE;


--
-- Name: token_usage_daily token_usage_daily_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.token_usage_daily
    ADD CONSTRAINT token_usage_daily_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: token_usage_ledger token_usage_ledger_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.token_usage_ledger
    ADD CONSTRAINT token_usage_ledger_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id) ON DELETE SET NULL;


--
-- Name: token_usage_ledger token_usage_ledger_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.token_usage_ledger
    ADD CONSTRAINT token_usage_ledger_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: user_model_profiles user_model_profiles_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_model_profiles
    ADD CONSTRAINT user_model_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: user_profiles user_profiles_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT user_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: user_provider_credentials user_provider_credentials_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_provider_credentials
    ADD CONSTRAINT user_provider_credentials_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Rust runtime artifact and idempotency contracts
--

CREATE TABLE public.artifact_records (
    id uuid DEFAULT public.gen_random_uuid() NOT NULL,
    user_id uuid NOT NULL,
    kind character varying(32) NOT NULL,
    storage_key character varying(500) NOT NULL,
    filename character varying(255) NOT NULL,
    mime_type character varying(255) NOT NULL,
    byte_size bigint NOT NULL,
    checksum character varying(128) NOT NULL,
    status character varying(20) DEFAULT 'pending' NOT NULL,
    metadata jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    expires_at timestamp with time zone,
    CONSTRAINT artifact_records_pkey PRIMARY KEY (id),
    CONSTRAINT artifact_records_storage_key_key UNIQUE (storage_key),
    CONSTRAINT ck_artifact_records_kind CHECK (kind::text = ANY (ARRAY['media', 'generated_image', 'sticker', 'import', 'backup', 'export', 'restore_stage']::text[])),
    CONSTRAINT ck_artifact_records_status CHECK (status::text = ANY (ARRAY['pending', 'ready', 'quarantined', 'deleted', 'failed']::text[])),
    CONSTRAINT ck_artifact_records_byte_size CHECK (byte_size >= 0),
    CONSTRAINT artifact_records_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE
);

CREATE INDEX ix_artifact_records_user_kind_created
    ON public.artifact_records USING btree (user_id, kind, created_at DESC, id DESC);

CREATE TABLE public.idempotency_records (
    user_id uuid NOT NULL,
    operation character varying(100) NOT NULL,
    idempotency_key character varying(255) NOT NULL,
    request_hash character(64) NOT NULL,
    status character varying(20) DEFAULT 'in_progress' NOT NULL,
    response_status integer,
    response_body jsonb,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    completed_at timestamp with time zone,
    expires_at timestamp with time zone DEFAULT (now() + '24:00:00'::interval) NOT NULL,
    CONSTRAINT idempotency_records_pkey PRIMARY KEY (user_id, operation, idempotency_key),
    CONSTRAINT ck_idempotency_records_status CHECK (status::text = ANY (ARRAY['in_progress', 'completed']::text[])),
    CONSTRAINT ck_idempotency_records_response CHECK (
        (status = 'in_progress' AND response_status IS NULL AND response_body IS NULL)
        OR (status = 'completed' AND response_status IS NOT NULL AND response_body IS NOT NULL)
    ),
    CONSTRAINT idempotency_records_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE
);

CREATE INDEX ix_idempotency_records_expires_at
    ON public.idempotency_records USING btree (expires_at);


--
-- PostgreSQL database dump complete
--
