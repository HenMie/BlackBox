//! Real handler + PostgreSQL + HTTP provider integration. The provider is gated
//! so that receiving a first delta proves the entire path does not buffer it.
use super::*;
use crate::public_api::{
    middleware::load_user_by_id,
    structured_messages::{MessagePart, RunCreateRequest, create_run},
};
use crate::{
    app::AppState,
    backend_runtime::{BackendRuntimeConfig, build_live_backend_runtime_service},
};
use axum::{
    Json, Router,
    body::Body,
    extract::{Path, State},
    http::HeaderMap,
    response::Response,
    routing::post,
};
use futures_util::{StreamExt, TryStreamExt};
use std::{
    convert::Infallible,
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    },
    time::Duration,
};
use tokio::sync::{Mutex, oneshot};

const TEST_KEY: &str = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=";

#[derive(Clone)]
struct Upstream {
    requests: Arc<AtomicUsize>,
    release: Arc<Mutex<Option<oneshot::Receiver<String>>>>,
}

async fn upstream(State(state): State<Upstream>, Json(body): Json<Value>) -> Response {
    assert_eq!(body["stream"], true);
    state.requests.fetch_add(1, Ordering::SeqCst);
    let release = state
        .release
        .lock()
        .await
        .take()
        .expect("only one paid invocation is allowed");
    let first = format!(
        "data: {}\n\n",
        json!({"choices":[{"index":0,"delta":{"content":"第一段👋"},"finish_reason":null}]})
    );
    let stream = futures_util::stream::once(async move { Ok::<_, Infallible>(first) }).chain(
        futures_util::stream::once(async move { Ok::<_, Infallible>(release.await.unwrap()) }),
    );
    Response::builder()
        .header("content-type", "text/event-stream")
        .body(Body::from_stream(stream))
        .unwrap()
}

struct ApiFixture {
    pool: PgPool,
    identity: RunIdentity,
    state: AppState,
    preset: Uuid,
    requests: Arc<AtomicUsize>,
    release: Option<oneshot::Sender<String>>,
    server: tokio::task::JoinHandle<()>,
}

impl ApiFixture {
    async fn new() -> Self {
        Self::with_key(TEST_KEY).await
    }

    async fn with_key(encryption_key: &str) -> Self {
        let (pool, identity, journal) = fixture().await;
        close_owner(journal).await;
        sqlx::query("DELETE FROM idempotency_records WHERE user_id=$1")
            .bind(identity.user_id)
            .execute(&pool)
            .await
            .unwrap();
        sqlx::query("DELETE FROM chat_messages WHERE conversation_id=$1")
            .bind(identity.conversation_id)
            .execute(&pool)
            .await
            .unwrap();
        let requests = Arc::new(AtomicUsize::new(0));
        let (release, receiver) = oneshot::channel();
        let app = Router::new()
            .route("/{*path}", post(upstream))
            .with_state(Upstream {
                requests: requests.clone(),
                release: Arc::new(Mutex::new(Some(receiver))),
            });
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let base_url = format!("http://{}/v1", listener.local_addr().unwrap());
        let server = tokio::spawn(async move {
            axum::serve(listener, app).await.unwrap();
        });
        let preset = Uuid::new_v4();
        let encrypted =
            blackbox_auth::encrypt_api_key("integration-test-key", encryption_key).unwrap();
        sqlx::query("INSERT INTO model_presets(id,name,provider,base_url,encrypted_key,model_name,is_valid,max_output_tokens) VALUES($1,'stream-test','openai',$2,$3,'test-model',TRUE,512)")
            .bind(preset).bind(base_url).bind(encrypted).execute(&pool).await.unwrap();
        sqlx::query("UPDATE conversations SET model_preset_id=$2,max_tokens=512 WHERE id=$1")
            .bind(identity.conversation_id)
            .bind(preset)
            .execute(&pool)
            .await
            .unwrap();
        let config = BackendRuntimeConfig {
            database_url: std::env::var(DATABASE_ENV).unwrap(),
            storage_path: "./storage".into(),
            cors_origins: vec![],
            max_upload_size_mb: 10,
            export_queue_name: "test-export".into(),
            backup_queue_name: "test-backup".into(),
            restore_queue_name: "test-restore".into(),
            moments_queue_name: "test-moments".into(),
            moments_dead_letter_queue_name: "test-moments-dead".into(),
            diary_queue_name: "test-diary".into(),
            diary_dead_letter_queue_name: "test-diary-dead".into(),
            error_log_cleanup_queue_name: "test-cleanup".into(),
            error_log_cleanup_dead_letter_queue_name: "test-cleanup-dead".into(),
            redis_url: "redis://127.0.0.1:1".into(),
            encryption_key_b64: encryption_key.into(),
            openai_compat_litellm_enabled: false,
            provider_validation_public_https_only: true,
            auth_secret_key: "integration-test-only".into(),
            auth_access_ttl_minutes: 1,
            auth_refresh_ttl_days: 1,
            bcrypt_cost: 4,
        };
        let mut state = AppState::test_stub();
        state.db_pool = Some(pool.clone());
        state.backend_runtime = Some(Arc::new(
            build_live_backend_runtime_service(&config).unwrap(),
        ));
        Self {
            pool,
            identity,
            state,
            preset,
            requests,
            release: Some(release),
            server,
        }
    }

