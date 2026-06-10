use serde::{Deserialize, Serialize};

use crate::{
    WorkerOwnerFlipGuardDecision, WorkerOwnerFlipGuardInput, evaluate_worker_owner_flip_guard,
    reliable_queue_redis::{RedisReliableQueueClaimCyclePlan, RedisReliableQueueDepths},
};

pub const WORKER_HANDOFF_EVIDENCE_STOP_LINE: &str = "Worker handoff evidence is Phase 2 decision evidence only: it records Rust worker runtime evidence, reliable-queue or visibility-timeout evidence, retry/dead-letter evidence, Python old-consumer shutdown evidence, queue-drain observation with processing-deadline depth plus expired-processing requeue / claim-cycle evidence, no-dual-consumer observation, status closeout parity, in-flight rollback policy, and rollback-target evidence before any worker owner transfer; it does not stop Python workers, drain queues by itself, switch dequeue roles, wire reliable queues to production workers, execute jobs, transfer storage/artifact ownership, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerQueueDrainObservation {
    pub rust_ready_queue_name: String,
    pub rust_ready_queue_depth: u64,
    pub rust_processing_queue_name: String,
    pub rust_processing_queue_depth: u64,
    pub rust_processing_deadline_set_name: String,
    pub rust_processing_deadline_depth: u64,
    pub rust_dead_letter_queue_name: String,
    pub rust_dead_letter_queue_depth_observed: bool,
    pub expired_processing_requeue_evidence: String,
    pub old_owner_queue_name: String,
    pub old_owner_domain_depth: u64,
    pub old_owner_domain_filter_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub enum WorkerQueueDrainObservationBuildError {
    NegativeRustReadyDepth,
    NegativeRustProcessingDepth,
    NegativeRustProcessingDeadlineDepth,
    NegativeRustDeadLetterDepth,
    OutstandingRustReadyMessages,
    OutstandingRustProcessingMessages,
    OutstandingRustProcessingDeadlines,
    OutstandingOldOwnerMessages,
    MissingOldOwnerQueueName,
    MissingOldOwnerDomainFilterEvidence,
    ExpiredProcessingRequeueNotChecked,
    ClaimCycleAfterDrainSnapshot,
    ClaimCycleQueueMismatch,
    DuplicateQueueName,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerNoDualConsumerObservation {
    pub rust_consumer_identity: String,
    pub python_consumer_identity: String,
    pub python_consumer_stopped: bool,
    pub rust_consumer_single_owner: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum WorkerRollbackPolicyStrategy {
    Drain,
    Fail,
    Requeue,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum WorkerRollbackTargetStrategy {
    PythonMemoryWritebackTask,
    PythonMemoryRebuildTask,
    PythonExportUserTask,
    PythonBackupUserTask,
    PythonRestoreUserTask,
    PythonErrorLogCleanupTask,
    PythonMomentsTask,
    PythonDiaryGenerationTask,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerHandoffEvidenceInput {
    pub domain: String,
    pub rust_worker_runtime_evidence: String,
    pub reliable_queue_or_visibility_timeout_evidence: String,
    pub retry_dead_letter_policy_evidence: String,
    pub python_old_consumer_shutdown_evidence: String,
    pub queue_drain_observation: WorkerQueueDrainObservation,
    pub no_dual_consumer_observation: WorkerNoDualConsumerObservation,
    pub status_closeout_parity_evidence: String,
    pub in_flight_rollback_policy_evidence: String,
    pub rollback_target_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerHandoffEvidenceDecision {
    pub domain: String,
    pub worker_handoff_evidence_ready: bool,
    pub owner_flip_decision: WorkerOwnerFlipGuardDecision,
    pub stop_line: &'static str,
}

pub fn evaluate_worker_handoff_evidence(
    input: WorkerHandoffEvidenceInput,
) -> WorkerHandoffEvidenceDecision {
    let guard_input = WorkerOwnerFlipGuardInput {
        domain: input.domain.clone(),
        rust_worker_runtime_ready: has_evidence(&input.rust_worker_runtime_evidence),
        reliable_queue_or_visibility_timeout_ready: has_evidence(
            &input.reliable_queue_or_visibility_timeout_evidence,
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
    WorkerHandoffEvidenceDecision {
        domain: input.domain,
        worker_handoff_evidence_ready: owner_flip_decision.rust_worker_owner_flip_allowed,
        owner_flip_decision,
        stop_line: WORKER_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

pub fn materialize_worker_queue_drain_observation_from_reliable_queue(
    depths: &RedisReliableQueueDepths,
    claim_cycle: &RedisReliableQueueClaimCyclePlan,
    old_owner_queue_name: impl Into<String>,
    old_owner_domain_depth: u64,
    old_owner_domain_filter_evidence: impl Into<String>,
) -> Result<WorkerQueueDrainObservation, WorkerQueueDrainObservationBuildError> {
    let ready_depth = non_negative_depth(
        depths.ready_depth,
        WorkerQueueDrainObservationBuildError::NegativeRustReadyDepth,
    )?;
    let processing_depth = non_negative_depth(
        depths.processing_depth,
        WorkerQueueDrainObservationBuildError::NegativeRustProcessingDepth,
    )?;
    let processing_deadline_depth = non_negative_depth(
        depths.processing_deadline_depth,
        WorkerQueueDrainObservationBuildError::NegativeRustProcessingDeadlineDepth,
    )?;
    non_negative_depth(
        depths.dead_letter_depth,
        WorkerQueueDrainObservationBuildError::NegativeRustDeadLetterDepth,
    )?;

    if ready_depth != 0 {
        return Err(WorkerQueueDrainObservationBuildError::OutstandingRustReadyMessages);
    }
    if processing_depth != 0 {
        return Err(WorkerQueueDrainObservationBuildError::OutstandingRustProcessingMessages);
    }
    if processing_deadline_depth != 0 {
        return Err(WorkerQueueDrainObservationBuildError::OutstandingRustProcessingDeadlines);
    }
    if old_owner_domain_depth != 0 {
        return Err(WorkerQueueDrainObservationBuildError::OutstandingOldOwnerMessages);
    }
    if claim_cycle.max_expired_requeues == 0 {
        return Err(WorkerQueueDrainObservationBuildError::ExpiredProcessingRequeueNotChecked);
    }
    if claim_cycle.claimed_at_epoch_ms > depths.observed_at_epoch_ms
        || claim_cycle.expired_requeue_batch.requeued_at_epoch_ms > depths.observed_at_epoch_ms
    {
        return Err(WorkerQueueDrainObservationBuildError::ClaimCycleAfterDrainSnapshot);
    }
    if !claim_cycle_matches_depth_lanes(depths, claim_cycle) {
        return Err(WorkerQueueDrainObservationBuildError::ClaimCycleQueueMismatch);
    }

    let old_owner_queue_name = old_owner_queue_name.into();
    if old_owner_queue_name.trim().is_empty() || !has_identity_material(&old_owner_queue_name) {
        return Err(WorkerQueueDrainObservationBuildError::MissingOldOwnerQueueName);
    }
    let old_owner_domain_filter_evidence = old_owner_domain_filter_evidence.into();
    if old_owner_domain_filter_evidence.trim().is_empty()
        || !has_identity_material(&old_owner_domain_filter_evidence)
    {
        return Err(WorkerQueueDrainObservationBuildError::MissingOldOwnerDomainFilterEvidence);
    }

    let observation = WorkerQueueDrainObservation {
        rust_ready_queue_name: depths.ready_queue_name.clone(),
        rust_ready_queue_depth: ready_depth,
        rust_processing_queue_name: depths.processing_queue_name.clone(),
        rust_processing_queue_depth: processing_depth,
        rust_processing_deadline_set_name: depths.processing_deadline_set_name.clone(),
        rust_processing_deadline_depth: processing_deadline_depth,
        rust_dead_letter_queue_name: depths.dead_letter_queue_name.clone(),
        rust_dead_letter_queue_depth_observed: true,
        expired_processing_requeue_evidence: claim_cycle_requeue_evidence(claim_cycle),
        old_owner_queue_name,
        old_owner_domain_depth,
        old_owner_domain_filter_evidence,
    };
    if !queue_lanes_are_partitioned(&observation) {
        return Err(WorkerQueueDrainObservationBuildError::DuplicateQueueName);
    }

    Ok(observation)
}

fn non_negative_depth(
    depth: i64,
    error: WorkerQueueDrainObservationBuildError,
) -> Result<u64, WorkerQueueDrainObservationBuildError> {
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

pub fn worker_rollback_policy_strategy(value: &str) -> Option<WorkerRollbackPolicyStrategy> {
    match leading_policy_token(value).as_str() {
        "drain" => Some(WorkerRollbackPolicyStrategy::Drain),
        "fail" => Some(WorkerRollbackPolicyStrategy::Fail),
        "requeue" => Some(WorkerRollbackPolicyStrategy::Requeue),
        _ => None,
    }
}

pub fn worker_rollback_target_strategy(
    domain: &str,
    value: &str,
) -> Option<WorkerRollbackTargetStrategy> {
    let strategy = match leading_policy_token(value).as_str() {
        "python_memory_writeback_task" => WorkerRollbackTargetStrategy::PythonMemoryWritebackTask,
        "python_memory_rebuild_task" => WorkerRollbackTargetStrategy::PythonMemoryRebuildTask,
        "python_export_user_task" => WorkerRollbackTargetStrategy::PythonExportUserTask,
        "python_backup_user_task" => WorkerRollbackTargetStrategy::PythonBackupUserTask,
        "python_restore_user_task" => WorkerRollbackTargetStrategy::PythonRestoreUserTask,
        "python_error_log_cleanup_task" => WorkerRollbackTargetStrategy::PythonErrorLogCleanupTask,
        "python_moments_task" => WorkerRollbackTargetStrategy::PythonMomentsTask,
        "python_diary_generation_task" => WorkerRollbackTargetStrategy::PythonDiaryGenerationTask,
        _ => return None,
    };

    if worker_rollback_target_matches_domain(domain, &strategy) {
        Some(strategy)
    } else {
        None
    }
}

fn leading_policy_token(value: &str) -> String {
    value
        .trim()
        .split(|character: char| character == ':' || character.is_whitespace())
        .next()
        .unwrap_or_default()
        .to_ascii_lowercase()
}

fn worker_rollback_target_matches_domain(
    domain: &str,
    strategy: &WorkerRollbackTargetStrategy,
) -> bool {
    matches!(
        (domain, strategy),
        (
            "memory_writeback_finalize",
            WorkerRollbackTargetStrategy::PythonMemoryWritebackTask
        ) | (
            "memory_rebuild_table_fill_all",
            WorkerRollbackTargetStrategy::PythonMemoryRebuildTask
        ) | (
            "export_artifact_execute",
            WorkerRollbackTargetStrategy::PythonExportUserTask
        ) | (
            "backup_artifact_execute",
            WorkerRollbackTargetStrategy::PythonBackupUserTask
        ) | (
            "restore_executor",
            WorkerRollbackTargetStrategy::PythonRestoreUserTask
        ) | (
            "maintenance_error_log_cleanup",
            WorkerRollbackTargetStrategy::PythonErrorLogCleanupTask
        ) | (
            "moments_publish_ai_reply",
            WorkerRollbackTargetStrategy::PythonMomentsTask
        ) | (
            "diary_generation",
            WorkerRollbackTargetStrategy::PythonDiaryGenerationTask
        )
    )
}

fn queue_drain_observed(observation: &WorkerQueueDrainObservation) -> bool {
    has_evidence(&observation.rust_ready_queue_name)
        && has_evidence(&observation.rust_processing_queue_name)
        && has_evidence(&observation.rust_processing_deadline_set_name)
        && has_evidence(&observation.rust_dead_letter_queue_name)
        && has_evidence(&observation.expired_processing_requeue_evidence)
        && has_evidence(&observation.old_owner_queue_name)
        && has_evidence(&observation.old_owner_domain_filter_evidence)
        && observation.rust_ready_queue_depth == 0
        && observation.rust_processing_queue_depth == 0
        && observation.rust_processing_deadline_depth == 0
        && observation.rust_dead_letter_queue_depth_observed
        && observation.old_owner_domain_depth == 0
        && queue_lanes_are_partitioned(observation)
}

fn no_dual_consumer_observed(observation: &WorkerNoDualConsumerObservation) -> bool {
    has_evidence(&observation.rust_consumer_identity)
        && has_evidence(&observation.python_consumer_identity)
        && has_identity_material(&observation.rust_consumer_identity)
        && has_identity_material(&observation.python_consumer_identity)
        && has_evidence(&observation.evidence_ref)
        && observation.python_consumer_stopped
        && observation.rust_consumer_single_owner
        && observation.rust_consumer_identity.trim() != observation.python_consumer_identity.trim()
}

fn queue_lanes_are_partitioned(observation: &WorkerQueueDrainObservation) -> bool {
    let queue_names = [
        observation.rust_ready_queue_name.trim(),
        observation.rust_processing_queue_name.trim(),
        observation.rust_processing_deadline_set_name.trim(),
        observation.rust_dead_letter_queue_name.trim(),
        observation.old_owner_queue_name.trim(),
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
        WORKER_HANDOFF_EVIDENCE_STOP_LINE, WorkerHandoffEvidenceInput,
        WorkerNoDualConsumerObservation, WorkerQueueDrainObservation,
        WorkerQueueDrainObservationBuildError, WorkerRollbackPolicyStrategy,
        WorkerRollbackTargetStrategy, evaluate_worker_handoff_evidence,
        materialize_worker_queue_drain_observation_from_reliable_queue,
        worker_rollback_policy_strategy, worker_rollback_target_strategy,
    };
    use crate::{
        build_reliable_queue_message,
        reliable_queue_redis::{
            RedisReliableQueueClaimCyclePlan, build_redis_reliable_queue_claim_cycle_plan,
            build_redis_reliable_queue_claim_plan, build_redis_reliable_queue_depths,
            build_redis_reliable_queue_expired_requeue_plan, default_redis_reliable_queue_names,
        },
    };

    fn ready_input(domain: &str) -> WorkerHandoffEvidenceInput {
        WorkerHandoffEvidenceInput {
            domain: domain.to_string(),
            rust_worker_runtime_evidence: "rust worker image and role started".to_string(),
            reliable_queue_or_visibility_timeout_evidence: "processing queue lease observed"
                .to_string(),
            retry_dead_letter_policy_evidence: "retry/dead-letter drill artifact".to_string(),
            python_old_consumer_shutdown_evidence: "python worker container stopped".to_string(),
            queue_drain_observation: WorkerQueueDrainObservation {
                rust_ready_queue_name: "rust-reliable:backup-artifact-execute:ready".to_string(),
                rust_ready_queue_depth: 0,
                rust_processing_queue_name: "rust-reliable:backup-artifact-execute:processing"
                    .to_string(),
                rust_processing_queue_depth: 0,
                rust_processing_deadline_set_name:
                    "rust-reliable:backup-artifact-execute:processing-deadline".to_string(),
                rust_processing_deadline_depth: 0,
                rust_dead_letter_queue_name: "rust-reliable:backup-artifact-execute:dead-letter"
                    .to_string(),
                rust_dead_letter_queue_depth_observed: true,
                expired_processing_requeue_evidence:
                    "claim-cycle summary recorded expired processing requeue check before drain"
                        .to_string(),
                old_owner_queue_name: "taskiq".to_string(),
                old_owner_domain_depth: 0,
                old_owner_domain_filter_evidence:
                    "filtered taskiq payloads for app.services.backup:backup_user_task".to_string(),
            },
            no_dual_consumer_observation: WorkerNoDualConsumerObservation {
                rust_consumer_identity: "blackbox-rust-backup-worker".to_string(),
                python_consumer_identity: "blackbox-taskiq-worker".to_string(),
                python_consumer_stopped: true,
                rust_consumer_single_owner: true,
                evidence_ref: "ps/compose and queue inspection artifact".to_string(),
            },
            status_closeout_parity_evidence: "AsyncJob completed/failed closeout parity"
                .to_string(),
            in_flight_rollback_policy_evidence: "drain: active Rust queue then rollback"
                .to_string(),
            rollback_target_evidence: rollback_target_evidence_for_domain(domain).to_string(),
        }
    }

    fn rollback_target_evidence_for_domain(domain: &str) -> &'static str {
        match domain {
            "memory_writeback_finalize" => {
                "python_memory_writeback_task: Python memory writeback rollback target verified"
            }
            "memory_rebuild_table_fill_all" => {
                "python_memory_rebuild_task: Python memory rebuild rollback target verified"
            }
            "export_artifact_execute" => {
                "python_export_user_task: Python export rollback target verified"
            }
            "backup_artifact_execute" => {
                "python_backup_user_task: Python backup rollback target verified"
            }
            "restore_executor" => {
                "python_restore_user_task: Python restore rollback target verified"
            }
            "maintenance_error_log_cleanup" => {
                "python_error_log_cleanup_task: Python error-log cleanup rollback target verified"
            }
            "moments_publish_ai_reply" => {
                "python_moments_task: Python moments rollback target verified"
            }
            "diary_generation" => {
                "python_diary_generation_task: Python diary rollback target verified"
            }
            _ => "python_unknown_task: Python rollback target verified",
        }
    }

    fn claim_cycle_for_domain(
        domain: &str,
        observed_at_epoch_ms: i64,
    ) -> RedisReliableQueueClaimCyclePlan {
        let names = default_redis_reliable_queue_names(domain);
        let expired = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            format!(r#"{{"domain":"{domain}","idempotency_key":"expired"}}"#),
            observed_at_epoch_ms - 1,
        )
        .expect("expired requeue plan should build");
        let message = build_reliable_queue_message(
            domain,
            format!("rust.{domain}.execute"),
            "job:typed-drain",
            json!({"job_id":"typed-drain"}),
            3,
            observed_at_epoch_ms - 2,
        )
        .expect("message should build");
        let claim = build_redis_reliable_queue_claim_plan(
            &names,
            serde_json::to_string(&message).expect("message should serialize"),
            "rust-worker-typed-drain",
            observed_at_epoch_ms - 1,
            300_000,
        )
        .expect("claim plan should build");

        build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "rust-worker-typed-drain",
            observed_at_epoch_ms - 1,
            300_000,
            8,
            vec![expired],
            Some(claim),
        )
        .expect("claim cycle should build")
    }

    #[test]
    fn worker_handoff_materializes_queue_drain_from_reliable_queue_depths_and_claim_cycle() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 2, 70_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_domain("backup_artifact_execute", 70_000);

        let observation = materialize_worker_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            "filtered TaskIQ payloads for app.services.backup:backup_user_task",
        )
        .expect("typed queue drain observation should materialize");

        assert_eq!(observation.rust_ready_queue_name, names.ready_queue_name);
        assert_eq!(
            observation.rust_processing_deadline_set_name,
            names.processing_deadline_set_name
        );
        assert!(observation.rust_dead_letter_queue_depth_observed);
        assert!(
            observation
                .expired_processing_requeue_evidence
                .contains("claim-cycle expired-processing requeue check")
        );

        let mut input = ready_input("backup_artifact_execute");
        input.queue_drain_observation = observation;
        let decision = evaluate_worker_handoff_evidence(input);

        assert!(decision.worker_handoff_evidence_ready);
        assert!(decision.owner_flip_decision.missing_evidence.is_empty());
    }

    #[test]
    fn worker_handoff_typed_queue_drain_blocks_outstanding_ready_depth() {
        let names = default_redis_reliable_queue_names("export_artifact_execute");
        let depths = build_redis_reliable_queue_depths(&names, 1, 0, 0, 0, 70_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_domain("export_artifact_execute", 70_000);

        let error = materialize_worker_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            "filtered TaskIQ payloads for app.services.backup:export_user_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            WorkerQueueDrainObservationBuildError::OutstandingRustReadyMessages
        );
    }

    #[test]
    fn worker_handoff_typed_queue_drain_requires_matching_claim_cycle_lanes() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 70_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_domain("restore_executor", 70_000);

        let error = materialize_worker_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            "filtered TaskIQ payloads for app.services.backup:backup_user_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            WorkerQueueDrainObservationBuildError::ClaimCycleQueueMismatch
        );
    }

    #[test]
    fn worker_handoff_typed_queue_drain_rejects_unchecked_expired_requeue_cycle() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 70_000)
            .expect("depth snapshot should build");
        let claim_cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "rust-worker-typed-drain",
            69_999,
            300_000,
            0,
            Vec::new(),
            None,
        )
        .expect("claim cycle should build");

        let error = materialize_worker_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            "filtered TaskIQ payloads for app.services.backup:backup_user_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            WorkerQueueDrainObservationBuildError::ExpiredProcessingRequeueNotChecked
        );
    }

    #[test]
    fn worker_handoff_typed_queue_drain_rejects_separator_only_old_owner_filter_evidence() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 70_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_domain("backup_artifact_execute", 70_000);

        let error = materialize_worker_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            " -- :: // __ ",
        )
        .unwrap_err();

        assert_eq!(
            error,
            WorkerQueueDrainObservationBuildError::MissingOldOwnerDomainFilterEvidence
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_missing_shutdown_and_drain() {
        let mut input = ready_input("backup_artifact_execute");
        input.python_old_consumer_shutdown_evidence.clear();
        input.queue_drain_observation.rust_ready_queue_depth = 1;

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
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
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_missing_expired_processing_requeue_evidence() {
        let mut input = ready_input("backup_artifact_execute");
        input
            .queue_drain_observation
            .expired_processing_requeue_evidence
            .clear();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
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
    fn worker_handoff_evidence_blocks_outstanding_processing_deadline_leases() {
        let mut input = ready_input("backup_artifact_execute");
        input.queue_drain_observation.rust_processing_deadline_depth = 1;

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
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
    fn worker_handoff_evidence_blocks_old_owner_queue_aliasing_rust_lanes() {
        let mut input = ready_input("backup_artifact_execute");
        input.queue_drain_observation.old_owner_queue_name =
            input.queue_drain_observation.rust_ready_queue_name.clone();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_separator_only_queue_lanes() {
        let mut input = ready_input("backup_artifact_execute");
        input.queue_drain_observation.old_owner_queue_name = ":::".to_string();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn worker_handoff_typed_queue_drain_rejects_separator_only_old_owner_queue() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 70_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_domain("backup_artifact_execute", 70_000);

        let error = materialize_worker_queue_drain_observation_from_reliable_queue(
            &depths,
            &claim_cycle,
            ":::",
            0,
            "filtered TaskIQ payloads for app.services.backup:backup_user_task",
        )
        .unwrap_err();

        assert_eq!(
            error,
            WorkerQueueDrainObservationBuildError::MissingOldOwnerQueueName
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_overlapping_rust_queue_lanes() {
        let mut input = ready_input("restore_executor");
        input.queue_drain_observation.rust_processing_queue_name =
            input.queue_drain_observation.rust_ready_queue_name.clone();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_dual_consumer_windows() {
        let mut input = ready_input("export_artifact_execute");
        input.no_dual_consumer_observation.python_consumer_stopped = false;

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_shared_consumer_identity() {
        let mut input = ready_input("diary_generation");
        input.no_dual_consumer_observation.python_consumer_identity = input
            .no_dual_consumer_observation
            .rust_consumer_identity
            .clone();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_separator_only_consumer_identity() {
        let mut input = ready_input("diary_generation");
        input.no_dual_consumer_observation.rust_consumer_identity = ":::".to_string();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_separator_only_proof_refs() {
        let mut input = ready_input("restore_executor");
        let separator_only_ref = " -- :: // __ ";
        input.rust_worker_runtime_evidence = separator_only_ref.to_string();
        input.reliable_queue_or_visibility_timeout_evidence = separator_only_ref.to_string();
        input.retry_dead_letter_policy_evidence = separator_only_ref.to_string();
        input.python_old_consumer_shutdown_evidence = separator_only_ref.to_string();
        input.status_closeout_parity_evidence = separator_only_ref.to_string();
        input.in_flight_rollback_policy_evidence = separator_only_ref.to_string();
        input.rollback_target_evidence = separator_only_ref.to_string();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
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
    fn worker_handoff_evidence_blocks_vague_rollback_policy_text() {
        let mut input = ready_input("backup_artifact_execute");
        input.in_flight_rollback_policy_evidence =
            "operator recorded rollback notes for active work".to_string();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"in-flight rollback policy is not recorded")
        );
    }

    #[test]
    fn worker_handoff_evidence_accepts_only_explicit_rollback_policy_strategies() {
        assert_eq!(
            worker_rollback_policy_strategy("drain: active Rust queue then rollback"),
            Some(WorkerRollbackPolicyStrategy::Drain)
        );
        assert_eq!(
            worker_rollback_policy_strategy("fail active candidate envelope on rollback"),
            Some(WorkerRollbackPolicyStrategy::Fail)
        );
        assert_eq!(
            worker_rollback_policy_strategy("requeue: active processing payloads to Python owner"),
            Some(WorkerRollbackPolicyStrategy::Requeue)
        );
        assert_eq!(
            worker_rollback_policy_strategy("suppress duplicate active work"),
            None
        );
        assert_eq!(worker_rollback_policy_strategy(""), None);
    }

    #[test]
    fn worker_handoff_evidence_accepts_only_explicit_domain_rollback_target_strategies() {
        assert_eq!(
            worker_rollback_target_strategy(
                "backup_artifact_execute",
                "python_backup_user_task: Python backup rollback target verified"
            ),
            Some(WorkerRollbackTargetStrategy::PythonBackupUserTask)
        );
        assert_eq!(
            worker_rollback_target_strategy(
                "restore_executor",
                "python_restore_user_task: Python restore rollback target verified"
            ),
            Some(WorkerRollbackTargetStrategy::PythonRestoreUserTask)
        );
        assert_eq!(
            worker_rollback_target_strategy(
                "backup_artifact_execute",
                "python_restore_user_task: wrong domain target"
            ),
            None
        );
        assert_eq!(
            worker_rollback_target_strategy(
                "backup_artifact_execute",
                "operator recorded rollback target notes"
            ),
            None
        );
        assert_eq!(
            worker_rollback_target_strategy("backup_artifact_execute", ""),
            None
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_vague_rollback_target_text() {
        let mut input = ready_input("backup_artifact_execute");
        input.rollback_target_evidence =
            "operator recorded rollback target notes for active work".to_string();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python rollback target verification is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_wrong_domain_rollback_target_text() {
        let mut input = ready_input("backup_artifact_execute");
        input.rollback_target_evidence =
            "python_restore_user_task: Python restore rollback target verified".to_string();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python rollback target verification is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_allows_only_complete_supported_domains() {
        for domain in [
            "memory_writeback_finalize",
            "memory_rebuild_table_fill_all",
            "export_artifact_execute",
            "backup_artifact_execute",
            "restore_executor",
            "maintenance_error_log_cleanup",
            "moments_publish_ai_reply",
            "diary_generation",
        ] {
            let decision = evaluate_worker_handoff_evidence(ready_input(domain));

            assert!(decision.worker_handoff_evidence_ready);
            assert!(decision.owner_flip_decision.missing_evidence.is_empty());
            assert_eq!(decision.stop_line, WORKER_HANDOFF_EVIDENCE_STOP_LINE);
        }
    }

    #[test]
    fn worker_handoff_evidence_rejects_unsupported_domain() {
        let decision = evaluate_worker_handoff_evidence(ready_input("scheduler_lock_scaffold"));

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"domain must be a supported worker owner-flip domain")
        );
    }

    #[test]
    fn stop_line_keeps_evidence_packet_non_runtime_handoff() {
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("Phase 2 decision evidence only"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("queue-drain observation"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("processing-deadline depth"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("expired-processing requeue"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("claim-cycle evidence"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("no-dual-consumer observation"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("does not stop Python workers"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("drain queues by itself"));
        assert!(
            WORKER_HANDOFF_EVIDENCE_STOP_LINE
                .contains("wire reliable queues to production workers")
        );
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
