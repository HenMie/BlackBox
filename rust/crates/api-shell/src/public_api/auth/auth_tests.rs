//! Postgres-backed integration tests for session & refresh-token revocation.
//! 依赖 dev 数据库(可用 BLACKBOX_TEST_DATABASE_URL 覆盖);连不上时打印原因并跳过。
//! 每个用例使用独立邮箱注册,结束后删除用户行(会话/token 经外键级联清理),
//! 因此可重复、可并行执行。

use axum::{Json, extract::State, http::StatusCode};
use blackbox_auth::{AuthTokenSettings, decode_token, refresh_token_hash};
use sqlx::PgPool;
use uuid::Uuid;

use super::*;
use crate::app::AppState;
use crate::public_api::middleware::AuthUser;

const TEST_SECRET: &str = "test-secret";
const TEST_PASSWORD: &str = "test-password-1";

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
            eprintln!("skipping auth db test: postgres unreachable: {err}");
            return None;
        }
    };
    if let Err(err) = sqlx::query("SELECT 1").execute(&pool).await {
        eprintln!("skipping auth db test: probe query failed: {err}");
        return None;
    }
    Some(pool)
}

fn state_with_pool(pool: PgPool) -> AppState {
    let mut state = AppState::test_stub();
    state.db_pool = Some(pool);
    state.auth_settings = Some(AuthTokenSettings::hs256(TEST_SECRET, 15, 7));
    state.bcrypt_cost = 4;
    state
}

async fn register_user(state: &AppState, tag: &str) -> (Uuid, String, TokenResponse) {
    let email = format!("auth-test-{tag}-{}@example.com", Uuid::new_v4());
    let (status, Json(tokens)) = register(
        State(state.clone()),
        Json(RegisterRequest {
            email: email.clone(),
            password: TEST_PASSWORD.to_owned(),
            username: "auth-test".to_owned(),
        }),
    )
    .await
    .expect("register should succeed");
    assert_eq!(status, StatusCode::CREATED);
    let claims = decode_token(
        &tokens.refresh_token,
        state.auth_settings.as_ref().expect("auth settings"),
    )
    .expect("refresh token should decode");
    let user_id = Uuid::parse_str(&claims.sub).expect("sub should be a uuid");
    (user_id, email, tokens)
}

async fn cleanup_user(pool: &PgPool, user_id: Uuid) {
    sqlx::query("DELETE FROM users WHERE id = $1")
        .bind(user_id)
        .execute(pool)
        .await
        .expect("user cleanup should succeed");
}

async fn refresh_tokens(
    state: &AppState,
    refresh_token: &str,
) -> Result<Json<TokenResponse>, ApiError> {
    refresh(
        State(state.clone()),
        Json(RefreshRequest {
            refresh_token: refresh_token.to_owned(),
        }),
    )
    .await
}

async fn single_session_id(pool: &PgPool, user_id: Uuid) -> Uuid {
    sqlx::query_scalar("SELECT id FROM auth_sessions WHERE user_id = $1")
        .bind(user_id)
        .fetch_one(pool)
        .await
        .expect("session should exist")
}

async fn session_revoked_at(pool: &PgPool, session_id: Uuid) -> Option<chrono::DateTime<Utc>> {
    sqlx::query_scalar("SELECT revoked_at FROM auth_sessions WHERE id = $1")
        .bind(session_id)
        .fetch_one(pool)
        .await
        .expect("session should exist")
}

