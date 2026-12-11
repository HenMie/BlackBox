use std::{collections::HashSet, time::Duration};

use chrono::{DateTime, Utc};
use reqwest::Client;
use serde::Serialize;
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use thiserror::Error;

use crate::model_catalog_metadata;

pub const MODEL_CATALOG_SOURCE_URL: &str = "https://models.dev/catalog.json";
pub const MODEL_CATALOG_SCHEMA_VERSION: &str = model_catalog_metadata::SCHEMA_VERSION;
const CATALOG_LOCK_KEY: &str = "blackbox:model_catalog_sync";
const MODEL_INSERT_CHUNK_SIZE: usize = 400;

#[derive(Debug, Error)]
pub enum ModelCatalogError {
    #[error("model catalog request failed: {0}")]
    Request(#[from] reqwest::Error),
    #[error("model catalog payload is invalid: {0}")]
    InvalidPayload(String),
    #[error("model catalog database operation failed: {0}")]
    Database(#[from] sqlx::Error),
}

#[derive(Debug, Clone)]
struct CatalogProvider {
    provider_id: String,
    name: String,
    api_url: Option<String>,
    metadata: Value,
}

#[derive(Debug, Clone)]
struct CatalogModel {
    provider_id: String,
    model_id: String,
    name: String,
    family: Option<String>,
    capabilities: Value,
    modalities: Value,
    context_window: Option<i32>,
    max_output_tokens: Option<i32>,
    pricing: Value,
    raw: Value,
    metadata: Value,
}

#[derive(Debug, Clone)]
struct ParsedCatalog {
    providers: Vec<CatalogProvider>,
    models: Vec<CatalogModel>,
    source_hash: String,
    raw: Value,
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
pub struct ModelCatalogSyncSummary {
    pub schema_version: &'static str,
    pub status: String,
    pub source_hash: String,
    pub provider_count: usize,
    pub model_count: usize,
    pub synced_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize)]
pub struct ModelCatalogSyncStateResponse {
    pub schema_version: Option<String>,
    pub source_url: String,
    pub status: String,
    pub source_hash: Option<String>,
    pub last_attempt_at: Option<DateTime<Utc>>,
    pub last_success_at: Option<DateTime<Utc>>,
    pub error: Option<String>,
    pub provider_count: i32,
    pub model_count: i32,
}

fn required_object<'a>(
    value: &'a Value,
    key: &str,
) -> Result<&'a Map<String, Value>, ModelCatalogError> {
    value
        .get(key)
        .and_then(Value::as_object)
        .filter(|object| !object.is_empty())
        .ok_or_else(|| {
            ModelCatalogError::InvalidPayload(format!("{key} must be a non-empty object"))
        })
}

fn normalized_capabilities(model: &Map<String, Value>) -> Value {
    let reasoning = model
        .get("reasoning")
        .and_then(Value::as_bool)
        .unwrap_or(false);
    let reasoning_options = model
        .get("reasoning_options")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default();
    let reasoning_efforts: Vec<String> = reasoning_options
        .iter()
        .filter(|option| option.get("type").and_then(Value::as_str) == Some("effort"))
        .flat_map(|option| {
            option
                .get("values")
                .and_then(Value::as_array)
                .into_iter()
                .flatten()
                .filter_map(Value::as_str)
                .map(str::to_string)
        })
        .collect();
    let thinking_toggle = reasoning_options
        .iter()
        .any(|option| option.get("type").and_then(Value::as_str) == Some("toggle"));
    let interleaved = model.get("interleaved").cloned().unwrap_or(Value::Null);

    json!({
        "temperature": model.get("temperature").and_then(Value::as_bool).unwrap_or(false),
        "top_p": model.get("top_p").and_then(Value::as_bool).unwrap_or(false),
        "reasoning": reasoning,
        "reasoning_efforts": reasoning_efforts,
        "reasoning_options": reasoning_options,
        "interleaved": interleaved,
        "thinking": thinking_toggle,
        "attachment": model.get("attachment").and_then(Value::as_bool).unwrap_or(false),
        "tool_call": model.get("tool_call").and_then(Value::as_bool).unwrap_or(false),
        "structured_output": model.get("structured_output").and_then(Value::as_bool).unwrap_or(false),
    })
}

