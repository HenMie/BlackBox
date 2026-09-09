use std::{collections::HashMap, env};

use blackbox_auth::decrypt_api_key;
use sqlx::{PgPool, Row, postgres::PgPoolOptions};
use uuid::Uuid;

fn provider_adapter(provider: &str) -> Result<&'static str, String> {
    match provider.trim().to_ascii_lowercase().as_str() {
        "openai" => Ok("openai"),
        "gemini" => Ok("gemini"),
        "claude" => Ok("claude"),
        "novelai" => Ok("novelai"),
        other => Err(format!("unsupported legacy provider {other:?}")),
    }
}

async fn migrate_legacy_provider_configs(pool: &PgPool) -> Result<(), Box<dyn std::error::Error>> {
    let rows = sqlx::query(
        "SELECT id, provider, base_url, encrypted_key, key_hint
         FROM model_presets WHERE provider_config_id IS NULL ORDER BY id",
    )
    .fetch_all(pool)
    .await?;
    if rows.is_empty() {
        return Ok(());
    }

    let encryption_key = env::var("ENCRYPTION_KEY")
        .map_err(|_| "ENCRYPTION_KEY is required to migrate legacy model credentials")?;
    let mut tx = pool.begin().await?;
    let mut configs: HashMap<(String, String, String), Uuid> = HashMap::new();

    for row in rows {
        let id: Uuid = row.get("id");
        let provider: String = row.get("provider");
        let base_url: Option<String> = row.get("base_url");
        let encrypted_key: String = row.get("encrypted_key");
        let key_hint: Option<String> = row.get("key_hint");
        let api_key = decrypt_api_key(&encrypted_key, &encryption_key)?;
        let provider_key = provider.trim().to_ascii_lowercase();
        let adapter_kind = provider_adapter(&provider_key)?;
        let normalized_url = base_url
            .as_deref()
            .map(str::trim)
            .filter(|value| !value.is_empty())
            .map(|value| value.trim_end_matches('/').to_string())
            .unwrap_or_default();
        let key = (provider_key.clone(), normalized_url.clone(), api_key);
        let config_id = if let Some(config_id) = configs.get(&key) {
            *config_id
        } else {
            let config_id = Uuid::new_v4();
            sqlx::query(
                "INSERT INTO model_provider_configs
                 (id, provider_key, display_name, adapter_kind, base_url,
                  encrypted_api_key, key_hint, is_enabled, is_valid)
                 VALUES ($1, $2, $3, $4, NULLIF($5, ''), $6, $7, TRUE, FALSE)",
            )
            .bind(config_id)
            .bind(&provider_key)
            .bind(&provider)
            .bind(adapter_kind)
            .bind(&normalized_url)
            .bind(&encrypted_key)
            .bind(&key_hint)
            .execute(&mut *tx)
            .await?;
            configs.insert(key, config_id);
            config_id
        };
        sqlx::query("UPDATE model_presets SET provider_config_id = $1 WHERE id = $2")
            .bind(config_id)
            .bind(id)
            .execute(&mut *tx)
            .await?;
    }

    tx.commit().await?;
    Ok(())
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let database_url =
        env::var("DATABASE_URL").map_err(|_| "DATABASE_URL is required for blackbox-migrate")?;
    let pool = PgPoolOptions::new()
        .max_connections(2)
        .connect(&database_url)
        .await?;

    sqlx::migrate!("./migrations").run(&pool).await?;
    migrate_legacy_provider_configs(&pool).await?;
    pool.close().await;
    println!("blackbox-migrate: schema is current");
    Ok(())
}