#[tokio::test]
async fn register_creates_one_session_and_stores_only_token_hash() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, _, tokens) = register_user(&state, "register").await;

    let session_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM auth_sessions WHERE user_id = $1")
            .bind(user_id)
            .fetch_one(&pool)
            .await
            .expect("session count should read");
    assert_eq!(session_count, 1, "register should create one session");

    let token_hash: String = sqlx::query_scalar(
        "SELECT rt.token_hash FROM auth_refresh_tokens rt \
         JOIN auth_sessions s ON s.id = rt.session_id WHERE s.user_id = $1",
    )
    .bind(user_id)
    .fetch_one(&pool)
    .await
    .expect("refresh token row should exist");
    assert_ne!(
        token_hash, tokens.refresh_token,
        "plaintext token must never be stored"
    );
    assert_eq!(
        token_hash,
        refresh_token_hash(&tokens.refresh_token, TEST_SECRET),
        "stored value should be the keyed HMAC of the token"
    );

    cleanup_user(&pool, user_id).await;
}

#[tokio::test]
async fn refresh_rotates_old_token_and_new_token_keeps_working() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, _, tokens) = register_user(&state, "rotate").await;
    let old_claims = decode_token(
        &tokens.refresh_token,
        state.auth_settings.as_ref().expect("auth settings"),
    )
    .expect("refresh token should decode");

    let Json(rotated) = refresh_tokens(&state, &tokens.refresh_token)
        .await
        .expect("first refresh should succeed");
    assert_ne!(rotated.refresh_token, tokens.refresh_token);

    let used_at: Option<chrono::DateTime<Utc>> =
        sqlx::query_scalar("SELECT used_at FROM auth_refresh_tokens WHERE jti = $1")
            .bind(Uuid::parse_str(&old_claims.jti).expect("jti should be a uuid"))
            .fetch_one(&pool)
            .await
            .expect("old token row should exist");
    assert!(used_at.is_some(), "rotated token should be marked used");

    let _ = refresh_tokens(&state, &rotated.refresh_token)
        .await
        .expect("rotated refresh token should work");

    cleanup_user(&pool, user_id).await;
}

#[tokio::test]
async fn concurrent_refresh_allows_single_success_and_revokes_family() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, _, tokens) = register_user(&state, "concurrent").await;

    let (first, second) = tokio::join!(
        refresh_tokens(&state, &tokens.refresh_token),
        refresh_tokens(&state, &tokens.refresh_token),
    );
    let (successes, failures): (Vec<_>, Vec<_>) =
        [first, second].into_iter().partition(Result::is_ok);
    assert_eq!(successes.len(), 1, "exactly one refresh should succeed");
    assert_eq!(failures.len(), 1, "exactly one refresh should fail");
    let err = failures.into_iter().next().expect("one failure");
    let err = err.expect_err("failure side should be an error");
    assert_eq!(err.status, StatusCode::UNAUTHORIZED);
    assert_eq!(
        err.code,
        Some(AUTH_REFRESH_REPLAYED_CODE),
        "losing refresh should report replay"
    );

    let session_id = single_session_id(&pool, user_id).await;
    assert!(
        session_revoked_at(&pool, session_id).await.is_some(),
        "replay should revoke the session family"
    );

    cleanup_user(&pool, user_id).await;
}

#[tokio::test]
async fn replayed_refresh_token_returns_replayed_and_revokes_family() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, _, tokens) = register_user(&state, "replay").await;

    let _ = refresh_tokens(&state, &tokens.refresh_token)
        .await
        .expect("first refresh should succeed");
    let err = refresh_tokens(&state, &tokens.refresh_token)
        .await
        .expect_err("replayed token should fail");
    assert_eq!(err.status, StatusCode::UNAUTHORIZED);
    assert_eq!(err.code, Some(AUTH_REFRESH_REPLAYED_CODE));

    let session_id = single_session_id(&pool, user_id).await;
    assert!(
        session_revoked_at(&pool, session_id).await.is_some(),
        "replay should revoke the session family"
    );

    cleanup_user(&pool, user_id).await;
}

