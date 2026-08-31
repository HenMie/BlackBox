use chrono::{Duration, Utc};
use sqlx::PgPool;
use sqlx::postgres::PgPoolOptions;

use crate::backend_runtime::{BackendRuntimeConfig, BackendRuntimeError};

/// 清理超过保留期的会话与 refresh token。
/// 会话删除经外键级联清理其 token;防御性再删一遍过期 token 行。
/// 返回删除的会话数。
pub async fn cleanup_expired_auth_sessions(
    pool: &PgPool,
    retention: Duration,
) -> Result<u64, sqlx::Error> {
    let cutoff = Utc::now() - retention;
    let deleted_sessions = sqlx::query("DELETE FROM auth_sessions WHERE expires_at < $1")
        .bind(cutoff)
        .execute(pool)
        .await?
        .rows_affected();
    sqlx::query("DELETE FROM auth_refresh_tokens WHERE expires_at < $1")
        .bind(cutoff)
        .execute(pool)
        .await?;
    Ok(deleted_sessions)
}

/// 周期性清理调度:以 refresh TTL 为保留期,每 24 小时执行一次。
pub async fn run_auth_session_cleanup_scheduler(
    config: &BackendRuntimeConfig,
) -> Result<(), BackendRuntimeError> {
    let pool = PgPoolOptions::new()
        .max_connections(2)
        .connect_lazy(&config.database_url)?;
    let retention = Duration::days(config.auth_refresh_ttl_days);
    let mut interval = tokio::time::interval(std::time::Duration::from_secs(24 * 60 * 60));
    loop {
        interval.tick().await;
        cleanup_expired_auth_sessions(&pool, retention).await?;
    }
}

#[cfg(test)]
mod tests {
    use chrono::{Duration, Utc};
    use sqlx::PgPool;
    use uuid::Uuid;

    use super::cleanup_expired_auth_sessions;

    async fn test_pool() -> Option<PgPool> {
        let url = std::env::var("BLACKBOX_TEST_DATABASE_URL")
            .unwrap_or_else(|_| "postgres://blackbox:blackbox@localhost:5432/blackbox".to_owned());
        let pool = match sqlx::postgres::PgPoolOptions::new()
            .max_connections(4)
            .connect(&url)
            .await
        {
            Ok(pool) => pool,
            Err(err) => {
                eprintln!("skipping auth cleanup db test: postgres unreachable: {err}");
                return None;
            }
        };
        if let Err(err) = sqlx::query("SELECT 1").execute(&pool).await {
            eprintln!("skipping auth cleanup db test: probe query failed: {err}");
            return None;
        }
        Some(pool)
    }

    #[tokio::test]
    async fn cleanup_deletes_expired_sessions_and_keeps_fresh_ones() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let user_id = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO users (id, email, password_hash, username, timezone, status, role) \
             VALUES ($1, $2, 'x', 'auth-cleanup-test', 'Asia/Shanghai', 'active', 'user')",
        )
        .bind(user_id)
        .bind(format!("auth-cleanup-test-{user_id}@example.com"))
        .execute(&pool)
        .await
        .expect("test user should insert");

        let now = Utc::now();
        let expired_session = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO auth_sessions (id, user_id, created_at, last_seen_at, expires_at) \
             VALUES ($1, $2, $3, $3, $4)",
        )
        .bind(expired_session)
        .bind(user_id)
        .bind(now - Duration::days(30))
        .bind(now - Duration::days(10))
        .execute(&pool)
        .await
        .expect("expired session should insert");
        sqlx::query(
            "INSERT INTO auth_refresh_tokens (jti, session_id, token_hash, issued_at, expires_at) \
             VALUES ($1, $2, 'hash', $3, $4)",
        )
        .bind(Uuid::new_v4())
        .bind(expired_session)
        .bind(now - Duration::days(30))
        .bind(now - Duration::days(10))
        .execute(&pool)
        .await
        .expect("expired token should insert");

        let fresh_session = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO auth_sessions (id, user_id, created_at, last_seen_at, expires_at) \
             VALUES ($1, $2, $3, $3, $4)",
        )
        .bind(fresh_session)
        .bind(user_id)
        .bind(now - Duration::days(1))
        .bind(now + Duration::days(6))
        .execute(&pool)
        .await
        .expect("fresh session should insert");

        let deleted = cleanup_expired_auth_sessions(&pool, Duration::days(7))
            .await
            .expect("cleanup should succeed");
        assert!(deleted >= 1, "cleanup should delete the expired session");

        let expired_left: i64 =
            sqlx::query_scalar("SELECT COUNT(*) FROM auth_sessions WHERE id = $1")
                .bind(expired_session)
                .fetch_one(&pool)
                .await
                .expect("count should read");
        let tokens_left: i64 =
            sqlx::query_scalar("SELECT COUNT(*) FROM auth_refresh_tokens WHERE session_id = $1")
                .bind(expired_session)
                .fetch_one(&pool)
                .await
                .expect("count should read");
        let fresh_left: i64 =
            sqlx::query_scalar("SELECT COUNT(*) FROM auth_sessions WHERE id = $1")
                .bind(fresh_session)
                .fetch_one(&pool)
                .await
                .expect("count should read");
        assert_eq!(expired_left, 0, "expired session should be deleted");
        assert_eq!(tokens_left, 0, "tokens should cascade with the session");
        assert_eq!(fresh_left, 1, "fresh session should be kept");

        sqlx::query("DELETE FROM users WHERE id = $1")
            .bind(user_id)
            .execute(&pool)
            .await
            .expect("user cleanup should succeed");
    }
}
