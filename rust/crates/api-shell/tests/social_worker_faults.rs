//! Process and wire faults against an explicitly isolated, migrated database.
use axum::{
    Json, Router, body::Body, extract::State, http::StatusCode, response::Response, routing::post,
};
use blackbox_api_shell::social_tasks::{self, SocialTaskKind, SocialTaskStatus, SubmitSocialTask};
use chrono::Utc;
use futures_util::{FutureExt, StreamExt};
use redis::AsyncCommands;
use serde_json::{Value, json};
use sqlx::PgPool;
use std::{
    convert::Infallible,
    panic::AssertUnwindSafe,
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    },
    time::Duration,
};
use tokio::{
    process::{Child, Command},
    sync::Notify,
};
use uuid::Uuid;

const KEY: &str = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=";

#[derive(Clone, Copy)]
enum WireFault {
    BadGateway,
    Truncated,
    StreamError,
    Gated,
    Complete,
}

#[derive(Clone)]
struct Upstream {
    fault: WireFault,
    calls: Arc<AtomicUsize>,
    received: Arc<Notify>,
    release: Arc<Notify>,
}

fn delta() -> String {
    format!(
        "data: {}\n\n",
        json!({"choices":[{"index":0,"delta":{"content":"fault-test result"},"finish_reason":null}]})
    )
}

fn finish() -> String {
    format!(
        "data: {}\n\ndata: [DONE]\n\n",
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":20,"completion_tokens":7,"total_tokens":27}})
    )
}

async fn handle_upstream(State(state): State<Upstream>, Json(body): Json<Value>) -> Response {
    assert_eq!(body["stream"], true);
    state.calls.fetch_add(1, Ordering::SeqCst);
    state.received.notify_one();
    if matches!(state.fault, WireFault::BadGateway) {
        return Response::builder()
            .status(StatusCode::BAD_GATEWAY)
            .body(Body::from("upstream unavailable"))
            .unwrap();
    }
    let response = match state.fault {
        WireFault::Gated => {
            let stream = futures_util::stream::once(async { Ok::<_, Infallible>(delta()) }).chain(
                futures_util::stream::once(async move {
                    state.release.notified().await;
                    Ok::<_, Infallible>(finish())
                }),
            );
            Body::from_stream(stream)
        }
        WireFault::Truncated => Body::from(delta()),
        WireFault::StreamError => Body::from(format!(
            "{}data: {}\n\n",
            delta(),
            json!({"error":{"message":"injected wire error"}})
        )),
        WireFault::Complete => Body::from(delta() + &finish()),
        WireFault::BadGateway => unreachable!(),
    };
    Response::builder()
        .header("content-type", "text/event-stream")
        .body(response)
        .unwrap()
}

struct Fixture {
    pool: PgPool,
    database: String,
    redis_url: String,
    queue: String,
    user: Uuid,
    preset: Uuid,
    task: Uuid,
    upstream: Upstream,
    server: tokio::task::JoinHandle<()>,
    commit_trigger: String,
}

