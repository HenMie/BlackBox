use super::*;
use crate::public_api::conversations::assistant_stream_frame;
use crate::public_api::idempotency::{RunClaim, claim_run};

const DATABASE_ENV: &str = "BLACKBOX_RUN_TEST_DATABASE_URL";

async fn fixture() -> (PgPool, RunIdentity, PgRunJournal) {
    let url = std::env::var(DATABASE_ENV)
        .expect("Set BLACKBOX_RUN_TEST_DATABASE_URL to the isolated migrated test database");
    let pool = sqlx::postgres::PgPoolOptions::new()
        .max_connections(4)
        .connect(&url)
        .await
        .unwrap();
    let user_id = Uuid::new_v4();
    let profile_id = Uuid::new_v4();
    let character_id = Uuid::new_v4();
    let conversation_id = Uuid::new_v4();
    let identity = RunIdentity {
        user_id,
        conversation_id,
        user_message_id: Uuid::new_v4(),
        assistant_message_id: Uuid::new_v4(),
        operation: format!("conversation.run:{conversation_id}"),
        key: Uuid::new_v4().to_string(),
    };
    let mut tx = pool.begin().await.unwrap();
    sqlx::query("INSERT INTO users(id,email,password_hash,username,timezone,status) VALUES($1,$2,'test-only','run-journal-test','UTC','active')")
        .bind(user_id).bind(format!("run-test-{user_id}@example.invalid")).execute(tx.as_mut()).await.unwrap();
    sqlx::query(
        "INSERT INTO user_profiles(id,user_id,username,is_default) VALUES($1,$2,'test',TRUE)",
    )
    .bind(profile_id)
    .bind(user_id)
    .execute(tx.as_mut())
    .await
    .unwrap();
    sqlx::query("INSERT INTO ai_characters(id,user_id,name,is_default,memory_enabled) VALUES($1,$2,'test',TRUE,FALSE)")
        .bind(character_id).bind(user_id).execute(tx.as_mut()).await.unwrap();
    sqlx::query("INSERT INTO conversations(id,user_id,character_id,user_profile_id,status) VALUES($1,$2,$3,$4,'active')")
        .bind(conversation_id).bind(user_id).bind(character_id).bind(profile_id).execute(tx.as_mut()).await.unwrap();
    sqlx::query("INSERT INTO chat_messages(id,conversation_id,role,parts,status) VALUES($1,$2,'user','[]','complete')")
        .bind(identity.user_message_id).bind(conversation_id).execute(tx.as_mut()).await.unwrap();
    sqlx::query("INSERT INTO chat_messages(id,conversation_id,parent_id,role,parts,status) VALUES($1,$2,$3,'assistant','[]','running')")
        .bind(identity.assistant_message_id).bind(conversation_id).bind(identity.user_message_id).execute(tx.as_mut()).await.unwrap();
    assert!(matches!(
        claim_run(
            &mut tx,
            user_id,
            &identity.operation,
            &identity.key,
            "test-hash"
        )
        .await
        .unwrap(),
        RunClaim::New
    ));
    let mut journal = PgRunJournal::acquire(&pool, identity.clone())
        .await
        .unwrap();
    journal.initialize(&mut tx).await.unwrap();
    tx.commit().await.unwrap();
    (pool, identity, journal)
}

async fn close_owner(mut journal: PgRunJournal) {
    sqlx::query("SELECT pg_advisory_unlock_all()")
        .execute(&mut journal.connection)
        .await
        .unwrap();
    journal.connection.close().await.unwrap();
}

async fn cleanup(pool: PgPool, user_id: Uuid) {
    sqlx::query("DELETE FROM users WHERE id = $1")
        .bind(user_id)
        .execute(&pool)
        .await
        .unwrap();
    pool.close().await;
}

fn usage(identity: &RunIdentity) -> TokenUsageLedgerWrite {
    TokenUsageLedgerWrite {
        user_id: identity.user_id,
        conversation_id: Some(identity.conversation_id),
        model_preset_id: None,
        provider: "test".into(),
        model: "test-model".into(),
        task_type: "main_chat".into(),
        prompt_tokens: 10,
        cache_write_prompt_tokens: 0,
        cache_read_prompt_tokens: 2,
        completion_tokens: 5,
        total_tokens: 15,
        estimated_cost: 0.001,
        effective_config: serde_json::json!({}),
    }
}

async fn append_partial(journal: &mut PgRunJournal) -> u64 {
    let mut sequence = 0;
    for content in ["第一段", "👋第二段"] {
        let frame = assistant_stream_frame(
            &mut sequence,
            "content_chunk",
            json!({
                "message_id": journal.identity.assistant_message_id, "content": content,
            }),
        );
        journal.append(sequence, &frame).await.unwrap();
    }
    sequence
}

fn terminal(sequence: &mut u64, identity: &RunIdentity) -> String {
    assistant_stream_frame(
        sequence,
        "done",
        json!({
            "message_id": identity.assistant_message_id, "finishReason": "stop", "status":"complete",
        }),
    )
}

