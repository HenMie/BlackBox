use blackbox_auth::hash_password;
use clap::Parser;
use serde_json::json;
use sqlx::postgres::PgPoolOptions;
use uuid::Uuid;

#[derive(Debug, Parser)]
struct Args {
    #[arg(long, env = "DATABASE_URL")]
    database_url: String,
    #[arg(long, env = "ADMIN_EMAIL")]
    email: String,
    #[arg(long, env = "ADMIN_PASSWORD", hide_env_values = true)]
    password: String,
    #[arg(long, env = "ADMIN_USERNAME", default_value = "Administrator")]
    username: String,
    #[arg(long, env = "BCRYPT_COST", default_value_t = 12)]
    bcrypt_cost: u32,
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args = Args::parse();
    if args.email.trim().is_empty() || args.password.is_empty() {
        return Err("ADMIN_EMAIL and ADMIN_PASSWORD must be non-empty".into());
    }
    if args.password.len() < 12 {
        return Err("ADMIN_PASSWORD must contain at least 12 characters".into());
    }

    let database_url = args.database_url;
    let pool = PgPoolOptions::new()
        .max_connections(2)
        .connect(&database_url)
        .await?;
    let email = args.email.trim().to_ascii_lowercase();
    let password_hash = hash_password(&args.password, args.bcrypt_cost)?;
    let display_settings = json!({
        "font_scale": "md",
        "chat_timestamp_format": "time_only"
    });

    let mut tx = pool.begin().await?;
    let admin_id: Uuid = sqlx::query_scalar(
        "INSERT INTO users \
         (id, email, password_hash, username, timezone, display_settings, status, role, last_online_at) \
         VALUES (gen_random_uuid(), $1, $2, $3, 'Asia/Shanghai', $4, 'active', 'admin', NULL) \
         ON CONFLICT (email) DO UPDATE SET password_hash = EXCLUDED.password_hash, \
             username = EXCLUDED.username, status = 'active', role = 'admin', updated_at = NOW() \
         RETURNING id",
    )
    .bind(&email)
    .bind(password_hash)
    .bind(args.username.trim())
    .bind(display_settings)
    .fetch_one(&mut *tx)
    .await?;

    sqlx::query(
        "INSERT INTO user_profiles (id, user_id, username, is_default) \
         SELECT gen_random_uuid(), $1, $2, true \
         WHERE NOT EXISTS (SELECT 1 FROM user_profiles WHERE user_id = $1)",
    )
    .bind(admin_id)
    .bind(args.username.trim())
    .execute(&mut *tx)
    .await?;
    tx.commit().await?;
    pool.close().await;
    println!("blackbox-bootstrap-admin: administrator is ready ({email})");
    Ok(())
}
