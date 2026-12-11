use chrono::NaiveDate;
use serde::{Deserialize, Serialize};

pub const DAILY_SCHEDULER_LEASE_MIN_TTL_MS: i64 = 24 * 60 * 60 * 1_000;
pub const DEFAULT_BACKUP_CRON_LEASE_TTL_MS: i64 = 25 * 60 * 60 * 1_000;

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

pub fn target_date_midnight_utc_ms(target_date: &str) -> Option<i64> {
    let date = NaiveDate::parse_from_str(target_date, "%Y-%m-%d").ok()?;
    if date.format("%Y-%m-%d").to_string() != target_date {
        return None;
    }
    date.and_hms_opt(0, 0, 0)?
        .and_utc()
        .timestamp()
        .checked_mul(1_000)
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
    use std::collections::HashMap;

    use super::{
        DAILY_SCHEDULER_LEASE_MIN_TTL_MS, DEFAULT_BACKUP_CRON_LEASE_TTL_MS,
        SchedulerLeaseBuildError, SchedulerLeaseDecision, SchedulerLeaseObservation,
        SchedulerLeaseRequest, build_scheduler_lease_request, decide_scheduler_lease,
        scheduler_lock_key, target_date_midnight_utc_ms,
    };
    use crate::{
        BACKUP_CRON_SCHEDULER_DOMAIN, DIARY_CRON_SCHEDULER_DOMAIN, MOMENTS_CRON_SCHEDULER_DOMAIN,
    };

    #[derive(Default)]
    struct InMemorySchedulerLeaseStore {
        entries: HashMap<String, SchedulerLeaseObservation>,
    }

    impl InMemorySchedulerLeaseStore {
        fn acquire_or_suppress(
            &mut self,
            request: SchedulerLeaseRequest,
            now_epoch_ms: i64,
        ) -> SchedulerLeaseDecision {
            let lock_key = scheduler_lock_key(
                &request.domain,
                &request.schedule_key,
                request.run_at_epoch_ms,
            );
            let existing = self
                .entries
                .get(&lock_key)
                .filter(|obs| obs.expires_at_epoch_ms > now_epoch_ms)
                .cloned();
            let decision = decide_scheduler_lease(request, existing, now_epoch_ms);
            if let SchedulerLeaseDecision::Acquired { lease } = &decision {
                self.entries.insert(
                    lease.lock_key.clone(),
                    SchedulerLeaseObservation {
                        lock_key: lease.lock_key.clone(),
                        owner_id: lease.owner_id.clone(),
                        expires_at_epoch_ms: lease.expires_at_epoch_ms,
                    },
                );
            }
            decision
        }
    }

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

    #[test]
    fn target_date_midnight_utc_ms_is_deterministic_and_strictly_validates_iso_dates() {
        assert_eq!(target_date_midnight_utc_ms("1970-01-01"), Some(0));
        let day_one =
            target_date_midnight_utc_ms("2026-05-14").expect("valid ISO date should parse");
        let day_two =
            target_date_midnight_utc_ms("2026-05-15").expect("valid ISO date should parse");
        assert_eq!(day_one, 1_778_716_800_000);
        assert_eq!(day_two - day_one, DAILY_SCHEDULER_LEASE_MIN_TTL_MS);
        assert!(target_date_midnight_utc_ms("2024-02-29").is_some());

        for invalid in [
            "",
            "2025-02-29",
            "2026-5-14",
            " 2026-05-14",
            "2026-05-14 ",
            "2026/05/14",
            "not-a-date",
        ] {
            assert_eq!(
                target_date_midnight_utc_ms(invalid),
                None,
                "expected invalid target_date to be rejected: {invalid:?}"
            );
        }
    }

    #[test]
    fn default_backup_cron_lease_ttl_covers_at_least_24_hours() {
        const { assert!(DEFAULT_BACKUP_CRON_LEASE_TTL_MS >= DAILY_SCHEDULER_LEASE_MIN_TTL_MS) };
        const { assert!(DEFAULT_BACKUP_CRON_LEASE_TTL_MS >= 86_400_000) };
        assert_eq!(DAILY_SCHEDULER_LEASE_MIN_TTL_MS, 86_400_000);
        assert_eq!(DEFAULT_BACKUP_CRON_LEASE_TTL_MS, 90_000_000);
    }

    #[test]
    fn daily_backup_cron_lease_suppresses_same_day_duplicates_and_allows_next_day() {
        let mut store = InMemorySchedulerLeaseStore::default();
        let day_one_midnight = target_date_midnight_utc_ms("2026-05-14").expect("day one");
        let day_two_midnight = target_date_midnight_utc_ms("2026-05-15").expect("day two");

        let req_tick_1 = build_scheduler_lease_request(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            "backup:2026-05-14",
            "scheduler-replica-a",
            day_one_midnight,
            DEFAULT_BACKUP_CRON_LEASE_TTL_MS,
        )
        .expect("tick 1 lease request");
        let req_tick_2 = build_scheduler_lease_request(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            "backup:2026-05-14",
            "scheduler-replica-b",
            day_one_midnight,
            DEFAULT_BACKUP_CRON_LEASE_TTL_MS,
        )
        .expect("tick 2 lease request");

        let first = store.acquire_or_suppress(req_tick_1, day_one_midnight + 5_123);
        let first_lock_key = match first {
            SchedulerLeaseDecision::Acquired { lease } => lease.lock_key,
            other => panic!("expected first tick to acquire lease, got {other:?}"),
        };

        // 60 seconds later, 20 minutes later (past old 15m TTL), and 23h59m59s later on same date
        for offset_ms in [
            65_789,
            20 * 60 * 1_000,
            DAILY_SCHEDULER_LEASE_MIN_TTL_MS - 1,
        ] {
            let duplicate =
                store.acquire_or_suppress(req_tick_2.clone(), day_one_midnight + offset_ms);
            assert!(
                matches!(
                    duplicate,
                    SchedulerLeaseDecision::DuplicateSuppressed {
                        ref lock_key,
                        ref current_owner_id,
                        ..
                    } if lock_key == &first_lock_key && current_owner_id == "scheduler-replica-a"
                ),
                "expected duplicate suppression at offset {offset_ms}ms, got {duplicate:?}"
            );
        }

        // Next UTC day gets a distinct lock key and acquires cleanly even while day one's 25h lease is still active
        let req_next_day = build_scheduler_lease_request(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            "backup:2026-05-15",
            "scheduler-replica-b",
            day_two_midnight,
            DEFAULT_BACKUP_CRON_LEASE_TTL_MS,
        )
        .expect("next day lease request");
        let next_day = store.acquire_or_suppress(req_next_day, day_two_midnight + 1_000);
        match next_day {
            SchedulerLeaseDecision::Acquired { lease } => {
                assert_ne!(lease.lock_key, first_lock_key);
                assert_eq!(
                    lease.lock_key,
                    format!("rust:scheduler-lock:backup_cron:backup-2026-05-15:{day_two_midnight}")
                );
            }
            other => panic!("expected next UTC date to acquire lease, got {other:?}"),
        }
    }
}