    async fn run(&self) -> Result<Response, ApiError> {
        let mut headers = HeaderMap::new();
        headers.insert("Idempotency-Key", self.identity.key.parse().unwrap());
        let user = load_user_by_id(&self.pool, self.identity.user_id)
            .await
            .unwrap()
            .unwrap();
        create_run(
            Path(self.identity.conversation_id),
            State(self.state.clone()),
            user,
            headers,
            Json(RunCreateRequest {
                parent_id: None,
                user_message_id: self.identity.user_message_id,
                assistant_message_id: self.identity.assistant_message_id,
                parts: vec![MessagePart::Text {
                    text: "hello".into(),
                }],
                model_preset_id: None,
                prompt_template_id: None,
            }),
        )
        .await
    }

    async fn wait_terminal(&self) {
        loop {
            let status: String = sqlx::query_scalar(
                "SELECT status FROM chat_run_records WHERE assistant_message_id=$1",
            )
            .bind(self.identity.assistant_message_id)
            .fetch_one(&self.pool)
            .await
            .unwrap();
            if status != "running" {
                return;
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    }

    async fn finish(self) {
        self.server.abort();
        let user_id = self.identity.user_id;
        sqlx::query("DELETE FROM users WHERE id=$1")
            .bind(user_id)
            .execute(&self.pool)
            .await
            .unwrap();
        sqlx::query("DELETE FROM model_presets WHERE id=$1")
            .bind(self.preset)
            .execute(&self.pool)
            .await
            .unwrap();
        self.pool.close().await;
    }
}

async fn first_delta(
    response: Response,
) -> (
    String,
    impl futures_util::Stream<Item = Result<axum::body::Bytes, axum::Error>> + Unpin,
) {
    let mut body = response.into_body().into_data_stream();
    let mut seen = String::new();
    while let Some(frame) = body.next().await {
        seen.push_str(std::str::from_utf8(&frame.unwrap()).unwrap());
        if seen.contains("第一段👋") {
            return (seen, body);
        }
    }
    panic!("stream ended before its first delta: {seen}");
}

fn successful_tail() -> String {
    format!(
        "data: {}\n\ndata: {}\n\ndata: [DONE]\n\n",
        json!({"choices":[{"index":0,"delta":{"content":"第二段"},"finish_reason":"stop"}]}),
        json!({"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":5,"total_tokens":15}})
    )
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn api_streams_before_completion_and_replays_once_after_disconnect() {
    tokio::time::timeout(Duration::from_secs(60), async {
        let mut fixture = ApiFixture::new().await;
        let (prefix, body) = first_delta(fixture.run().await.unwrap()).await;
        assert!(!prefix.contains("event: done"));
        let error = fixture.run().await.unwrap_err();
        assert_eq!(error.code, Some("run_in_progress"));
        assert_eq!(fixture.requests.load(Ordering::SeqCst), 1);
        drop(body);
        fixture
            .release
            .take()
            .unwrap()
            .send(successful_tail())
            .unwrap();
        fixture.wait_terminal().await;
        assert_eq!(
            message(&fixture.pool, &fixture.identity).await,
            ("complete".into(), "第一段👋第二段".into())
        );
        let replay = axum::body::to_bytes(fixture.run().await.unwrap().into_body(), usize::MAX)
            .await
            .unwrap();
        let replay = std::str::from_utf8(&replay).unwrap();
        assert!(replay.starts_with(&prefix));
        assert_eq!(replay.matches("event: content_chunk").count(), 2);
        assert_eq!(replay.matches("event: done").count(), 1);
        assert_eq!(fixture.requests.load(Ordering::SeqCst), 1);
        let count: i64 =
            sqlx::query_scalar("SELECT count(*) FROM token_usage_ledger WHERE user_id=$1")
                .bind(fixture.identity.user_id)
                .fetch_one(&fixture.pool)
                .await
                .unwrap();
        assert_eq!(count, 1);
        fixture.finish().await;
    })
    .await
    .expect("API streaming test must finish within 60s");
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn api_preserves_partial_text_on_provider_eof() {
    tokio::time::timeout(Duration::from_secs(60), async {
        let mut fixture = ApiFixture::new().await;
        let (_, body) = first_delta(fixture.run().await.unwrap()).await;
        fixture.release.take().unwrap().send(String::new()).unwrap();
        let rest = body.try_collect::<Vec<_>>().await.unwrap();
        let rest = rest
            .into_iter()
            .flat_map(|bytes| bytes.to_vec())
            .collect::<Vec<_>>();
        let rest = std::str::from_utf8(&rest).unwrap();
        assert!(rest.contains("event: error"));
        assert!(rest.contains("\"finishReason\":\"error\""));
        assert_eq!(
            message(&fixture.pool, &fixture.identity).await,
            ("error".into(), "第一段👋".into())
        );
        let count: i64 =
            sqlx::query_scalar("SELECT count(*) FROM token_usage_ledger WHERE user_id=$1")
                .bind(fixture.identity.user_id)
                .fetch_one(&fixture.pool)
                .await
                .unwrap();
        assert_eq!(count, 0);
        fixture.finish().await;
    })
    .await
    .expect("API error test must finish within 60s");
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn api_cancel_stops_a_live_run_and_preserves_visible_text() {
    tokio::time::timeout(Duration::from_secs(60), async {
        let fixture = ApiFixture::new().await;
        let (_, body) = first_delta(fixture.run().await.unwrap()).await;
        let user = load_user_by_id(&fixture.pool, fixture.identity.user_id)
            .await
            .unwrap()
            .unwrap();
        let (_, Json(cancelled)) = cancel_run(
            Path((
                fixture.identity.conversation_id,
                fixture.identity.assistant_message_id,
            )),
            State(fixture.state.clone()),
            user,
        )
        .await
        .unwrap();
        assert_eq!(cancelled.status, "cancel_requested");
        let rest = body.try_collect::<Vec<_>>().await.unwrap();
        let rest = rest
            .into_iter()
            .flat_map(|bytes| bytes.to_vec())
            .collect::<Vec<_>>();
        assert!(
            std::str::from_utf8(&rest)
                .unwrap()
                .contains("\"finishReason\":\"cancelled\"")
        );
        assert_eq!(
            message(&fixture.pool, &fixture.identity).await,
            ("cancelled".into(), "第一段👋".into())
        );
        assert_eq!(fixture.requests.load(Ordering::SeqCst), 1);
        fixture.finish().await;
    })
    .await
    .expect("API cancellation test must finish within 60s");
}

/// This lane uses a configured real provider. Missing credentials are a failure,
/// never a skipped or simulated provider result.
#[tokio::test]
#[ignore = "requires an isolated database with an explicitly selected real provider preset"]
async fn real_provider_streams_through_api_and_persists_identical_text() {
    tokio::time::timeout(Duration::from_secs(60), async {
        let key = std::env::var("BLACKBOX_REAL_ENCRYPTION_KEY").expect("real provider encryption key required");
        let preset = Uuid::parse_str(&std::env::var("BLACKBOX_REAL_PRESET_ID").expect("real preset required")).unwrap();
        let fixture = ApiFixture::with_key(&key).await;
        sqlx::query("UPDATE conversations SET model_preset_id=$2,max_tokens=2048 WHERE id=$1")
            .bind(fixture.identity.conversation_id).bind(preset).execute(&fixture.pool).await.unwrap();
        let started = std::time::Instant::now();
        eprintln!("real-provider {} request started at {}", fixture.identity.conversation_id, chrono::Utc::now());
        let mut headers = HeaderMap::new();
        headers.insert("Idempotency-Key", fixture.identity.key.parse().unwrap());
        let body = RunCreateRequest {
            parent_id:None, user_message_id:fixture.identity.user_message_id, assistant_message_id:fixture.identity.assistant_message_id,
            parts:vec![MessagePart::Text { text:"请用中文写一篇约350字的短文，描写雨后庭院，包含小标题和三个段落。直接开始正文。".into() }],
            model_preset_id:None, prompt_template_id:None,
        };
        let body_json = serde_json::to_value(&body).unwrap();
        let user = load_user_by_id(&fixture.pool, fixture.identity.user_id).await.unwrap().unwrap();
        let response = create_run(Path(fixture.identity.conversation_id), State(fixture.state.clone()), user.clone(), headers.clone(), Json(body)).await.unwrap();
        let mut stream = response.into_body().into_data_stream();
        let mut transcript = String::new();
        let mut content = String::new();
        let mut deltas = 0;
        let mut first_ms = None;
        let mut done_seen = false;
        while let Some(frame) = stream.next().await {
            let frame = String::from_utf8(frame.unwrap().to_vec()).unwrap();
            let envelope = frame_envelope(&frame).unwrap();
            match envelope["type"].as_str().unwrap() {
                "content_chunk" => {
                    if first_ms.is_none() {
                        first_ms = Some(started.elapsed().as_millis());
                        eprintln!("real-provider {} first downstream text at {} ({} ms)", fixture.identity.conversation_id, chrono::Utc::now(), first_ms.unwrap());
                    }
                    assert!(!done_seen);
                    deltas += 1;
                    content.push_str(envelope["data"]["content"].as_str().unwrap());
                }
                "error" => panic!("real provider failed: {}", envelope["data"]["error"]),
                "done" => { assert_eq!(envelope["data"]["status"], "complete"); done_seen = true; }
                _ => {}
            }
            transcript.push_str(&frame);
        }
        let total_ms = started.elapsed().as_millis();
        assert!(done_seen);
        assert!(deltas > 1, "long reply must demonstrate multiple updates");
        assert!(first_ms.unwrap() < total_ms);
        assert_eq!(message(&fixture.pool, &fixture.identity).await, ("complete".into(), content));
        let replay = create_run(Path(fixture.identity.conversation_id), State(fixture.state.clone()), user, headers,
            Json(serde_json::from_value(body_json).unwrap())).await.unwrap();
        let replay = axum::body::to_bytes(replay.into_body(), usize::MAX).await.unwrap();
        assert_eq!(std::str::from_utf8(&replay).unwrap(), transcript);
        let usages: i64 = sqlx::query_scalar("SELECT count(*) FROM token_usage_ledger WHERE user_id=$1")
            .bind(fixture.identity.user_id).fetch_one(&fixture.pool).await.unwrap();
        assert!(usages <= 1);
        eprintln!("real-provider acceptance: first_ms={}, complete_ms={total_ms}, deltas={deltas}, usage_rows={usages}", first_ms.unwrap());
        fixture.finish().await;
    }).await.expect("real provider acceptance must finish within 60s");
}

struct ObservedMemory {
    retained: std::sync::Mutex<Vec<Value>>,
    fail_retain: bool,
}

#[async_trait::async_trait]
impl crate::hindsight::HindsightPort for ObservedMemory {
    async fn health_ready(&self) -> Result<Value, crate::hindsight::HindsightError> {
        Ok(json!({}))
    }
    async fn bank_request(
        &self,
        method: reqwest::Method,
        _bank_id: &str,
        path: &[&str],
        _query: &[(String, String)],
        body: Option<Value>,
    ) -> Result<Value, crate::hindsight::HindsightError> {
        match (method.as_str(), path) {
            ("PUT", []) | ("GET", ["mental-models", _]) => Ok(json!({})),
            ("POST", ["memories", "recall"]) => Ok(json!({"results":[]})),
            ("POST", ["memories"]) => {
                let body = body.unwrap();
                self.retained.lock().unwrap().push(body.clone());
                if self.fail_retain {
                    return Err(crate::hindsight::HindsightError::Http {
                        status: StatusCode::SERVICE_UNAVAILABLE,
                        detail: "test failure".into(),
                    });
                }
                Ok(json!({"operation_id":body["operation_id"]}))
            }
            unexpected => panic!("unexpected memory request: {unexpected:?}"),
        }
    }
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn memory_writeback_runs_once_and_failure_does_not_discard_completed_reply() {
    tokio::time::timeout(Duration::from_secs(60), async {
        for fail_retain in [false, true] {
            let mut fixture = ApiFixture::new().await;
            sqlx::query("UPDATE ai_characters SET memory_enabled=TRUE WHERE user_id=$1")
                .bind(fixture.identity.user_id)
                .execute(&fixture.pool)
                .await
                .unwrap();
            let memory = Arc::new(ObservedMemory {
                retained: std::sync::Mutex::new(Vec::new()),
                fail_retain,
            });
            fixture.state.hindsight = memory.clone();
            let (_, body) = first_delta(fixture.run().await.unwrap()).await;
            drop(body);
            fixture
                .release
                .take()
                .unwrap()
                .send(successful_tail())
                .unwrap();
            fixture.wait_terminal().await;
            let replay = axum::body::to_bytes(fixture.run().await.unwrap().into_body(), usize::MAX)
                .await
                .unwrap();
            assert_eq!(
                message(&fixture.pool, &fixture.identity).await,
                ("complete".into(), "第一段👋第二段".into())
            );
            let saved: Value = sqlx::query_scalar("SELECT metadata FROM chat_messages WHERE id=$1")
                .bind(fixture.identity.assistant_message_id)
                .fetch_one(&fixture.pool)
                .await
                .unwrap();
            assert_eq!(
                saved["memory_retain"]["status"],
                if fail_retain { "failed" } else { "processing" }
            );
            assert!(
                std::str::from_utf8(&replay)
                    .unwrap()
                    .contains("event: memory_retain")
            );
            let requests = memory.retained.lock().unwrap().clone();
            assert_eq!(requests.len(), 1);
            let retained_content: Value =
                serde_json::from_str(requests[0]["items"][0]["content"].as_str().unwrap()).unwrap();
            assert_eq!(retained_content["messages"][1]["content"], "第一段👋第二段");
            fixture.finish().await;
        }
    })
    .await
    .expect("memory integration test must finish within 60s");
}

mod proxy;
