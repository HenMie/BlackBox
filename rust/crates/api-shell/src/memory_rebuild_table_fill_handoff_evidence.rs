use serde::{Deserialize, Serialize};

use crate::{
    MemoryRebuildOwnerFlipGuardDecision, MemoryRebuildOwnerFlipGuardInput,
    evaluate_memory_rebuild_owner_flip_guard, reliable_queue_redis as reliable_queue_adapter,
};

pub const MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE: &str = "Memory rebuild table_fill/all handoff evidence is source-bound owner-flip evidence for already Rust-owned table_fill/all runtime: it records Rust table-fill runtime parity evidence, finalize/token follow-up evidence, Python old-emitter shutdown evidence, queue partition observation, no-dual-consumer observation, in-flight drain policy, and rollback-target evidence; the evidence packet itself does not enqueue table_fill/all Rust jobs, does not transfer broad scheduler/runtime handoff, transfer public memory route ownership, prove storage/artifact handoff, broaden /api cutover, change auto_fill_if_due broad orchestration, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildTableFillQueuePartitionObservation {
    pub mode: String,
    pub rust_queue_name: String,
    pub rust_ready_queue_depth: u64,
    pub rust_processing_queue_name: String,
    pub rust_processing_queue_depth: u64,
    pub old_owner_queue_name: String,
    pub old_owner_domain_depth: u64,
    pub same_async_job_checked: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub enum MemoryRebuildTableFillQueuePartitionObservationBuildError {
    UnsupportedMode,
    NegativeRustReadyDepth,
    NegativeRustProcessingDepth,
    NegativeRustProcessingDeadlineDepth,
    NegativeRustDeadLetterDepth,
    OutstandingRustReadyMessages,
    OutstandingRustProcessingMessages,
    OutstandingRustProcessingDeadlines,
    OutstandingOldOwnerMessages,
    MissingOldOwnerQueueName,
    MissingEvidenceRef,
    SameAsyncJobNotChecked,
    ExpiredProcessingRequeueNotChecked,
    ClaimCycleAfterPartitionSnapshot,
    ClaimCycleQueueMismatch,
    DuplicateQueueName,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildTableFillNoDualConsumerObservation {
    pub rust_consumer_identity: String,
    pub python_consumer_identity: String,
    pub python_consumer_stopped: bool,
    pub rust_consumer_single_owner: bool,
    pub same_async_job_checked: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MemoryRebuildTableFillRollbackPolicyStrategy {
    Drain,
    Fail,
    Requeue,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MemoryRebuildTableFillRollbackTargetStrategy {
    PythonMemoryRebuildTask,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildTableFillHandoffEvidenceInput {
    pub mode: String,
    pub rust_table_fill_runtime_evidence: String,
    pub rust_finalize_followup_evidence: String,
    pub python_old_emitter_shutdown_evidence: String,
    pub queue_partition_observation: MemoryRebuildTableFillQueuePartitionObservation,
    pub no_dual_consumer_observation: MemoryRebuildTableFillNoDualConsumerObservation,
    pub in_flight_rollback_policy_evidence: String,
    pub rollback_target_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildTableFillHandoffEvidenceDecision {
    pub mode: String,
    pub table_fill_handoff_evidence_ready: bool,
    pub owner_flip_decision: MemoryRebuildOwnerFlipGuardDecision,
    pub stop_line: &'static str,
}

pub fn evaluate_memory_rebuild_table_fill_handoff_evidence(
    input: MemoryRebuildTableFillHandoffEvidenceInput,
) -> MemoryRebuildTableFillHandoffEvidenceDecision {
    let guard_input = MemoryRebuildOwnerFlipGuardInput {
        mode: input.mode.clone(),
        rust_table_fill_runtime_ready: has_evidence(&input.rust_table_fill_runtime_evidence),
        rust_finalize_followup_ready: has_evidence(&input.rust_finalize_followup_evidence),
        python_old_emitter_shutdown_proven: has_evidence(
            &input.python_old_emitter_shutdown_evidence,
        ),
        queue_partition_observed: queue_partition_observed(&input.queue_partition_observation),
        no_dual_consumer_observed: no_dual_consumer_observed(&input.no_dual_consumer_observation),
        in_flight_rollback_policy_recorded: has_evidence(&input.in_flight_rollback_policy_evidence)
            && memory_rebuild_table_fill_rollback_policy_strategy(
                &input.in_flight_rollback_policy_evidence,
            )
            .is_some(),
        rollback_target_verified: has_evidence(&input.rollback_target_evidence)
            && memory_rebuild_table_fill_rollback_target_strategy(
                &input.mode,
                &input.rollback_target_evidence,
            )
            .is_some(),
    };
    let owner_flip_decision = evaluate_memory_rebuild_owner_flip_guard(guard_input);

    MemoryRebuildTableFillHandoffEvidenceDecision {
        mode: input.mode,
        table_fill_handoff_evidence_ready: owner_flip_decision.rust_owner_flip_allowed,
        owner_flip_decision,
        stop_line: MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

pub fn materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
    mode: impl Into<String>,
    depths: &reliable_queue_adapter::RedisReliableQueueDepths,
    claim_cycle: &reliable_queue_adapter::RedisReliableQueueClaimCyclePlan,
    old_owner_queue_name: impl Into<String>,
    old_owner_domain_depth: u64,
    same_async_job_checked: bool,
    evidence_ref: impl Into<String>,
) -> Result<
    MemoryRebuildTableFillQueuePartitionObservation,
    MemoryRebuildTableFillQueuePartitionObservationBuildError,
> {
    let mode = mode.into();
    if !table_fill_or_all(&mode) {
        return Err(MemoryRebuildTableFillQueuePartitionObservationBuildError::UnsupportedMode);
    }

    let ready_depth = non_negative_depth(
        depths.ready_depth,
        MemoryRebuildTableFillQueuePartitionObservationBuildError::NegativeRustReadyDepth,
    )?;
    let processing_depth = non_negative_depth(
        depths.processing_depth,
        MemoryRebuildTableFillQueuePartitionObservationBuildError::NegativeRustProcessingDepth,
    )?;
    let processing_deadline_depth = non_negative_depth(
        depths.processing_deadline_depth,
        MemoryRebuildTableFillQueuePartitionObservationBuildError::NegativeRustProcessingDeadlineDepth,
    )?;
    non_negative_depth(
        depths.dead_letter_depth,
        MemoryRebuildTableFillQueuePartitionObservationBuildError::NegativeRustDeadLetterDepth,
    )?;

    if ready_depth != 0 {
        return Err(
            MemoryRebuildTableFillQueuePartitionObservationBuildError::OutstandingRustReadyMessages,
        );
    }
    if processing_depth != 0 {
        return Err(
            MemoryRebuildTableFillQueuePartitionObservationBuildError::OutstandingRustProcessingMessages,
        );
    }
    if processing_deadline_depth != 0 {
        return Err(
            MemoryRebuildTableFillQueuePartitionObservationBuildError::OutstandingRustProcessingDeadlines,
        );
    }
    if old_owner_domain_depth != 0 {
        return Err(
            MemoryRebuildTableFillQueuePartitionObservationBuildError::OutstandingOldOwnerMessages,
        );
    }
    if !same_async_job_checked {
        return Err(
            MemoryRebuildTableFillQueuePartitionObservationBuildError::SameAsyncJobNotChecked,
        );
    }
    if claim_cycle.max_expired_requeues == 0 {
        return Err(
            MemoryRebuildTableFillQueuePartitionObservationBuildError::ExpiredProcessingRequeueNotChecked,
        );
    }
    if claim_cycle.claimed_at_epoch_ms > depths.observed_at_epoch_ms
        || claim_cycle.expired_requeue_batch.requeued_at_epoch_ms > depths.observed_at_epoch_ms
    {
        return Err(
            MemoryRebuildTableFillQueuePartitionObservationBuildError::ClaimCycleAfterPartitionSnapshot,
        );
    }
    if !claim_cycle_matches_depth_lanes(depths, claim_cycle) {
        return Err(
            MemoryRebuildTableFillQueuePartitionObservationBuildError::ClaimCycleQueueMismatch,
        );
    }

    let old_owner_queue_name = old_owner_queue_name.into();
    if old_owner_queue_name.trim().is_empty() || !has_identity_material(&old_owner_queue_name) {
        return Err(
            MemoryRebuildTableFillQueuePartitionObservationBuildError::MissingOldOwnerQueueName,
        );
    }
    let evidence_ref = evidence_ref.into();
    if evidence_ref.trim().is_empty() || !has_identity_material(&evidence_ref) {
        return Err(MemoryRebuildTableFillQueuePartitionObservationBuildError::MissingEvidenceRef);
    }
    if !queue_lanes_are_partitioned(depths, &old_owner_queue_name) {
        return Err(MemoryRebuildTableFillQueuePartitionObservationBuildError::DuplicateQueueName);
    }

    Ok(MemoryRebuildTableFillQueuePartitionObservation {
        mode,
        rust_queue_name: depths.ready_queue_name.clone(),
        rust_ready_queue_depth: ready_depth,
        rust_processing_queue_name: depths.processing_queue_name.clone(),
        rust_processing_queue_depth: processing_depth,
        old_owner_queue_name,
        old_owner_domain_depth,
        same_async_job_checked,
        evidence_ref: format!(
            "{}; {}",
            evidence_ref.trim(),
            claim_cycle_requeue_evidence(claim_cycle)
        ),
    })
}

fn non_negative_depth(
    depth: i64,
    error: MemoryRebuildTableFillQueuePartitionObservationBuildError,
) -> Result<u64, MemoryRebuildTableFillQueuePartitionObservationBuildError> {
    u64::try_from(depth).map_err(|_| error)
}

fn claim_cycle_matches_depth_lanes(
    depths: &reliable_queue_adapter::RedisReliableQueueDepths,
    claim_cycle: &reliable_queue_adapter::RedisReliableQueueClaimCyclePlan,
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

fn claim_cycle_requeue_evidence(
    claim_cycle: &reliable_queue_adapter::RedisReliableQueueClaimCyclePlan,
) -> String {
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

fn queue_lanes_are_partitioned(
    depths: &reliable_queue_adapter::RedisReliableQueueDepths,
    old_owner_queue_name: &str,
) -> bool {
    let queue_names = [
        depths.ready_queue_name.trim(),
        depths.processing_queue_name.trim(),
        depths.processing_deadline_set_name.trim(),
        depths.dead_letter_queue_name.trim(),
        old_owner_queue_name.trim(),
    ];

    queue_names.iter().enumerate().all(|(index, name)| {
        !name.is_empty()
            && has_identity_material(name)
            && !queue_names[index + 1..].iter().any(|other| other == name)
    })
}

fn observation_queue_lanes_are_partitioned(
    observation: &MemoryRebuildTableFillQueuePartitionObservation,
) -> bool {
    let queue_names = [
        observation.rust_queue_name.trim(),
        observation.rust_processing_queue_name.trim(),
        observation.old_owner_queue_name.trim(),
    ];

    queue_names.iter().enumerate().all(|(index, name)| {
        !name.is_empty()
            && has_identity_material(name)
            && !queue_names[index + 1..].iter().any(|other| other == name)
    })
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty() && has_identity_material(value)
}

fn has_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

pub fn memory_rebuild_table_fill_rollback_policy_strategy(
    value: &str,
) -> Option<MemoryRebuildTableFillRollbackPolicyStrategy> {
    match leading_policy_token(value).as_str() {
        "drain" => Some(MemoryRebuildTableFillRollbackPolicyStrategy::Drain),
        "fail" => Some(MemoryRebuildTableFillRollbackPolicyStrategy::Fail),
        "requeue" => Some(MemoryRebuildTableFillRollbackPolicyStrategy::Requeue),
        _ => None,
    }
}

pub fn memory_rebuild_table_fill_rollback_target_strategy(
    mode: &str,
    value: &str,
) -> Option<MemoryRebuildTableFillRollbackTargetStrategy> {
    if !table_fill_or_all(mode) {
        return None;
    }

    match leading_policy_token(value).as_str() {
        "python_memory_rebuild_task" => {
            Some(MemoryRebuildTableFillRollbackTargetStrategy::PythonMemoryRebuildTask)
        }
        _ => None,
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

fn table_fill_or_all(mode: &str) -> bool {
    mode == "table_fill" || mode == "all"
}

fn queue_partition_observed(observation: &MemoryRebuildTableFillQueuePartitionObservation) -> bool {
    table_fill_or_all(&observation.mode)
        && has_evidence(&observation.rust_queue_name)
        && has_evidence(&observation.rust_processing_queue_name)
        && has_evidence(&observation.old_owner_queue_name)
        && observation_queue_lanes_are_partitioned(observation)
        && has_evidence(&observation.evidence_ref)
        && observation.rust_ready_queue_depth == 0
        && observation.rust_processing_queue_depth == 0
        && observation.old_owner_domain_depth == 0
        && observation.same_async_job_checked
}

fn no_dual_consumer_observed(
    observation: &MemoryRebuildTableFillNoDualConsumerObservation,
) -> bool {
    has_evidence(&observation.rust_consumer_identity)
        && has_evidence(&observation.python_consumer_identity)
        && has_identity_material(&observation.rust_consumer_identity)
        && has_identity_material(&observation.python_consumer_identity)
        && has_evidence(&observation.evidence_ref)
        && observation.python_consumer_stopped
        && observation.rust_consumer_single_owner
        && observation.same_async_job_checked
        && observation.rust_consumer_identity.trim() != observation.python_consumer_identity.trim()
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::{
        MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE,
        MemoryRebuildTableFillHandoffEvidenceInput,
        MemoryRebuildTableFillNoDualConsumerObservation,
        MemoryRebuildTableFillQueuePartitionObservation,
        MemoryRebuildTableFillQueuePartitionObservationBuildError,
        MemoryRebuildTableFillRollbackPolicyStrategy, MemoryRebuildTableFillRollbackTargetStrategy,
        evaluate_memory_rebuild_table_fill_handoff_evidence,
        materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue,
        memory_rebuild_table_fill_rollback_policy_strategy,
        memory_rebuild_table_fill_rollback_target_strategy,
    };
    use crate::{
        RedisReliableQueueClaimCyclePlan, build_redis_reliable_queue_claim_cycle_plan,
        build_redis_reliable_queue_claim_plan, build_redis_reliable_queue_depths,
        build_redis_reliable_queue_expired_requeue_plan, build_reliable_queue_message,
        default_redis_reliable_queue_names,
    };

    fn claim_cycle_for_table_fill(
        mode: &str,
        observed_at_epoch_ms: i64,
    ) -> RedisReliableQueueClaimCyclePlan {
        let domain = format!("memory_rebuild_{mode}");
        let names = default_redis_reliable_queue_names(&domain);
        let expired = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            format!(r#"{{"domain":"{domain}","idempotency_key":"expired"}}"#),
            observed_at_epoch_ms - 1,
        )
        .expect("expired requeue plan should build");
        let message = build_reliable_queue_message(
            &domain,
            format!("rust.{domain}.apply"),
            "job:table-fill-typed-partition",
            json!({"mode": mode, "job_id": "same-async-job"}),
            3,
            observed_at_epoch_ms - 2,
        )
        .expect("message should build");
        let claim = build_redis_reliable_queue_claim_plan(
            &names,
            serde_json::to_string(&message).expect("message should serialize"),
            "rust-memory-rebuild-table-fill-worker",
            observed_at_epoch_ms - 1,
            300_000,
        )
        .expect("claim plan should build");

        build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "rust-memory-rebuild-table-fill-worker",
            observed_at_epoch_ms - 1,
            300_000,
            8,
            vec![expired],
            Some(claim),
        )
        .expect("claim cycle should build")
    }

    fn ready_input(mode: &str) -> MemoryRebuildTableFillHandoffEvidenceInput {
        MemoryRebuildTableFillHandoffEvidenceInput {
            mode: mode.to_string(),
            rust_table_fill_runtime_evidence:
                "Rust table-fill apply/runtime parity and SQL repository proof packet".to_string(),
            rust_finalize_followup_evidence:
                "Rust token usage and finalize-follow-up parity proof packet".to_string(),
            python_old_emitter_shutdown_evidence:
                "Python table_fill/all start/enqueue path disabled for the cutover window"
                    .to_string(),
            queue_partition_observation: MemoryRebuildTableFillQueuePartitionObservation {
                mode: mode.to_string(),
                rust_queue_name: format!("rust-memory-rebuild-{mode}"),
                rust_ready_queue_depth: 0,
                rust_processing_queue_name: format!("rust-memory-rebuild-{mode}:processing"),
                rust_processing_queue_depth: 0,
                old_owner_queue_name: "taskiq".to_string(),
                old_owner_domain_depth: 0,
                same_async_job_checked: true,
                evidence_ref: "Redis queue inspection for same memory rebuild AsyncJob job_id"
                    .to_string(),
            },
            no_dual_consumer_observation: MemoryRebuildTableFillNoDualConsumerObservation {
                rust_consumer_identity: format!("blackbox-rust-memory-rebuild-{mode}-worker"),
                python_consumer_identity: "blackbox-taskiq-worker".to_string(),
                python_consumer_stopped: true,
                rust_consumer_single_owner: true,
                same_async_job_checked: true,
                evidence_ref: "compose/ps plus filtered TaskIQ queue inspection".to_string(),
            },
            in_flight_rollback_policy_evidence:
                "drain active table_fill/all owner queue before rollback".to_string(),
            rollback_target_evidence:
                "python_memory_rebuild_task: Python memory_rebuild_task table_fill/all rollback target verified".to_string(),
        }
    }

    #[test]
    fn table_fill_handoff_materializes_typed_queue_partition() {
        let names = default_redis_reliable_queue_names("memory_rebuild_table_fill");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 2, 120_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_table_fill("table_fill", 120_000);

        let observation =
            materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
                "table_fill",
                &depths,
                &claim_cycle,
                "taskiq",
                0,
                true,
                "filtered same AsyncJob table_fill payloads from old owner queue",
            )
            .expect("typed table-fill queue partition should materialize");

        assert_eq!(observation.mode, "table_fill");
        assert_eq!(observation.rust_queue_name, names.ready_queue_name);
        assert_eq!(
            observation.rust_processing_queue_name,
            names.processing_queue_name
        );
        assert_eq!(observation.old_owner_domain_depth, 0);
        assert!(observation.same_async_job_checked);
        assert!(
            observation
                .evidence_ref
                .contains("claim-cycle expired-processing requeue check")
        );

        let mut input = ready_input("table_fill");
        input.queue_partition_observation = observation;
        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(decision.table_fill_handoff_evidence_ready);
        assert!(decision.owner_flip_decision.missing_evidence.is_empty());
    }

    #[test]
    fn table_fill_typed_queue_partition_blocks_outstanding_rust_ready_depth() {
        let names = default_redis_reliable_queue_names("memory_rebuild_table_fill");
        let depths = build_redis_reliable_queue_depths(&names, 1, 0, 0, 0, 120_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_table_fill("table_fill", 120_000);

        let error =
            materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
                "table_fill",
                &depths,
                &claim_cycle,
                "taskiq",
                0,
                true,
                "filtered same AsyncJob table_fill payloads from old owner queue",
            )
            .unwrap_err();

        assert_eq!(
            error,
            MemoryRebuildTableFillQueuePartitionObservationBuildError::OutstandingRustReadyMessages
        );
    }

    #[test]
    fn table_fill_typed_queue_partition_blocks_old_owner_depth() {
        let names = default_redis_reliable_queue_names("memory_rebuild_all");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 120_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_table_fill("all", 120_000);

        let error =
            materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
                "all",
                &depths,
                &claim_cycle,
                "taskiq",
                1,
                true,
                "filtered same AsyncJob all-mode payloads from old owner queue",
            )
            .unwrap_err();

        assert_eq!(
            error,
            MemoryRebuildTableFillQueuePartitionObservationBuildError::OutstandingOldOwnerMessages
        );
    }

    #[test]
    fn table_fill_typed_queue_partition_requires_same_async_job_check() {
        let names = default_redis_reliable_queue_names("memory_rebuild_table_fill");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 120_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_table_fill("table_fill", 120_000);

        let error =
            materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
                "table_fill",
                &depths,
                &claim_cycle,
                "taskiq",
                0,
                false,
                "filtered payloads without same AsyncJob proof",
            )
            .unwrap_err();

        assert_eq!(
            error,
            MemoryRebuildTableFillQueuePartitionObservationBuildError::SameAsyncJobNotChecked
        );
    }

    #[test]
    fn table_fill_typed_queue_partition_requires_matching_claim_cycle_lanes() {
        let names = default_redis_reliable_queue_names("memory_rebuild_table_fill");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 120_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_table_fill("all", 120_000);

        let error =
            materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
                "table_fill",
                &depths,
                &claim_cycle,
                "taskiq",
                0,
                true,
                "filtered same AsyncJob table_fill payloads from old owner queue",
            )
            .unwrap_err();

        assert_eq!(
            error,
            MemoryRebuildTableFillQueuePartitionObservationBuildError::ClaimCycleQueueMismatch
        );
    }

    #[test]
    fn table_fill_typed_queue_partition_rejects_unchecked_expired_requeue_cycle() {
        let names = default_redis_reliable_queue_names("memory_rebuild_table_fill");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 120_000)
            .expect("depth snapshot should build");
        let claim_cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "rust-memory-rebuild-table-fill-worker",
            119_999,
            300_000,
            0,
            Vec::new(),
            None,
        )
        .expect("claim cycle should build");

        let error =
            materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
                "table_fill",
                &depths,
                &claim_cycle,
                "taskiq",
                0,
                true,
                "filtered same AsyncJob table_fill payloads from old owner queue",
            )
            .unwrap_err();

        assert_eq!(
            error,
            MemoryRebuildTableFillQueuePartitionObservationBuildError::ExpiredProcessingRequeueNotChecked
        );
    }

    #[test]
    fn table_fill_typed_queue_partition_rejects_old_owner_queue_aliasing_rust_lanes() {
        let names = default_redis_reliable_queue_names("memory_rebuild_table_fill");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 120_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_table_fill("table_fill", 120_000);

        let error =
            materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
                "table_fill",
                &depths,
                &claim_cycle,
                names.ready_queue_name.clone(),
                0,
                true,
                "filtered same AsyncJob table_fill payloads from old owner queue",
            )
            .unwrap_err();

        assert_eq!(
            error,
            MemoryRebuildTableFillQueuePartitionObservationBuildError::DuplicateQueueName
        );
    }

    #[test]
    fn table_fill_typed_queue_partition_rejects_separator_only_old_owner_queue() {
        let names = default_redis_reliable_queue_names("memory_rebuild_table_fill");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 120_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_table_fill("table_fill", 120_000);

        let error =
            materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
                "table_fill",
                &depths,
                &claim_cycle,
                ":::",
                0,
                true,
                "filtered same AsyncJob table_fill payloads from old owner queue",
            )
            .unwrap_err();

        assert_eq!(
            error,
            MemoryRebuildTableFillQueuePartitionObservationBuildError::MissingOldOwnerQueueName
        );
    }

    #[test]
    fn table_fill_typed_queue_partition_rejects_separator_only_evidence_ref() {
        let names = default_redis_reliable_queue_names("memory_rebuild_table_fill");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 120_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_table_fill("table_fill", 120_000);

        let error =
            materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue(
                "table_fill",
                &depths,
                &claim_cycle,
                "taskiq",
                0,
                true,
                " -- :: // __ ",
            )
            .unwrap_err();

        assert_eq!(
            error,
            MemoryRebuildTableFillQueuePartitionObservationBuildError::MissingEvidenceRef
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_missing_runtime_and_shutdown() {
        let mut input = ready_input("table_fill");
        input.rust_table_fill_runtime_evidence.clear();
        input.python_old_emitter_shutdown_evidence.clear();

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Rust table-fill runtime parity is not proven")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_missing_queue_partition() {
        let mut input = ready_input("all");
        input.queue_partition_observation.rust_ready_queue_depth = 1;

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue partition observation is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_separator_only_queue_lanes() {
        let mut input = ready_input("all");
        input.queue_partition_observation.old_owner_queue_name = ":::".to_string();

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue partition observation is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_dual_consumer_windows() {
        let mut input = ready_input("table_fill");
        input.no_dual_consumer_observation.python_consumer_stopped = false;

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_shared_consumer_identity() {
        let mut input = ready_input("table_fill");
        input.no_dual_consumer_observation.python_consumer_identity = input
            .no_dual_consumer_observation
            .rust_consumer_identity
            .clone();

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_separator_only_consumer_identity() {
        let mut input = ready_input("table_fill");
        input.no_dual_consumer_observation.rust_consumer_identity = ":::".to_string();

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_separator_only_proof_refs() {
        let mut input = ready_input("all");
        let separator_only_ref = " -- :: // __ ";
        input.rust_table_fill_runtime_evidence = separator_only_ref.to_string();
        input.rust_finalize_followup_evidence = separator_only_ref.to_string();
        input.python_old_emitter_shutdown_evidence = separator_only_ref.to_string();
        input.in_flight_rollback_policy_evidence = separator_only_ref.to_string();
        input.rollback_target_evidence = separator_only_ref.to_string();

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Rust table-fill runtime parity is not proven")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Rust finalize-followup/token parity is not proven")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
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
    fn table_fill_handoff_evidence_blocks_vague_rollback_policy_text() {
        let mut input = ready_input("table_fill");
        input.in_flight_rollback_policy_evidence =
            "operator recorded rollback notes for table-fill work".to_string();

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"in-flight rollback policy is not recorded")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_vague_rollback_target_text() {
        let mut input = ready_input("table_fill");
        input.rollback_target_evidence =
            "operator recorded rollback target notes for table-fill work".to_string();

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python rollback target verification is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_wrong_target_token() {
        let mut input = ready_input("all");
        input.rollback_target_evidence =
            "python_restore_user_task: Python restore rollback target verified".to_string();

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python rollback target verification is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_accepts_only_explicit_rollback_target_strategy() {
        assert_eq!(
            memory_rebuild_table_fill_rollback_target_strategy(
                "table_fill",
                "python_memory_rebuild_task: Python memory_rebuild_task rollback target verified"
            ),
            Some(MemoryRebuildTableFillRollbackTargetStrategy::PythonMemoryRebuildTask)
        );
        assert_eq!(
            memory_rebuild_table_fill_rollback_target_strategy(
                "all",
                "python_memory_rebuild_task Python memory rebuild rollback target verified"
            ),
            Some(MemoryRebuildTableFillRollbackTargetStrategy::PythonMemoryRebuildTask)
        );
        assert_eq!(
            memory_rebuild_table_fill_rollback_target_strategy(
                "vectors",
                "python_memory_rebuild_task: wrong mode"
            ),
            None
        );
        assert_eq!(
            memory_rebuild_table_fill_rollback_target_strategy(
                "table_fill",
                "operator rollback target notes"
            ),
            None
        );
        assert_eq!(
            memory_rebuild_table_fill_rollback_target_strategy("table_fill", ""),
            None
        );
    }

    #[test]
    fn table_fill_handoff_evidence_accepts_only_explicit_rollback_policy_strategies() {
        assert_eq!(
            memory_rebuild_table_fill_rollback_policy_strategy(
                "drain: active table_fill/all queue before rollback"
            ),
            Some(MemoryRebuildTableFillRollbackPolicyStrategy::Drain)
        );
        assert_eq!(
            memory_rebuild_table_fill_rollback_policy_strategy(
                "fail active candidate evidence packet before owner adoption"
            ),
            Some(MemoryRebuildTableFillRollbackPolicyStrategy::Fail)
        );
        assert_eq!(
            memory_rebuild_table_fill_rollback_policy_strategy(
                "requeue: active AsyncJob payloads to rollback target"
            ),
            Some(MemoryRebuildTableFillRollbackPolicyStrategy::Requeue)
        );
        assert_eq!(
            memory_rebuild_table_fill_rollback_policy_strategy("operator rollback notes"),
            None
        );
        assert_eq!(memory_rebuild_table_fill_rollback_policy_strategy(""), None);
    }

    #[test]
    fn table_fill_handoff_evidence_allows_only_complete_supported_modes() {
        for mode in ["table_fill", "all"] {
            let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(ready_input(mode));

            assert!(decision.table_fill_handoff_evidence_ready);
            assert!(decision.owner_flip_decision.missing_evidence.is_empty());
            assert_eq!(
                decision.stop_line,
                MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
            );
        }
    }

    #[test]
    fn table_fill_handoff_evidence_rejects_vectors_mode() {
        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(ready_input("vectors"));

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .iter()
                .any(|item| item.contains("mode must be table_fill or all"))
        );
    }

    #[test]
    fn stop_line_keeps_table_fill_handoff_non_runtime_cutover() {
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("source-bound owner-flip evidence")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("queue partition observation")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("no-dual-consumer observation")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("already Rust-owned table_fill/all runtime")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("broad scheduler/runtime handoff")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("storage/artifact handoff")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("auto_fill_if_due broad orchestration")
        );
        assert!(MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