async fn message(pool: &PgPool, identity: &RunIdentity) -> (String, String) {
    sqlx::query_as("SELECT status, parts->0->>'text' FROM chat_messages WHERE id = $1")
        .bind(identity.assistant_message_id)
        .fetch_one(pool)
        .await
        .unwrap()
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn final_message_usage_and_replay_commit_together() {
    let (pool, identity, mut journal) = fixture().await;
    let mut sequence = append_partial(&mut journal).await;
    let usage = usage(&identity);
    journal.save_usage(&usage).await.unwrap();
    let completion = RunCompletion {
        outcome: RunOutcome::Completed,
        content: "第一段👋第二段".into(),
        metadata: json!({}),
        usage: Some(usage),
    };
    let done = terminal(&mut sequence, &identity);
    journal.finish(sequence, &done, &completion).await.unwrap();
    assert_eq!(
        message(&pool, &identity).await,
        ("complete".into(), completion.content.clone())
    );
    let count: i64 =
        sqlx::query_scalar("SELECT count(*) FROM token_usage_ledger WHERE user_id = $1")
            .bind(identity.user_id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(count, 1);
    let mut tx = pool.begin().await.unwrap();
    let RunClaim::Replay { body, .. } = claim_run(
        &mut tx,
        identity.user_id,
        &identity.operation,
        &identity.key,
        "test-hash",
    )
    .await
    .unwrap() else {
        panic!("expected replay")
    };
    tx.commit().await.unwrap();
    let replay = body["frames"].as_str().unwrap();
    assert!(replay.contains("第一段"));
    assert!(replay.contains("👋第二段"));
    assert!(replay.ends_with(&done));
    assert!(journal.finish(sequence, &done, &completion).await.is_err());
    let after: i64 =
        sqlx::query_scalar("SELECT count(*) FROM token_usage_ledger WHERE user_id = $1")
            .bind(identity.user_id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(after, 1);
    close_owner(journal).await;
    cleanup(pool, identity.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn interrupted_owner_recovers_partial_text_without_new_usage() {
    let (pool, identity, mut journal) = fixture().await;
    append_partial(&mut journal).await;
    close_owner(journal).await;
    let mut recovered = PgRunJournal::acquire(&pool, identity.clone())
        .await
        .unwrap();
    let replay = recovered.recover_interrupted().await.unwrap();
    assert!(replay.contains("run_interrupted"));
    assert!(replay.contains("\"finishReason\":\"interrupted\""));
    assert_eq!(
        message(&pool, &identity).await,
        ("incomplete".into(), "第一段👋第二段".into())
    );
    let count: i64 =
        sqlx::query_scalar("SELECT count(*) FROM token_usage_ledger WHERE user_id = $1")
            .bind(identity.user_id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(count, 0);
    close_owner(recovered).await;
    cleanup(pool, identity.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn live_owner_cannot_be_replaced_by_a_reconnecting_request() {
    let (pool, identity, journal) = fixture().await;
    let error = match PgRunJournal::acquire(&pool, identity.clone()).await {
        Ok(_) => panic!("a live owner must remain exclusive"),
        Err(error) => error,
    };
    assert_eq!(error.status, StatusCode::CONFLICT);
    assert_eq!(error.code, Some("run_in_progress"));
    close_owner(journal).await;
    cleanup(pool, identity.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn failed_finalization_rolls_back_message_terminal_and_usage() {
    let (pool, identity, mut journal) = fixture().await;
    let mut sequence = append_partial(&mut journal).await;
    let mut invalid_usage = usage(&identity);
    invalid_usage.model_preset_id = Some(Uuid::new_v4());
    let completion = RunCompletion {
        outcome: RunOutcome::Completed,
        content: "第一段👋第二段".into(),
        metadata: json!({}),
        usage: Some(invalid_usage),
    };
    let done = terminal(&mut sequence, &identity);
    assert!(journal.finish(sequence, &done, &completion).await.is_err());
    let status: String = sqlx::query_scalar("SELECT status FROM chat_messages WHERE id = $1")
        .bind(identity.assistant_message_id)
        .fetch_one(&pool)
        .await
        .unwrap();
    assert_eq!(status, "running");
    let frames: i64 = sqlx::query_scalar("SELECT count(*) FROM chat_run_events WHERE user_id = $1")
        .bind(identity.user_id)
        .fetch_one(&pool)
        .await
        .unwrap();
    assert_eq!(
        frames, 2,
        "uncommitted done must not enter the replay journal"
    );
    let count: i64 =
        sqlx::query_scalar("SELECT count(*) FROM token_usage_ledger WHERE user_id = $1")
            .bind(identity.user_id)
            .fetch_one(&pool)
            .await
            .unwrap();
    assert_eq!(count, 0);
    close_owner(journal).await;
    cleanup(pool, identity.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn cancellation_wins_if_requested_before_final_commit() {
    let (pool, identity, mut journal) = fixture().await;
    let mut sequence = append_partial(&mut journal).await;
    sqlx::query(
        "UPDATE chat_run_records SET cancel_requested = TRUE WHERE assistant_message_id = $1",
    )
    .bind(identity.assistant_message_id)
    .execute(&pool)
    .await
    .unwrap();
    let done = terminal(&mut sequence, &identity);
    let committed = journal
        .finish(
            sequence,
            &done,
            &RunCompletion {
                outcome: RunOutcome::Completed,
                content: "第一段👋第二段".into(),
                metadata: json!({}),
                usage: None,
            },
        )
        .await
        .unwrap();
    assert_eq!(committed.outcome, RunOutcome::Cancelled);
    assert!(committed.frame.contains("\"finishReason\":\"cancelled\""));
    assert_eq!(message(&pool, &identity).await.0, "cancelled");
    close_owner(journal).await;
    cleanup(pool, identity.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn expiry_does_not_delete_a_running_journal() {
    let (pool, identity, mut journal) = fixture().await;
    let mut sequence = append_partial(&mut journal).await;
    sqlx::query(
        "UPDATE idempotency_records SET expires_at = NOW() - INTERVAL '1 day' WHERE user_id = $1",
    )
    .bind(identity.user_id)
    .execute(&pool)
    .await
    .unwrap();
    let mut tx = pool.begin().await.unwrap();
    assert!(matches!(
        claim_run(
            &mut tx,
            identity.user_id,
            &identity.operation,
            &identity.key,
            "test-hash"
        )
        .await
        .unwrap(),
        RunClaim::InProgress
    ));
    tx.commit().await.unwrap();
    let count: i64 = sqlx::query_scalar("SELECT count(*) FROM chat_run_events WHERE user_id = $1")
        .bind(identity.user_id)
        .fetch_one(&pool)
        .await
        .unwrap();
    assert_eq!(count, 2);
    let done = terminal(&mut sequence, &identity);
    journal
        .finish(
            sequence,
            &done,
            &RunCompletion {
                outcome: RunOutcome::Completed,
                content: "第一段👋第二段".into(),
                metadata: json!({}),
                usage: None,
            },
        )
        .await
        .unwrap();
    let mut tx = pool.begin().await.unwrap();
    assert!(matches!(
        claim_run(
            &mut tx,
            identity.user_id,
            &identity.operation,
            &identity.key,
            "test-hash"
        )
        .await
        .unwrap(),
        RunClaim::Replay { .. }
    ));
    tx.commit().await.unwrap();
    close_owner(journal).await;
    cleanup(pool, identity.user_id).await;
}

mod api;

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn cancelling_an_abandoned_run_finishes_it_immediately() {
    let (pool, identity, mut journal) = fixture().await;
    append_partial(&mut journal).await;
    close_owner(journal).await;
    let mut state = crate::app::AppState::test_stub();
    state.db_pool = Some(pool.clone());
    let user = crate::public_api::middleware::load_user_by_id(&pool, identity.user_id)
        .await
        .unwrap()
        .unwrap();
    let (_, axum::Json(result)) = cancel_run(
        axum::extract::Path((identity.conversation_id, identity.assistant_message_id)),
        axum::extract::State(state),
        user,
    )
    .await
    .unwrap();
    assert_eq!(result.status, "cancelled");
    assert_eq!(
        message(&pool, &identity).await,
        ("cancelled".into(), "第一段👋第二段".into())
    );
    let mut journal = PgRunJournal::acquire(&pool, identity.clone())
        .await
        .unwrap();
    let replay = journal.replay().await.unwrap();
    assert!(!replay.contains("run_interrupted"));
    assert!(replay.contains("\"finishReason\":\"cancelled\""));
    close_owner(journal).await;
    cleanup(pool, identity.user_id).await;
}

#[tokio::test]
#[ignore = "requires isolated PostgreSQL; set BLACKBOX_RUN_TEST_DATABASE_URL and run --ignored"]
async fn final_commit_releases_ownership_before_http_delivery_finishes() {
    let (pool, identity, mut journal) = fixture().await;
    let mut sequence = append_partial(&mut journal).await;
    let done = terminal(&mut sequence, &identity);
    journal
        .finish(
            sequence,
            &done,
            &RunCompletion {
                outcome: RunOutcome::Completed,
                content: "第一段👋第二段".into(),
                metadata: json!({}),
                usage: None,
            },
        )
        .await
        .unwrap();
    // The original journal and its connection deliberately remain alive, as
    // they do while a slow client is still draining its HTTP response.
    let mut replay_owner = PgRunJournal::acquire(&pool, identity.clone())
        .await
        .unwrap();
    assert!(replay_owner.replay().await.unwrap().ends_with(&done));
    close_owner(replay_owner).await;
    close_owner(journal).await;
    cleanup(pool, identity.user_id).await;
}