fn parse_catalog(bytes: &[u8]) -> Result<ParsedCatalog, ModelCatalogError> {
    let source_hash = format!("{:x}", Sha256::digest(bytes));
    let payload: Value = serde_json::from_slice(bytes)
        .map_err(|error| ModelCatalogError::InvalidPayload(error.to_string()))?;
    let model_values = required_object(&payload, "models")?;
    let provider_values = required_object(&payload, "providers")?;
    let mut providers = Vec::new();
    let mut models = Vec::new();
    let mut identities = HashSet::new();
    let mut official_provider_set = HashSet::new();

    // `models` is the canonical model ownership map. Provider entries also
    // contain deployments from gateways and resellers, so iterating their
    // nested `models` objects would create duplicate third-party records.
    for canonical_key in model_values.keys() {
        let (provider_id, model_id) = canonical_key.split_once('/').ok_or_else(|| {
            ModelCatalogError::InvalidPayload(format!(
                "canonical model id {canonical_key:?} must be provider/model"
            ))
        })?;
        if provider_id.is_empty() || provider_id.len() > 100 {
            return Err(ModelCatalogError::InvalidPayload(format!(
                "provider id {provider_id:?} is invalid"
            )));
        }
        if model_id.is_empty() || model_id.len() > 200 {
            return Err(ModelCatalogError::InvalidPayload(format!(
                "model id {model_id:?} is invalid"
            )));
        }

        // Some canonical model owners (for example open-weight projects) do
        // not expose a provider entry. They cannot be used to create a model
        // preset, so leave them out of the provider-backed catalog.
        let Some(provider_value) = provider_values.get(provider_id) else {
            continue;
        };
        let provider = provider_value.as_object().ok_or_else(|| {
            ModelCatalogError::InvalidPayload(format!("provider {provider_id} must be an object"))
        })?;
        let provider_models = required_object(provider_value, "models")?;
        let Some(model_value) = provider_models
            .get(model_id)
            .or_else(|| provider_models.get(canonical_key))
        else {
            continue;
        };
        let model = model_value.as_object().ok_or_else(|| {
            ModelCatalogError::InvalidPayload(format!("model {canonical_key} must be an object"))
        })?;
        if !identities.insert((provider_id.to_string(), model_id.to_string())) {
            return Err(ModelCatalogError::InvalidPayload(format!(
                "duplicate provider model {provider_id}/{model_id}"
            )));
        }
        if official_provider_set.insert(provider_id.to_string()) {
            let mut metadata = provider.clone();
            metadata.remove("models");
            providers.push(CatalogProvider {
                provider_id: provider_id.to_string(),
                name: provider
                    .get("name")
                    .and_then(Value::as_str)
                    .unwrap_or(provider_id)
                    .to_string(),
                api_url: provider
                    .get("api")
                    .and_then(Value::as_str)
                    .map(str::to_string),
                metadata: Value::Object(metadata),
            });
        }
        let limits = model.get("limit").and_then(Value::as_object);
        let capabilities = normalized_capabilities(model);
        let metadata =
            model_catalog_metadata::normalize(model, &capabilities, &source_hash, canonical_key)?;
        models.push(CatalogModel {
            provider_id: provider_id.to_string(),
            model_id: model_id.to_string(),
            name: model
                .get("name")
                .and_then(Value::as_str)
                .unwrap_or(model_id)
                .to_string(),
            family: model
                .get("family")
                .and_then(Value::as_str)
                .map(str::to_string),
            capabilities,
            modalities: model
                .get("modalities")
                .cloned()
                .unwrap_or_else(|| json!({})),
            context_window: model_catalog_metadata::limit(
                limits.and_then(|limit| limit.get("context")),
                &format!("{canonical_key}.limit.context"),
            )?,
            max_output_tokens: model_catalog_metadata::limit(
                limits.and_then(|limit| limit.get("output")),
                &format!("{canonical_key}.limit.output"),
            )?,
            pricing: model.get("cost").cloned().unwrap_or_else(|| json!({})),
            raw: model_value.clone(),
            metadata,
        });
    }

    if models.is_empty() {
        return Err(ModelCatalogError::InvalidPayload(
            "catalog contains no official provider models".to_string(),
        ));
    }
    Ok(ParsedCatalog {
        providers,
        models,
        source_hash,
        raw: payload,
    })
}

