use redis::AsyncCommands;
use serde::{Deserialize, Serialize};
use thiserror::Error;

use crate::scheduler_lock::{
    SchedulerLease, SchedulerLeaseDecision, SchedulerLeaseRequest, decide_scheduler_lease,
};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisSchedulerLockWrite {
    pub key: String,
    pub owner_id: String,
    pub ttl_ms: i64,
    pub ttl_mode: &'static str,
    pub condition: &'static str,
}

#[derive(Debug, Error)]
pub enum RedisSchedulerLockError {
    #[error("scheduler lock decision unexpectedly did not acquire without an existing observation")]
    UnexpectedDecision,
    #[error(transparent)]
    Redis(#[from] redis::RedisError),
}

pub struct RedisSchedulerLeaseStore {
    client: redis::Client,
}

impl RedisSchedulerLeaseStore {
    pub fn new(redis_url: &str) -> Result<Self, RedisSchedulerLockError> {
        let client = redis::Client::open(redis_url)?;
        Ok(Self { client })
    }

    pub async fn acquire_or_suppress_duplicate(
        &self,
        request: SchedulerLeaseRequest,
        now_epoch_ms: i64,
    ) -> Result<SchedulerLeaseDecision, RedisSchedulerLockError> {
        let decision = decide_scheduler_lease(request, None, now_epoch_ms);
        let SchedulerLeaseDecision::Acquired { lease } = decision else {
            return Err(RedisSchedulerLockError::UnexpectedDecision);
        };

        let write = build_redis_scheduler_lock_write(&lease, now_epoch_ms);
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let acquired: bool = redis::cmd("SET")
            .arg(&write.key)
            .arg(&write.owner_id)
            .arg(write.ttl_mode)
            .arg(write.ttl_ms)
            .arg(write.condition)
            .query_async(&mut conn)
            .await
            .unwrap_or(false);

        if acquired {
            return Ok(SchedulerLeaseDecision::Acquired { lease });
        }

        let current_owner_id: Option<String> = conn.get(&write.key).await?;
        let remaining_ttl_ms: i64 = redis::cmd("PTTL")
            .arg(&write.key)
            .query_async(&mut conn)
            .await
            .unwrap_or(0);

        Ok(SchedulerLeaseDecision::DuplicateSuppressed {
            lock_key: write.key,
            current_owner_id: current_owner_id.unwrap_or_else(|| "unknown".to_string()),
            expires_at_epoch_ms: now_epoch_ms.saturating_add(remaining_ttl_ms.max(0)),
        })
    }
}

pub fn build_redis_scheduler_lock_write(
    lease: &SchedulerLease,
    now_epoch_ms: i64,
) -> RedisSchedulerLockWrite {
    RedisSchedulerLockWrite {
        key: lease.lock_key.clone(),
        owner_id: lease.owner_id.clone(),
        ttl_ms: lease
            .expires_at_epoch_ms
            .saturating_sub(now_epoch_ms)
            .max(1),
        ttl_mode: "PX",
        condition: "NX",
    }
}

#[cfg(test)]
mod tests {
    use super::build_redis_scheduler_lock_write;
    use crate::scheduler_lock::{
        SchedulerLeaseDecision, build_scheduler_lease_request, decide_scheduler_lease,
    };

    #[test]
    fn redis_scheduler_lock_write_uses_set_px_nx_shape() {
        let request = build_scheduler_lease_request(
            "diary_cron",
            "minute:2026-05-14T23:30Z",
            "scheduler-a",
            1_000,
            30_000,
        )
        .expect("request should build");

        let SchedulerLeaseDecision::Acquired { lease } =
            decide_scheduler_lease(request, None, 1_500)
        else {
            panic!("empty lock should acquire");
        };
        let write = build_redis_scheduler_lock_write(&lease, 1_500);

        assert_eq!(
            write.key,
            "rust:scheduler-lock:diary_cron:minute-2026-05-14t23-30z:1000"
        );
        assert_eq!(write.owner_id, "scheduler-a");
        assert_eq!(write.ttl_ms, 30_000);
        assert_eq!(write.ttl_mode, "PX");
        assert_eq!(write.condition, "NX");
    }

    #[test]
    fn redis_scheduler_lock_write_never_uses_zero_or_negative_ttl() {
        let request =
            build_scheduler_lease_request("moments_cron", "minute:late", "scheduler-a", 2_000, 1)
                .expect("request should build");
        let SchedulerLeaseDecision::Acquired { lease } =
            decide_scheduler_lease(request, None, 2_000)
        else {
            panic!("empty lock should acquire");
        };
        let write = build_redis_scheduler_lock_write(&lease, 2_010);

        assert_eq!(write.ttl_ms, 1);
    }
}
