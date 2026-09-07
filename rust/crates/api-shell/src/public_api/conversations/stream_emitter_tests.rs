use std::sync::{Arc, Mutex};

use async_trait::async_trait;
use blackbox_runtime_kernel::TokenUsageLedgerWrite;
use futures_util::{FutureExt, StreamExt};
use serde_json::json;
use tokio::sync::{Notify, mpsc, oneshot};

use super::*;
use crate::public_api::run_journal::{CommittedRun, RunCompletion, RunJournalPort, RunOutcome};

#[derive(Default)]
struct JournalState {
    frames: Vec<String>,
    completion: Option<RunCompletion>,
    cancel_requested: bool,
}

struct MemoryJournal {
    state: Arc<Mutex<JournalState>>,
    append_entered: Option<Arc<Notify>>,
    append_release: Option<oneshot::Receiver<()>>,
    finish_entered: Option<Arc<Notify>>,
    finish_release: Option<oneshot::Receiver<()>>,
    fail_append: bool,
}

impl MemoryJournal {
    fn new(state: Arc<Mutex<JournalState>>) -> Self {
        Self {
            state,
            append_entered: None,
            append_release: None,
            finish_entered: None,
            finish_release: None,
            fail_append: false,
        }
    }
}

#[async_trait]
impl RunJournalPort for MemoryJournal {
    async fn append(&mut self, _event_id: u64, frame: &str) -> Result<(), ApiError> {
        if let Some(entered) = &self.append_entered {
            entered.notify_one();
        }
        if let Some(release) = self.append_release.take() {
            release.await.unwrap();
        }
        if self.fail_append {
            return Err(ApiError::internal("test journal failure"));
        }
        self.state.lock().unwrap().frames.push(frame.to_owned());
        Ok(())
    }
    async fn save_usage(&mut self, _usage: &TokenUsageLedgerWrite) -> Result<(), ApiError> {
        Ok(())
    }
    async fn save_generated(&mut self, _content: &str, _metadata: &Value) -> Result<(), ApiError> {
        Ok(())
    }
    async fn cancel_requested(&mut self) -> Result<bool, ApiError> {
        Ok(self.state.lock().unwrap().cancel_requested)
    }
    async fn finish(
        &mut self,
        _event_id: u64,
        frame: &str,
        completion: &RunCompletion,
    ) -> Result<CommittedRun, ApiError> {
        if let Some(entered) = &self.finish_entered {
            entered.notify_one();
        }
        if let Some(release) = self.finish_release.take() {
            release.await.unwrap();
        }
        let mut state = self.state.lock().unwrap();
        state.frames.push(frame.to_owned());
        state.completion = Some(completion.clone());
        Ok(CommittedRun {
            frame: frame.to_owned(),
            outcome: completion.outcome,
        })
    }
}

#[tokio::test]
async fn content_is_durable_before_it_reaches_the_http_body() {
    let state = Arc::new(Mutex::new(JournalState::default()));
    let entered = Arc::new(Notify::new());
    let (release, released) = oneshot::channel();
    let mut journal = MemoryJournal::new(state.clone());
    journal.append_entered = Some(entered.clone());
    journal.append_release = Some(released);
    let (sender, receiver) = mpsc::channel(1);
    let mut body = assistant_stream_channel_response(StatusCode::OK, receiver)
        .into_body()
        .into_data_stream();
    let task = tokio::spawn(async move {
        let mut emitter = AssistantStreamEmitter::new(sender, Uuid::nil(), Box::new(journal));
        emitter
            .emit("content_chunk", json!({"content":"first"}))
            .await
            .unwrap();
    });
    tokio::time::timeout(StdDuration::from_secs(5), entered.notified())
        .await
        .unwrap();
    assert!(body.next().now_or_never().is_none());
    assert!(state.lock().unwrap().frames.is_empty());
    release.send(()).unwrap();
    let frame = body.next().await.unwrap().unwrap();
    assert!(std::str::from_utf8(&frame).unwrap().contains("first"));
    assert_eq!(state.lock().unwrap().frames.len(), 1);
    task.await.unwrap();
}

#[tokio::test]
async fn a_disconnected_consumer_does_not_cancel_generation() {
    let state = Arc::new(Mutex::new(JournalState::default()));
    let journal = MemoryJournal::new(state.clone());
    let (sender, receiver) = mpsc::channel(1);
    drop(receiver);
    let mut emitter = AssistantStreamEmitter::new(sender, Uuid::nil(), Box::new(journal));
    let value = emitter
        .wait_with_heartbeats("generation", async { "reply" })
        .await
        .unwrap();
    assert_eq!(value, "reply");
    emitter
        .emit("content_chunk", json!({"content":value}))
        .await
        .unwrap();
    emitter.finish(RunOutcome::Completed, "stop").await.unwrap();
    let state = state.lock().unwrap();
    assert_eq!(state.frames.len(), 2);
    assert_eq!(state.completion.as_ref().unwrap().content, "reply");
}