async fn record_sync_failure(pool: &PgPool, error: &ModelCatalogError) -> Result<(), sqlx::Error> {
    sqlx::query(
        "UPDATE model_catalog_sync_state SET \
         status = CASE WHEN last_success_at IS NULL THEN 'failed' ELSE 'stale' END, \
         error = $1, updated_at = NOW() WHERE scope = 'global'",
    )
    .bind(error.to_string())
    .execute(pool)
    .await?;
    Ok(())
}

async fn persist_catalog(
    pool: &PgPool,
    catalog: &ParsedCatalog,
) -> Result<ModelCatalogSyncSummary, ModelCatalogError> {
    let synced_at = Utc::now();
    let mut tx = pool.begin().await?;
    sqlx::query("SELECT pg_advisory_xact_lock(hashtext($1))")
        .bind(CATALOG_LOCK_KEY)
        .execute(&mut *tx)
        .await?;
    sqlx::query("INSERT INTO model_catalog_snapshots (source_hash, source_url, schema_version, raw) VALUES ($1, $2, $3, $4) ON CONFLICT (source_hash) DO NOTHING")
        .bind(&catalog.source_hash)
        .bind(MODEL_CATALOG_SOURCE_URL)
        .bind(MODEL_CATALOG_SCHEMA_VERSION)
        .bind(&catalog.raw)
        .execute(&mut *tx)
        .await?;
    sqlx::query("UPDATE model_catalog_providers SET available = FALSE")
        .execute(&mut *tx)
        .await?;
    sqlx::query("UPDATE model_catalog_models SET available = FALSE")
        .execute(&mut *tx)
        .await?;

    let mut providers = QueryBuilder::<Postgres>::new(
        "INSERT INTO model_catalog_providers \
         (provider_id, name, api_url, metadata, available, last_seen_at) ",
    );
    providers.push_values(&catalog.providers, |mut row, provider| {
        row.push_bind(&provider.provider_id)
            .push_bind(&provider.name)
            .push_bind(&provider.api_url)
            .push_bind(&provider.metadata)
            .push_bind(true)
            .push_bind(synced_at);
    });
    providers.push(
        " ON CONFLICT (provider_id) DO UPDATE SET name = EXCLUDED.name, \
         api_url = EXCLUDED.api_url, metadata = EXCLUDED.metadata, available = TRUE, \
         last_seen_at = EXCLUDED.last_seen_at",
    );
    providers.build().execute(&mut *tx).await?;

    for chunk in catalog.models.chunks(MODEL_INSERT_CHUNK_SIZE) {
        let mut models = QueryBuilder::<Postgres>::new(
            "INSERT INTO model_catalog_models \
             (provider_id, model_id, name, family, capabilities, modalities, context_window, \
              max_output_tokens, pricing, raw, metadata, available, last_seen_at) ",
        );
        models.push_values(chunk, |mut row, model| {
            row.push_bind(&model.provider_id)
                .push_bind(&model.model_id)
                .push_bind(&model.name)
                .push_bind(&model.family)
                .push_bind(&model.capabilities)
                .push_bind(&model.modalities)
                .push_bind(model.context_window)
                .push_bind(model.max_output_tokens)
                .push_bind(&model.pricing)
                .push_bind(&model.raw)
                .push_bind(&model.metadata)
                .push_bind(true)
                .push_bind(synced_at);
        });
        models.push(
            " ON CONFLICT (provider_id, model_id) DO UPDATE SET name = EXCLUDED.name, \
             family = EXCLUDED.family, capabilities = EXCLUDED.capabilities, \
             modalities = EXCLUDED.modalities, context_window = EXCLUDED.context_window, \
             max_output_tokens = EXCLUDED.max_output_tokens, pricing = EXCLUDED.pricing, \
             raw = EXCLUDED.raw, metadata = EXCLUDED.metadata, available = TRUE, last_seen_at = EXCLUDED.last_seen_at",
        );
        models.build().execute(&mut *tx).await?;
    }

    sqlx::query(
        "UPDATE model_catalog_sync_state SET status = 'current', source_hash = $1, \
         last_success_at = $2, error = NULL, provider_count = $3, model_count = $4, \
         updated_at = NOW() WHERE scope = 'global'",
    )
    .bind(&catalog.source_hash)
    .bind(synced_at)
    .bind(catalog.providers.len() as i32)
    .bind(catalog.models.len() as i32)
    .execute(&mut *tx)
    .await?;
    tx.commit().await?;

    Ok(ModelCatalogSyncSummary {
        schema_version: MODEL_CATALOG_SCHEMA_VERSION,
        status: "current".to_string(),
        source_hash: catalog.source_hash.clone(),
        provider_count: catalog.providers.len(),
        model_count: catalog.models.len(),
        synced_at,
    })
}

