//! Targeted cadence tests for the moments/diary worker loop.
//!
//! The loop itself (`backend_runtime::run_moments_diary_domain_worker`) needs a
//! live database and Redis, so these tests cover the decision it makes: when
//! maintenance is due and when an idle worker is allowed to sleep.
//! [`WorkerLoop`] replays the loop's exact shape against a fake clock and a
//! fake queue.
use super::*;

const INTERVAL: StdDuration = StdDuration::from_millis(1_000);

/// Mirrors the body of `backend_runtime::run_moments_diary_domain_worker`:
/// maintenance when due, then one consume; sleep only when the consume was
/// empty.
struct WorkerLoop {
    cadence: WorkerCadence,
    now: Instant,
    queued: usize,
    consumed: usize,
    maintenance_runs: usize,
    waits: Vec<StdDuration>,
}

impl WorkerLoop {
    fn new(queued: usize) -> Self {
        Self {
            cadence: WorkerCadence::new(INTERVAL),
            now: Instant::now(),
            queued,
            consumed: 0,
            maintenance_runs: 0,
            waits: Vec::new(),
        }
    }

    fn step(&mut self) {
        if self.cadence.maintenance_due(self.now) {
            self.maintenance_runs += 1;
        }
        if self.queued > 0 {
            self.queued -= 1;
            self.consumed += 1;
            return;
        }
        let wait = self.cadence.idle_wait(self.now);
        self.waits.push(wait);
        self.now += wait;
    }
}

#[test]
fn maintenance_is_periodic_not_per_consume() {
    let mut cadence = WorkerCadence::new(INTERVAL);
    let start = Instant::now();

    assert!(cadence.maintenance_due(start));
    assert!(!cadence.maintenance_due(start));
    assert!(!cadence.maintenance_due(start + INTERVAL - StdDuration::from_millis(1)));
    assert!(cadence.maintenance_due(start + INTERVAL));
    assert!(!cadence.maintenance_due(start + INTERVAL));
}

#[test]
fn busy_worker_keeps_consuming_without_waiting() {
    let mut worker = WorkerLoop::new(4);
    let start = worker.now;

    while worker.queued > 0 {
        worker.step();
    }

    assert_eq!(worker.consumed, 4);
    assert!(
        worker.waits.is_empty(),
        "a worker with work available must not sleep"
    );
    assert_eq!(worker.now, start, "draining must not advance the clock");
    assert_eq!(
        worker.maintenance_runs, 1,
        "maintenance stays on its interval while the queue is drained"
    );
}

#[test]
fn idle_worker_sleeps_until_the_next_maintenance_pass() {
    let mut worker = WorkerLoop::new(1);

    worker.step(); // maintenance + consume
    assert!(worker.waits.is_empty());

    worker.step(); // empty queue: sleeps the remainder of the interval
    assert_eq!(worker.waits, vec![INTERVAL]);
    assert_eq!(worker.consumed, 1);

    // The sleep lands exactly on the next maintenance pass, which then runs.
    worker.step();
    assert_eq!(worker.maintenance_runs, 2);
    assert_eq!(worker.waits, vec![INTERVAL, INTERVAL]);
}

#[test]
fn idle_worker_keeps_maintenance_on_its_period() {
    let mut worker = WorkerLoop::new(0);
    let start = worker.now;

    for _ in 0..5 {
        worker.step();
    }

    assert_eq!(worker.maintenance_runs, 5);
    assert_eq!(worker.consumed, 0);
    assert!(worker.waits.iter().all(|wait| *wait == INTERVAL));
    assert_eq!(worker.now, start + INTERVAL * 5);
}

#[test]
fn idle_wait_never_outlasts_the_next_maintenance_pass() {
    let mut cadence = WorkerCadence::new(INTERVAL);
    let start = Instant::now();

    assert!(cadence.maintenance_due(start));
    assert_eq!(cadence.idle_wait(start), INTERVAL);
    assert_eq!(cadence.idle_wait(start + INTERVAL / 2), INTERVAL / 2);
    assert_eq!(cadence.idle_wait(start + INTERVAL), StdDuration::ZERO);
}

#[test]
fn work_announced_by_maintenance_is_consumed_immediately() {
    let mut worker = WorkerLoop::new(0);

    worker.step(); // maintenance pass with an empty queue -> sleeps
    assert_eq!(worker.waits, vec![INTERVAL]);

    worker.queued = 1; // outbox dispatch announced a task while the worker slept
    worker.step(); // maintenance runs, then consumes: no sleep in between

    assert_eq!(worker.consumed, 1);
    assert_eq!(
        worker.waits,
        vec![INTERVAL],
        "consuming work must not add a wait"
    );
    assert_eq!(worker.maintenance_runs, 2);
}

