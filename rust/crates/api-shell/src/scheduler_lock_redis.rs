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
    #[error("scheduler lock duplicate observation for {key} was inconsistent: {reason}")]
    InconsistentDuplicateObservation { key: String, reason: &'static str },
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
        let acquired = scheduler_lock_set_result(
            redis::cmd("SET")
                .arg(&write.key)
                .arg(&write.owner_id)
                .arg(write.ttl_mode)
                .arg(write.ttl_ms)
                .arg(write.condition)
                .query_async::<bool>(&mut conn)
                .await,
        )?;

        if acquired {
            return Ok(SchedulerLeaseDecision::Acquired { lease });
        }

        let current_owner_id: Option<String> = conn.get(&write.key).await?;
        let remaining_ttl_ms = scheduler_lock_ttl_result(
            redis::cmd("PTTL")
                .arg(&write.key)
                .query_async::<i64>(&mut conn)
                .await,
        )?;

        build_redis_duplicate_suppressed_decision(
            &write.key,
            current_owner_id,
            remaining_ttl_ms,
            now_epoch_ms,
        )
    }
}

fn scheduler_lock_set_result(
    result: redis::RedisResult<bool>,
) -> Result<bool, RedisSchedulerLockError> {
    result.map_err(RedisSchedulerLockError::Redis)
}

fn scheduler_lock_ttl_result(
    result: redis::RedisResult<i64>,
) -> Result<i64, RedisSchedulerLockError> {
    result.map_err(RedisSchedulerLockError::Redis)
}

fn build_redis_duplicate_suppressed_decision(
    lock_key: &str,
    current_owner_id: Option<String>,
    remaining_ttl_ms: i64,
    now_epoch_ms: i64,
) -> Result<SchedulerLeaseDecision, RedisSchedulerLockError> {
    let current_owner_id = current_owner_id
        .filter(|owner_id| !owner_id.trim().is_empty())
        .ok_or_else(
            || RedisSchedulerLockError::InconsistentDuplicateObservation {
                key: lock_key.to_string(),
                reason: "missing_current_owner_after_set_nx_conflict",
            },
        )?;
    if current_owner_id != current_owner_id.trim() {
        return Err(RedisSchedulerLockError::InconsistentDuplicateObservation {
            key: lock_key.to_string(),
            reason: "noncanonical_current_owner_after_set_nx_conflict",
        });
    }
    if remaining_ttl_ms < 0 {
        return Err(RedisSchedulerLockError::InconsistentDuplicateObservation {
            key: lock_key.to_string(),
            reason: "missing_or_non_expiring_ttl_after_set_nx_conflict",
        });
    }

    Ok(SchedulerLeaseDecision::DuplicateSuppressed {
        lock_key: lock_key.to_string(),
        current_owner_id,
        expires_at_epoch_ms: now_epoch_ms.saturating_add(remaining_ttl_ms),
    })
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
    use super::{
        RedisSchedulerLockError, build_redis_duplicate_suppressed_decision,
        build_redis_scheduler_lock_write, scheduler_lock_set_result, scheduler_lock_ttl_result,
    };
    use crate::scheduler_lock::{
        SchedulerLeaseDecision, build_scheduler_lease_request, decide_scheduler_lease,
    };

    fn redis_test_error() -> redis::RedisError {
        redis::RedisError::from((
            redis::ErrorKind::IoError,
            "forced scheduler lock redis failure",
        ))
    }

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

    #[test]
    fn redis_scheduler_lock_set_errors_are_propagated() {
        let error = scheduler_lock_set_result(Err(redis_test_error())).unwrap_err();

        assert!(matches!(error, RedisSchedulerLockError::Redis(_)));
        assert_eq!(scheduler_lock_set_result(Ok(false)).unwrap(), false);
    }

    #[test]
    fn redis_scheduler_lock_ttl_errors_are_propagated() {
        let error = scheduler_lock_ttl_result(Err(redis_test_error())).unwrap_err();

        assert!(matches!(error, RedisSchedulerLockError::Redis(_)));
        assert_eq!(scheduler_lock_ttl_result(Ok(1_234)).unwrap(), 1_234);
    }

    #[test]
    fn redis_scheduler_duplicate_observation_requires_current_owner() {
        let error =
            build_redis_duplicate_suppressed_decision("rust:scheduler-lock:test", None, 5_000, 100)
                .unwrap_err();

        assert!(matches!(
            error,
            RedisSchedulerLockError::InconsistentDuplicateObservation {
                reason: "missing_current_owner_after_set_nx_conflict",
                ..
            }
        ));

        let blank_owner_error = build_redis_duplicate_suppressed_decision(
            "rust:scheduler-lock:test",
            Some(" ".to_string()),
            5_000,
            100,
        )
        .unwrap_err();
        assert!(matches!(
            blank_owner_error,
            RedisSchedulerLockError::InconsistentDuplicateObservation {
                reason: "missing_current_owner_after_set_nx_conflict",
                ..
            }
        ));

        let noncanonical_owner_error = build_redis_duplicate_suppressed_decision(
            "rust:scheduler-lock:test",
            Some(" scheduler-a ".to_string()),
            5_000,
            100,
        )
        .unwrap_err();
        assert!(matches!(
            noncanonical_owner_error,
            RedisSchedulerLockError::InconsistentDuplicateObservation {
                reason: "noncanonical_current_owner_after_set_nx_conflict",
                ..
            }
        ));
    }

    #[test]
    fn redis_scheduler_duplicate_observation_requires_expiring_ttl() {
        let error = build_redis_duplicate_suppressed_decision(
            "rust:scheduler-lock:test",
            Some("scheduler-a".to_string()),
            -1,
            100,
        )
        .unwrap_err();

        assert!(matches!(
            error,
            RedisSchedulerLockError::InconsistentDuplicateObservation {
                reason: "missing_or_non_expiring_ttl_after_set_nx_conflict",
                ..
            }
        ));
    }

    #[test]
    fn redis_scheduler_duplicate_observation_uses_observed_owner_and_ttl() {
        let decision = build_redis_duplicate_suppressed_decision(
            "rust:scheduler-lock:test",
            Some("scheduler-a".to_string()),
            5_000,
            100,
        )
        .expect("active duplicate lock should produce duplicate suppression");

        assert_eq!(
            decision,
            SchedulerLeaseDecision::DuplicateSuppressed {
                lock_key: "rust:scheduler-lock:test".to_string(),
                current_owner_id: "scheduler-a".to_string(),
                expires_at_epoch_ms: 5_100,
            }
        );
    }
}