pub async fn sync_model_catalog(
    pool: &PgPool,
) -> Result<ModelCatalogSyncSummary, ModelCatalogError> {
    sqlx::query(
        "UPDATE model_catalog_sync_state SET status = 'syncing', last_attempt_at = NOW(), \
         error = NULL, updated_at = NOW() WHERE scope = 'global'",
    )
    .execute(pool)
    .await?;

    let result = async {
        let bytes = Client::builder()
            .timeout(Duration::from_secs(30))
            .build()?
            .get(MODEL_CATALOG_SOURCE_URL)
            .send()
            .await?
            .error_for_status()?
            .bytes()
            .await?;
        let catalog = parse_catalog(&bytes)?;
        persist_catalog(pool, &catalog).await
    }
    .await;

    if let Err(error) = &result {
        record_sync_failure(pool, error).await?;
    }
    result
}

pub async fn read_model_catalog_sync_state(
    pool: &PgPool,
) -> Result<ModelCatalogSyncStateResponse, ModelCatalogError> {
    let row = sqlx::query(
        "SELECT s.source_url, s.status, s.source_hash, s.last_attempt_at, s.last_success_at, s.error, \
         s.provider_count, s.model_count, snapshot.schema_version FROM model_catalog_sync_state s \
         LEFT JOIN model_catalog_snapshots snapshot ON snapshot.source_hash = s.source_hash WHERE s.scope = 'global'",
    )
    .fetch_one(pool)
    .await?;
    Ok(ModelCatalogSyncStateResponse {
        schema_version: row.get("schema_version"),
        source_url: row.get("source_url"),
        status: row.get("status"),
        source_hash: row.get("source_hash"),
        last_attempt_at: row.get("last_attempt_at"),
        last_success_at: row.get("last_success_at"),
        error: row.get("error"),
        provider_count: row.get("provider_count"),
        model_count: row.get("model_count"),
    })
}

pub async fn initialize_model_catalog(pool: &PgPool) -> Result<(), ModelCatalogError> {
    match sync_model_catalog(pool).await {
        Ok(_) => Ok(()),
        Err(sync_error) => {
            let state = read_model_catalog_sync_state(pool).await?;
            if state.last_success_at.is_some() && state.model_count > 0 {
                eprintln!("model catalog startup sync failed; using stale snapshot: {sync_error}");
                Ok(())
            } else {
                Err(sync_error)
            }
        }
    }
}

async fn configured_sync_interval_hours(pool: &PgPool) -> Result<i32, ModelCatalogError> {
    let interval = sqlx::query_scalar::<_, i32>(
        "SELECT model_catalog_sync_interval_hours FROM system_settings ORDER BY created_at LIMIT 1",
    )
    .fetch_optional(pool)
    .await?
    .unwrap_or(24);
    Ok(interval)
}

