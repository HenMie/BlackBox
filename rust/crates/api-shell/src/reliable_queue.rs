use serde::{Deserialize, Serialize};
use serde_json::Value;
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ReliableQueueMessage {
    pub id: Uuid,
    pub domain: String,
    pub task_name: String,
    pub idempotency_key: String,
    pub payload: Value,
    pub attempts: u32,
    pub max_attempts: u32,
    pub created_at_epoch_ms: i64,
    pub available_at_epoch_ms: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ReliableQueueLease {
    pub message: ReliableQueueMessage,
    pub processing_key: String,
    pub leased_until_epoch_ms: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ReliableQueueAck {
    pub message_id: Uuid,
    pub processing_key: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ReliableQueueDeadLetter {
    pub message: ReliableQueueMessage,
    pub error: String,
    pub failed_at_epoch_ms: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum ReliableQueueFailureDisposition {
    Retry {
        message: ReliableQueueMessage,
        retry_at_epoch_ms: i64,
        failure_reason: String,
    },
    DeadLetter(ReliableQueueDeadLetter),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ReliableQueueBuildError {
    EmptyDomain,
    NonCanonicalDomain,
    EmptyTaskName,
    NonCanonicalTaskName,
    EmptyIdempotencyKey,
    NonCanonicalIdempotencyKey,
    InvalidMaxAttempts,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ReliableQueueClaimError {
    EmptyProcessingKey,
    NonCanonicalProcessingKey,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ReliableQueueLeaseError {
    EmptyProcessingKey,
    NonCanonicalProcessingKey,
    UnclaimedMessage,
    ExpiredLease,
    EmptyFailureReason,
    NonCanonicalFailureReason,
}

pub fn build_reliable_queue_message(
    domain: impl Into<String>,
    task_name: impl Into<String>,
    idempotency_key: impl Into<String>,
    payload: Value,
    max_attempts: u32,
    now_epoch_ms: i64,
) -> Result<ReliableQueueMessage, ReliableQueueBuildError> {
    let domain = domain.into();
    if domain.trim().is_empty() {
        return Err(ReliableQueueBuildError::EmptyDomain);
    }
    if domain != domain.trim() {
        return Err(ReliableQueueBuildError::NonCanonicalDomain);
    }
    if !has_queue_identity_material(&domain) {
        return Err(ReliableQueueBuildError::NonCanonicalDomain);
    }
    let task_name = task_name.into();
    if task_name.trim().is_empty() {
        return Err(ReliableQueueBuildError::EmptyTaskName);
    }
    if task_name != task_name.trim() {
        return Err(ReliableQueueBuildError::NonCanonicalTaskName);
    }
    if !has_queue_identity_material(&task_name) {
        return Err(ReliableQueueBuildError::NonCanonicalTaskName);
    }
    let idempotency_key = idempotency_key.into();
    if idempotency_key.trim().is_empty() {
        return Err(ReliableQueueBuildError::EmptyIdempotencyKey);
    }
    if idempotency_key != idempotency_key.trim() {
        return Err(ReliableQueueBuildError::NonCanonicalIdempotencyKey);
    }
    if !has_queue_identity_material(&idempotency_key) {
        return Err(ReliableQueueBuildError::NonCanonicalIdempotencyKey);
    }
    if max_attempts == 0 {
        return Err(ReliableQueueBuildError::InvalidMaxAttempts);
    }

    Ok(ReliableQueueMessage {
        id: Uuid::new_v4(),
        domain,
        task_name,
        idempotency_key,
        payload,
        attempts: 0,
        max_attempts,
        created_at_epoch_ms: now_epoch_ms,
        available_at_epoch_ms: now_epoch_ms,
    })
}

pub fn claim_reliable_queue_message(
    mut message: ReliableQueueMessage,
    processing_key: impl Into<String>,
    now_epoch_ms: i64,
    visibility_timeout_ms: i64,
) -> Result<ReliableQueueLease, ReliableQueueClaimError> {
    let processing_key = processing_key.into();
    if processing_key.trim().is_empty() {
        return Err(ReliableQueueClaimError::EmptyProcessingKey);
    }
    if processing_key != processing_key.trim() {
        return Err(ReliableQueueClaimError::NonCanonicalProcessingKey);
    }
    if !has_queue_identity_material(&processing_key) {
        return Err(ReliableQueueClaimError::NonCanonicalProcessingKey);
    }

    message.attempts = message.attempts.saturating_add(1);
    Ok(ReliableQueueLease {
        message,
        processing_key,
        leased_until_epoch_ms: now_epoch_ms.saturating_add(visibility_timeout_ms.max(0)),
    })
}

pub fn acknowledge_reliable_queue_message(
    lease: &ReliableQueueLease,
) -> Result<ReliableQueueAck, ReliableQueueLeaseError> {
    validate_reliable_queue_lease(lease)?;
    Ok(ReliableQueueAck {
        message_id: lease.message.id,
        processing_key: lease.processing_key.clone(),
    })
}

pub fn acknowledge_reliable_queue_message_at(
    lease: &ReliableQueueLease,
    now_epoch_ms: i64,
) -> Result<ReliableQueueAck, ReliableQueueLeaseError> {
    validate_reliable_queue_live_lease(lease, now_epoch_ms)?;
    Ok(ReliableQueueAck {
        message_id: lease.message.id,
        processing_key: lease.processing_key.clone(),
    })
}

pub fn handle_reliable_queue_failure(
    lease: ReliableQueueLease,
    error: impl Into<String>,
    now_epoch_ms: i64,
    retry_delay_ms: i64,
) -> Result<ReliableQueueFailureDisposition, ReliableQueueLeaseError> {
    validate_reliable_queue_live_lease(&lease, now_epoch_ms)?;
    let error = error.into();
    validate_reliable_queue_failure_reason(&error)?;
    if lease.message.attempts >= lease.message.max_attempts {
        return Ok(ReliableQueueFailureDisposition::DeadLetter(
            ReliableQueueDeadLetter {
                message: lease.message,
                error,
                failed_at_epoch_ms: now_epoch_ms,
            },
        ));
    }

    let retry_at_epoch_ms = now_epoch_ms.saturating_add(retry_delay_ms.max(0));
    let mut message = lease.message;
    message.available_at_epoch_ms = retry_at_epoch_ms;
    Ok(ReliableQueueFailureDisposition::Retry {
        message,
        retry_at_epoch_ms,
        failure_reason: error,
    })
}

pub fn validate_reliable_queue_lease(
    lease: &ReliableQueueLease,
) -> Result<(), ReliableQueueLeaseError> {
    if lease.processing_key.trim().is_empty() {
        return Err(ReliableQueueLeaseError::EmptyProcessingKey);
    }
    if lease.processing_key != lease.processing_key.trim() {
        return Err(ReliableQueueLeaseError::NonCanonicalProcessingKey);
    }
    if !has_queue_identity_material(&lease.processing_key) {
        return Err(ReliableQueueLeaseError::NonCanonicalProcessingKey);
    }
    if lease.message.attempts == 0 {
        return Err(ReliableQueueLeaseError::UnclaimedMessage);
    }
    Ok(())
}

pub fn validate_reliable_queue_live_lease(
    lease: &ReliableQueueLease,
    now_epoch_ms: i64,
) -> Result<(), ReliableQueueLeaseError> {
    validate_reliable_queue_lease(lease)?;
    if lease_is_expired(lease, now_epoch_ms) {
        return Err(ReliableQueueLeaseError::ExpiredLease);
    }
    Ok(())
}

pub fn validate_reliable_queue_failure_reason(reason: &str) -> Result<(), ReliableQueueLeaseError> {
    if reason.trim().is_empty() {
        return Err(ReliableQueueLeaseError::EmptyFailureReason);
    }
    if reason != reason.trim() {
        return Err(ReliableQueueLeaseError::NonCanonicalFailureReason);
    }
    Ok(())
}

pub fn lease_is_expired(lease: &ReliableQueueLease, now_epoch_ms: i64) -> bool {
    now_epoch_ms >= lease.leased_until_epoch_ms
}

fn has_queue_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::{
        ReliableQueueBuildError, ReliableQueueClaimError, ReliableQueueFailureDisposition,
        ReliableQueueLease, ReliableQueueLeaseError, acknowledge_reliable_queue_message,
        acknowledge_reliable_queue_message_at, build_reliable_queue_message,
        claim_reliable_queue_message, handle_reliable_queue_failure, lease_is_expired,
        validate_reliable_queue_failure_reason, validate_reliable_queue_lease,
        validate_reliable_queue_live_lease,
    };

    #[test]
    fn reliable_queue_message_requires_domain_task_idempotency_and_attempt_budget() {
        assert_eq!(
            build_reliable_queue_message("", "task", "id", json!({}), 1, 1000).unwrap_err(),
            ReliableQueueBuildError::EmptyDomain
        );
        assert_eq!(
            build_reliable_queue_message("domain", "", "id", json!({}), 1, 1000).unwrap_err(),
            ReliableQueueBuildError::EmptyTaskName
        );
        assert_eq!(
            build_reliable_queue_message("domain", "task", "", json!({}), 1, 1000).unwrap_err(),
            ReliableQueueBuildError::EmptyIdempotencyKey
        );
        assert_eq!(
            build_reliable_queue_message("domain", "task", "id", json!({}), 0, 1000).unwrap_err(),
            ReliableQueueBuildError::InvalidMaxAttempts
        );
        assert_eq!(
            build_reliable_queue_message(":::", "task", "id", json!({}), 1, 1000).unwrap_err(),
            ReliableQueueBuildError::NonCanonicalDomain
        );
        assert_eq!(
            build_reliable_queue_message(" domain ", "task", "id", json!({}), 1, 1000).unwrap_err(),
            ReliableQueueBuildError::NonCanonicalDomain
        );
        assert_eq!(
            build_reliable_queue_message("domain", ":::", "id", json!({}), 1, 1000).unwrap_err(),
            ReliableQueueBuildError::NonCanonicalTaskName
        );
        assert_eq!(
            build_reliable_queue_message("domain", " task ", "id", json!({}), 1, 1000).unwrap_err(),
            ReliableQueueBuildError::NonCanonicalTaskName
        );
        assert_eq!(
            build_reliable_queue_message("domain", "task", ":::", json!({}), 1, 1000).unwrap_err(),
            ReliableQueueBuildError::NonCanonicalIdempotencyKey
        );
        assert_eq!(
            build_reliable_queue_message("domain", "task", " id ", json!({}), 1, 1000).unwrap_err(),
            ReliableQueueBuildError::NonCanonicalIdempotencyKey
        );
    }

    #[test]
    fn reliable_queue_claim_adds_attempt_and_visibility_deadline() {
        let message = build_reliable_queue_message(
            "memory_rebuild_vectors",
            "rust.memory_rebuild.execute",
            "job:123",
            json!({"job_id":"123"}),
            3,
            1000,
        )
        .expect("message should build");

        let lease = claim_reliable_queue_message(message, "worker-1", 1500, 30_000)
            .expect("canonical processing key should claim");

        assert_eq!(lease.message.attempts, 1);
        assert_eq!(lease.processing_key, "worker-1");
        assert_eq!(lease.leased_until_epoch_ms, 31_500);
        assert!(!lease_is_expired(&lease, 31_499));
        assert!(lease_is_expired(&lease, 31_500));
    }

    #[test]
    fn reliable_queue_ack_targets_message_and_processing_key() {
        let message = build_reliable_queue_message(
            "export_artifact_execute",
            "rust.export.execute",
            "job:456",
            json!({"job_id":"456"}),
            2,
            1000,
        )
        .expect("message should build");
        let lease = claim_reliable_queue_message(message, "export-worker", 1000, 10_000)
            .expect("canonical processing key should claim");
        let ack = acknowledge_reliable_queue_message(&lease).expect("claimed lease should ack");

        assert_eq!(ack.message_id, lease.message.id);
        assert_eq!(ack.processing_key, "export-worker");
    }

    #[test]
    fn reliable_queue_clamps_negative_visibility_and_retry_delays_to_now() {
        let message = build_reliable_queue_message(
            "backup_artifact_execute",
            "rust.backup.execute",
            "job:clamped-delay",
            json!({"job_id":"clamped-delay"}),
            2,
            1000,
        )
        .expect("message should build");
        let expired_lease =
            claim_reliable_queue_message(message.clone(), "backup-worker", 2000, -30_000)
                .expect("canonical processing key should claim");

        assert_eq!(expired_lease.leased_until_epoch_ms, 2000);
        assert!(lease_is_expired(&expired_lease, 2000));

        let live_lease = claim_reliable_queue_message(message, "backup-worker", 2000, 10_000)
            .expect("canonical processing key should claim");
        let retry = handle_reliable_queue_failure(live_lease, "retry-now", 3000, -5_000)
            .expect("claimed lease failure should plan retry");
        match retry {
            ReliableQueueFailureDisposition::Retry {
                message,
                retry_at_epoch_ms,
                failure_reason,
            } => {
                assert_eq!(retry_at_epoch_ms, 3000);
                assert_eq!(failure_reason, "retry-now");
                assert_eq!(message.available_at_epoch_ms, 3000);
                assert_eq!(message.attempts, 1);
            }
            ReliableQueueFailureDisposition::DeadLetter(_) => panic!("first failure should retry"),
        }
    }

    #[test]
    fn reliable_queue_failure_requires_explicit_canonical_reason() {
        let message = build_reliable_queue_message(
            "export_artifact_execute",
            "rust.export.execute",
            "job:failure-reason",
            json!({"job_id":"failure-reason"}),
            2,
            1000,
        )
        .expect("message should build");
        let blank_reason_lease =
            claim_reliable_queue_message(message.clone(), "export-worker", 1000, 10_000)
                .expect("canonical processing key should claim");
        let spaced_reason_lease =
            claim_reliable_queue_message(message, "export-worker", 1000, 10_000)
                .expect("canonical processing key should claim");

        assert_eq!(
            validate_reliable_queue_failure_reason("   ").unwrap_err(),
            ReliableQueueLeaseError::EmptyFailureReason
        );
        assert_eq!(
            handle_reliable_queue_failure(blank_reason_lease, "", 2000, 5_000).unwrap_err(),
            ReliableQueueLeaseError::EmptyFailureReason
        );
        assert_eq!(
            handle_reliable_queue_failure(spaced_reason_lease, " transient ", 2000, 5_000)
                .unwrap_err(),
            ReliableQueueLeaseError::NonCanonicalFailureReason
        );
    }

    #[test]
    fn reliable_queue_failure_retries_until_attempt_budget_is_exhausted() {
        let message = build_reliable_queue_message(
            "backup_artifact_execute",
            "rust.backup.execute",
            "job:789:2026-05-14",
            json!({"job_id":"789"}),
            2,
            1000,
        )
        .expect("message should build");
        let first_lease = claim_reliable_queue_message(message, "backup-worker", 1000, 10_000)
            .expect("canonical processing key should claim");

        let retry = handle_reliable_queue_failure(first_lease, "transient", 2000, 5_000)
            .expect("claimed lease failure should plan retry");
        let retry_message = match retry {
            ReliableQueueFailureDisposition::Retry {
                message,
                retry_at_epoch_ms,
                failure_reason,
            } => {
                assert_eq!(retry_at_epoch_ms, 7000);
                assert_eq!(failure_reason, "transient");
                message
            }
            ReliableQueueFailureDisposition::DeadLetter(_) => panic!("first failure should retry"),
        };
        assert_eq!(retry_message.attempts, 1);
        assert_eq!(retry_message.available_at_epoch_ms, 7000);

        let second_lease =
            claim_reliable_queue_message(retry_message, "backup-worker", 7000, 10_000)
                .expect("canonical processing key should claim");
        let dead = handle_reliable_queue_failure(second_lease, "permanent", 8000, 5_000)
            .expect("claimed lease failure should plan dead-letter");
        match dead {
            ReliableQueueFailureDisposition::DeadLetter(dead) => {
                assert_eq!(dead.error, "permanent");
                assert_eq!(dead.failed_at_epoch_ms, 8000);
                assert_eq!(dead.message.attempts, 2);
            }
            ReliableQueueFailureDisposition::Retry { .. } => {
                panic!("second failure should dead-letter")
            }
        }
    }

    #[test]
    fn reliable_queue_claim_requires_canonical_processing_key() {
        let message = build_reliable_queue_message(
            "memory_writeback_execute",
            "rust.memory.writeback.execute",
            "job:processing-key",
            json!({"job_id":"processing-key"}),
            3,
            1000,
        )
        .expect("message should build");

        assert_eq!(
            claim_reliable_queue_message(message.clone(), "", 1500, 30_000).unwrap_err(),
            ReliableQueueClaimError::EmptyProcessingKey
        );
        assert_eq!(
            claim_reliable_queue_message(message.clone(), "   ", 1500, 30_000).unwrap_err(),
            ReliableQueueClaimError::EmptyProcessingKey
        );
        assert_eq!(
            claim_reliable_queue_message(message.clone(), ":::", 1500, 30_000).unwrap_err(),
            ReliableQueueClaimError::NonCanonicalProcessingKey
        );
        assert_eq!(
            claim_reliable_queue_message(message, " worker-1 ", 1500, 30_000).unwrap_err(),
            ReliableQueueClaimError::NonCanonicalProcessingKey
        );
    }

    #[test]
    fn reliable_queue_ack_and_failure_require_claimed_canonical_lease() {
        let message = build_reliable_queue_message(
            "memory_writeback_execute",
            "rust.memory.writeback.execute",
            "job:lease-state",
            json!({"job_id":"lease-state"}),
            3,
            1000,
        )
        .expect("message should build");
        let unclaimed = ReliableQueueLease {
            message: message.clone(),
            processing_key: "worker-1".to_string(),
            leased_until_epoch_ms: 31_500,
        };
        let noncanonical = ReliableQueueLease {
            message: {
                let mut claimed_message = message.clone();
                claimed_message.attempts = 1;
                claimed_message
            },
            processing_key: " worker-1 ".to_string(),
            leased_until_epoch_ms: 31_500,
        };
        let separator_only = ReliableQueueLease {
            message: {
                let mut claimed_message = message;
                claimed_message.attempts = 1;
                claimed_message
            },
            processing_key: ":::".to_string(),
            leased_until_epoch_ms: 31_500,
        };

        assert_eq!(
            validate_reliable_queue_lease(&unclaimed).unwrap_err(),
            ReliableQueueLeaseError::UnclaimedMessage
        );
        assert_eq!(
            acknowledge_reliable_queue_message(&unclaimed).unwrap_err(),
            ReliableQueueLeaseError::UnclaimedMessage
        );
        assert_eq!(
            handle_reliable_queue_failure(unclaimed, "unclaimed", 2_000, 5_000).unwrap_err(),
            ReliableQueueLeaseError::UnclaimedMessage
        );
        assert_eq!(
            acknowledge_reliable_queue_message(&noncanonical).unwrap_err(),
            ReliableQueueLeaseError::NonCanonicalProcessingKey
        );
        assert_eq!(
            handle_reliable_queue_failure(noncanonical, "noncanonical", 2_000, 5_000).unwrap_err(),
            ReliableQueueLeaseError::NonCanonicalProcessingKey
        );
        assert_eq!(
            acknowledge_reliable_queue_message(&separator_only).unwrap_err(),
            ReliableQueueLeaseError::NonCanonicalProcessingKey
        );
        assert_eq!(
            handle_reliable_queue_failure(separator_only, "noncanonical", 2_000, 5_000)
                .unwrap_err(),
            ReliableQueueLeaseError::NonCanonicalProcessingKey
        );
    }

    #[test]
    fn reliable_queue_timed_ack_and_failure_reject_expired_lease() {
        let message = build_reliable_queue_message(
            "backup_artifact_execute",
            "rust.backup.execute",
            "job:expired-lease",
            json!({"job_id":"expired-lease"}),
            3,
            1000,
        )
        .expect("message should build");
        let lease = claim_reliable_queue_message(message, "backup-worker", 2000, 10_000)
            .expect("canonical processing key should claim");

        validate_reliable_queue_live_lease(&lease, 11_999)
            .expect("lease should still be live before deadline");
        assert_eq!(
            validate_reliable_queue_live_lease(&lease, 12_000).unwrap_err(),
            ReliableQueueLeaseError::ExpiredLease
        );
        assert_eq!(
            acknowledge_reliable_queue_message_at(&lease, 12_000).unwrap_err(),
            ReliableQueueLeaseError::ExpiredLease
        );
        assert_eq!(
            handle_reliable_queue_failure(lease, "stale-worker", 12_000, 5_000).unwrap_err(),
            ReliableQueueLeaseError::ExpiredLease
        );
    }
}