#[tokio::test]
async fn logout_then_refresh_returns_session_revoked() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, _, tokens) = register_user(&state, "logout").await;

    let status = logout(
        State(state.clone()),
        Json(RefreshRequest {
            refresh_token: tokens.refresh_token.clone(),
        }),
    )
    .await
    .expect("logout should succeed");
    assert_eq!(status, StatusCode::NO_CONTENT);

    let err = refresh_tokens(&state, &tokens.refresh_token)
        .await
        .expect_err("refresh after logout should fail");
    assert_eq!(err.status, StatusCode::UNAUTHORIZED);
    assert_eq!(err.code, Some(AUTH_SESSION_REVOKED_CODE));

    cleanup_user(&pool, user_id).await;
}

#[tokio::test]
async fn logout_all_revokes_every_session() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, email, first) = register_user(&state, "logout-all").await;
    let Json(second) = login(
        State(state.clone()),
        Json(LoginRequest {
            email: email.clone(),
            password: TEST_PASSWORD.to_owned(),
        }),
    )
    .await
    .expect("second login should succeed");

    let auth_user = AuthUser {
        id: user_id,
        email,
        username: "auth-test".to_owned(),
        timezone: DEFAULT_TIMEZONE.to_owned(),
        display_settings: serde_json::json!({}),
        status: "active".to_owned(),
        role: "user".to_owned(),
        last_online_at: None,
    };
    let status = logout_all(State(state.clone()), auth_user)
        .await
        .expect("logout_all should succeed");
    assert_eq!(status, StatusCode::NO_CONTENT);

    for token in [first.refresh_token, second.refresh_token] {
        let err = refresh_tokens(&state, &token)
            .await
            .expect_err("refresh after logout-all should fail");
        assert_eq!(err.status, StatusCode::UNAUTHORIZED);
        assert_eq!(err.code, Some(AUTH_SESSION_REVOKED_CODE));
    }

    cleanup_user(&pool, user_id).await;
}

#[tokio::test]
async fn password_reset_revocation_blocks_old_refresh_but_login_still_works() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, email, tokens) = register_user(&state, "pw-reset").await;

    // 与 admin 重置密码同事务的吊销(此处直接复用同一 helper)。
    let mut tx = pool.begin().await.expect("tx should begin");
    revoke_user_sessions(&mut tx, user_id, "password_reset")
        .await
        .expect("revoke should succeed");
    tx.commit().await.expect("tx should commit");

    let err = refresh_tokens(&state, &tokens.refresh_token)
        .await
        .expect_err("refresh after password reset should fail");
    assert_eq!(err.status, StatusCode::UNAUTHORIZED);
    assert_eq!(err.code, Some(AUTH_SESSION_REVOKED_CODE));

    let _ = login(
        State(state.clone()),
        Json(LoginRequest {
            email,
            password: TEST_PASSWORD.to_owned(),
        }),
    )
    .await
    .expect("login with existing password should still work");

    cleanup_user(&pool, user_id).await;
}

#[tokio::test]
async fn disabled_user_refresh_returns_account_disabled() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, _, tokens) = register_user(&state, "disabled").await;

    sqlx::query("UPDATE users SET status = 'disabled' WHERE id = $1")
        .bind(user_id)
        .execute(&pool)
        .await
        .expect("status update should succeed");

    let err = refresh_tokens(&state, &tokens.refresh_token)
        .await
        .expect_err("disabled user refresh should fail");
    assert_eq!(err.status, StatusCode::UNAUTHORIZED);
    assert_eq!(err.code, Some(AUTH_ACCOUNT_DISABLED_CODE));

    let session_id = single_session_id(&pool, user_id).await;
    let reason: Option<String> =
        sqlx::query_scalar("SELECT revoke_reason FROM auth_sessions WHERE id = $1")
            .bind(session_id)
            .fetch_one(&pool)
            .await
            .expect("session should exist");
    assert_eq!(reason.as_deref(), Some("account_disabled"));

    cleanup_user(&pool, user_id).await;
}

