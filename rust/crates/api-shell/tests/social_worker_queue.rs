use redis::AsyncCommands;
use std::time::Duration;
use tokio::process::Command;
use uuid::Uuid;

#[tokio::test]
#[ignore = "requires an empty isolated migrated PostgreSQL and Redis"]
async fn production_workers_leave_legacy_envelopes_untouched() {
    let database = std::env::var("BLACKBOX_SOCIAL_TEST_DATABASE_URL")
        .expect("Set an isolated migrated PostgreSQL URL");
    let redis_url =
        std::env::var("BLACKBOX_SOCIAL_TEST_REDIS_URL").expect("Set an isolated Redis URL");
    let client = redis::Client::open(redis_url.clone()).unwrap();
    let mut redis = client.get_multiplexed_async_connection().await.unwrap();
    for (kind, variable) in [
        ("moments", "RUST_MOMENTS_QUEUE_NAME"),
        ("diary", "RUST_DIARY_QUEUE_NAME"),
    ] {
        let queue = format!("social-legacy-isolation-{}", Uuid::new_v4());
        let _: i64 = redis
            .lpush(&queue, "legacy-envelope-retained")
            .await
            .unwrap();
        let result = tokio::time::timeout(
            Duration::from_secs(60),
            Command::new(env!("CARGO_BIN_EXE_blackbox-worker"))
                .env("DATABASE_URL", &database)
                .env("REDIS_URL", &redis_url)
                .env("SECRET_KEY", "isolated-worker-test-signing-key")
                .env(
                    "ENCRYPTION_KEY",
                    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
                )
                .env("STORAGE_PATH", std::env::temp_dir().join(&queue))
                .env("BLACKBOX_WORKER_KIND", kind)
                .env("RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS", "1")
                .env(variable, &queue)
                .kill_on_drop(true)
                .output(),
        )
        .await;
        let remaining: Vec<String> = redis.lrange(&queue, 0, -1).await.unwrap();
        let _: i64 = redis.del(&queue).await.unwrap();
        let output = result.expect("worker exceeded 60s").expect("worker launch");
        assert!(
            output.status.success(),
            "{kind} worker failed: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert_eq!(
            remaining,
            ["legacy-envelope-retained"],
            "{kind} consumed the old queue"
        );
    }
}
