use serde::{Deserialize, Serialize};

use crate::{
    ERROR_LOG_CLEANUP_RUNTIME_DOMAIN, WorkerOwnerFlipGuardDecision, WorkerOwnerFlipGuardInput,
    evaluate_worker_owner_flip_guard,
    reliable_queue_redis::{RedisReliableQueueClaimCyclePlan, RedisReliableQueueDepths},
    worker_rollback_policy_strategy, worker_rollback_target_strategy,
};

pub const ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE: &str = "Error-log cleanup handoff evidence is Phase 2 decision evidence only: it records Rust admin trigger evidence, Rust maintenance worker runtime evidence, visibility-timeout or queue-lease evidence, retry/dead-letter evidence, Python admin old-emitter shutdown evidence, Python TaskIQ old-consumer shutdown evidence, queue-drain observation with processing-deadline depth plus expired-processing requeue / claim-cycle evidence, no-dual-consumer observation, deleted-count/status closeout parity, in-flight rollback policy, and Python rollback-target evidence before any maintenance_error_log_cleanup owner transfer; it does not disable Python gates, stop Python workers, drain queues by itself, switch broad admin ownership, wire reliable queues to production workers, execute cleanup, transfer scheduler ownership, broaden /api, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupQueueDrainObservation {
    pub rust_ready_queue_name: String,
    pub rust_ready_queue_depth: u64,
    pub rust_processing_queue_name: String,
    pub rust_processing_queue_depth: u64,
    pub rust_processing_deadline_set_name: String,
    pub rust_processing_deadline_depth: u64,
    pub rust_dead_letter_queue_name: String,
    pub rust_dead_letter_queue_depth_observed: bool,
    pub expired_processing_requeue_evidence: String,
    pub python_taskiq_queue_name: String,
    pub python_cleanup_task_depth: u64,
    pub python_cleanup_task_filter_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub enum ErrorLogCleanupQueueDrainObservationBuildError {
    NegativeRustReadyDepth,
    NegativeRustProcessingDepth,
    NegativeRustProcessingDeadlineDepth,
    NegativeRustDeadLetterDepth,
    OutstandingRustReadyMessages,
    OutstandingRustProcessingMessages,
    OutstandingRustProcessingDeadlines,
    OutstandingPythonCleanupTasks,
    MissingPythonTaskiqQueueName,
    MissingPythonCleanupTaskFilterEvidence,
    ExpiredProcessingRequeueNotChecked,
    ClaimCycleAfterDrainSnapshot,
    ClaimCycleQueueMismatch,
    DuplicateQueueName,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupNoDualConsumerObservation {
    pub rust_maintenance_worker_identity: String,
    pub python_taskiq_worker_identity: String,
    pub python_worker_stopped: bool,
    pub rust_worker_single_owner: bool,
    pub same_retention_envelope_checked: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupHandoffEvidenceInput {
    pub domain: String,
    pub rust_admin_trigger_evidence: String,
    pub rust_worker_runtime_evidence: String,
    pub visibility_timeout_or_queue_lease_evidence: String,
    pub retry_dead_letter_policy_evidence: String,
    pub python_old_emitter_shutdown_evidence: String,
    pub python_old_consumer_shutdown_evidence: String,
    pub queue_drain_observation: ErrorLogCleanupQueueDrainObservation,
    pub no_dual_consumer_observation: ErrorLogCleanupNoDualConsumerObservation,
    pub status_closeout_parity_evidence: String,
    pub in_flight_rollback_policy_evidence: String,
    pub rollback_target_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupHandoffEvidenceDecision {
    pub domain: String,
    pub error_log_cleanup_handoff_evidence_ready: bool,
    pub missing_evidence: Vec<&'static str>,
    pub owner_flip_decision: WorkerOwnerFlipGuardDecision,
    pub stop_line: &'static str,
}

pub fn evaluate_error_log_cleanup_handoff_evidence(
    input: ErrorLogCleanupHandoffEvidenceInput,
) -> ErrorLogCleanupHandoffEvidenceDecision {
    let mut missing_evidence = Vec::new();

    if input.domain != ERROR_LOG_CLEANUP_RUNTIME_DOMAIN {
        missing_evidence.push("domain must be maintenance_error_log_cleanup");
    }
    if !has_evidence(&input.rust_admin_trigger_evidence) {
        missing_evidence.push("Rust admin cleanup trigger evidence is missing");
    }
    if !has_evidence(&input.python_old_emitter_shutdown_evidence) {
        missing_evidence.push("Python old-emitter shutdown proof is missing");
    }

    let guard_input = WorkerOwnerFlipGuardInput {
        domain: input.domain.clone(),
        rust_worker_runtime_ready: has_evidence(&input.rust_worker_runtime_evidence),
        reliable_queue_or_visibility_timeout_ready: has_evidence(
            &input.visibility_timeout_or_queue_lease_evidence,
        ),
        retry_dead_letter_policy_ready: has_evidence(&input.retry_dead_letter_policy_evidence),
        python_old_consumer_shutdown_proven: has_evidence(
            &input.python_old_consumer_shutdown_evidence,
        ),
        queue_drain_observed: queue_drain_observed(&input.queue_drain_observation),
        no_dual_consumer_observed: no_dual_consumer_observed(&input.no_dual_consumer_observation),
        status_closeout_parity_proven: has_evidence(&input.status_closeout_parity_evidence),
        in_flight_rollback_policy_recorded: has_evidence(&input.in_flight_rollback_policy_evidence)
            && worker_rollback_policy_strategy(&input.in_flight_rollback_policy_evidence).is_some(),
        rollback_target_verified: has_evidence(&input.rollback_target_evidence)
            && worker_rollback_target_strategy(&input.domain, &input.rollback_target_evidence)
                .is_some(),
    };
    let owner_flip_decision = evaluate_worker_owner_flip_guard(guard_input);
    let error_log_cleanup_handoff_evidence_ready =
        missing_evidence.is_empty() && owner_flip_decision.rust_worker_owner_flip_allowed;

    ErrorLogCleanupHandoffEvidenceDecision {
        domain: input.domain,
        error_log_cleanup_handoff_evidence_ready,
        missing_evidence,
        owner_flip_decision,
        stop_line: ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

pub fn materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
    depths: &RedisReliableQueueDepths,
    claim_cycle: &RedisReliableQueueClaimCyclePlan,
    python_taskiq_queue_name: impl Into<String>,
    python_cleanup_task_depth: u64,
    python_cleanup_task_filter_evidence: impl Into<String>,
) -> Result<ErrorLogCleanupQueueDrainObservation, ErrorLogCleanupQueueDrainObservationBuildError> {
    let ready_depth = non_negative_depth(
        depths.ready_depth,
        ErrorLogCleanupQueueDrainObservationBuildError::NegativeRustReadyDepth,
    )?;
    let processing_depth = non_negative_depth(
        depths.processing_depth,
        ErrorLogCleanupQueueDrainObservationBuildError::NegativeRustProcessingDepth,
    )?;
    let processing_deadline_depth = non_negative_depth(
        depths.processing_deadline_depth,
        ErrorLogCleanupQueueDrainObservationBuildError::NegativeRustProcessingDeadlineDepth,
    )?;
    non_negative_depth(
        depths.dead_letter_depth,
        ErrorLogCleanupQueueDrainObservationBuildError::NegativeRustDeadLetterDepth,
    )?;

    if ready_depth != 0 {
        return Err(ErrorLogCleanupQueueDrainObservationBuildError::OutstandingRustReadyMessages);
    }
    if processing_depth != 0 {
        return Err(
            ErrorLogCleanupQueueDrainObservationBuildError::OutstandingRustProcessingMessages,
        );
    }
    if processing_deadline_depth != 0 {
        return Err(
            ErrorLogCleanupQueueDrainObservationBuildError::OutstandingRustProcessingDeadlines,
        );
    }
    if python_cleanup_task_depth != 0 {
        return Err(ErrorLogCleanupQueueDrainObservationBuildError::OutstandingPythonCleanupTasks);
    }
    if claim_cycle.max_expired_requeues == 0 {
        return Err(
            ErrorLogCleanupQueueDrainObservationBuildError::ExpiredProcessingRequeueNotChecked,
        );
    }
    if claim_cycle.claimed_at_epoch_ms > depths.observed_at_epoch_ms
        || claim_cycle.expired_requeue_batch.requeued_at_epoch_ms > depths.observed_at_epoch_ms
    {
        return Err(ErrorLogCleanupQueueDrainObservationBuildError::ClaimCycleAfterDrainSnapshot);
    }
    if !claim_cycle_matches_depth_lanes(depths, claim_cycle) {
        return Err(ErrorLogCleanupQueueDrainObservationBuildError::ClaimCycleQueueMismatch);
    }

    let python_taskiq_queue_name = python_taskiq_queue_name.into();
    if python_taskiq_queue_name.trim().is_empty()
        || !has_identity_material(&python_taskiq_queue_name)
    {
        return Err(ErrorLogCleanupQueueDrainObservationBuildError::MissingPythonTaskiqQueueName);
    }
    let python_cleanup_task_filter_evidence = python_cleanup_task_filter_evidence.into();
    if python_cleanup_task_filter_evidence.trim().is_empty()
        || !has_identity_material(&python_cleanup_task_filter_evidence)
    {
        return Err(
            ErrorLogCleanupQueueDrainObservationBuildError::MissingPythonCleanupTaskFilterEvidence,
        );
    }

    let observation = ErrorLogCleanupQueueDrainObservation {
        rust_ready_queue_name: depths.ready_queue_name.clone(),
        rust_ready_queue_depth: ready_depth,
        rust_processing_queue_name: depths.processing_queue_name.clone(),
        rust_processing_queue_depth: processing_depth,
        rust_processing_deadline_set_name: depths.processing_deadline_set_name.clone(),
        rust_processing_deadline_depth: processing_deadline_depth,
        rust_dead_letter_queue_name: depths.dead_letter_queue_name.clone(),
        rust_dead_letter_queue_depth_observed: true,
        expired_processing_requeue_evidence: claim_cycle_requeue_evidence(claim_cycle),
        python_taskiq_queue_name,
        python_cleanup_task_depth,
        python_cleanup_task_filter_evidence,
    };
    if !queue_lanes_are_partitioned(&observation) {
        return Err(ErrorLogCleanupQueueDrainObservationBuildError::DuplicateQueueName);
    }

    Ok(observation)
}

fn non_negative_depth(
    depth: i64,
    error: ErrorLogCleanupQueueDrainObservationBuildError,
) -> Result<u64, ErrorLogCleanupQueueDrainObservationBuildError> {
    u64::try_from(depth).map_err(|_| error)
}

fn claim_cycle_matches_depth_lanes(
    depths: &RedisReliableQueueDepths,
    claim_cycle: &RedisReliableQueueClaimCyclePlan,
) -> bool {
    claim_cycle.expired_requeue_batch.ready_queue_name == depths.ready_queue_name
        && claim_cycle.expired_requeue_batch.processing_queue_name == depths.processing_queue_name
        && claim_cycle
            .expired_requeue_batch
            .processing_deadline_set_name
            == depths.processing_deadline_set_name
        && claim_cycle
            .expired_requeue_batch
            .requeued_messages
            .iter()
            .all(|requeued| {
                requeued.ready_queue_name == depths.ready_queue_name
                    && requeued.processing_queue_name == depths.processing_queue_name
                    && requeued.processing_deadline_set_name == depths.processing_deadline_set_name
            })
        && claim_cycle.claim.as_ref().is_none_or(|claim| {
            claim.source_queue_name == depths.ready_queue_name
                && claim.processing_queue_name == depths.processing_queue_name
        })
}

fn claim_cycle_requeue_evidence(claim_cycle: &RedisReliableQueueClaimCyclePlan) -> String {
    let claim_state = if claim_cycle.claim.is_some() {
        "claim observed"
    } else {
        "no claim observed"
    };
    format!(
        "claim-cycle expired-processing requeue check at {}: max_expired_requeues={}, requeued_messages={}, processing_key={}, {}",
        claim_cycle.expired_requeue_batch.requeued_at_epoch_ms,
        claim_cycle.max_expired_requeues,
        claim_cycle.expired_requeue_batch.requeued_messages.len(),
        claim_cycle.processing_key,
        claim_state
    )
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty() && has_identity_material(value)
}

fn has_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

fn queue_drain_observed(observation: &ErrorLogCleanupQueueDrainObservation) -> bool {
    has_evidence(&observation.rust_ready_queue_name)
        && has_evidence(&observation.rust_processing_queue_name)
        && has_evidence(&observation.rust_processing_deadline_set_name)
        && has_evidence(&observation.rust_dead_letter_queue_name)
        && has_evidence(&observation.expired_processing_requeue_evidence)
        && has_evidence(&observation.python_taskiq_queue_name)
        && has_evidence(&observation.python_cleanup_task_filter_evidence)
        && observation.rust_ready_queue_depth == 0
        && observation.rust_processing_queue_depth == 0
        && observation.rust_processing_deadline_depth == 0
        && observation.rust_dead_letter_queue_depth_observed
        && observation.python_cleanup_task_depth == 0
        && queue_lanes_are_partitioned(observation)
}

fn no_dual_consumer_observed(observation: &ErrorLogCleanupNoDualConsumerObservation) -> bool {
    has_evidence(&observation.rust_maintenance_worker_identity)
        && has_evidence(&observation.python_taskiq_worker_identity)
        && has_identity_material(&observation.rust_maintenance_worker_identity)
        && has_identity_material(&observation.python_taskiq_worker_identity)
        && has_evidence(&observation.evidence_ref)
        && observation.python_worker_stopped
        && observation.rust_worker_single_owner
        && observation.same_retention_envelope_checked
        && observation.rust_maintenance_worker_identity.trim()
            != observation.python_taskiq_worker_identity.trim()
}

fn queue_lanes_are_partitioned(observation: &ErrorLogCleanupQueueDrainObservation) -> bool {
    let queue_names = [
        observation.rust_ready_queue_name.trim(),
        observation.rust_processing_queue_name.trim(),
        observation.rust_processing_deadline_set_name.trim(),
        observation.rust_dead_letter_queue_name.trim(),
        observation.python_taskiq_queue_name.trim(),
    ];

    queue_names.iter().enumerate().all(|(index, name)| {
        !name.is_empty()
            && has_identity_material(name)
            && !queue_names[index + 1..].iter().any(|other| other == name)
    })
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::{
        ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE, ErrorLogCleanupHandoffEvidenceInput,
        ErrorLogCleanupNoDualConsumerObservation, ErrorLogCleanupQueueDrainObservation,
        ErrorLogCleanupQueueDrainObservationBuildError,
        evaluate_error_log_cleanup_handoff_evidence,
        materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue,
    };
    use crate::{
        build_reliable_queue_message,
        reliable_queue_redis::{
            RedisReliableQueueClaimCyclePlan, build_redis_reliable_queue_claim_cycle_plan,
            build_redis_reliable_queue_claim_plan, build_redis_reliable_queue_depths,
            build_redis_reliable_queue_expired_requeue_plan, default_redis_reliable_queue_names,
        },
    };

    fn claim_cycle_for_cleanup(observed_at_epoch_ms: i64) -> RedisReliableQueueClaimCyclePlan {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let expired = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            r#"{"domain":"maintenance_error_log_cleanup","idempotency_key":"expired"}"#.to_string(),
            observed_at_epoch_ms - 1,
        )
        .expect("expired requeue plan should build");
        let message = build_reliable_queue_message(
            "maintenance_error_log_cleanup",
            "rust.maintenance_error_log_cleanup.execute",
            "job:error-log-cleanup-typed-drain",
            json!({"retention_days": 30}),
            3,
            observed_at_epoch_ms - 2,
        )
        .expect("message should build");
        let claim = build_redis_reliable_queue_claim_plan(
            &names,
            serde_json::to_string(&message).expect("message should serialize"),
            "rust-maintenance-worker-typed-drain",
            observed_at_epoch_ms - 1,
            300_000,
        )
        .expect("claim plan should build");

        build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "rust-maintenance-worker-typed-drain",
            observed_at_epoch_ms - 1,
            300_000,
            8,
            vec![expired],
            Some(claim),
        )
        .expect("claim cycle should build")
    }

    fn ready_input() -> ErrorLogCleanupHandoffEvidenceInput {
        ErrorLogCleanupHandoffEvidenceInput {
            domain: "maintenance_error_log_cleanup".to_string(),
            rust_admin_trigger_evidence:
                "POST /api/admin/error-logs/cleanup enqueued rust maintenance envelope".to_string(),
            rust_worker_runtime_evidence: "blackbox-rust-maintenance-worker consumed envelope"
                .to_string(),
            visibility_timeout_or_queue_lease_evidence: "300000ms lease observed".to_string(),
            retry_dead_letter_policy_evidence: "3-attempt retry/dead-letter drill artifact"
                .to_string(),
            python_old_emitter_shutdown_evidence:
                "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED=false in production runtime".to_string(),
            python_old_consumer_shutdown_evidence:
                "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=false and TaskIQ worker drained"
                    .to_string(),
            queue_drain_observation: ErrorLogCleanupQueueDrainObservation {
                rust_ready_queue_name: "rust-maintenance-error-log-cleanup".to_string(),
                rust_ready_queue_depth: 0,
                rust_processing_queue_name: "rust-maintenance-error-log-cleanup:processing"
                    .to_string(),
                rust_processing_queue_depth: 0,
                rust_processing_deadline_set_name:
                    "rust-maintenance-error-log-cleanup:processing-deadline".to_string(),
                rust_processing_deadline_depth: 0,
                rust_dead_letter_queue_name: "rust-maintenance-error-log-cleanup-dead-letter"
                    .to_string(),
                rust_dead_letter_queue_depth_observed: true,
                expired_processing_requeue_evidence:
                    "claim-cycle summary recorded cleanup expired processing requeue before drain"
                        .to_string(),
                python_taskiq_queue_name: "taskiq".to_string(),
                python_cleanup_task_depth: 0,
                python_cleanup_task_filter_evidence:
                    "filtered TaskIQ payloads for app.services.error_log:cleanup_error_logs_task"
                        .to_string(),
            },
            no_dual_consumer_observation: ErrorLogCleanupNoDualConsumerObservation {
                rust_maintenance_worker_identity: "blackbox-rust-maintenance-worker".to_string(),
                python_taskiq_worker_identity: "blackbox-taskiq-worker".to_string(),
                python_worker_stopped: true,
                rust_worker_single_owner: true,
                same_retention_envelope_checked: true,
                evidence_ref: "same retention_days/requested_at envelope inspected".to_string(),
            },
            status_closeout_parity_evidence: "deleted-count cleanup_completed response parity"
                .to_string(),
            in_flight_rollback_policy_evidence:
                "drain active Rust cleanup envelopes before Python rollback handles new requests"
                    .to_string(),
            rollback_target_evidence:
                "python_error_log_cleanup_task: Python admin cleanup route and TaskIQ worker verified"
                    .to_string(),
        }
    }

    #[test]
    fn error_log_cleanup_handoff_materializes_typed_queue_drain() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 3, 90_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_cleanup(90_000);

        let observation =
            materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
                &depths,
                &claim_cycle,
                "taskiq",
                0,
                "filtered TaskIQ payloads for app.services.error_log:cleanup_error_logs_task",
            )
            .expect("typed cleanup queue drain observation should materialize");

        assert_eq!(observation.rust_ready_queue_name, names.ready_queue_name);
        assert_eq!(
            observation.rust_processing_deadline_set_name,
            names.processing_deadline_set_name
        );
        assert!(observation.rust_dead_letter_queue_depth_observed);
        assert_eq!(observation.python_cleanup_task_depth, 0);
        assert!(
            observation
                .expired_processing_requeue_evidence
                .contains("claim-cycle expired-processing requeue check")
        );

        let mut input = ready_input();
        input.queue_drain_observation = observation;
        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.owner_flip_decision.missing_evidence.is_empty());
    }

    #[test]
    fn error_log_cleanup_typed_queue_drain_blocks_outstanding_rust_ready_depth() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let depths = build_redis_reliable_queue_depths(&names, 1, 0, 0, 0, 90_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_cleanup(90_000);

        let error = materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            "filtered TaskIQ payloads for app.services.error_log:cleanup_error_logs_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            ErrorLogCleanupQueueDrainObservationBuildError::OutstandingRustReadyMessages
        );
    }

    #[test]
    fn error_log_cleanup_typed_queue_drain_blocks_outstanding_python_taskiq_depth() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 90_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_cleanup(90_000);

        let error = materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            1,
            "filtered TaskIQ payloads for app.services.error_log:cleanup_error_logs_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            ErrorLogCleanupQueueDrainObservationBuildError::OutstandingPythonCleanupTasks
        );
    }

    #[test]
    fn error_log_cleanup_typed_queue_drain_requires_matching_claim_cycle_lanes() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 90_000)
            .expect("depth snapshot should build");
        let other_names = default_redis_reliable_queue_names("backup_artifact_execute");
        let claim_cycle = build_redis_reliable_queue_claim_cycle_plan(
            &other_names,
            "rust-maintenance-worker-typed-drain",
            89_999,
            300_000,
            8,
            Vec::new(),
            None,
        )
        .expect("claim cycle should build");

        let error = materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            "filtered TaskIQ payloads for app.services.error_log:cleanup_error_logs_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            ErrorLogCleanupQueueDrainObservationBuildError::ClaimCycleQueueMismatch
        );
    }

    #[test]
    fn error_log_cleanup_typed_queue_drain_requires_python_filter_evidence() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 90_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_cleanup(90_000);

        let error = materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            "   ",
        )
        .unwrap_err();

        assert_eq!(
            error,
            ErrorLogCleanupQueueDrainObservationBuildError::MissingPythonCleanupTaskFilterEvidence
        );
    }

    #[test]
    fn error_log_cleanup_typed_queue_drain_rejects_separator_only_python_filter_evidence() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 90_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_cleanup(90_000);

        let error = materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            " -- :: // __ ",
        )
        .unwrap_err();

        assert_eq!(
            error,
            ErrorLogCleanupQueueDrainObservationBuildError::MissingPythonCleanupTaskFilterEvidence
        );
    }

    #[test]
    fn error_log_cleanup_typed_queue_drain_rejects_unchecked_expired_requeue_cycle() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 90_000)
            .expect("depth snapshot should build");
        let claim_cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "rust-maintenance-worker-typed-drain",
            89_999,
            300_000,
            0,
            Vec::new(),
            None,
        )
        .expect("claim cycle should build");

        let error = materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            "filtered TaskIQ payloads for app.services.error_log:cleanup_error_logs_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            ErrorLogCleanupQueueDrainObservationBuildError::ExpiredProcessingRequeueNotChecked
        );
    }

    #[test]
    fn error_log_cleanup_typed_queue_drain_rejects_old_python_queue_aliasing_rust_lanes() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 90_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_cleanup(90_000);

        let error = materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            names.ready_queue_name.clone(),
            0,
            "filtered TaskIQ payloads for app.services.error_log:cleanup_error_logs_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            ErrorLogCleanupQueueDrainObservationBuildError::DuplicateQueueName
        );
    }

    #[test]
    fn error_log_cleanup_typed_queue_drain_rejects_separator_only_python_queue() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 90_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_cleanup(90_000);

        let error = materialize_error_log_cleanup_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            ":::",
            0,
            "filtered TaskIQ payloads for app.services.error_log:cleanup_error_logs_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            ErrorLogCleanupQueueDrainObservationBuildError::MissingPythonTaskiqQueueName
        );
    }

    #[test]
    fn error_log_cleanup_handoff_requires_both_python_emitter_and_consumer_shutdown() {
        let mut input = ready_input();
        input.python_old_emitter_shutdown_evidence.clear();
        input.python_old_consumer_shutdown_evidence.clear();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-consumer shutdown proof is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_requires_queue_drain_and_no_dual_consumer() {
        let mut input = ready_input();
        input.queue_drain_observation.rust_ready_queue_depth = 1;
        input
            .no_dual_consumer_observation
            .same_retention_envelope_checked = false;

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_outstanding_processing_deadline_leases() {
        let mut input = ready_input();
        input.queue_drain_observation.rust_processing_deadline_depth = 1;

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .iter()
                .all(|evidence| *evidence != "Python old-consumer shutdown proof is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_missing_expired_processing_requeue_evidence() {
        let mut input = ready_input();
        input
            .queue_drain_observation
            .expired_processing_requeue_evidence
            .clear();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .iter()
                .all(|evidence| *evidence != "Python old-consumer shutdown proof is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_old_owner_queue_aliasing_rust_lanes() {
        let mut input = ready_input();
        input.queue_drain_observation.python_taskiq_queue_name =
            input.queue_drain_observation.rust_ready_queue_name.clone();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_separator_only_queue_lanes() {
        let mut input = ready_input();
        input.queue_drain_observation.python_taskiq_queue_name = ":::".to_string();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_overlapping_rust_queue_lanes() {
        let mut input = ready_input();
        input.queue_drain_observation.rust_processing_queue_name =
            input.queue_drain_observation.rust_ready_queue_name.clone();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_shared_consumer_identity() {
        let mut input = ready_input();
        input
            .no_dual_consumer_observation
            .python_taskiq_worker_identity = input
            .no_dual_consumer_observation
            .rust_maintenance_worker_identity
            .clone();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_separator_only_consumer_identity() {
        let mut input = ready_input();
        input
            .no_dual_consumer_observation
            .rust_maintenance_worker_identity = ":::".to_string();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_vague_rollback_policy_text() {
        let mut input = ready_input();
        input.in_flight_rollback_policy_evidence =
            "operator recorded rollback notes for active cleanup work".to_string();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"in-flight rollback policy is not recorded")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_vague_rollback_target_text() {
        let mut input = ready_input();
        input.rollback_target_evidence =
            "operator recorded rollback target notes for cleanup".to_string();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python rollback target verification is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_wrong_domain_rollback_target_text() {
        let mut input = ready_input();
        input.rollback_target_evidence =
            "python_restore_user_task: Python restore rollback target verified".to_string();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python rollback target verification is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_separator_only_proof_refs() {
        let mut input = ready_input();
        let separator_only_ref = " -- :: // __ ";
        input.rust_admin_trigger_evidence = separator_only_ref.to_string();
        input.rust_worker_runtime_evidence = separator_only_ref.to_string();
        input.visibility_timeout_or_queue_lease_evidence = separator_only_ref.to_string();
        input.retry_dead_letter_policy_evidence = separator_only_ref.to_string();
        input.python_old_emitter_shutdown_evidence = separator_only_ref.to_string();
        input.python_old_consumer_shutdown_evidence = separator_only_ref.to_string();
        input.status_closeout_parity_evidence = separator_only_ref.to_string();
        input.in_flight_rollback_policy_evidence = separator_only_ref.to_string();
        input.rollback_target_evidence = separator_only_ref.to_string();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust admin cleanup trigger evidence is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Rust worker runtime readiness is not proven")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"reliable queue or visibility-timeout readiness is not proven")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"retry/dead-letter policy is not proven")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-consumer shutdown proof is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"status closeout parity is not proven")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"in-flight rollback policy is not recorded")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python rollback target verification is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_allows_only_complete_domain_evidence() {
        let decision = evaluate_error_log_cleanup_handoff_evidence(ready_input());

        assert!(decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(decision.owner_flip_decision.missing_evidence.is_empty());
        assert_eq!(
            decision.stop_line,
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE
        );
    }

    #[test]
    fn error_log_cleanup_handoff_rejects_wrong_domain() {
        let mut input = ready_input();
        input.domain = "backup_artifact_execute".to_string();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"domain must be maintenance_error_log_cleanup")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_stop_line_keeps_nonclaims_explicit() {
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("Phase 2 decision evidence only")
        );
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("Rust admin trigger evidence")
        );
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE
                .contains("Python admin old-emitter shutdown evidence")
        );
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE
                .contains("Python TaskIQ old-consumer shutdown evidence")
        );
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("queue-drain observation"));
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("processing-deadline depth"));
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("expired-processing requeue")
        );
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("claim-cycle evidence"));
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("no-dual-consumer observation")
        );
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("does not disable Python gates")
        );
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("execute cleanup"));
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("broaden /api"));
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