impl Fixture {
    async fn new(fault: WireFault) -> Self {
        let database = std::env::var("BLACKBOX_SOCIAL_TEST_DATABASE_URL")
            .expect("isolated migrated PostgreSQL required");
        let redis_url =
            std::env::var("BLACKBOX_SOCIAL_TEST_REDIS_URL").expect("isolated Redis required");
        let pool = PgPool::connect(&database).await.unwrap();
        let user = Uuid::new_v4();
        let character = Uuid::new_v4();
        let preset = Uuid::new_v4();
        let upstream = Upstream {
            fault,
            calls: Default::default(),
            received: Default::default(),
            release: Default::default(),
        };
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let base_url = format!("http://{}/v1", listener.local_addr().unwrap());
        let router = Router::new()
            .route("/{*path}", post(handle_upstream))
            .with_state(upstream.clone());
        let mut tx = pool.begin().await.unwrap();
        sqlx::query("INSERT INTO users(id,email,password_hash,username,timezone,status) VALUES($1,$2,'test-only','wire-test','UTC','active')")
            .bind(user).bind(format!("social-wire-{user}@example.invalid")).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO ai_characters(id,user_id,name,is_default,memory_enabled,diary_enabled,moment_enabled) VALUES($1,$2,'wire-test',FALSE,FALSE,FALSE,FALSE)")
            .bind(character).bind(user).execute(tx.as_mut()).await.unwrap();
        let encrypted = blackbox_auth::encrypt_api_key("test-only", KEY).unwrap();
        sqlx::query("INSERT INTO model_presets(id,name,provider,base_url,encrypted_key,model_name,is_valid,max_output_tokens) VALUES($1,'wire-test','openai',$2,$3,'test-model',TRUE,512)")
            .bind(preset).bind(base_url).bind(encrypted).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO user_model_profiles(id,user_id,task_type,model_preset_id,max_tokens) VALUES($1,$2,'moment',$3,512)")
            .bind(Uuid::new_v4()).bind(user).bind(preset).execute(tx.as_mut()).await.unwrap();
        let task = social_tasks::submit_task(
            &mut tx,
            &SubmitSocialTask {
                user_id: user,
                character_id: character,
                kind: SocialTaskKind::Moment,
                business_key: format!("manual:{user}"),
                target_date: None,
                source_interaction_id: None,
                input: json!({"character_id":character,"trigger_type":"manual"}),
            },
            &user.to_string(),
            Utc::now(),
        )
        .await
        .unwrap()
        .id;
        tx.commit().await.unwrap();
        let server = tokio::spawn(async move {
            axum::serve(listener, router).await.unwrap();
        });
        Self {
            pool,
            database,
            redis_url,
            queue: format!("social-wire-{user}"),
            user,
            preset,
            task,
            upstream,
            server,
            commit_trigger: format!("social_fault_{}", user.simple()),
        }
    }

    fn worker(&self) -> Child {
        self.worker_with_redis(&self.redis_url)
    }

    fn worker_with_redis(&self, redis_url: &str) -> Child {
        Command::new(env!("CARGO_BIN_EXE_blackbox-worker"))
            .env("DATABASE_URL", &self.database)
            .env("REDIS_URL", redis_url)
            .env("SECRET_KEY", "isolated-worker-test-signing-key")
            .env("ENCRYPTION_KEY", KEY)
            .env("STORAGE_PATH", std::env::temp_dir().join(&self.queue))
            .env("BLACKBOX_WORKER_KIND", "moments")
            .env("RUST_MOMENTS_QUEUE_NAME", &self.queue)
            .env("RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS", "1")
            .kill_on_drop(true)
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::piped())
            .spawn()
            .unwrap()
    }

    async fn run_worker(&self, success: bool) {
        let output =
            tokio::time::timeout(Duration::from_secs(60), self.worker().wait_with_output())
                .await
                .expect("worker must finish within 60s")
                .unwrap();
        assert_eq!(
            output.status.success(),
            success,
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
    }

    async fn expire_claim(&self) {
        sqlx::query("UPDATE social_generation_tasks SET lease_expires_at=NOW()-INTERVAL '1 second' WHERE job_id=$1")
            .bind(self.task).execute(&self.pool).await.unwrap();
    }

    async fn assert_uncertain_once(&self) {
        let task = social_tasks::get_task(&self.pool, self.user, self.task)
            .await
            .unwrap();
        assert_eq!(task.status, SocialTaskStatus::Uncertain);
        assert!(!task.retryable);
        assert!(task.result_id.is_none());
        assert_eq!(task.error_code.as_deref(), Some("provider_result_unknown"));
        assert_eq!(self.upstream.calls.load(Ordering::SeqCst), 1);
        let counts:(i64,i64,i64,i64) = sqlx::query_as("SELECT (SELECT count(*) FROM ai_moments WHERE user_id=$1),(SELECT count(*) FROM token_usage_ledger WHERE user_id=$1),(SELECT count(*) FROM social_memory_jobs WHERE user_id=$1),(SELECT count(*) FROM bark_notification_deliveries WHERE user_id=$1)")
            .bind(self.user).fetch_one(&self.pool).await.unwrap();
        assert_eq!(counts, (0, 0, 0, 0));
        let outcome: String =
            sqlx::query_scalar("SELECT outcome FROM social_generation_attempts WHERE job_id=$1")
                .bind(self.task)
                .fetch_one(&self.pool)
                .await
                .unwrap();
        assert_eq!(outcome, "uncertain");
    }

    async fn reject_commit(&self) {
        // The deferred constraint fires at COMMIT, after content/usage/task writes ran.
        let name = &self.commit_trigger;
        sqlx::raw_sql(&format!("CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.user_id = '{}'::uuid THEN RAISE EXCEPTION 'injected social commit failure'; END IF; RETURN NEW; END $$; CREATE CONSTRAINT TRIGGER {name} AFTER INSERT ON token_usage_ledger DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION {name}();",self.user))
            .execute(&self.pool).await.unwrap();
    }

    async fn cleanup(self) {
        self.server.abort();
        let _ = self.server.await;
        sqlx::raw_sql(&format!(
            "DROP TRIGGER IF EXISTS {0} ON token_usage_ledger; DROP FUNCTION IF EXISTS {0}();",
            self.commit_trigger
        ))
        .execute(&self.pool)
        .await
        .unwrap();
        sqlx::query("DELETE FROM users WHERE id=$1")
            .bind(self.user)
            .execute(&self.pool)
            .await
            .unwrap();
        sqlx::query("DELETE FROM model_presets WHERE id=$1")
            .bind(self.preset)
            .execute(&self.pool)
            .await
            .unwrap();
        let mut redis = redis::Client::open(self.redis_url)
            .unwrap()
            .get_multiplexed_async_connection()
            .await
            .unwrap();
        let _: i64 = redis.del(format!("{}:tasks-v1", self.queue)).await.unwrap();
        self.pool.close().await;
    }
}