pub fn spawn_model_catalog_periodic_sync(pool: PgPool) {
    tokio::spawn(async move {
        loop {
            tokio::time::sleep(Duration::from_secs(3600)).await;
            let interval_hours = match configured_sync_interval_hours(&pool).await {
                Ok(value) => value,
                Err(error) => {
                    eprintln!("model catalog interval read failed: {error}");
                    continue;
                }
            };
            if interval_hours == 0 {
                continue;
            }
            let state = match read_model_catalog_sync_state(&pool).await {
                Ok(value) => value,
                Err(error) => {
                    eprintln!("model catalog state read failed: {error}");
                    continue;
                }
            };
            let due = state.last_attempt_at.is_none_or(|last_attempt| {
                Utc::now().signed_duration_since(last_attempt).num_hours()
                    >= i64::from(interval_hours)
            });
            if due && let Err(error) = sync_model_catalog(&pool).await {
                eprintln!("model catalog periodic sync failed: {error}");
            }
        }
    });
}

#[cfg(test)]
mod tests {
    use super::parse_catalog;
    use serde_json::{Value, json};

    fn catalog_with_model(model: Value) -> Vec<u8> {
        serde_json::to_vec(&json!({
            "models": {"test/model": {"id": "test/model"}},
            "providers": {"test": {"name": "Test", "models": {"model": model}}}
        }))
        .unwrap()
    }

    #[test]
    fn parser_preserves_versioned_metadata_and_price_units() {
        let model = json!({
            "name": "Model", "reasoning": true,
            "reasoning_options": [
                {"type": "effort", "values": [null, "low", "high"]},
                {"type": "budget_tokens", "min": -1, "max": 8192},
                {"type": "toggle"}
            ],
            "interleaved": {"field": "reasoning_details"},
            "modalities": {"input": ["text", "image", "audio"], "output": ["text"]},
            "limit": {"context": 100000, "input": 80000, "output": 10000},
            "cost": {"input": 2, "output": 8, "reasoning": 9, "cache_read": 0.2,
                "cache_write": 2.5, "input_audio": 3, "output_audio": 5,
                "tiers": [{"tier": {"size": 200000}, "input": 4, "output": 16}]},
            "provider": {"body": {"unknown_extension": true}}
        });
        let bytes = catalog_with_model(model.clone());
        let catalog = parse_catalog(&bytes).unwrap();
        let parsed = &catalog.models[0];
        assert_eq!(parsed.raw, model);
        for field in [
            "limit",
            "modalities",
            "cost",
            "reasoning_options",
            "interleaved",
        ] {
            assert_eq!(parsed.metadata[field], model[field]);
        }
        assert_eq!(parsed.pricing, model["cost"]);
        assert_eq!(
            parsed.metadata["price_unit"],
            json!({"currency": "USD", "tokens": 1000000})
        );
        assert_eq!(
            parsed.metadata["schema_version"],
            super::MODEL_CATALOG_SCHEMA_VERSION
        );
        assert_eq!(parsed.metadata["source_hash"], catalog.source_hash);
        assert_eq!(parsed.capabilities["thinking"], true);
        assert_eq!(
            parsed.capabilities["reasoning_efforts"],
            json!(["low", "high"])
        );
        assert_eq!(
            catalog.source_hash,
            parse_catalog(&bytes).unwrap().source_hash
        );
    }

    #[test]
    fn parser_identifies_invalid_metadata_fields() {
        let cases = [
            (json!({"limit": {"input": -1}}), "limit.input"),
            (json!({"limit": {"output": "many"}}), "limit.output"),
            (json!({"cost": {"reasoning": -0.1}}), "cost.reasoning"),
            (json!({"cost": {"cache_read": "free"}}), "cost.cache_read"),
            (json!({"temperature": "true"}), "temperature"),
            (json!({"modalities": {"input": "text"}}), "modalities.input"),
            (json!({"reasoning_options": {}}), "reasoning_options"),
            (
                json!({"reasoning_options": [{"type": "effort", "values": [1]}]}),
                "reasoning_options[0].values",
            ),
            (
                json!({"reasoning_options": [{"type": "budget_tokens", "min": 10, "max": 5}]}),
                "reasoning_options[0].min",
            ),
            (json!({"interleaved": {"field": false}}), "interleaved"),
        ];
        for (model, path) in cases {
            let error = parse_catalog(&catalog_with_model(model))
                .unwrap_err()
                .to_string();
            assert!(error.contains(&format!("test/model.{path}")), "{error}");
        }
    }