#[tokio::test]
async fn journal_failure_does_not_publish_unacknowledged_content() {
    let state = Arc::new(Mutex::new(JournalState::default()));
    let mut journal = MemoryJournal::new(state.clone());
    journal.fail_append = true;
    let (sender, mut receiver) = mpsc::channel(1);
    let mut emitter = AssistantStreamEmitter::new(sender, Uuid::nil(), Box::new(journal));
    assert!(
        emitter
            .emit("content_chunk", json!({"content":"uncommitted"}))
            .await
            .is_err()
    );
    assert!(emitter.content.is_empty());
    assert_eq!(
        emitter.seq, 0,
        "a failed journal append must not create a replay sequence gap"
    );
    assert!(receiver.try_recv().is_err());
    assert!(state.lock().unwrap().frames.is_empty());
}

#[tokio::test]
async fn done_is_published_only_after_final_commit() {
    let state = Arc::new(Mutex::new(JournalState::default()));
    let entered = Arc::new(Notify::new());
    let (release, released) = oneshot::channel();
    let mut journal = MemoryJournal::new(state.clone());
    journal.finish_entered = Some(entered.clone());
    journal.finish_release = Some(released);
    let (sender, mut receiver) = mpsc::channel(1);
    let task = tokio::spawn(async move {
        let mut emitter = AssistantStreamEmitter::new(sender, Uuid::nil(), Box::new(journal));
        emitter.finish(RunOutcome::Completed, "stop").await.unwrap();
    });
    tokio::time::timeout(StdDuration::from_secs(5), entered.notified())
        .await
        .unwrap();
    assert!(receiver.try_recv().is_err());
    assert!(state.lock().unwrap().completion.is_none());
    release.send(()).unwrap();
    let frame = receiver.recv().await.unwrap();
    assert!(frame.contains("event: done"));
    assert!(frame.contains("\"message_id\""));
    assert!(state.lock().unwrap().completion.is_some());
    task.await.unwrap();
}

#[tokio::test]
async fn failed_generation_preserves_received_text_and_unknown_usage() {
    let state = Arc::new(Mutex::new(JournalState::default()));
    let (sender, mut receiver) = mpsc::channel(4);
    let mut emitter = AssistantStreamEmitter::new(
        sender,
        Uuid::nil(),
        Box::new(MemoryJournal::new(state.clone())),
    );
    emitter
        .emit("content_chunk", json!({"content":"partial"}))
        .await
        .unwrap();
    emitter.finish(RunOutcome::Error, "error").await.unwrap();
    let completion = state.lock().unwrap().completion.clone().unwrap();
    assert_eq!(completion.content, "partial");
    assert_eq!(completion.outcome, RunOutcome::Error);
    assert!(completion.usage.is_none());
    receiver.recv().await.unwrap();
    let done = receiver.recv().await.unwrap();
    assert!(done.contains("\"inputTokens\":null"));
    assert!(done.contains("\"status\":\"unknown\""));
}

#[tokio::test]
async fn cancellation_finalizes_even_while_the_consumer_queue_is_full() {
    let state = Arc::new(Mutex::new(JournalState {
        cancel_requested: true,
        ..Default::default()
    }));
    let finished = Arc::new(Notify::new());
    let mut journal = MemoryJournal::new(state.clone());
    journal.finish_entered = Some(finished.clone());
    let (sender, mut receiver) = mpsc::channel(1);
    sender
        .send("occupied transport slot".to_owned())
        .await
        .unwrap();
    let task = tokio::spawn(async move {
        let mut emitter = AssistantStreamEmitter::new(sender, Uuid::nil(), Box::new(journal));
        let result = emitter
            .emit("content_chunk", json!({"content":"durable partial"}))
            .await;
        assert!(matches!(result, Err(ChatSseProductionError::Cancelled)));
        emitter
            .finish(RunOutcome::Cancelled, "cancelled")
            .await
            .unwrap();
    });
    let entered = tokio::time::timeout(StdDuration::from_secs(1), finished.notified()).await;
    if entered.is_err() {
        task.abort();
    }
    assert!(
        entered.is_ok(),
        "a blocked transport must not prevent cancellation finalization"
    );
    assert_eq!(
        state.lock().unwrap().completion.as_ref().unwrap().outcome,
        RunOutcome::Cancelled
    );
    assert_eq!(receiver.recv().await.unwrap(), "occupied transport slot");
    let content = receiver.recv().await.unwrap();
    let done = receiver.recv().await.unwrap();
    assert!(content.contains("durable partial"));
    assert!(done.contains("\"finishReason\":\"cancelled\""));
    task.await.unwrap();
}