#[tokio::test]
#[ignore = "requires isolated migrated PostgreSQL and Redis; run serially"]
async fn wire_failures_are_uncertain_and_never_reinvoke_provider() {
    for fault in [
        WireFault::BadGateway,
        WireFault::Truncated,
        WireFault::StreamError,
    ] {
        let fixture = Fixture::new(fault).await;
        let result = AssertUnwindSafe(async {
            fixture.run_worker(true).await;
            fixture.assert_uncertain_once().await;
            fixture.run_worker(true).await;
            fixture.assert_uncertain_once().await;
        })
        .catch_unwind()
        .await;
        fixture.cleanup().await;
        if let Err(error) = result {
            std::panic::resume_unwind(error);
        }
    }
}

#[tokio::test]
#[ignore = "requires isolated migrated PostgreSQL and Redis; run serially"]
async fn database_commit_failure_rolls_back_content_usage_and_result_before_recovery() {
    let fixture = Fixture::new(WireFault::Complete).await;
    let result = AssertUnwindSafe(async {
        fixture.reject_commit().await;
        fixture.run_worker(false).await;
        let task = social_tasks::get_task(&fixture.pool, fixture.user, fixture.task)
            .await
            .unwrap();
        assert_eq!(task.status, SocialTaskStatus::Running);
        fixture.expire_claim().await;
        fixture.run_worker(true).await;
        fixture.assert_uncertain_once().await;
    })
    .catch_unwind()
    .await;
    fixture.cleanup().await;
    if let Err(error) = result {
        std::panic::resume_unwind(error);
    }
}

#[tokio::test]
#[ignore = "requires isolated migrated PostgreSQL and Redis; run serially"]
async fn killed_worker_and_duplicate_notification_do_not_repeat_paid_request() {
    let fixture = Fixture::new(WireFault::Gated).await;
    let result = AssertUnwindSafe(async {
        let mut first = fixture.worker();
        tokio::time::timeout(
            Duration::from_secs(30),
            fixture.upstream.received.notified(),
        )
        .await
        .unwrap();
        let mut redis = redis::Client::open(fixture.redis_url.clone())
            .unwrap()
            .get_multiplexed_async_connection()
            .await
            .unwrap();
        let _: i64 = redis
            .lpush(
                format!("{}:tasks-v1", fixture.queue),
                fixture.task.to_string(),
            )
            .await
            .unwrap();
        fixture.run_worker(true).await;
        assert_eq!(fixture.upstream.calls.load(Ordering::SeqCst), 1);
        first.kill().await.unwrap();
        fixture.upstream.release.notify_one();
        fixture.expire_claim().await;
        fixture.run_worker(true).await;
        fixture.assert_uncertain_once().await;
    })
    .catch_unwind()
    .await;
    fixture.cleanup().await;
    if let Err(error) = result {
        std::panic::resume_unwind(error);
    }
}