    #[test]
    fn parser_preserves_zero_limits_and_absent_prices() {
        let catalog = parse_catalog(&catalog_with_model(
            json!({"limit": {"context": 0, "output": 0}}),
        ))
        .unwrap();
        assert_eq!(catalog.models[0].context_window, Some(0));
        assert_eq!(catalog.models[0].max_output_tokens, Some(0));
        assert!(catalog.models[0].metadata["cost"].is_null());
    }

    #[tokio::test]
    #[ignore = "requires an isolated PostgreSQL database via BLACKBOX_CATALOG_TEST_DATABASE_URL"]
    async fn catalog_import_is_idempotent_and_preserves_admin_configuration() {
        tokio::time::timeout(std::time::Duration::from_secs(60), async {
            use sqlx::Row;
            let url = std::env::var("BLACKBOX_CATALOG_TEST_DATABASE_URL").expect("isolated catalog test database URL");
            let pool = sqlx::PgPool::connect(&url).await.unwrap();
            sqlx::migrate!("../migrate/migrations").run(&pool).await.unwrap();
            let preset_id = uuid::Uuid::new_v4();
            sqlx::query("INSERT INTO model_presets (id, name, provider, encrypted_key, model_name, is_valid, max_output_tokens, capabilities, input_price_per_million) VALUES ($1, 'Manual model', 'test', 'test-key', 'model', TRUE, 777, '{\"temperature\":false}', 12)")
                .bind(preset_id).execute(&pool).await.unwrap();
            let bytes = catalog_with_model(json!({"temperature": true, "limit": {"input": 1000, "output": 2000}, "cost": {"input": 1, "reasoning": 3}}));
            let catalog = parse_catalog(&bytes).unwrap();
            super::persist_catalog(&pool, &catalog).await.unwrap();
            super::persist_catalog(&pool, &catalog).await.unwrap();
            verify_admin_catalog_import(&pool, &catalog).await;
            let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM model_catalog_models WHERE provider_id = 'test' AND model_id = 'model'").fetch_one(&pool).await.unwrap();
            assert_eq!(count, 1);
            let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM model_catalog_snapshots WHERE source_hash = $1").bind(&catalog.source_hash).fetch_one(&pool).await.unwrap();
            assert_eq!(count, 1);
            let snapshot = sqlx::query("SELECT raw, schema_version FROM model_catalog_snapshots WHERE source_hash = $1").bind(&catalog.source_hash).fetch_one(&pool).await.unwrap();
            assert_eq!(snapshot.get::<Value, _>("raw"), catalog.raw);
            assert_eq!(snapshot.get::<String, _>("schema_version"), super::MODEL_CATALOG_SCHEMA_VERSION);
            let row = sqlx::query("SELECT catalog_provider_id, capabilities, max_output_tokens, input_price_per_million FROM model_presets WHERE id = $1").bind(preset_id).fetch_one(&pool).await.unwrap();
            assert_eq!(row.get::<Option<String>, _>("catalog_provider_id"), None);
            assert_eq!(row.get::<Value, _>("capabilities"), json!({"temperature": false}));
            assert_eq!(row.get::<i32, _>("max_output_tokens"), 777);
            assert_eq!(row.get::<f64, _>("input_price_per_million"), 12.0);
            sqlx::query("UPDATE model_presets SET catalog_provider_id = 'test', catalog_model_id = 'model' WHERE id = $1").bind(preset_id).execute(&pool).await.unwrap();
            let changed = parse_catalog(&catalog_with_model(json!({"temperature": true, "limit": {"output": 4000}, "cost": {"input": 5}}))).unwrap();
            super::persist_catalog(&pool, &changed).await.unwrap();
            let row = sqlx::query("SELECT capabilities, max_output_tokens, input_price_per_million FROM model_presets WHERE id = $1").bind(preset_id).fetch_one(&pool).await.unwrap();
            assert_eq!(row.get::<Value, _>("capabilities"), json!({"temperature": false}));
            assert_eq!(row.get::<i32, _>("max_output_tokens"), 777);
            assert_eq!(row.get::<f64, _>("input_price_per_million"), 12.0);
            let metadata: Value = sqlx::query_scalar("SELECT metadata FROM model_catalog_models WHERE provider_id = 'test' AND model_id = 'model'").fetch_one(&pool).await.unwrap();
            assert_eq!(metadata["cost"]["input"], 5);
            assert_eq!(metadata["source_hash"], changed.source_hash);
            let state = super::read_model_catalog_sync_state(&pool).await.unwrap();
            assert_eq!(state.schema_version.as_deref(), Some(super::MODEL_CATALOG_SCHEMA_VERSION));
            assert_eq!(state.source_hash.as_deref(), Some(changed.source_hash.as_str()));
            pool.close().await;
        }).await.expect("catalog integration test exceeded 60 seconds");
    }

