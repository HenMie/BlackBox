use super::*;
use crate::social_generation::{
    GeneratedSocialText, PreparedSocialModel, SocialTextModel, execute_task,
};
use std::sync::Arc;
use tokio::sync::Notify;

fn scheduler_time(value: &str) -> DateTime<Utc> {
    DateTime::parse_from_rfc3339(value)
        .unwrap()
        .with_timezone(&Utc)
}

struct RecallFixture(Value);

struct BarkFixture {
    calls: std::sync::atomic::AtomicUsize,
    outcome: std::sync::atomic::AtomicUsize,
}

#[async_trait]
impl crate::social_notifications::BarkDeliveryPort for BarkFixture {
    async fn deliver(
        &self,
        _: &str,
        _: &str,
        _: &str,
        _: Option<&str>,
    ) -> crate::social_notifications::DeliveryOutcome {
        use crate::social_notifications::DeliveryOutcome;
        use std::sync::atomic::Ordering;
        self.calls.fetch_add(1, Ordering::SeqCst);
        match self.outcome.load(Ordering::SeqCst) {
            0 => DeliveryOutcome::Accepted,
            1 => DeliveryOutcome::Rejected {
                code: "bark_rejected",
                message: "Bark rejected the notification",
            },
            _ => DeliveryOutcome::Unknown,
        }
    }
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn social_notification_content_transaction_deduplicates_workers_and_retries_only_delivery() {
    use crate::social_notifications as notifications;
    use std::sync::atomic::{AtomicUsize, Ordering};
    let (pool, mut request) = fixture().await;
    sqlx::query("UPDATE users SET bark_enabled=true,bark_url='https://push.example.com/test-key' WHERE id=$1").bind(request.user_id).execute(&pool).await.unwrap();
    request.kind = SocialTaskKind::Moment;
    request.target_date = None;
    request.input = json!({"character_id":request.character_id,"trigger_type":"scheduled"});
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    let task = submit(&pool, &request, "notification").await;
    let model = TextModel {
        prompts: Default::default(),
        fail: false,
    };
    execute_task(&state, &pool, &model, task.id, Duration::seconds(60))
        .await
        .unwrap();
    let before = get_task(&pool, request.user_id, task.id).await.unwrap();
    assert_eq!(before.status, SocialTaskStatus::Completed);
    assert_eq!(
        notifications::get(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        "pending"
    );
    let port = BarkFixture {
        calls: AtomicUsize::new(0),
        outcome: AtomicUsize::new(1),
    };
    let (a, b) = tokio::join!(
        notifications::run_once(&pool, &port, Utc::now()),
        notifications::run_once(&pool, &port, Utc::now())
    );
    a.unwrap();
    b.unwrap();
    assert_eq!(port.calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        notifications::get(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        "failed"
    );
    notifications::run_once(&pool, &port, Utc::now())
        .await
        .unwrap();
    assert_eq!(port.calls.load(Ordering::SeqCst), 1);
    let (a, b) = tokio::join!(
        notifications::retry(&pool, request.user_id, task.id),
        notifications::retry(&pool, request.user_id, task.id)
    );
    a.unwrap();
    b.unwrap();
    port.outcome.store(0, Ordering::SeqCst);
    notifications::run_once(&pool, &port, Utc::now())
        .await
        .unwrap();
    let delivery = notifications::get(&pool, request.user_id, task.id)
        .await
        .unwrap();
    assert_eq!(delivery.status, "sent");
    assert_eq!(delivery.attempts, 2);
    assert_eq!(port.calls.load(Ordering::SeqCst), 2);
    execute_task(&state, &pool, &model, task.id, Duration::seconds(60))
        .await
        .unwrap();
    assert_eq!(
        notifications::get(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        "sent"
    );
    assert_eq!(
        get_task(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .result_id,
        before.result_id
    );
    assert_eq!(model.prompts.lock().await.len(), 1);
    assert_eq!(
        notifications::get(&pool, Uuid::new_v4(), task.id)
            .await
            .unwrap_err()
            .status,
        StatusCode::NOT_FOUND
    );
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn social_notification_unknown_and_expired_send_never_replay_and_optout_stays_disabled() {
    use crate::social_notifications as notifications;
    use std::sync::atomic::{AtomicUsize, Ordering};
    let (pool, request) = fixture().await;
    sqlx::query("UPDATE users SET bark_enabled=true,bark_url='https://push.example.com/test-key' WHERE id=$1").bind(request.user_id).execute(&pool).await.unwrap();
    let task = submit(&pool, &request, "notification-unknown").await;
    let claim = claim_task(&pool, task.id, Utc::now(), Duration::seconds(60))
        .await
        .unwrap()
        .unwrap();
    let mut tx = pool.begin().await.unwrap();
    notifications::enqueue(
        &mut tx,
        &claim,
        Uuid::new_v4(),
        "content",
        false,
        Utc::now(),
    )
    .await
    .unwrap();
    tx.rollback().await.unwrap();
    assert!(
        notifications::get(&pool, request.user_id, task.id)
            .await
            .is_err()
    );
    let mut tx = pool.begin().await.unwrap();
    notifications::enqueue(
        &mut tx,
        &claim,
        Uuid::new_v4(),
        "content",
        false,
        Utc::now(),
    )
    .await
    .unwrap();
    tx.commit().await.unwrap();
    let port = BarkFixture {
        calls: AtomicUsize::new(0),
        outcome: AtomicUsize::new(2),
    };
    notifications::run_once(&pool, &port, Utc::now())
        .await
        .unwrap();
    assert_eq!(
        notifications::get(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        "uncertain"
    );
    assert!(
        notifications::retry(&pool, request.user_id, task.id)
            .await
            .is_err()
    );
    notifications::run_once(&pool, &port, Utc::now())
        .await
        .unwrap();
    assert_eq!(port.calls.load(Ordering::SeqCst), 1);
    sqlx::query("UPDATE bark_notification_deliveries SET status='processing',phase='sending',lease_until=now()-interval '1 second' WHERE task_id=$1").bind(task.id).execute(&pool).await.unwrap();
    notifications::run_once(&pool, &port, Utc::now())
        .await
        .unwrap();
    assert_eq!(
        notifications::get(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        "uncertain"
    );
    assert_eq!(port.calls.load(Ordering::SeqCst), 1);
    sqlx::query("UPDATE bark_notification_deliveries SET status='processing',phase='preparing',lease_until=now()-interval '1 second' WHERE task_id=$1").bind(task.id).execute(&pool).await.unwrap();
    sqlx::query("UPDATE users SET bark_enabled=false WHERE id=$1")
        .bind(request.user_id)
        .execute(&pool)
        .await
        .unwrap();
    notifications::run_once(&pool, &port, Utc::now())
        .await
        .unwrap();
    assert_eq!(
        notifications::get(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        "disabled"
    );
    sqlx::query("UPDATE users SET bark_enabled=true WHERE id=$1")
        .bind(request.user_id)
        .execute(&pool)
        .await
        .unwrap();
    notifications::run_once(&pool, &port, Utc::now())
        .await
        .unwrap();
    assert_eq!(port.calls.load(Ordering::SeqCst), 1);
    cleanup(pool, request.user_id).await;
}

struct MemoryFixture {
    fail_retain: std::sync::atomic::AtomicBool,
    bodies: std::sync::Mutex<Vec<Value>>,
    status: std::sync::Mutex<&'static str>,
    retries: std::sync::atomic::AtomicUsize,
}

#[async_trait]
impl crate::hindsight::HindsightPort for MemoryFixture {
    async fn health_ready(&self) -> Result<Value, crate::hindsight::HindsightError> {
        Ok(json!({}))
    }
    async fn bank_request(
        &self,
        method: reqwest::Method,
        _: &str,
        path: &[&str],
        _: &[(String, String)],
        body: Option<Value>,
    ) -> Result<Value, crate::hindsight::HindsightError> {
        use std::sync::atomic::Ordering;
        if path == ["memories", "recall"] {
            return Ok(json!({"results":[]}));
        }
        if path == ["memories"] {
            let body = body.unwrap();
            self.bodies.lock().unwrap().push(body.clone());
            if self.fail_retain.swap(false, Ordering::SeqCst) {
                return Err(crate::hindsight::HindsightError::Http {
                    status: StatusCode::BAD_GATEWAY,
                    detail: "private upstream content must not reach the client".into(),
                });
            }
            return Ok(json!({"success":true,"async":true,"operation_id":body["operation_id"]}));
        }
        if method == reqwest::Method::POST && path.last() == Some(&"retry") {
            self.retries.fetch_add(1, Ordering::SeqCst);
            *self.status.lock().unwrap() = "processing";
            return Ok(json!({"success":true,"operation_id":path[1]}));
        }
        if method == reqwest::Method::GET {
            return Ok(json!({"status":*self.status.lock().unwrap()}));
        }
        Ok(json!({}))
    }
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn social_memory_generation_commits_disabled_intent_and_retry_never_regenerates_content() {
    let (pool, mut request) = fixture().await;
    request.kind = SocialTaskKind::Moment;
    request.target_date = None;
    request.input = json!({"character_id":request.character_id,"trigger_type":"manual"});
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    let task = submit(&pool, &request, "memory-content").await;
    let model = TextModel {
        prompts: Default::default(),
        fail: false,
    };
    execute_task(&state, &pool, &model, task.id, Duration::seconds(60))
        .await
        .unwrap();
    let generated = get_task(&pool, request.user_id, task.id).await.unwrap();
    let id = generated.result_id.unwrap();
    let status: String =
        sqlx::query_scalar("SELECT memory_sync_status FROM ai_moments WHERE id=$1")
            .bind(id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(status, "disabled");
    assert!(
        crate::social_memory::retry(&pool, request.user_id, id, Utc::now())
            .await
            .is_err()
    );
    sqlx::query("UPDATE ai_characters SET memory_enabled=TRUE WHERE id=$1")
        .bind(request.character_id)
        .execute(&pool)
        .await
        .unwrap();
    let port = MemoryFixture {
        fail_retain: true.into(),
        bodies: Default::default(),
        status: std::sync::Mutex::new("completed"),
        retries: Default::default(),
    };
    let now = Utc::now();
    crate::social_memory::retry(&pool, request.user_id, id, now)
        .await
        .unwrap();
    crate::social_memory::run_once(&pool, &port, now)
        .await
        .unwrap();
    let row = sqlx::query(
        "SELECT memory_sync_status,memory_sync_error,content FROM ai_moments WHERE id=$1",
    )
    .bind(id)
    .fetch_one(&pool)
    .await
    .unwrap();
    assert_eq!(row.get::<String, _>("memory_sync_status"), "failed");
    assert!(
        !row.get::<String, _>("memory_sync_error")
            .contains("private")
    );
    assert!(!row.get::<String, _>("content").is_empty());
    crate::social_memory::retry(&pool, request.user_id, id, now)
        .await
        .unwrap();
    crate::social_memory::run_once(&pool, &port, now)
        .await
        .unwrap();
    crate::social_memory::run_once(&pool, &port, now + Duration::seconds(6))
        .await
        .unwrap();
    {
        let bodies = port.bodies.lock().unwrap();
        assert_eq!(bodies.len(), 2);
        assert_eq!(bodies[0], bodies[1]);
        assert_eq!(bodies[0]["items"][0]["metadata"]["moment_id"], json!(id));
    }
    assert_eq!(model.prompts.lock().await.len(), 1);
    assert_eq!(
        get_task(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        SocialTaskStatus::Completed
    );
    let mut repeated = pool.begin().await.unwrap();
    crate::social_memory::enqueue(
        &mut repeated,
        request.user_id,
        request.character_id,
        SocialTaskKind::Moment,
        id,
        now,
    )
    .await
    .unwrap();
    repeated.commit().await.unwrap();
    let status: String =
        sqlx::query_scalar("SELECT memory_sync_status FROM ai_moments WHERE id=$1")
            .bind(id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(status, "completed");
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn social_memory_diary_claim_recovery_and_operation_retry_are_independent_of_generation() {
    use std::sync::atomic::Ordering;
    let (pool, request) = fixture().await;
    sqlx::query("UPDATE ai_characters SET memory_enabled=TRUE WHERE id=$1")
        .bind(request.character_id)
        .execute(&pool)
        .await
        .unwrap();
    let id = Uuid::new_v4();
    let now = Utc::now();
    let mut tx = pool.begin().await.unwrap();
    sqlx::query("INSERT INTO ai_diary_entries(id,user_id,character_id,entry_date,content,scope) VALUES($1,$2,$3,'2026-09-08','Immutable diary','diary')")
        .bind(id).bind(request.user_id).bind(request.character_id).execute(tx.as_mut()).await.unwrap();
    crate::social_memory::enqueue(
        &mut tx,
        request.user_id,
        request.character_id,
        SocialTaskKind::Diary,
        id,
        now,
    )
    .await
    .unwrap();
    tx.commit().await.unwrap();
    sqlx::query("UPDATE social_memory_jobs SET claim_token=$2,lease_expires_at=$3 WHERE id=$1")
        .bind(id)
        .bind(Uuid::new_v4())
        .bind(now - Duration::seconds(1))
        .execute(&pool)
        .await
        .unwrap();
    let port = MemoryFixture {
        fail_retain: false.into(),
        bodies: Default::default(),
        status: std::sync::Mutex::new("failed"),
        retries: Default::default(),
    };
    let (a, b) = tokio::join!(
        crate::social_memory::run_once(&pool, &port, now),
        crate::social_memory::run_once(&pool, &port, now)
    );
    a.unwrap();
    b.unwrap();
    assert_eq!(port.bodies.lock().unwrap().len(), 1);
    crate::social_memory::run_once(&pool, &port, now + Duration::seconds(6))
        .await
        .unwrap();
    crate::social_memory::retry(&pool, request.user_id, id, now + Duration::seconds(7))
        .await
        .unwrap();
    crate::social_memory::run_once(&pool, &port, now + Duration::seconds(7))
        .await
        .unwrap();
    assert_eq!(port.retries.load(Ordering::SeqCst), 1);
    *port.status.lock().unwrap() = "failed";
    sqlx::query("UPDATE social_memory_jobs SET status='pending',phase='retry_sent',available_at=$2 WHERE id=$1").bind(id).bind(now).execute(&pool).await.unwrap();
    crate::social_memory::run_once(&pool, &port, now + Duration::seconds(8))
        .await
        .unwrap();
    assert_eq!(
        port.retries.load(Ordering::SeqCst),
        1,
        "An interrupted retry must only poll, never send another retry automatically"
    );
    let text: String = sqlx::query_scalar("SELECT content FROM ai_diary_entries WHERE id=$1")
        .bind(id)
        .fetch_one(&pool)
        .await
        .unwrap();
    assert_eq!(text, "Immutable diary");
    cleanup(pool, request.user_id).await;
}

#[async_trait]
impl crate::hindsight::HindsightPort for RecallFixture {
    async fn health_ready(&self) -> Result<Value, crate::hindsight::HindsightError> {
        Ok(json!({}))
    }
    async fn bank_request(
        &self,
        _: reqwest::Method,
        _: &str,
        path: &[&str],
        _: &[(String, String)],
        _: Option<Value>,
    ) -> Result<Value, crate::hindsight::HindsightError> {
        if path == ["memories", "recall"] {
            Ok(self.0.clone())
        } else {
            Ok(json!({}))
        }
    }
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn malformed_recall_fails_before_generation_and_valid_empty_results_are_allowed() {
    let (pool, mut request) = fixture().await;
    sqlx::query("UPDATE ai_characters SET memory_enabled=TRUE WHERE id=$1")
        .bind(request.character_id)
        .execute(&pool)
        .await
        .unwrap();
    request.kind = SocialTaskKind::Moment;
    request.target_date = None;
    request.input = json!({"character_id":request.character_id,"trigger_type":"manual"});
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    for (index, response) in [
        json!({"results":[{"text":"Valid"},{"text":23}]}),
        json!({"results":[{}]}),
        json!({"results":null}),
        json!({"results":[]}),
    ]
    .into_iter()
    .enumerate()
    {
        request.business_key = format!("recall-{index}");
        state.hindsight = std::sync::Arc::new(RecallFixture(response));
        let diary_context = crate::public_api::diary::load_recent_memory_context(
            &state,
            &pool,
            request.user_id,
            request.character_id,
            NaiveDate::from_ymd_opt(2026, 9, 8).unwrap(),
        )
        .await;
        let task = submit(&pool, &request, &format!("recall-{index}")).await;
        let model = TextModel {
            prompts: Default::default(),
            fail: false,
        };
        execute_task(&state, &pool, &model, task.id, Duration::seconds(60))
            .await
            .unwrap();
        let result = get_task(&pool, request.user_id, task.id).await.unwrap();
        if index < 3 {
            assert_eq!(
                diary_context.unwrap_err().code,
                Some("memory_recall_invalid")
            );
            assert_eq!(result.status, SocialTaskStatus::Failed);
            assert_eq!(result.error_code.as_deref(), Some("memory_recall_invalid"));
            assert!(model.prompts.lock().await.is_empty());
            assert!(result.retryable);
        } else {
            assert_eq!(diary_context.unwrap(), "");
            assert_eq!(result.status, SocialTaskStatus::Completed);
            assert_eq!(model.prompts.lock().await.len(), 1);
        }
    }
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn social_scheduler_manual_and_uncertain_tasks_reserve_quota_without_capping_manual_requests()
{
    let (pool, mut request) = fixture().await;
    sqlx::query("UPDATE ai_characters SET diary_enabled=FALSE,moment_enabled=TRUE,moment_auto_rule=$2 WHERE id=$1")
        .bind(request.character_id).bind(json!({"mode":"fixed_time","daily_max_posts":1,"fixed_time":{"time":"12:00"}})).execute(&pool).await.unwrap();
    request.kind = SocialTaskKind::Moment;
    request.target_date = None;
    request.input = json!({"character_id":request.character_id,"trigger_type":"manual"});
    request.business_key = "manual-first".into();
    let first = submit(&pool, &request, "manual-first").await;
    sqlx::query("UPDATE async_jobs SET status='uncertain' WHERE id=$1")
        .bind(first.id)
        .execute(&pool)
        .await
        .unwrap();
    let results =
        crate::social_scheduler::tick(&pool, scheduler_time("2026-09-08T12:05:00Z"), &|| {
            panic!("Quota must be checked before randomness")
        })
        .await
        .unwrap();
    assert_eq!(
        results
            .iter()
            .find(|r| r.character_id == request.character_id && r.kind == SocialTaskKind::Moment)
            .unwrap()
            .decision,
        "quota_reached"
    );
    request.business_key = "manual-second".into();
    let second = submit(&pool, &request, "manual-second").await;
    assert_ne!(first.id, second.id);
    let tasks: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM social_generation_tasks WHERE user_id=$1")
            .bind(request.user_id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(tasks, 2);
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn social_scheduler_diary_uses_local_date_and_reuses_manual_task_after_missed_tick() {
    let (pool, mut request) = fixture().await;
    sqlx::query("UPDATE users SET timezone='Asia/Tokyo' WHERE id=$1")
        .bind(request.user_id)
        .execute(&pool)
        .await
        .unwrap();
    sqlx::query("UPDATE ai_characters SET diary_enabled=TRUE,moment_enabled=FALSE,diary_auto_rule='{\"time\":\"23:00\"}' WHERE id=$1").bind(request.character_id).execute(&pool).await.unwrap();
    let before =
        crate::social_scheduler::tick(&pool, scheduler_time("2026-09-08T13:59:00Z"), &|| {
            panic!("Diary must not roll")
        })
        .await
        .unwrap();
    assert!(before.iter().any(|r| r.character_id == request.character_id
        && r.kind == SocialTaskKind::Diary
        && r.decision == "not_due"));
    request.target_date = Some(NaiveDate::from_ymd_opt(2026, 9, 8).unwrap());
    request.business_key = format!("{}:2026-09-08", request.character_id);
    request.input = json!({"character_id":request.character_id,"target_date":"2026-09-08"});
    let manual = submit(&pool, &request, "manual-diary").await;
    let after =
        crate::social_scheduler::tick(&pool, scheduler_time("2026-09-08T14:05:00Z"), &|| {
            panic!("Diary must not roll")
        })
        .await
        .unwrap();
    assert_eq!(
        after
            .iter()
            .find(|r| r.character_id == request.character_id && r.kind == SocialTaskKind::Diary)
            .unwrap()
            .task_id,
        Some(manual.id)
    );
    let repeated =
        crate::social_scheduler::tick(&pool, scheduler_time("2026-09-08T14:06:00Z"), &|| {
            panic!("Diary must not roll")
        })
        .await
        .unwrap();
    assert_eq!(
        repeated
            .iter()
            .find(|r| r.character_id == request.character_id && r.kind == SocialTaskKind::Diary)
            .unwrap()
            .decision,
        "duplicate"
    );
    let tasks: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM social_generation_tasks WHERE user_id=$1")
            .bind(request.user_id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(tasks, 1);
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn social_scheduler_dst_gap_and_fold_preserve_one_local_diary() {
    let (pool, request) = fixture().await;
    sqlx::query("UPDATE users SET timezone='America/Los_Angeles' WHERE id=$1")
        .bind(request.user_id)
        .execute(&pool)
        .await
        .unwrap();
    sqlx::query("UPDATE ai_characters SET diary_enabled=TRUE,moment_enabled=FALSE,diary_auto_rule='{\"time\":\"02:30\"}' WHERE id=$1").bind(request.character_id).execute(&pool).await.unwrap();
    let gap = crate::social_scheduler::tick(&pool, scheduler_time("2026-03-08T10:05:00Z"), &|| 0.0)
        .await
        .unwrap();
    let gap_id = gap
        .iter()
        .find(|r| r.character_id == request.character_id && r.kind == SocialTaskKind::Diary)
        .unwrap()
        .task_id
        .unwrap();
    assert_eq!(
        get_task(&pool, request.user_id, gap_id)
            .await
            .unwrap()
            .target_date
            .unwrap()
            .to_string(),
        "2026-03-08"
    );
    sqlx::query("UPDATE ai_characters SET diary_auto_rule='{\"time\":\"01:30\"}' WHERE id=$1")
        .bind(request.character_id)
        .execute(&pool)
        .await
        .unwrap();
    let first =
        crate::social_scheduler::tick(&pool, scheduler_time("2026-11-01T08:30:00Z"), &|| 0.0)
            .await
            .unwrap();
    let second =
        crate::social_scheduler::tick(&pool, scheduler_time("2026-11-01T09:30:00Z"), &|| 0.0)
            .await
            .unwrap();
    let first = first
        .iter()
        .find(|r| r.character_id == request.character_id && r.kind == SocialTaskKind::Diary)
        .unwrap();
    let second = second
        .iter()
        .find(|r| r.character_id == request.character_id && r.kind == SocialTaskKind::Diary)
        .unwrap();
    assert_eq!(first.task_id, second.task_id);
    assert_eq!(second.decision, "duplicate");
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn social_scheduler_concurrent_ticks_reserve_inflight_quota_and_roll_once() {
    use std::sync::atomic::{AtomicUsize, Ordering};
    let (pool, request) = fixture().await;
    sqlx::query("UPDATE ai_characters SET diary_enabled=FALSE,moment_enabled=TRUE,moment_auto_rule=$2 WHERE id=$1")
        .bind(request.character_id).bind(json!({"mode":"probability","daily_max_posts":1,"probability":{"interval_minutes":30,"probability":1.0}})).execute(&pool).await.unwrap();
    let count = AtomicUsize::new(0);
    let random = || {
        count.fetch_add(1, Ordering::SeqCst);
        0.2
    };
    let now = scheduler_time("2026-09-08T12:03:00Z");
    let (a, b) = tokio::join!(
        crate::social_scheduler::tick(&pool, now, &random),
        crate::social_scheduler::tick(&pool, now, &random)
    );
    a.unwrap();
    b.unwrap();
    assert_eq!(count.load(Ordering::SeqCst), 1);
    let later =
        crate::social_scheduler::tick(&pool, scheduler_time("2026-09-08T12:31:00Z"), &random)
            .await
            .unwrap();
    assert_eq!(
        later
            .iter()
            .find(|r| r.character_id == request.character_id && r.kind == SocialTaskKind::Moment)
            .unwrap()
            .decision,
        "quota_reached"
    );
    assert_eq!(count.load(Ordering::SeqCst), 1);
    let tasks: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM social_generation_tasks WHERE user_id=$1")
            .bind(request.user_id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(tasks, 1);
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn social_scheduler_random_decision_is_not_rerolled_and_invalid_partner_is_observable() {
    use crate::public_api::{
        middleware::load_user_by_id,
        social::{ScheduleStateQuery, get_schedule_state},
    };
    use axum::{
        Json,
        extract::{Query, State},
    };
    let (pool, request) = fixture().await;
    sqlx::query("UPDATE ai_characters SET diary_enabled=FALSE,moment_enabled=TRUE,moment_auto_rule=$2 WHERE id=$1")
        .bind(request.character_id).bind(json!({"mode":"random_window","daily_max_posts":2,"random_window":{"start_time":"09:00","end_time":"10:00","posts_per_day":2}})).execute(&pool).await.unwrap();
    let invalid = Uuid::new_v4();
    sqlx::query("INSERT INTO ai_characters(id,user_id,name,is_default,diary_enabled,moment_enabled,diary_auto_rule) VALUES($1,$2,'Invalid',FALSE,TRUE,FALSE,'{\"time\":\"25:00\"}')")
        .bind(invalid).bind(request.user_id).execute(&pool).await.unwrap();
    let now = scheduler_time("2026-09-08T09:05:00Z");
    crate::social_scheduler::tick(&pool, now, &|| 0.9)
        .await
        .unwrap();
    let second = crate::social_scheduler::tick(&pool, now, &|| {
        panic!("Duplicate occurrence must not re-roll")
    })
    .await
    .unwrap();
    assert_eq!(
        second
            .iter()
            .find(|r| r.character_id == request.character_id && r.kind == SocialTaskKind::Moment)
            .unwrap()
            .decision,
        "duplicate"
    );
    let roll: f64 = sqlx::query_scalar(
        "SELECT random_value FROM social_schedule_occurrences WHERE character_id=$1",
    )
    .bind(request.character_id)
    .fetch_one(&pool)
    .await
    .unwrap();
    assert_eq!(roll, 0.9);
    let user = load_user_by_id(&pool, request.user_id)
        .await
        .unwrap()
        .unwrap();
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    let Json(states) = get_schedule_state(
        State(state),
        user,
        Query(ScheduleStateQuery {
            character_id: invalid,
        }),
    )
    .await
    .unwrap();
    assert!(
        states
            .iter()
            .any(|s| s.error_code.as_deref() == Some("invalid_auto_rule"))
    );
    let next =
        crate::social_scheduler::tick(&pool, scheduler_time("2026-09-08T09:06:00Z"), &|| 0.0)
            .await
            .unwrap();
    assert!(
        next.iter()
            .any(|r| r.character_id == request.character_id && r.decision == "created")
    );
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn moment_like_target_replays_and_concurrent_writes_do_not_toggle_or_duplicate() {
    use crate::public_api::{
        middleware::load_user_by_id,
        moments::{MomentLikeUpdate, set_moment_like},
    };
    use axum::{
        Json,
        extract::{Path, State},
    };
    let (pool, request) = fixture().await;
    let moment_id = Uuid::new_v4();
    sqlx::query("INSERT INTO ai_moments(id,user_id,character_id,content,trigger_type) VALUES($1,$2,$3,'Like test','manual')")
        .bind(moment_id).bind(request.user_id).bind(request.character_id).execute(&pool).await.unwrap();
    sqlx::query("INSERT INTO ai_moment_interactions(id,moment_id,user_id,interaction_type,actor_type,content) VALUES($1,$2,$3,'comment','user','Keep this comment')")
        .bind(Uuid::new_v4()).bind(moment_id).bind(request.user_id).execute(&pool).await.unwrap();
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    let user = load_user_by_id(&pool, request.user_id)
        .await
        .unwrap()
        .unwrap();
    let set_like = |liked| {
        set_moment_like(
            Path(moment_id),
            State(state.clone()),
            user.clone(),
            Json(MomentLikeUpdate { liked }),
        )
    };
    let (first, second) = tokio::join!(set_like(true), set_like(true));
    assert!(first.unwrap().0.liked);
    assert!(second.unwrap().0.liked);
    assert!(set_like(true).await.unwrap().0.liked);
    let likes: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM ai_moment_interactions WHERE moment_id=$1 AND interaction_type='like'")
        .bind(moment_id).fetch_one(&pool).await.unwrap();
    assert_eq!(likes, 1);
    let (first, second) = tokio::join!(set_like(false), set_like(false));
    assert!(!first.unwrap().0.liked);
    assert!(!second.unwrap().0.liked);
    let rows: Vec<String> = sqlx::query_scalar(
        "SELECT interaction_type FROM ai_moment_interactions WHERE moment_id=$1",
    )
    .bind(moment_id)
    .fetch_all(&pool)
    .await
    .unwrap();
    assert_eq!(rows, ["comment"]);
    let (other_pool, other_request) = fixture().await;
    let other_user = load_user_by_id(&other_pool, other_request.user_id)
        .await
        .unwrap()
        .unwrap();
    let error = set_moment_like(
        Path(moment_id),
        State(state),
        other_user,
        Json(MomentLikeUpdate { liked: true }),
    )
    .await
    .unwrap_err();
    assert_eq!(error.status, StatusCode::NOT_FOUND);
    cleanup(other_pool, other_request.user_id).await;
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn diary_recent_previews_preserve_full_content_and_account_ownership() {
    use crate::public_api::{
        diary::{DiaryByDateQuery, DiaryRecentQuery, get_diary_by_date, list_recent_diary_entries},
        middleware::load_user_by_id,
    };
    use axum::{
        Json,
        extract::{Query, State},
    };
    let (pool, request) = fixture().await;
    sqlx::query("UPDATE ai_characters SET diary_enabled=FALSE WHERE id=$1")
        .bind(request.character_id)
        .execute(&pool)
        .await
        .unwrap();
    let full_content = "一起散步的日子。".repeat(100);
    for year in 2023..=2026 {
        sqlx::query("INSERT INTO ai_diary_entries(id,user_id,character_id,entry_date,content,scope) VALUES($1,$2,$3,$4,$5,'diary')")
            .bind(Uuid::new_v4()).bind(request.user_id).bind(request.character_id)
            .bind(NaiveDate::from_ymd_opt(year, 2, 9).unwrap()).bind(&full_content)
            .execute(&pool).await.unwrap();
    }
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    let user = load_user_by_id(&pool, request.user_id)
        .await
        .unwrap()
        .unwrap();
    let Json(preview) = list_recent_diary_entries(
        Query(DiaryRecentQuery {
            character_id: request.character_id,
        }),
        State(state.clone()),
        user.clone(),
    )
    .await
    .unwrap();
    assert_eq!(preview.entries.len(), 3);
    assert_eq!(
        preview
            .entries
            .iter()
            .map(|entry| entry.entry_date.to_string())
            .collect::<Vec<_>>(),
        ["2026-02-09", "2025-02-09", "2024-02-09"]
    );
    assert_eq!(preview.entries[0].excerpt.chars().count(), 240);
    let Json(entry) = get_diary_by_date(
        Query(DiaryByDateQuery {
            character_id: request.character_id,
            entry_date: preview.entries[0].entry_date,
        }),
        State(state.clone()),
        user,
    )
    .await
    .unwrap();
    assert_eq!(entry.content, full_content);
    let (other_pool, other_request) = fixture().await;
    let other_user = load_user_by_id(&other_pool, other_request.user_id)
        .await
        .unwrap()
        .unwrap();
    let error = list_recent_diary_entries(
        Query(DiaryRecentQuery {
            character_id: request.character_id,
        }),
        State(state),
        other_user,
    )
    .await
    .unwrap_err();
    assert_eq!(error.status, StatusCode::NOT_FOUND);
    cleanup(other_pool, other_request.user_id).await;
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn comment_and_reply_task_commit_without_redis_and_retry_replays_original_identity() {
    use crate::public_api::{
        middleware::load_user_by_id,
        moments::{
            MomentCommentCreate, MomentsFeedQuery, comment_on_moment, get_moments_feed,
            list_interactions,
        },
    };
    use axum::{
        Json,
        extract::{Path, Query, State},
        http::{HeaderMap, HeaderName, HeaderValue},
    };
    let (pool, request) = fixture().await;
    let profile = Uuid::new_v4();
    let moment = Uuid::new_v4();
    sqlx::query(
        "INSERT INTO user_profiles(id,user_id,username,is_default) VALUES($1,$2,'Alice',TRUE)",
    )
    .bind(profile)
    .bind(request.user_id)
    .execute(&pool)
    .await
    .unwrap();
    sqlx::query("INSERT INTO ai_moments(id,user_id,character_id,content,trigger_type) VALUES($1,$2,$3,'Sunset','manual')").bind(moment).bind(request.user_id).bind(request.character_id).execute(&pool).await.unwrap();
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    state.redis_client = None;
    let headers = HeaderMap::from_iter([(
        HeaderName::from_static("idempotency-key"),
        HeaderValue::from_static("comment-once"),
    )]);
    let user = load_user_by_id(&pool, request.user_id)
        .await
        .unwrap()
        .unwrap();
    let (status, Json(first)) = comment_on_moment(
        Path(moment),
        State(state.clone()),
        user.clone(),
        headers.clone(),
        Json(MomentCommentCreate {
            content: "Wonderful".into(),
            user_profile_id: profile,
        }),
    )
    .await
    .unwrap();
    assert_eq!(status, StatusCode::CREATED);
    assert!(first.reply_task_id.is_some());
    let (_, Json(replay)) = comment_on_moment(
        Path(moment),
        State(state.clone()),
        user.clone(),
        headers.clone(),
        Json(MomentCommentCreate {
            content: "Wonderful".into(),
            user_profile_id: profile,
        }),
    )
    .await
    .unwrap();
    assert_eq!(first.id, replay.id);
    assert_eq!(first.reply_task_id, replay.reply_task_id);
    let error = comment_on_moment(
        Path(moment),
        State(state.clone()),
        user.clone(),
        headers.clone(),
        Json(MomentCommentCreate {
            content: "Different".into(),
            user_profile_id: profile,
        }),
    )
    .await
    .unwrap_err();
    assert_eq!(error.code, Some("idempotency_conflict"));
    sqlx::query("UPDATE user_profiles SET username='Bob' WHERE id=$1")
        .bind(profile)
        .execute(&pool)
        .await
        .unwrap();
    let model = TextModel {
        prompts: Default::default(),
        fail: false,
    };
    execute_task(
        &state,
        &pool,
        &model,
        first.reply_task_id.unwrap(),
        Duration::seconds(60),
    )
    .await
    .unwrap();
    assert!(model.prompts.lock().await[0].contains("Alice"));
    let Json(interactions) = list_interactions(Path(moment), State(state.clone()), user.clone())
        .await
        .unwrap();
    let restored = interactions.iter().find(|row| row.id == first.id).unwrap();
    assert_eq!(restored.reply_task_id, first.reply_task_id);
    assert_eq!(restored.user_profile_username.as_deref(), Some("Alice"));
    let Json(feed) = get_moments_feed(
        Query(MomentsFeedQuery {
            character_id: Some(request.character_id),
            cursor: None,
            limit: Some(20),
        }),
        State(state.clone()),
        user.clone(),
    )
    .await
    .unwrap();
    let feed_comment = feed.moments[0]
        .interactions
        .iter()
        .find(|row| row.id == first.id)
        .unwrap();
    assert_eq!(feed_comment.reply_task_id, first.reply_task_id);
    assert_eq!(feed_comment.user_profile_username.as_deref(), Some("Alice"));
    sqlx::query("DELETE FROM user_profiles WHERE id=$1")
        .bind(profile)
        .execute(&pool)
        .await
        .unwrap();
    let (_, Json(replayed_after_delete)) = comment_on_moment(
        Path(moment),
        State(state.clone()),
        user,
        headers,
        Json(MomentCommentCreate {
            content: "Wonderful".into(),
            user_profile_id: profile,
        }),
    )
    .await
    .unwrap();
    assert_eq!(replayed_after_delete.id, first.id);
    assert_eq!(replayed_after_delete.user_profile_id, Some(profile));
    assert_eq!(
        replayed_after_delete.user_profile_username.as_deref(),
        Some("Alice")
    );
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM ai_moment_interactions WHERE moment_id=$1")
            .bind(moment)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(count, 2);
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn task_history_paginates_without_leaking_another_accounts_jobs() {
    let (pool, mut request) = fixture().await;
    request.kind = SocialTaskKind::Moment;
    request.target_date = None;
    for index in 0..3 {
        request.business_key = format!("moment-{index}");
        submit(&pool, &request, &format!("key-{index}")).await;
    }
    let first = list_tasks(
        &pool,
        request.user_id,
        Some(request.character_id),
        Some(SocialTaskKind::Moment),
        None,
        2,
    )
    .await
    .unwrap();
    assert_eq!(first.items.len(), 2);
    assert!(first.has_more);
    let after = cursor::decode(first.next_cursor.as_deref()).unwrap();
    let second = list_tasks(&pool, request.user_id, None, None, after, 2)
        .await
        .unwrap();
    assert_eq!(second.items.len(), 1);
    assert!(!second.has_more);
    assert!(!first.items.iter().any(|item| item.id == second.items[0].id));
    assert!(
        list_tasks(&pool, Uuid::new_v4(), None, None, None, 2)
            .await
            .unwrap()
            .items
            .is_empty()
    );
    cleanup(pool, request.user_id).await;
}

struct TextModel {
    prompts: tokio::sync::Mutex<Vec<String>>,
    fail: bool,
}

#[async_trait]
impl SocialTextModel for TextModel {
    async fn prepare(&self, _: Uuid, _: SocialTaskKind) -> Result<PreparedSocialModel, ApiError> {
        use blackbox_provider_gateway::{
            AdapterKind, Pricing, ResolvedTextRuntime, TextRuntimePricing,
        };
        Ok(PreparedSocialModel {
            resolved: ResolvedTextRuntime {
                adapter_kind: AdapterKind::OpenAiCompat,
                provider: "test".into(),
                model: "test".into(),
                base_url: None,
                api_key: "test-only".into(),
                pricing: TextRuntimePricing {
                    model_preset_id: Uuid::nil(),
                    pricing: Pricing {
                        input_price_per_million: 0.0,
                        cache_write_input_price_per_million: 0.0,
                        cache_read_input_price_per_million: 0.0,
                        output_price_per_million: 0.0,
                    },
                },
            },
            generation: crate::public_api::model_config::ResolvedTaskGenerationConfig {
                model_preset_id: Uuid::nil(),
                temperature: None,
                top_p: None,
                top_k: None,
                presence_penalty: None,
                frequency_penalty: None,
                seed: None,
                max_tokens: 500,
                reasoning_effort: None,
                reasoning_budget: None,
                reasoning_enabled: None,
                response_format: None,
                parallel_tool_calls: None,
                thinking_mode: "auto".into(),
            },
        })
    }
    async fn generate(
        &self,
        claim: &TaskClaim,
        _: PreparedSocialModel,
        prompt: &str,
    ) -> Result<GeneratedSocialText, ApiError> {
        self.prompts.lock().await.push(prompt.into());
        if self.fail {
            return Err(ApiError::unavailable("Provider result is unknown"));
        }
        Ok(GeneratedSocialText {
            content: "今天一起谈起了海边的日落。".into(),
            usage: Some(blackbox_runtime_kernel::TokenUsageLedgerWrite {
                user_id: claim.user_id,
                conversation_id: None,
                model_preset_id: None,
                provider: "test".into(),
                model: "test".into(),
                task_type: "diary".into(),
                prompt_tokens: 20,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: 0,
                completion_tokens: 10,
                total_tokens: 30,
                estimated_cost: 0.0,
                effective_config: serde_json::json!({}),
            }),
        })
    }
}

async fn add_diary_messages(pool: &PgPool, request: &SubmitSocialTask) {
    let profile = Uuid::new_v4();
    let conversation = Uuid::new_v4();
    let message = Uuid::new_v4();
    sqlx::query(
        "INSERT INTO user_profiles(id,user_id,username,is_default) VALUES($1,$2,'Alice',TRUE)",
    )
    .bind(profile)
    .bind(request.user_id)
    .execute(pool)
    .await
    .unwrap();
    sqlx::query("INSERT INTO conversations(id,user_id,character_id,user_profile_id,status) VALUES($1,$2,$3,$4,'active')").bind(conversation).bind(request.user_id).bind(request.character_id).bind(profile).execute(pool).await.unwrap();
    sqlx::query("INSERT INTO chat_messages(id,conversation_id,role,parts,status,created_at) VALUES($1,$2,'user',$3,'complete','2026-09-07T00:00:00Z')").bind(message).bind(conversation).bind(json!([{"type":"text","text":"海边的日落"}])).execute(pool).await.unwrap();
    sqlx::query("INSERT INTO chat_messages(id,conversation_id,role,parts,status,created_at) VALUES($1,$2,'user',$3,'complete','2026-09-07T00:00:00Z')").bind(Uuid::new_v4()).bind(conversation).bind(json!([{"type":"text","text":"discarded-branch-secret"}])).execute(pool).await.unwrap();
    sqlx::query("UPDATE conversations SET active_message_id=$2 WHERE id=$1")
        .bind(conversation)
        .bind(message)
        .execute(pool)
        .await
        .unwrap();
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn diary_execution_uses_effective_messages_and_commits_content_usage_and_task_once() {
    let (pool, mut request) = fixture().await;
    request.input = json!({"character_id":request.character_id,"target_date":"2026-09-07"});
    add_diary_messages(&pool, &request).await;
    let task = submit(&pool, &request, "diary-execute").await;
    let model = TextModel {
        prompts: Default::default(),
        fail: false,
    };
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    execute_task(&state, &pool, &model, task.id, Duration::seconds(60))
        .await
        .unwrap();
    execute_task(&state, &pool, &model, task.id, Duration::seconds(60))
        .await
        .unwrap();
    let task = get_task(&pool, request.user_id, task.id).await.unwrap();
    assert_eq!(
        task.status,
        SocialTaskStatus::Completed,
        "{:?}",
        task.error_message
    );
    let prompts = model.prompts.lock().await;
    assert_eq!(prompts.len(), 1);
    assert!(prompts[0].contains("海边的日落"));
    assert!(prompts[0].contains("Alice"));
    assert!(!prompts[0].contains("discarded-branch-secret"));
    let content: String = sqlx::query_scalar("SELECT content FROM ai_diary_entries WHERE id=$1")
        .bind(task.result_id)
        .fetch_one(&pool)
        .await
        .unwrap();
    assert!(content.contains("日落"));
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM token_usage_ledger WHERE user_id=$1")
        .bind(request.user_id)
        .fetch_one(&pool)
        .await
        .unwrap();
    assert_eq!(count, 1);
    drop(prompts);
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn diary_without_messages_skips_model_and_provider_failure_remains_uncertain() {
    let (pool, mut request) = fixture().await;
    request.input = json!({"character_id":request.character_id,"target_date":"2026-09-07"});
    let task = submit(&pool, &request, "skip").await;
    let model = TextModel {
        prompts: Default::default(),
        fail: true,
    };
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    execute_task(&state, &pool, &model, task.id, Duration::seconds(60))
        .await
        .unwrap();
    assert_eq!(
        get_task(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        SocialTaskStatus::Skipped
    );
    assert!(model.prompts.lock().await.is_empty());
    cleanup(pool, request.user_id).await;

    let (pool, mut request) = fixture().await;
    request.input = json!({"character_id":request.character_id,"target_date":"2026-09-07"});
    add_diary_messages(&pool, &request).await;
    let task = submit(&pool, &request, "uncertain").await;
    state.db_pool = Some(pool.clone());
    execute_task(&state, &pool, &model, task.id, Duration::seconds(60))
        .await
        .unwrap();
    let task = get_task(&pool, request.user_id, task.id).await.unwrap();
    assert_eq!(task.status, SocialTaskStatus::Uncertain);
    assert!(!task.retryable);
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM ai_diary_entries WHERE user_id=$1")
        .bind(request.user_id)
        .fetch_one(&pool)
        .await
        .unwrap();
    assert_eq!(count, 0);
    cleanup(pool, request.user_id).await;
}

struct RecordingQueue {
    unavailable: bool,
    published: tokio::sync::Mutex<Vec<Uuid>>,
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL and BLACKBOX_SOCIAL_TEST_REDIS_URL"]
async fn durable_outbox_delivers_real_redis_notification_and_database_claim_consumes_it() {
    let (pool, request) = fixture().await;
    let task = submit(&pool, &request, "redis-real").await;
    let redis_url =
        std::env::var("BLACKBOX_SOCIAL_TEST_REDIS_URL").expect("Set isolated Redis URL");
    let queue = crate::social_worker::RedisSocialTaskQueue {
        client: redis::Client::open(redis_url).unwrap(),
        moments_queue: format!("social-test-moments:{}", task.id),
        diary_queue: format!("social-test-diary:{}", task.id),
    };
    let report = dispatch_outbox(&pool, &queue, Utc::now(), Duration::seconds(30))
        .await
        .unwrap();
    assert_eq!(report.failed, 0);
    assert_eq!(
        queue.receive(SocialTaskKind::Diary).await.unwrap(),
        Some(task.id)
    );
    assert!(
        queue
            .receive(SocialTaskKind::Diary)
            .await
            .unwrap()
            .is_none()
    );
    claim_task(&pool, task.id, Utc::now(), Duration::seconds(60))
        .await
        .unwrap()
        .unwrap();
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM social_generation_outbox WHERE job_id=$1")
            .bind(task.id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(count, 0);
    cleanup(pool, request.user_id).await;
}

#[async_trait]
impl SocialTaskQueue for RecordingQueue {
    async fn publish(&self, id: Uuid, _: SocialTaskKind) -> Result<(), QueuePublishError> {
        if self.unavailable {
            return Err(QueuePublishError);
        }
        self.published.lock().await.push(id);
        Ok(())
    }
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn redis_outage_preserves_committed_task_and_recovers_dispatch() {
    let (pool, request) = fixture().await;
    let task = submit(&pool, &request, "queue").await;
    let now = Utc::now();
    let unavailable = RecordingQueue {
        unavailable: true,
        published: Default::default(),
    };
    let report = dispatch_outbox(&pool, &unavailable, now, Duration::seconds(1))
        .await
        .unwrap();
    assert!(report.failed >= 1);
    assert_eq!(
        get_task(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        SocialTaskStatus::Queued
    );
    let error: Option<String> =
        sqlx::query_scalar("SELECT last_error FROM social_generation_outbox WHERE job_id=$1")
            .bind(task.id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(error.as_deref(), Some("queue_unavailable"));
    let queue = RecordingQueue {
        unavailable: false,
        published: Default::default(),
    };
    dispatch_outbox(
        &pool,
        &queue,
        now + Duration::seconds(2),
        Duration::seconds(1),
    )
    .await
    .unwrap();
    assert!(queue.published.lock().await.contains(&task.id));
    // A lost queue notification can be re-published while the task is queued.
    dispatch_outbox(
        &pool,
        &queue,
        now + Duration::seconds(4),
        Duration::seconds(1),
    )
    .await
    .unwrap();
    assert_eq!(
        queue
            .published
            .lock()
            .await
            .iter()
            .filter(|id| **id == task.id)
            .count(),
        2
    );
    claim_task(
        &pool,
        task.id,
        now + Duration::seconds(4),
        Duration::seconds(60),
    )
    .await
    .unwrap()
    .unwrap();
    dispatch_outbox(
        &pool,
        &queue,
        now + Duration::seconds(6),
        Duration::seconds(1),
    )
    .await
    .unwrap();
    assert_eq!(
        queue
            .published
            .lock()
            .await
            .iter()
            .filter(|id| **id == task.id)
            .count(),
        2
    );
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn deleting_character_removes_task_payload_and_dispatch_records() {
    let (pool, request) = fixture().await;
    let task = submit(&pool, &request, "delete").await;
    sqlx::query("DELETE FROM ai_characters WHERE id=$1")
        .bind(request.character_id)
        .execute(&pool)
        .await
        .unwrap();
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM async_jobs WHERE id=$1")
        .bind(task.id)
        .fetch_one(&pool)
        .await
        .unwrap();
    assert_eq!(count, 0);
    cleanup(pool, request.user_id).await;
}

async fn fixture() -> (PgPool, SubmitSocialTask) {
    let url = std::env::var("BLACKBOX_SOCIAL_TEST_DATABASE_URL")
        .expect("Set BLACKBOX_SOCIAL_TEST_DATABASE_URL to an isolated migrated database");
    let pool = sqlx::postgres::PgPoolOptions::new()
        .max_connections(5)
        .connect(&url)
        .await
        .unwrap();
    let user_id = Uuid::new_v4();
    let character_id = Uuid::new_v4();
    sqlx::query("INSERT INTO users(id,email,password_hash,username,timezone,status) VALUES($1,$2,'test-only','social-test','UTC','active')")
        .bind(user_id).bind(format!("social-{user_id}@example.invalid")).execute(&pool).await.unwrap();
    sqlx::query("INSERT INTO ai_characters(id,user_id,name,is_default,memory_enabled) VALUES($1,$2,'test',TRUE,FALSE)")
        .bind(character_id).bind(user_id).execute(&pool).await.unwrap();
    (
        pool,
        SubmitSocialTask {
            user_id,
            character_id,
            kind: SocialTaskKind::Diary,
            business_key: format!("{character_id}:2026-09-07"),
            target_date: Some(NaiveDate::from_ymd_opt(2026, 9, 7).unwrap()),
            source_interaction_id: None,
            input: json!({"target_date":"2026-09-07"}),
        },
    )
}

async fn submit(pool: &PgPool, request: &SubmitSocialTask, key: &str) -> SocialGenerationTask {
    let mut tx = pool.begin().await.unwrap();
    let task = submit_task(&mut tx, request, key, Utc::now())
        .await
        .unwrap();
    tx.commit().await.unwrap();
    task
}

async fn cleanup(pool: PgPool, user_id: Uuid) {
    sqlx::query("DELETE FROM users WHERE id = $1")
        .bind(user_id)
        .execute(&pool)
        .await
        .unwrap();
    pool.close().await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn durable_submission_replays_and_rejects_parameter_changes() {
    let (pool, request) = fixture().await;
    let a = submit(&pool, &request, "key").await;
    let b = submit(&pool, &request, "key").await;
    let c = submit(&pool, &request, "another-device-key").await;
    assert_eq!(a.id, b.id);
    assert_eq!(a.id, c.id);
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM social_generation_outbox WHERE job_id = $1")
            .bind(a.id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(count, 1);
    let mut changed = request.clone();
    changed.input = json!({"target_date":"2026-09-08"});
    let mut tx = pool.begin().await.unwrap();
    let error = submit_task(&mut tx, &changed, "key", Utc::now())
        .await
        .unwrap_err();
    assert_eq!(error.code, Some("idempotency_conflict"));
    tx.rollback().await.unwrap();
    assert_eq!(
        get_task(&pool, Uuid::new_v4(), a.id)
            .await
            .unwrap_err()
            .status,
        StatusCode::NOT_FOUND
    );
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn submission_and_outbox_roll_back_together() {
    let (pool, request) = fixture().await;
    let mut tx = pool.begin().await.unwrap();
    let task = submit_task(&mut tx, &request, "rollback", Utc::now())
        .await
        .unwrap();
    tx.rollback().await.unwrap();
    assert_eq!(
        get_task(&pool, request.user_id, task.id)
            .await
            .unwrap_err()
            .status,
        StatusCode::NOT_FOUND
    );
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM social_generation_outbox WHERE job_id = $1")
            .bind(task.id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(count, 0);
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn concurrent_workers_only_claim_once_and_completed_tasks_never_reexecute() {
    let (pool, request) = fixture().await;
    let task = submit(&pool, &request, "claim").await;
    let now = Utc::now();
    let (a, b) = tokio::join!(
        claim_task(&pool, task.id, now, Duration::seconds(60)),
        claim_task(&pool, task.id, now, Duration::seconds(60))
    );
    let claims: Vec<_> = [a.unwrap(), b.unwrap()].into_iter().flatten().collect();
    assert_eq!(claims.len(), 1);
    let claim = &claims[0];
    mark_provider_started(&pool, claim, now).await.unwrap();
    let result_id = Uuid::new_v4();
    let mut tx = pool.begin().await.unwrap();
    finish_task(
        &mut tx,
        claim,
        &TaskCompletion::Completed { result_id },
        now,
    )
    .await
    .unwrap();
    tx.commit().await.unwrap();
    let completed = get_task(&pool, request.user_id, task.id).await.unwrap();
    assert_eq!(completed.status, SocialTaskStatus::Completed);
    assert_eq!(completed.result_id, Some(result_id));
    assert!(
        claim_task(&pool, task.id, now, Duration::seconds(60))
            .await
            .unwrap()
            .is_none()
    );
    assert_eq!(
        retry_task(&pool, request.user_id, task.id, now)
            .await
            .unwrap_err()
            .code,
        Some("task_not_retryable")
    );
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn recovery_requeues_before_provider_but_fences_uncertain_execution() {
    let (pool, request) = fixture().await;
    let task = submit(&pool, &request, "recover").await;
    let now = Utc::now();
    let old = claim_task(&pool, task.id, now, Duration::seconds(1))
        .await
        .unwrap()
        .unwrap();
    let later = now + Duration::seconds(2);
    recover_expired_claims(&pool, later).await.unwrap();
    assert_eq!(
        get_task(&pool, request.user_id, task.id)
            .await
            .unwrap()
            .status,
        SocialTaskStatus::Queued
    );
    assert_eq!(
        mark_provider_started(&pool, &old, later)
            .await
            .unwrap_err()
            .code,
        Some("task_claim_lost")
    );
    let new = claim_task(&pool, task.id, later, Duration::seconds(1))
        .await
        .unwrap()
        .unwrap();
    mark_provider_started(&pool, &new, later).await.unwrap();
    let expired = later + Duration::seconds(2);
    recover_expired_claims(&pool, expired).await.unwrap();
    let uncertain = get_task(&pool, request.user_id, task.id).await.unwrap();
    assert_eq!(uncertain.status, SocialTaskStatus::Uncertain);
    assert!(!uncertain.retryable);
    assert_eq!(
        retry_task(&pool, request.user_id, task.id, expired)
            .await
            .unwrap_err()
            .code,
        Some("task_not_retryable")
    );
    let mut tx = pool.begin().await.unwrap();
    assert_eq!(
        finish_task(
            &mut tx,
            &new,
            &TaskCompletion::Completed {
                result_id: Uuid::new_v4()
            },
            expired
        )
        .await
        .unwrap_err()
        .code,
        Some("task_claim_lost")
    );
    tx.rollback().await.unwrap();
    cleanup(pool, request.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn confirmed_failure_can_retry_without_duplicating_outbox() {
    let (pool, request) = fixture().await;
    let task = submit(&pool, &request, "failure").await;
    let now = Utc::now();
    let claim = claim_task(&pool, task.id, now, Duration::seconds(60))
        .await
        .unwrap()
        .unwrap();
    let mut tx = pool.begin().await.unwrap();
    finish_task(
        &mut tx,
        &claim,
        &TaskCompletion::Failed {
            code: "memory_unavailable",
            message: "Memory recall unavailable".into(),
            retryable: true,
        },
        now,
    )
    .await
    .unwrap();
    tx.commit().await.unwrap();
    let (a, b) = tokio::join!(
        retry_task(&pool, request.user_id, task.id, now),
        retry_task(&pool, request.user_id, task.id, now)
    );
    assert_eq!(a.unwrap().status, SocialTaskStatus::Queued);
    assert_eq!(b.unwrap().status, SocialTaskStatus::Queued);
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM social_generation_outbox WHERE job_id = $1")
            .bind(task.id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(count, 1);
    cleanup(pool, request.user_id).await;
}

/// Holds the task's row lock from an open transaction while `generate` is in
/// flight, so `renew_claim` can only finish after the operation itself commits
/// or rolls back. Releasing that lock requires the operation future to be
/// polled again.
struct RowLockModel {
    pool: PgPool,
    locked: Arc<Notify>,
    release: Arc<Notify>,
    renewed: Arc<Notify>,
}

#[async_trait]
impl SocialTextModel for RowLockModel {
    async fn prepare(
        &self,
        user_id: Uuid,
        kind: SocialTaskKind,
    ) -> Result<PreparedSocialModel, ApiError> {
        TextModel {
            prompts: Default::default(),
            fail: false,
        }
        .prepare(user_id, kind)
        .await
    }

    async fn generate(
        &self,
        claim: &TaskClaim,
        _: PreparedSocialModel,
        _: &str,
    ) -> Result<GeneratedSocialText, ApiError> {
        // Mirrors the production shape: the operation owns an open transaction
        // that holds this task's row while the renewal tries to update it.
        let mut tx = self.pool.begin().await?;
        sqlx::query("SELECT 1 FROM social_generation_tasks WHERE job_id=$1 FOR UPDATE")
            .bind(claim.task.id)
            .fetch_one(tx.as_mut())
            .await?;
        self.locked.notify_one();
        self.release.notified().await;
        tx.rollback().await?;
        // Stay in flight until the blocked renewal has actually completed, so
        // the assertion below observes real progress from both futures.
        self.renewed.notified().await;
        Ok(GeneratedSocialText {
            content: "租约锁竞争下的日记".into(),
            usage: None,
        })
    }
}

async fn lease_expires_at(pool: &PgPool, task: Uuid) -> Option<DateTime<Utc>> {
    sqlx::query_scalar("SELECT lease_expires_at FROM social_generation_tasks WHERE job_id=$1")
        .bind(task)
        .fetch_one(pool)
        .await
        .unwrap()
}

/// True while a backend of this database waits on a row lock for the renewal
/// UPDATE, i.e. `renew_claim` is blocked by a transaction this worker holds.
async fn renewal_waits_for_row_lock(pool: &PgPool) -> bool {
    sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE datname=current_database() \
         AND wait_event_type='Lock' AND query LIKE '%lease_expires_at%')",
    )
    .fetch_one(pool)
    .await
    .unwrap()
}

async fn wait_for_renewal_row_lock(pool: &PgPool) {
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(10);
    while std::time::Instant::now() < deadline {
        if renewal_waits_for_row_lock(pool).await {
            return;
        }
        tokio::time::sleep(std::time::Duration::from_millis(10)).await;
    }
    panic!("renew_claim never waited on the row lock held by the operation");
}

async fn wait_for_lease_extension(pool: &PgPool, task: Uuid, claimed: DateTime<Utc>) {
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(10);
    while std::time::Instant::now() < deadline {
        if lease_expires_at(pool, task)
            .await
            .is_some_and(|lease| lease > claimed)
        {
            return;
        }
        tokio::time::sleep(std::time::Duration::from_millis(10)).await;
    }
    panic!("renew_claim never extended the lease while the operation was in flight");
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
async fn renewal_blocked_on_the_operation_row_still_lets_the_operation_finish() {
    let (pool, mut request) = fixture().await;
    request.kind = SocialTaskKind::Moment;
    request.target_date = None;
    request.input = json!({"character_id":request.character_id,"trigger_type":"manual"});
    let task = submit(&pool, &request, "renewal-lock").await;
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    let model = RowLockModel {
        pool: pool.clone(),
        locked: Arc::new(Notify::new()),
        release: Arc::new(Notify::new()),
        renewed: Arc::new(Notify::new()),
    };
    let lease = Duration::seconds(3);
    let execute = execute_task(&state, &pool, &model, task.id, lease);
    let drive = async {
        model.locked.notified().await;
        let claimed = lease_expires_at(&pool, task.id)
            .await
            .expect("a claimed task holds a lease");
        wait_for_renewal_row_lock(&pool).await;
        // The renewal is blocked on this worker's own row. Only continuing to
        // poll the operation can release it: the mocked generate is still
        // suspended here holding the lock.
        model.release.notify_one();
        wait_for_lease_extension(&pool, task.id, claimed).await;
        model.renewed.notify_one();
    };
    let (result, ()) = tokio::time::timeout(std::time::Duration::from_secs(20), async {
        tokio::join!(execute, drive)
    })
    .await
    .expect("execute_task must keep polling the operation while renew_claim waits on its row");
    result.unwrap();
    let finished = get_task(&pool, request.user_id, task.id).await.unwrap();
    assert_eq!(finished.status, SocialTaskStatus::Completed);
    assert!(lease_expires_at(&pool, task.id).await.is_none());
    cleanup(pool, request.user_id).await;
}
