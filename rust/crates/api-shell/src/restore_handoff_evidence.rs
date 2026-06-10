use serde::{Deserialize, Serialize};

use crate::{
    WorkerHandoffEvidenceDecision, WorkerHandoffEvidenceInput, WorkerNoDualConsumerObservation,
    WorkerQueueDrainObservationBuildError, evaluate_worker_handoff_evidence,
    materialize_worker_queue_drain_observation_from_reliable_queue,
    reliable_queue_redis::{RedisReliableQueueClaimCyclePlan, RedisReliableQueueDepths},
};

pub const RESTORE_HANDOFF_EVIDENCE_STOP_LINE: &str = "Restore handoff evidence is Phase 3 decision evidence only: it combines restore_executor worker handoff evidence with restore/import stage-and-swap parity, import/restore closeout handoff, uploads extraction owner transfer, rollback after Rust restore effects, external storage sign-off, and route-owner manifest storage flip evidence before any restore runtime or storage/artifact owner transfer; it does not stop Python workers, drain queues, run restore/import, mutate uploads, flip route-owner manifest fields, complete storage/artifact handoff, broaden /api, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreSpecificHandoffEvidence {
    pub stage_and_swap_parity_evidence: String,
    pub import_restore_closeout_handoff_evidence: String,
    pub uploads_extraction_owner_transfer_evidence: String,
    pub rollback_after_rust_restore_effects_evidence: String,
    pub external_storage_signoff_evidence: String,
    pub route_owner_manifest_storage_flip_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreHandoffEvidenceInput {
    pub domain: String,
    pub worker_handoff_evidence: WorkerHandoffEvidenceInput,
    pub restore_specific_evidence: RestoreSpecificHandoffEvidence,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreHandoffEvidenceDecision {
    pub domain: String,
    pub restore_handoff_evidence_ready: bool,
    pub worker_handoff_evidence_ready: bool,
    pub worker_handoff_decision: WorkerHandoffEvidenceDecision,
    pub missing_evidence: Vec<&'static str>,
    pub current_owner: &'static str,
    pub required_rollback_policy: &'static str,
    pub stop_line: &'static str,
}

pub fn evaluate_restore_handoff_evidence(
    input: RestoreHandoffEvidenceInput,
) -> RestoreHandoffEvidenceDecision {
    let mut missing_evidence = Vec::new();
    if input.domain != "restore_artifact" {
        missing_evidence.push("domain must be restore_artifact");
    }
    if input.worker_handoff_evidence.domain != "restore_executor" {
        missing_evidence.push("worker handoff evidence domain must be restore_executor");
    }

    let worker_handoff_decision = evaluate_worker_handoff_evidence(input.worker_handoff_evidence);
    if !worker_handoff_decision.worker_handoff_evidence_ready {
        missing_evidence.push("restore_executor worker handoff evidence is missing");
    }
    if !has_evidence(
        &input
            .restore_specific_evidence
            .stage_and_swap_parity_evidence,
    ) {
        missing_evidence.push("stage-and-swap parity evidence is missing");
    }
    if !has_evidence(
        &input
            .restore_specific_evidence
            .import_restore_closeout_handoff_evidence,
    ) {
        missing_evidence.push("import/restore closeout handoff evidence is missing");
    }
    if !has_evidence(
        &input
            .restore_specific_evidence
            .uploads_extraction_owner_transfer_evidence,
    ) {
        missing_evidence.push("uploads extraction owner transfer evidence is missing");
    }
    if !has_evidence(
        &input
            .restore_specific_evidence
            .rollback_after_rust_restore_effects_evidence,
    ) {
        missing_evidence.push("rollback after Rust restore effects evidence is missing");
    }
    if !has_evidence(
        &input
            .restore_specific_evidence
            .external_storage_signoff_evidence,
    ) {
        missing_evidence.push("external storage sign-off verdict is missing");
    }
    if !has_evidence(
        &input
            .restore_specific_evidence
            .route_owner_manifest_storage_flip_evidence,
    ) {
        missing_evidence.push("route-owner manifest storage flip evidence is missing");
    }

    RestoreHandoffEvidenceDecision {
        domain: input.domain,
        restore_handoff_evidence_ready: missing_evidence.is_empty(),
        worker_handoff_evidence_ready: worker_handoff_decision.worker_handoff_evidence_ready,
        worker_handoff_decision,
        missing_evidence,
        current_owner: "Python restore_user_task, restore/import closeout, uploads extraction, and storage/artifact rollback",
        required_rollback_policy: "prove Python rollback can safely resume restore/import visibility for Rust-affected artifacts without dual consumers, duplicate closeout, or orphaned uploads before restore runtime or storage ownership is transferred",
        stop_line: RESTORE_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

pub fn build_restore_executor_worker_handoff_evidence_from_reliable_queue(
    depths: &RedisReliableQueueDepths,
    claim_cycle: &RedisReliableQueueClaimCyclePlan,
    old_owner_queue_name: impl Into<String>,
    old_owner_domain_depth: u64,
    old_owner_domain_filter_evidence: impl Into<String>,
    rust_worker_runtime_evidence: impl Into<String>,
    reliable_queue_or_visibility_timeout_evidence: impl Into<String>,
    retry_dead_letter_policy_evidence: impl Into<String>,
    python_old_consumer_shutdown_evidence: impl Into<String>,
    no_dual_consumer_observation: WorkerNoDualConsumerObservation,
    status_closeout_parity_evidence: impl Into<String>,
    in_flight_rollback_policy_evidence: impl Into<String>,
    rollback_target_evidence: impl Into<String>,
) -> Result<WorkerHandoffEvidenceInput, WorkerQueueDrainObservationBuildError> {
    let queue_drain_observation = materialize_worker_queue_drain_observation_from_reliable_queue(
        depths,
        claim_cycle,
        old_owner_queue_name,
        old_owner_domain_depth,
        old_owner_domain_filter_evidence,
    )?;

    Ok(WorkerHandoffEvidenceInput {
        domain: "restore_executor".to_string(),
        rust_worker_runtime_evidence: rust_worker_runtime_evidence.into(),
        reliable_queue_or_visibility_timeout_evidence:
            reliable_queue_or_visibility_timeout_evidence.into(),
        retry_dead_letter_policy_evidence: retry_dead_letter_policy_evidence.into(),
        python_old_consumer_shutdown_evidence: python_old_consumer_shutdown_evidence.into(),
        queue_drain_observation,
        no_dual_consumer_observation,
        status_closeout_parity_evidence: status_closeout_parity_evidence.into(),
        in_flight_rollback_policy_evidence: in_flight_rollback_policy_evidence.into(),
        rollback_target_evidence: rollback_target_evidence.into(),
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

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::{
        RESTORE_HANDOFF_EVIDENCE_STOP_LINE, RestoreHandoffEvidenceInput,
        RestoreSpecificHandoffEvidence,
        build_restore_executor_worker_handoff_evidence_from_reliable_queue,
        evaluate_restore_handoff_evidence,
    };
    use crate::{
        WorkerHandoffEvidenceInput, WorkerNoDualConsumerObservation, WorkerQueueDrainObservation,
        WorkerQueueDrainObservationBuildError, build_reliable_queue_message,
        reliable_queue_redis::{
            RedisReliableQueueClaimCyclePlan, build_redis_reliable_queue_claim_cycle_plan,
            build_redis_reliable_queue_claim_plan, build_redis_reliable_queue_depths,
            build_redis_reliable_queue_expired_requeue_plan, default_redis_reliable_queue_names,
        },
    };

    fn ready_worker_input(domain: &str) -> WorkerHandoffEvidenceInput {
        WorkerHandoffEvidenceInput {
            domain: domain.to_string(),
            rust_worker_runtime_evidence: "restore worker started".to_string(),
            reliable_queue_or_visibility_timeout_evidence: "restore reliable queue lease observed"
                .to_string(),
            retry_dead_letter_policy_evidence: "restore retry/dead-letter drill".to_string(),
            python_old_consumer_shutdown_evidence: "Python restore worker stopped".to_string(),
            queue_drain_observation: WorkerQueueDrainObservation {
                rust_ready_queue_name: "rust-restore-artifact".to_string(),
                rust_ready_queue_depth: 0,
                rust_processing_queue_name: "rust-restore-artifact-processing".to_string(),
                rust_processing_queue_depth: 0,
                rust_processing_deadline_set_name: "rust-restore-artifact-processing-deadline"
                    .to_string(),
                rust_processing_deadline_depth: 0,
                rust_dead_letter_queue_name: "rust-restore-artifact-dead-letter".to_string(),
                rust_dead_letter_queue_depth_observed: true,
                expired_processing_requeue_evidence:
                    "restore claim-cycle summary recorded expired processing requeue before drain"
                        .to_string(),
                old_owner_queue_name: "taskiq".to_string(),
                old_owner_domain_depth: 0,
                old_owner_domain_filter_evidence:
                    "filtered taskiq payloads for app.services.backup:restore_user_task".to_string(),
            },
            no_dual_consumer_observation: WorkerNoDualConsumerObservation {
                rust_consumer_identity: "blackbox-rust-restore-worker".to_string(),
                python_consumer_identity: "blackbox-taskiq-worker".to_string(),
                python_consumer_stopped: true,
                rust_consumer_single_owner: true,
                evidence_ref: "compose ps and queue inspection".to_string(),
            },
            status_closeout_parity_evidence: "AsyncJob restore closeout parity".to_string(),
            in_flight_rollback_policy_evidence: "drain active Rust restore queue before rollback"
                .to_string(),
            rollback_target_evidence:
                "python_restore_user_task: Python restore rollback target verified".to_string(),
        }
    }

    fn ready_restore_evidence() -> RestoreSpecificHandoffEvidence {
        RestoreSpecificHandoffEvidence {
            stage_and_swap_parity_evidence: "stage-and-swap parity artifact".to_string(),
            import_restore_closeout_handoff_evidence: "import/restore closeout handoff artifact"
                .to_string(),
            uploads_extraction_owner_transfer_evidence:
                "uploads extraction owner transfer artifact".to_string(),
            rollback_after_rust_restore_effects_evidence:
                "rollback after Rust restore effects artifact".to_string(),
            external_storage_signoff_evidence: "external storage sign-off".to_string(),
            route_owner_manifest_storage_flip_evidence:
                "route-owner manifest storage flip approval".to_string(),
        }
    }

    fn ready_no_dual_observation() -> WorkerNoDualConsumerObservation {
        WorkerNoDualConsumerObservation {
            rust_consumer_identity: "blackbox-rust-restore-worker".to_string(),
            python_consumer_identity: "blackbox-taskiq-worker".to_string(),
            python_consumer_stopped: true,
            rust_consumer_single_owner: true,
            evidence_ref: "compose ps and queue inspection".to_string(),
        }
    }

    fn ready_input() -> RestoreHandoffEvidenceInput {
        RestoreHandoffEvidenceInput {
            domain: "restore_artifact".to_string(),
            worker_handoff_evidence: ready_worker_input("restore_executor"),
            restore_specific_evidence: ready_restore_evidence(),
        }
    }

    fn claim_cycle_for_restore_executor(
        observed_at_epoch_ms: i64,
    ) -> RedisReliableQueueClaimCyclePlan {
        let names = default_redis_reliable_queue_names("restore_executor");
        let expired = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            r#"{"domain":"restore_executor","idempotency_key":"expired"}"#.to_string(),
            observed_at_epoch_ms - 1,
        )
        .expect("expired requeue plan should build");
        let message = build_reliable_queue_message(
            "restore_executor",
            "rust.restore.execute",
            "restore:typed-drain",
            json!({"job_id":"restore-typed-drain","filename":"typed-drain.zip"}),
            3,
            observed_at_epoch_ms - 2,
        )
        .expect("message should build");
        let claim = build_redis_reliable_queue_claim_plan(
            &names,
            serde_json::to_string(&message).expect("message should serialize"),
            "rust-restore-worker-typed-drain",
            observed_at_epoch_ms - 1,
            300_000,
        )
        .expect("claim plan should build");

        build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "rust-restore-worker-typed-drain",
            observed_at_epoch_ms - 1,
            300_000,
            8,
            vec![expired],
            Some(claim),
        )
        .expect("claim cycle should build")
    }

    #[test]
    fn restore_handoff_materializes_worker_handoff_from_typed_reliable_queue_drain() {
        let names = default_redis_reliable_queue_names("restore_executor");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 1, 70_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_restore_executor(70_000);

        let worker_handoff_evidence =
            build_restore_executor_worker_handoff_evidence_from_reliable_queue(
                &depths,
                &claim_cycle,
                "taskiq",
                0,
                "filtered taskiq payloads for app.services.backup:restore_user_task",
                "restore worker started",
                "restore reliable queue lease observed",
                "restore retry/dead-letter drill",
                "Python restore worker stopped",
                ready_no_dual_observation(),
                "AsyncJob restore closeout parity",
                "drain: active Rust restore queue before rollback",
                "python_restore_user_task: Python restore rollback target verified",
            )
            .expect("typed restore worker handoff evidence should materialize");

        assert_eq!(worker_handoff_evidence.domain, "restore_executor");
        assert_eq!(
            worker_handoff_evidence
                .queue_drain_observation
                .rust_ready_queue_name,
            names.ready_queue_name
        );
        assert!(
            worker_handoff_evidence
                .queue_drain_observation
                .expired_processing_requeue_evidence
                .contains("claim-cycle expired-processing requeue check")
        );

        let decision = evaluate_restore_handoff_evidence(RestoreHandoffEvidenceInput {
            domain: "restore_artifact".to_string(),
            worker_handoff_evidence,
            restore_specific_evidence: ready_restore_evidence(),
        });

        assert!(decision.restore_handoff_evidence_ready);
        assert!(decision.worker_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
    }

    #[test]
    fn restore_handoff_typed_worker_drain_blocks_outstanding_ready_depth() {
        let names = default_redis_reliable_queue_names("restore_executor");
        let depths = build_redis_reliable_queue_depths(&names, 1, 0, 0, 0, 70_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_restore_executor(70_000);

        let error = build_restore_executor_worker_handoff_evidence_from_reliable_queue(
            &depths,
            &claim_cycle,
            "taskiq",
            0,
            "filtered taskiq payloads for app.services.backup:restore_user_task",
            "restore worker started",
            "restore reliable queue lease observed",
            "restore retry/dead-letter drill",
            "Python restore worker stopped",
            ready_no_dual_observation(),
            "AsyncJob restore closeout parity",
            "drain: active Rust restore queue before rollback",
            "python_restore_user_task: Python restore rollback target verified",
        )
        .unwrap_err();

        assert_eq!(
            error,
            WorkerQueueDrainObservationBuildError::OutstandingRustReadyMessages
        );
    }

    #[test]
    fn restore_handoff_typed_worker_drain_rejects_mismatched_claim_cycle_lanes() {
        let names = default_redis_reliable_queue_names("restore_executor");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 70_000)
            .expect("depth snapshot should build");
        let mismatched_names = default_redis_reliable_queue_names("backup_artifact_execute");
        let mismatched_claim_cycle = build_redis_reliable_queue_claim_cycle_plan(
            &mismatched_names,
            "rust-restore-worker-typed-drain",
            69_999,
            300_000,
            8,
            vec![
                build_redis_reliable_queue_expired_requeue_plan(
                    &mismatched_names,
                    r#"{"domain":"backup_artifact_execute","idempotency_key":"expired"}"#
                        .to_string(),
                    69_999,
                )
                .expect("expired requeue plan should build"),
            ],
            None,
        )
        .expect("claim cycle should build");

        let error = build_restore_executor_worker_handoff_evidence_from_reliable_queue(
            &depths,
            &mismatched_claim_cycle,
            "taskiq",
            0,
            "filtered taskiq payloads for app.services.backup:restore_user_task",
            "restore worker started",
            "restore reliable queue lease observed",
            "restore retry/dead-letter drill",
            "Python restore worker stopped",
            ready_no_dual_observation(),
            "AsyncJob restore closeout parity",
            "drain: active Rust restore queue before rollback",
            "python_restore_user_task: Python restore rollback target verified",
        )
        .unwrap_err();

        assert_eq!(
            error,
            WorkerQueueDrainObservationBuildError::ClaimCycleQueueMismatch
        );
    }

    #[test]
    fn restore_handoff_typed_worker_drain_still_requires_restore_specific_evidence() {
        let names = default_redis_reliable_queue_names("restore_executor");
        let depths = build_redis_reliable_queue_depths(&names, 0, 0, 0, 0, 70_000)
            .expect("depth snapshot should build");
        let claim_cycle = claim_cycle_for_restore_executor(70_000);
        let worker_handoff_evidence =
            build_restore_executor_worker_handoff_evidence_from_reliable_queue(
                &depths,
                &claim_cycle,
                "taskiq",
                0,
                "filtered taskiq payloads for app.services.backup:restore_user_task",
                "restore worker started",
                "restore reliable queue lease observed",
                "restore retry/dead-letter drill",
                "Python restore worker stopped",
                ready_no_dual_observation(),
                "AsyncJob restore closeout parity",
                "drain: active Rust restore queue before rollback",
                "python_restore_user_task: Python restore rollback target verified",
            )
            .expect("typed restore worker handoff evidence should materialize");
        let mut restore_specific_evidence = ready_restore_evidence();
        restore_specific_evidence
            .external_storage_signoff_evidence
            .clear();

        let decision = evaluate_restore_handoff_evidence(RestoreHandoffEvidenceInput {
            domain: "restore_artifact".to_string(),
            worker_handoff_evidence,
            restore_specific_evidence,
        });

        assert!(!decision.restore_handoff_evidence_ready);
        assert!(decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
    }

    #[test]
    fn restore_handoff_evidence_blocks_missing_worker_and_restore_specific_evidence() {
        let mut input = ready_input();
        input
            .worker_handoff_evidence
            .python_old_consumer_shutdown_evidence
            .clear();
        input
            .restore_specific_evidence
            .stage_and_swap_parity_evidence
            .clear();
        input
            .restore_specific_evidence
            .rollback_after_rust_restore_effects_evidence
            .clear();

        let decision = evaluate_restore_handoff_evidence(input);

        assert!(!decision.restore_handoff_evidence_ready);
        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"restore_executor worker handoff evidence is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"stage-and-swap parity evidence is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback after Rust restore effects evidence is missing")
        );
        assert!(
            decision
                .worker_handoff_decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-consumer shutdown proof is missing")
        );
    }

    #[test]
    fn restore_handoff_evidence_rejects_separator_only_restore_specific_refs() {
        let mut input = ready_input();
        let separator_only_ref = " -- :: // __ ";
        input.restore_specific_evidence = RestoreSpecificHandoffEvidence {
            stage_and_swap_parity_evidence: separator_only_ref.to_string(),
            import_restore_closeout_handoff_evidence: separator_only_ref.to_string(),
            uploads_extraction_owner_transfer_evidence: separator_only_ref.to_string(),
            rollback_after_rust_restore_effects_evidence: separator_only_ref.to_string(),
            external_storage_signoff_evidence: separator_only_ref.to_string(),
            route_owner_manifest_storage_flip_evidence: separator_only_ref.to_string(),
        };

        let decision = evaluate_restore_handoff_evidence(input);

        assert!(!decision.restore_handoff_evidence_ready);
        assert!(decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"stage-and-swap parity evidence is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"import/restore closeout handoff evidence is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"uploads extraction owner transfer evidence is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback after Rust restore effects evidence is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"route-owner manifest storage flip evidence is missing")
        );
    }

    #[test]
    fn restore_handoff_evidence_rejects_wrong_domain() {
        let mut input = ready_input();
        input.domain = "backup_artifact".to_string();
        input.worker_handoff_evidence.domain = "backup_artifact_execute".to_string();

        let decision = evaluate_restore_handoff_evidence(input);

        assert!(!decision.restore_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"domain must be restore_artifact")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"worker handoff evidence domain must be restore_executor")
        );
    }

    #[test]
    fn restore_handoff_evidence_allows_only_complete_restore_packet() {
        let decision = evaluate_restore_handoff_evidence(ready_input());

        assert!(decision.restore_handoff_evidence_ready);
        assert!(decision.worker_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert_eq!(decision.stop_line, RESTORE_HANDOFF_EVIDENCE_STOP_LINE);
    }

    #[test]
    fn restore_handoff_evidence_keeps_python_owner_and_rollback_policy_explicit() {
        let decision = evaluate_restore_handoff_evidence(ready_input());

        assert_eq!(
            decision.current_owner,
            "Python restore_user_task, restore/import closeout, uploads extraction, and storage/artifact rollback"
        );
        assert!(
            decision
                .required_rollback_policy
                .contains("without dual consumers")
        );
        assert!(
            decision
                .required_rollback_policy
                .contains("orphaned uploads")
        );
        assert!(
            decision
                .required_rollback_policy
                .contains("before restore runtime or storage ownership is transferred")
        );
        assert!(decision.stop_line.contains("does not stop Python workers"));
        assert!(decision.stop_line.contains("mutate uploads"));
        assert!(
            decision
                .stop_line
                .contains("complete storage/artifact handoff")
        );
    }

    #[test]
    fn restore_handoff_stop_line_is_non_runtime_handoff() {
        assert!(RESTORE_HANDOFF_EVIDENCE_STOP_LINE.contains("Phase 3 decision evidence only"));
        assert!(RESTORE_HANDOFF_EVIDENCE_STOP_LINE.contains("restore_executor worker handoff"));
        assert!(RESTORE_HANDOFF_EVIDENCE_STOP_LINE.contains("does not stop Python workers"));
        assert!(RESTORE_HANDOFF_EVIDENCE_STOP_LINE.contains("drain queues"));
        assert!(RESTORE_HANDOFF_EVIDENCE_STOP_LINE.contains("run restore/import"));
        assert!(RESTORE_HANDOFF_EVIDENCE_STOP_LINE.contains("mutate uploads"));
        assert!(RESTORE_HANDOFF_EVIDENCE_STOP_LINE.contains("complete storage/artifact handoff"));
        assert!(RESTORE_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