    async fn verify_admin_catalog_import(pool: &sqlx::PgPool, catalog: &super::ParsedCatalog) {
        use crate::public_api::{
            admin_model_providers::{create_model_entry, list_model_entries, update_model_entry},
            middleware::{AdminUser, AuthUser},
        };
        use axum::{
            Json,
            extract::{Path, State},
        };
        let admin = || {
            AdminUser(AuthUser {
                id: uuid::Uuid::nil(),
                email: "catalog-test@example.com".into(),
                username: "catalog-test".into(),
                timezone: "UTC".into(),
                display_settings: json!({}),
                status: "active".into(),
                role: "admin".into(),
                last_online_at: None,
            })
        };
        let provider_id = uuid::Uuid::new_v4();
        sqlx::query("INSERT INTO model_provider_configs (id, provider_key, display_name, adapter_kind, encrypted_api_key, is_valid) VALUES ($1, 'test', 'Catalog test', 'openai_compat', 'test-key', TRUE)")
            .bind(provider_id).execute(pool).await.unwrap();
        let state = crate::app::AppState {
            db_pool: Some(pool.clone()),
            ..crate::app::AppState::test_stub()
        };
        let body = serde_json::from_value(json!({"name": "Imported model", "model_id": "model", "catalog_provider_id": "test", "catalog_model_id": "model", "is_enabled": true})).unwrap();
        let (_, Json(created)) = create_model_entry(
            Path(provider_id),
            State(state.clone()),
            admin(),
            axum::http::HeaderMap::new(),
            Json(body),
        )
        .await
        .unwrap();
        assert_eq!(created.max_output_tokens, 2000);
        assert_eq!(created.capabilities["temperature"], true);
        assert_eq!(created.input_price_per_million, 1.0);
        assert_eq!(
            created.catalog_metadata,
            Some(catalog.models[0].metadata.clone())
        );
        assert_eq!(created.metadata_overrides, json!({}));
        let body = serde_json::from_value(json!({"max_output_tokens": 500, "capabilities": {"temperature": false}, "input_price_per_million": 0.0})).unwrap();
        let Json(updated) = update_model_entry(
            Path((provider_id, created.id)),
            State(state.clone()),
            admin(),
            axum::http::HeaderMap::new(),
            Json(body),
        )
        .await
        .unwrap();
        assert_eq!(updated.input_price_per_million, 0.0);
        assert_eq!(updated.max_output_tokens, 500);
        assert_eq!(updated.catalog_metadata, created.catalog_metadata);
        assert_eq!(
            updated.metadata_overrides,
            json!({"capabilities": {"temperature": false}, "limit": {"output": 500}, "cost": {"input": 0.0}})
        );
        super::persist_catalog(pool, catalog).await.unwrap();
        let Json(reopened) = list_model_entries(Path(provider_id), State(state), admin())
            .await
            .unwrap();
        assert_eq!(reopened.len(), 1);
        assert_eq!(reopened[0].metadata_overrides, updated.metadata_overrides);
        assert_eq!(reopened[0].capabilities["temperature"], false);
        assert_eq!(reopened[0].catalog_metadata, created.catalog_metadata);
    }