#[test]
fn brpop_timeout_is_always_strictly_positive_and_bounded() {
    assert_eq!(brpop_timeout_secs(StdDuration::from_millis(1)), 0.05);
    assert_eq!(brpop_timeout_secs(StdDuration::from_millis(500)), 0.5);
    assert_eq!(brpop_timeout_secs(StdDuration::from_secs(120)), 30.0);
}

#[test]
fn queue_from_state_routes_diary_and_moments_separately() {
    let mut state = AppState::test_stub();
    assert!(queue_from_state(&state).is_none());

    state.redis_client = Some(redis::Client::open("redis://127.0.0.1:6379/0").unwrap());
    state.moments_queue_name = "custom-moments".into();
    state.diary_queue_name = "custom-diary".into();

    let queue = queue_from_state(&state).expect("queue should build when redis is configured");
    assert_eq!(queue.name(SocialTaskKind::Diary), "custom-diary:tasks-v1");
    assert_eq!(
        queue.name(SocialTaskKind::Moment),
        "custom-moments:tasks-v1"
    );
    assert_eq!(
        queue.name(SocialTaskKind::MomentReply),
        "custom-moments:tasks-v1"
    );
}

#[tokio::test]
async fn notify_task_best_effort_skips_when_unconfigured_or_not_queued() {
    let state = AppState::test_stub();
    let now = Utc::now();
    let queued = SocialGenerationTask {
        id: Uuid::new_v4(),
        character_id: Uuid::new_v4(),
        kind: SocialTaskKind::Diary,
        status: SocialTaskStatus::Queued,
        attempt: 0,
        target_date: None,
        source_interaction_id: None,
        result_id: None,
        error_code: None,
        error_message: None,
        retryable: false,
        created_at: now,
        updated_at: now,
    };
    notify_task_best_effort(&state, &queued).await;

    let mut configured = AppState::test_stub();
    configured.redis_client = Some(redis::Client::open("redis://127.0.0.1:1/0").unwrap());
    let mut completed = queued;
    completed.status = SocialTaskStatus::Completed;
    // Must short-circuit without touching Redis when status != Queued.
    notify_task_best_effort(&configured, &completed).await;
}

/// Real-Redis coverage for `RedisSocialTaskQueue::publish`.
///
/// The queue's contract is only observable against a real server: `LPOS`/`LPUSH`
/// run as one script, and `receive` drains from the opposite end with `RPOP`.
/// Every test builds a random key for its own kind and deletes only that key, so
/// these never read or clear a queue that is not theirs.
mod publish_dedup {
    use super::*;

    async fn isolated_queue(kind: SocialTaskKind) -> (RedisSocialTaskQueue, String) {
        let redis_url =
            std::env::var("BLACKBOX_SOCIAL_TEST_REDIS_URL").expect("Set an isolated Redis URL");
        let key = format!("social-test-publish-{}:{}", Uuid::new_v4(), kind.as_str());
        let queue = RedisSocialTaskQueue {
            client: redis::Client::open(redis_url).expect("isolated Redis URL must parse"),
            moments_queue: key.clone(),
            diary_queue: key.clone(),
        };
        (queue, key)
    }

    async fn cleanup(queue: &RedisSocialTaskQueue, key: &str) {
        use redis::AsyncCommands;
        let mut connection = queue
            .client
            .get_multiplexed_async_connection()
            .await
            .unwrap();
        let removed: i64 = connection.del(key).await.unwrap();
        assert!(removed <= 1, "cleanup must touch only the test key");
    }

    #[tokio::test]
    #[ignore = "requires isolated Redis; set BLACKBOX_SOCIAL_TEST_REDIS_URL"]
    async fn repeated_publish_leaves_one_notification() {
        let (queue, key) = isolated_queue(SocialTaskKind::Moment).await;
        let task = Uuid::new_v4();

        // The outbox retries until its row is cleared, so the same id is
        // published many times while it is still queued.
        for _ in 0..5 {
            queue.publish(task, SocialTaskKind::Moment).await.unwrap();
        }

        use redis::AsyncCommands;
        let mut connection = queue
            .client
            .get_multiplexed_async_connection()
            .await
            .unwrap();
        let queued: Vec<String> = connection.lrange(&key, 0, -1).await.unwrap();
        assert_eq!(queued, vec![task.to_string()], "retries must not stack ids");

        assert_eq!(
            queue.receive(SocialTaskKind::Moment).await.unwrap(),
            Some(task)
        );
        assert_eq!(queue.receive(SocialTaskKind::Moment).await.unwrap(), None);
        cleanup(&queue, &key).await;
    }

