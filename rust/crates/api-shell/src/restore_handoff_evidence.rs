use serde::{Deserialize, Serialize};

use crate::{
    WorkerHandoffEvidenceDecision, WorkerHandoffEvidenceInput, evaluate_worker_handoff_evidence,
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

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

#[cfg(test)]
mod tests {
    use super::{
        RESTORE_HANDOFF_EVIDENCE_STOP_LINE, RestoreHandoffEvidenceInput,
        RestoreSpecificHandoffEvidence, evaluate_restore_handoff_evidence,
    };
    use crate::{
        WorkerHandoffEvidenceInput, WorkerNoDualConsumerObservation, WorkerQueueDrainObservation,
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
            rollback_target_evidence: "Python restore rollback target verified".to_string(),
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

    fn ready_input() -> RestoreHandoffEvidenceInput {
        RestoreHandoffEvidenceInput {
            domain: "restore_artifact".to_string(),
            worker_handoff_evidence: ready_worker_input("restore_executor"),
            restore_specific_evidence: ready_restore_evidence(),
        }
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