    #[test]
    #[ignore = "requires BLACKBOX_CATALOG_SNAPSHOT_PATH pointing at an externally downloaded models.dev catalog"]
    fn parser_accepts_external_catalog_snapshot() {
        let path = std::env::var("BLACKBOX_CATALOG_SNAPSHOT_PATH").expect("catalog snapshot path");
        let catalog = parse_catalog(&std::fs::read(path).unwrap()).unwrap();
        println!(
            "Validated {} official providers and {} models, source hash {}",
            catalog.providers.len(),
            catalog.models.len(),
            catalog.source_hash
        );
    }

    #[test]
    fn parser_normalizes_provider_model_capabilities() {
        let payload = br#"{
          "models": {"openai/gpt-test": {"id": "openai/gpt-test"}},
          "providers": {"openai": {
            "id": "openai", "name": "OpenAI", "api": "https://api.openai.com/v1",
            "models": {"gpt-test": {
              "id": "gpt-test", "name": "GPT Test", "family": "gpt",
              "temperature": true, "top_p": true, "reasoning": true,
              "reasoning_options": [{"type": "effort", "values": ["low", "high"]}],
              "modalities": {"input": ["text"], "output": ["text"]},
              "limit": {"context": 1000, "output": 200}, "cost": {"input": 1}
            }}
          }}
        }"#;
        let catalog = parse_catalog(payload).expect("catalog should parse");
        assert_eq!(catalog.providers.len(), 1);
        assert_eq!(catalog.models.len(), 1);
        assert_eq!(catalog.models[0].model_id, "gpt-test");
        assert_eq!(catalog.models[0].max_output_tokens, Some(200));
        assert_eq!(catalog.models[0].capabilities["temperature"], true);
        assert_eq!(catalog.models[0].capabilities["top_p"], true);
        assert_eq!(
            catalog.models[0].capabilities["reasoning_options"][0]["type"],
            "effort"
        );
        assert_eq!(
            catalog.models[0].capabilities["reasoning_efforts"][1],
            "high"
        );
    }

    #[test]
    fn parser_keeps_only_models_served_by_their_official_provider() {
        let payload = br#"{
          "models": {
            "openai/gpt-5.6-luna": {"id": "openai/gpt-5.6-luna"},
            "alibaba/qwen-test": {"id": "alibaba/qwen-test"},
            "zhipuai/glm-test": {"id": "zhipuai/glm-test"}
          },
          "providers": {
            "openai": {"name": "OpenAI", "models": {
              "gpt-5.6-luna": {"id": "gpt-5.6-luna", "limit": {"output": 128000}}
            }},
            "alibaba": {"name": "Alibaba", "models": {
              "qwen-test": {"id": "qwen-test", "limit": {"output": 1000}},
              "glm-test": {"id": "glm-test", "limit": {"output": 1000}}
            }},
            "zhipuai": {"name": "Zhipu AI", "models": {
              "glm-test": {"id": "glm-test", "limit": {"output": 2000}}
            }},
            "openrouter": {"name": "OpenRouter", "models": {
              "openai/gpt-5.6-luna": {"id": "openai/gpt-5.6-luna"},
              "alibaba/qwen-test": {"id": "alibaba/qwen-test"},
              "zhipuai/glm-test": {"id": "zhipuai/glm-test"}
            }}
          }
        }"#;
        let catalog = parse_catalog(payload).expect("official provider models should parse");
        let providers: Vec<&str> = catalog
            .providers
            .iter()
            .map(|provider| provider.provider_id.as_str())
            .collect();
        let models: Vec<(&str, &str)> = catalog
            .models
            .iter()
            .map(|model| (model.provider_id.as_str(), model.model_id.as_str()))
            .collect();

        assert_eq!(providers, vec!["alibaba", "openai", "zhipuai"]);
        assert_eq!(
            models,
            vec![
                ("alibaba", "qwen-test"),
                ("openai", "gpt-5.6-luna"),
                ("zhipuai", "glm-test"),
            ]
        );
        assert_eq!(catalog.models[1].max_output_tokens, Some(128000));
    }
}