    #[tokio::test]
    #[ignore = "requires isolated Redis; set BLACKBOX_SOCIAL_TEST_REDIS_URL"]
    async fn publish_after_receive_restores_a_lost_notification() {
        let (queue, key) = isolated_queue(SocialTaskKind::Diary).await;
        let task = Uuid::new_v4();

        queue.publish(task, SocialTaskKind::Diary).await.unwrap();
        assert_eq!(
            queue.receive(SocialTaskKind::Diary).await.unwrap(),
            Some(task),
            "a consumed notification is gone from the list"
        );

        // Deduplication must not remember consumed ids: the outbox re-publishing
        // a task whose notification was lost has to enqueue it again.
        queue.publish(task, SocialTaskKind::Diary).await.unwrap();
        assert_eq!(
            queue.receive(SocialTaskKind::Diary).await.unwrap(),
            Some(task)
        );
        assert_eq!(queue.receive(SocialTaskKind::Diary).await.unwrap(), None);
        cleanup(&queue, &key).await;
    }

    #[tokio::test]
    #[ignore = "requires isolated Redis; set BLACKBOX_SOCIAL_TEST_REDIS_URL"]
    async fn distinct_ids_are_received_in_publish_order() {
        let (queue, key) = isolated_queue(SocialTaskKind::Moment).await;
        let tasks = [Uuid::new_v4(), Uuid::new_v4(), Uuid::new_v4()];

        for task in tasks {
            queue.publish(task, SocialTaskKind::Moment).await.unwrap();
        }

        for task in tasks {
            assert_eq!(
                queue.receive(SocialTaskKind::Moment).await.unwrap(),
                Some(task),
                "LPUSH plus RPOP must keep publish order"
            );
        }
        assert_eq!(queue.receive(SocialTaskKind::Moment).await.unwrap(), None);
        cleanup(&queue, &key).await;
    }

    #[tokio::test]
    #[ignore = "requires isolated Redis; set BLACKBOX_SOCIAL_TEST_REDIS_URL"]
    async fn deduplication_is_per_kind() {
        let (queue, moments_key) = isolated_queue(SocialTaskKind::Moment).await;
        let diary_key = format!("social-test-publish-{}:diary", Uuid::new_v4());
        let queue = RedisSocialTaskQueue {
            diary_queue: diary_key.clone(),
            ..queue
        };
        let task = Uuid::new_v4();

        queue.publish(task, SocialTaskKind::Moment).await.unwrap();
        queue.publish(task, SocialTaskKind::Diary).await.unwrap();

        assert_eq!(
            queue.receive(SocialTaskKind::Moment).await.unwrap(),
            Some(task)
        );
        assert_eq!(
            queue.receive(SocialTaskKind::Diary).await.unwrap(),
            Some(task)
        );
        cleanup(&queue, &moments_key).await;
        cleanup(&queue, &diary_key).await;
    }

    #[tokio::test]
    #[ignore = "requires isolated Redis; set BLACKBOX_SOCIAL_TEST_REDIS_URL"]
    async fn receive_blocking_wakes_immediately_on_publish() {
        let (queue, key) = isolated_queue(SocialTaskKind::Diary).await;
        let publisher = RedisSocialTaskQueue {
            client: queue.client.clone(),
            moments_queue: queue.moments_queue.clone(),
            diary_queue: queue.diary_queue.clone(),
        };
        let task = Uuid::new_v4();

        let started = Instant::now();
        let waiter = tokio::spawn(async move {
            queue
                .receive_blocking(SocialTaskKind::Diary, StdDuration::from_secs(10))
                .await
        });

        tokio::time::sleep(StdDuration::from_millis(120)).await;
        notify_queue_best_effort(&publisher, task, SocialTaskKind::Diary).await;

        let received = waiter.await.unwrap().unwrap();
        assert_eq!(received, Some(task));
        assert!(
            started.elapsed() < StdDuration::from_secs(2),
            "BRPOP must wake promptly after publish instead of waiting the full timeout"
        );
        cleanup(&publisher, &key).await;
    }

    #[tokio::test]
    #[ignore = "requires isolated Redis; set BLACKBOX_SOCIAL_TEST_REDIS_URL"]
    async fn receive_blocking_returns_none_when_timeout_elapses() {
        let (queue, key) = isolated_queue(SocialTaskKind::Moment).await;
        let started = Instant::now();
        let received = queue
            .receive_blocking(SocialTaskKind::Moment, StdDuration::from_millis(120))
            .await
            .unwrap();
        assert_eq!(received, None);
        assert!(
            started.elapsed() < StdDuration::from_secs(2),
            "BRPOP must return cleanly after bounded timeout on an empty queue"
        );
        cleanup(&queue, &key).await;
    }
}
