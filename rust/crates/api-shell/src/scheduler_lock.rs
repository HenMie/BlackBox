use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerLeaseRequest {
    pub domain: String,
    pub schedule_key: String,
    pub owner_id: String,
    pub run_at_epoch_ms: i64,
    pub ttl_ms: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerLease {
    pub lock_key: String,
    pub domain: String,
    pub schedule_key: String,
    pub owner_id: String,
    pub run_at_epoch_ms: i64,
    pub expires_at_epoch_ms: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerLeaseObservation {
    pub lock_key: String,
    pub owner_id: String,
    pub expires_at_epoch_ms: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum SchedulerLeaseDecision {
    Acquired {
        lease: SchedulerLease,
    },
    DuplicateSuppressed {
        lock_key: String,
        current_owner_id: String,
        expires_at_epoch_ms: i64,
    },
    ExpiredCanRetry {
        lock_key: String,
        expired_owner_id: String,
        expired_at_epoch_ms: i64,
    },
    ObservationMismatch {
        expected_lock_key: String,
        observed_lock_key: String,
    },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SchedulerLeaseBuildError {
    EmptyDomain,
    NonCanonicalDomain,
    EmptyScheduleKey,
    NonCanonicalScheduleKey,
    EmptyOwnerId,
    NonCanonicalOwnerId,
    InvalidTtl,
}

pub fn build_scheduler_lease_request(
    domain: impl Into<String>,
    schedule_key: impl Into<String>,
    owner_id: impl Into<String>,
    run_at_epoch_ms: i64,
    ttl_ms: i64,
) -> Result<SchedulerLeaseRequest, SchedulerLeaseBuildError> {
    let domain = domain.into();
    if domain.trim().is_empty() {
        return Err(SchedulerLeaseBuildError::EmptyDomain);
    }
    if domain != domain.trim() {
        return Err(SchedulerLeaseBuildError::NonCanonicalDomain);
    }
    if !has_lock_key_material(&domain) {
        return Err(SchedulerLeaseBuildError::NonCanonicalDomain);
    }
    let schedule_key = schedule_key.into();
    if schedule_key.trim().is_empty() {
        return Err(SchedulerLeaseBuildError::EmptyScheduleKey);
    }
    if schedule_key != schedule_key.trim() {
        return Err(SchedulerLeaseBuildError::NonCanonicalScheduleKey);
    }
    if !has_lock_key_material(&schedule_key) {
        return Err(SchedulerLeaseBuildError::NonCanonicalScheduleKey);
    }
    let owner_id = owner_id.into();
    if owner_id.trim().is_empty() {
        return Err(SchedulerLeaseBuildError::EmptyOwnerId);
    }
    if owner_id != owner_id.trim() {
        return Err(SchedulerLeaseBuildError::NonCanonicalOwnerId);
    }
    if !has_lock_key_material(&owner_id) {
        return Err(SchedulerLeaseBuildError::NonCanonicalOwnerId);
    }
    if ttl_ms <= 0 {
        return Err(SchedulerLeaseBuildError::InvalidTtl);
    }

    Ok(SchedulerLeaseRequest {
        domain,
        schedule_key,
        owner_id,
        run_at_epoch_ms,
        ttl_ms,
    })
}

pub fn scheduler_lock_key(domain: &str, schedule_key: &str, run_at_epoch_ms: i64) -> String {
    format!(
        "rust:scheduler-lock:{}:{}:{}",
        normalize_lock_part(domain),
        normalize_lock_part(schedule_key),
        run_at_epoch_ms
    )
}

pub fn decide_scheduler_lease(
    request: SchedulerLeaseRequest,
    existing: Option<SchedulerLeaseObservation>,
    now_epoch_ms: i64,
) -> SchedulerLeaseDecision {
    let lock_key = scheduler_lock_key(
        &request.domain,
        &request.schedule_key,
        request.run_at_epoch_ms,
    );

    if let Some(existing) = existing {
        if existing.lock_key != lock_key {
            return SchedulerLeaseDecision::ObservationMismatch {
                expected_lock_key: lock_key,
                observed_lock_key: existing.lock_key,
            };
        }
        if existing.expires_at_epoch_ms > now_epoch_ms {
            return SchedulerLeaseDecision::DuplicateSuppressed {
                lock_key: existing.lock_key,
                current_owner_id: existing.owner_id,
                expires_at_epoch_ms: existing.expires_at_epoch_ms,
            };
        }
        return SchedulerLeaseDecision::ExpiredCanRetry {
            lock_key: existing.lock_key,
            expired_owner_id: existing.owner_id,
            expired_at_epoch_ms: existing.expires_at_epoch_ms,
        };
    }

    SchedulerLeaseDecision::Acquired {
        lease: SchedulerLease {
            lock_key,
            domain: request.domain,
            schedule_key: request.schedule_key,
            owner_id: request.owner_id,
            run_at_epoch_ms: request.run_at_epoch_ms,
            expires_at_epoch_ms: now_epoch_ms.saturating_add(request.ttl_ms),
        },
    }
}

fn normalize_lock_part(value: &str) -> String {
    let mut normalized = String::new();
    let mut last_was_separator = false;

    for character in value.trim().chars() {
        if character.is_ascii_alphanumeric() || matches!(character, '_' | '.') {
            normalized.push(character.to_ascii_lowercase());
            last_was_separator = false;
        } else if !last_was_separator && !normalized.is_empty() {
            normalized.push('-');
            last_was_separator = true;
        }
    }

    let normalized = normalized.trim_end_matches('-').to_string();
    if normalized.is_empty() {
        "wildcard".to_string()
    } else {
        normalized
    }
}

fn has_lock_key_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

#[cfg(test)]
mod tests {
    use super::{
        SchedulerLeaseBuildError, SchedulerLeaseDecision, SchedulerLeaseObservation,
        build_scheduler_lease_request, decide_scheduler_lease, scheduler_lock_key,
    };
    use crate::{
        BACKUP_CRON_SCHEDULER_DOMAIN, DIARY_CRON_SCHEDULER_DOMAIN, MOMENTS_CRON_SCHEDULER_DOMAIN,
    };

    #[test]
    fn scheduler_lease_request_requires_domain_schedule_owner_and_positive_ttl() {
        assert_eq!(
            build_scheduler_lease_request("", "daily", "scheduler-1", 1000, 60_000).unwrap_err(),
            SchedulerLeaseBuildError::EmptyDomain
        );
        assert_eq!(
            build_scheduler_lease_request(" backup ", "daily", "scheduler-1", 1000, 60_000)
                .unwrap_err(),
            SchedulerLeaseBuildError::NonCanonicalDomain
        );
        assert_eq!(
            build_scheduler_lease_request(":::", "daily", "scheduler-1", 1000, 60_000).unwrap_err(),
            SchedulerLeaseBuildError::NonCanonicalDomain
        );
        assert_eq!(
            build_scheduler_lease_request("backup", "", "scheduler-1", 1000, 60_000).unwrap_err(),
            SchedulerLeaseBuildError::EmptyScheduleKey
        );
        assert_eq!(
            build_scheduler_lease_request("backup", " daily ", "scheduler-1", 1000, 60_000)
                .unwrap_err(),
            SchedulerLeaseBuildError::NonCanonicalScheduleKey
        );
        assert_eq!(
            build_scheduler_lease_request("backup", "*/ * * * *", "scheduler-1", 1000, 60_000)
                .unwrap_err(),
            SchedulerLeaseBuildError::NonCanonicalScheduleKey
        );
        assert_eq!(
            build_scheduler_lease_request("backup", "daily", "", 1000, 60_000).unwrap_err(),
            SchedulerLeaseBuildError::EmptyOwnerId
        );
        assert_eq!(
            build_scheduler_lease_request("backup", "daily", ":::", 1000, 60_000).unwrap_err(),
            SchedulerLeaseBuildError::NonCanonicalOwnerId
        );
        assert_eq!(
            build_scheduler_lease_request("backup", "daily", " scheduler-1 ", 1000, 60_000)
                .unwrap_err(),
            SchedulerLeaseBuildError::NonCanonicalOwnerId
        );
        assert_eq!(
            build_scheduler_lease_request("backup", "daily", "scheduler-1", 1000, 0).unwrap_err(),
            SchedulerLeaseBuildError::InvalidTtl
        );
        assert_eq!(
            build_scheduler_lease_request("backup", "daily", "scheduler-1", 1000, -1).unwrap_err(),
            SchedulerLeaseBuildError::InvalidTtl
        );
    }

    #[test]
    fn scheduler_lock_key_is_deterministic_and_domain_scoped() {
        assert_eq!(
            scheduler_lock_key("Diary Cron", "*/5 * * * *", 42_000),
            "rust:scheduler-lock:diary-cron:5:42000"
        );
        assert_ne!(
            scheduler_lock_key("diary", "*/5 * * * *", 42_000),
            scheduler_lock_key("moments", "*/5 * * * *", 42_000)
        );
    }

    #[test]
    fn scheduler_lease_acquires_when_no_active_lock_exists() {
        let request = build_scheduler_lease_request(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            "daily:2026-05-14",
            "scheduler-a",
            1000,
            30_000,
        )
        .expect("request should build");

        let decision = decide_scheduler_lease(request, None, 1500);

        match decision {
            SchedulerLeaseDecision::Acquired { lease } => {
                assert_eq!(lease.domain, BACKUP_CRON_SCHEDULER_DOMAIN);
                assert_eq!(lease.schedule_key, "daily:2026-05-14");
                assert_eq!(lease.owner_id, "scheduler-a");
                assert_eq!(lease.run_at_epoch_ms, 1000);
                assert_eq!(lease.expires_at_epoch_ms, 31_500);
                assert_eq!(
                    lease.lock_key,
                    "rust:scheduler-lock:backup_cron:daily-2026-05-14:1000"
                );
            }
            SchedulerLeaseDecision::DuplicateSuppressed { .. }
            | SchedulerLeaseDecision::ExpiredCanRetry { .. }
            | SchedulerLeaseDecision::ObservationMismatch { .. } => {
                panic!("empty lock should acquire")
            }
        }
    }

    #[test]
    fn scheduler_lease_suppresses_duplicate_while_lock_is_active() {
        let request = build_scheduler_lease_request(
            MOMENTS_CRON_SCHEDULER_DOMAIN,
            "minute:123",
            "scheduler-b",
            123,
            10_000,
        )
        .expect("request should build");
        let existing = SchedulerLeaseObservation {
            lock_key: scheduler_lock_key(MOMENTS_CRON_SCHEDULER_DOMAIN, "minute:123", 123),
            owner_id: "scheduler-a".to_string(),
            expires_at_epoch_ms: 20_000,
        };

        let decision = decide_scheduler_lease(request, Some(existing), 19_999);

        assert_eq!(
            decision,
            SchedulerLeaseDecision::DuplicateSuppressed {
                lock_key: "rust:scheduler-lock:moments_cron:minute-123:123".to_string(),
                current_owner_id: "scheduler-a".to_string(),
                expires_at_epoch_ms: 20_000,
            }
        );
    }

    #[test]
    fn scheduler_lease_rejects_mismatched_existing_lock_observation() {
        let request = build_scheduler_lease_request(
            MOMENTS_CRON_SCHEDULER_DOMAIN,
            "minute:123",
            "scheduler-b",
            123,
            10_000,
        )
        .expect("request should build");
        let existing = SchedulerLeaseObservation {
            lock_key: scheduler_lock_key(DIARY_CRON_SCHEDULER_DOMAIN, "minute:123", 123),
            owner_id: "scheduler-a".to_string(),
            expires_at_epoch_ms: 20_000,
        };

        let decision = decide_scheduler_lease(request, Some(existing), 19_999);

        assert_eq!(
            decision,
            SchedulerLeaseDecision::ObservationMismatch {
                expected_lock_key: "rust:scheduler-lock:moments_cron:minute-123:123".to_string(),
                observed_lock_key: "rust:scheduler-lock:diary_cron:minute-123:123".to_string(),
            }
        );
    }

    #[test]
    fn scheduler_lease_reports_expired_lock_as_retryable_without_claiming_it() {
        let request = build_scheduler_lease_request(
            DIARY_CRON_SCHEDULER_DOMAIN,
            "minute:456",
            "scheduler-b",
            456,
            10_000,
        )
        .expect("request should build");
        let existing = SchedulerLeaseObservation {
            lock_key: scheduler_lock_key(DIARY_CRON_SCHEDULER_DOMAIN, "minute:456", 456),
            owner_id: "scheduler-a".to_string(),
            expires_at_epoch_ms: 20_000,
        };

        let decision = decide_scheduler_lease(request, Some(existing), 20_000);

        assert_eq!(
            decision,
            SchedulerLeaseDecision::ExpiredCanRetry {
                lock_key: "rust:scheduler-lock:diary_cron:minute-456:456".to_string(),
                expired_owner_id: "scheduler-a".to_string(),
                expired_at_epoch_ms: 20_000,
            }
        );
    }
}