#[tokio::test]
async fn user_delete_cascades_session_and_token_rows() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, _, _) = register_user(&state, "delete").await;
    let session_id = single_session_id(&pool, user_id).await;

    sqlx::query("DELETE FROM users WHERE id = $1")
        .bind(user_id)
        .execute(&pool)
        .await
        .expect("user delete should succeed");

    let session_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM auth_sessions WHERE id = $1 OR user_id = $2")
            .bind(session_id)
            .bind(user_id)
            .fetch_one(&pool)
            .await
            .expect("session count should read");
    let token_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM auth_refresh_tokens WHERE session_id = $1")
            .bind(session_id)
            .fetch_one(&pool)
            .await
            .expect("token count should read");
    assert_eq!(session_count, 0, "user delete should cascade sessions");
    assert_eq!(token_count, 0, "session delete should cascade tokens");
}

#[test]
fn validate_change_password_rejects_short_empty_and_identical_passwords() {
    let empty_err = validate_change_password_request(&ChangePasswordRequest {
        current_password: String::new(),
        new_password: "new-password-1".to_owned(),
    })
    .expect_err("empty current password should fail");
    assert_eq!(empty_err.status, StatusCode::UNPROCESSABLE_ENTITY);

    let short_err = validate_change_password_request(&ChangePasswordRequest {
        current_password: TEST_PASSWORD.to_owned(),
        new_password: "short".to_owned(),
    })
    .expect_err("short new password should fail");
    assert_eq!(short_err.status, StatusCode::UNPROCESSABLE_ENTITY);

    let same_err = validate_change_password_request(&ChangePasswordRequest {
        current_password: TEST_PASSWORD.to_owned(),
        new_password: TEST_PASSWORD.to_owned(),
    })
    .expect_err("identical new password should fail");
    assert_eq!(same_err.status, StatusCode::UNPROCESSABLE_ENTITY);

    validate_change_password_request(&ChangePasswordRequest {
        current_password: TEST_PASSWORD.to_owned(),
        new_password: "brand-new-password-2".to_owned(),
    })
    .expect("valid change password request should pass");
}

#[tokio::test]
async fn change_password_verifies_current_revokes_prior_sessions_and_issues_fresh_tokens() {
    let Some(pool) = test_pool().await else {
        return;
    };
    let state = state_with_pool(pool.clone());
    let (user_id, email, original_tokens) = register_user(&state, "change-pw").await;
    let auth_user = AuthUser {
        id: user_id,
        email: email.clone(),
        username: "auth-test".to_owned(),
        timezone: DEFAULT_TIMEZONE.to_owned(),
        display_settings: serde_json::json!({}),
        status: "active".to_owned(),
        role: "user".to_owned(),
        last_online_at: None,
    };

    let wrong_err = change_password(
        State(state.clone()),
        auth_user.clone(),
        Json(ChangePasswordRequest {
            current_password: "wrong-password".to_owned(),
            new_password: "brand-new-password-2".to_owned(),
        }),
    )
    .await
    .expect_err("wrong current password should fail");
    assert_eq!(wrong_err.status, StatusCode::UNAUTHORIZED);
    assert_eq!(wrong_err.code, Some(INVALID_CURRENT_PASSWORD_CODE));

    let Json(fresh_tokens) = change_password(
        State(state.clone()),
        auth_user,
        Json(ChangePasswordRequest {
            current_password: TEST_PASSWORD.to_owned(),
            new_password: "brand-new-password-2".to_owned(),
        }),
    )
    .await
    .expect("change password should succeed");

    let old_refresh_err = refresh_tokens(&state, &original_tokens.refresh_token)
        .await
        .expect_err("prior refresh token must be revoked");
    assert_eq!(old_refresh_err.status, StatusCode::UNAUTHORIZED);

    let _ = refresh_tokens(&state, &fresh_tokens.refresh_token)
        .await
        .expect("fresh refresh token should succeed");

    let _ = login(
        State(state.clone()),
        Json(LoginRequest {
            email,
            password: "brand-new-password-2".to_owned(),
        }),
    )
    .await
    .expect("login with new password should succeed");

    cleanup_user(&pool, user_id).await;
}