#[tokio::test]
#[ignore = "requires isolated migrated PostgreSQL and Redis; run serially"]
async fn unavailable_redis_preserves_outbox_then_real_worker_completes_once() {
    let fixture = Fixture::new(WireFault::Complete).await;
    let result = AssertUnwindSafe(async {
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let unavailable = format!("redis://{}", listener.local_addr().unwrap());
        drop(listener);
        let output = tokio::time::timeout(Duration::from_secs(60), fixture.worker_with_redis(&unavailable).wait_with_output())
            .await.unwrap().unwrap();
        assert!(!output.status.success());
        assert_eq!(fixture.upstream.calls.load(Ordering::SeqCst), 0);
        let task = social_tasks::get_task(&fixture.pool, fixture.user, fixture.task).await.unwrap();
        assert_eq!(task.status, SocialTaskStatus::Queued);
        let error: String = sqlx::query_scalar("SELECT last_error FROM social_generation_outbox WHERE job_id=$1")
            .bind(fixture.task).fetch_one(&fixture.pool).await.unwrap();
        assert_eq!(error, "queue_unavailable");
        sqlx::query("UPDATE social_generation_outbox SET available_at=NOW() WHERE job_id=$1")
            .bind(fixture.task).execute(&fixture.pool).await.unwrap();
        fixture.run_worker(true).await;
        fixture.run_worker(true).await;
        let task = social_tasks::get_task(&fixture.pool, fixture.user, fixture.task).await.unwrap();
        assert_eq!(task.status, SocialTaskStatus::Completed);
        assert_eq!(fixture.upstream.calls.load(Ordering::SeqCst), 1);
        let counts: (i64, i64) = sqlx::query_as("SELECT (SELECT count(*) FROM ai_moments WHERE user_id=$1),(SELECT count(*) FROM token_usage_ledger WHERE user_id=$1)")
            .bind(fixture.user).fetch_one(&fixture.pool).await.unwrap();
        assert_eq!(counts, (1, 1));
    }).catch_unwind().await;
    fixture.cleanup().await;
    if let Err(error) = result {
        std::panic::resume_unwind(error);
    }
}

#[tokio::test]
#[ignore = "requires isolated migrated PostgreSQL and Redis; run serially"]
async fn provider_http_timeout_keeps_partial_text_out_of_saved_content() {
    let fixture = Fixture::new(WireFault::Gated).await;
    let result = AssertUnwindSafe(async {
        let resolver =
            blackbox_provider_gateway::SqlxTextRuntimeResolver::new(fixture.pool.clone());
        // Inject a short HTTP deadline to exercise the real adapter's timeout path.
        let client = reqwest::Client::builder()
            .timeout(Duration::from_millis(250))
            .build()
            .unwrap();
        let model = blackbox_api_shell::social_generation::GatewaySocialTextModel {
            pool: &fixture.pool,
            resolver: &resolver,
            client: &client,
            encryption_key: KEY,
            openai_compat_litellm_enabled: false,
        };
        let config = blackbox_api_shell::BackendRuntimeConfig {
            database_url: fixture.database.clone(),
            redis_url: fixture.redis_url.clone(),
            storage_path: std::env::temp_dir()
                .join(&fixture.queue)
                .to_str()
                .unwrap()
                .into(),
            cors_origins: vec![],
            max_upload_size_mb: 10,
            export_queue_name: "unused-export".into(),
            backup_queue_name: "unused-backup".into(),
            restore_queue_name: "unused-restore".into(),
            moments_queue_name: fixture.queue.clone(),
            moments_dead_letter_queue_name: "unused-moments-dead".into(),
            diary_queue_name: "unused-diary".into(),
            diary_dead_letter_queue_name: "unused-diary-dead".into(),
            error_log_cleanup_queue_name: "unused-cleanup".into(),
            error_log_cleanup_dead_letter_queue_name: "unused-cleanup-dead".into(),
            encryption_key_b64: KEY.into(),
            openai_compat_litellm_enabled: false,
            provider_validation_public_https_only: true,
            auth_secret_key: "isolated-test-only".into(),
            auth_access_ttl_minutes: 1,
            auth_refresh_ttl_days: 1,
            bcrypt_cost: 4,
        };
        let state = blackbox_api_shell::build_app_state_from_config(&config).unwrap();
        blackbox_api_shell::social_generation::execute_task(
            &state,
            &fixture.pool,
            &model,
            fixture.task,
            chrono::Duration::seconds(60),
        )
        .await
        .unwrap();
        fixture.assert_uncertain_once().await;
        fixture.upstream.release.notify_one();
        fixture.run_worker(true).await;
        fixture.assert_uncertain_once().await;
    })
    .catch_unwind()
    .await;
    fixture.cleanup().await;
    if let Err(error) = result {
        std::panic::resume_unwind(error);
    }
}
