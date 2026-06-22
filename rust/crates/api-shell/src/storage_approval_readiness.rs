use serde::{Deserialize, Serialize};

use crate::restore_archive::restore_artifact_summary_ref_shape_ready;

pub const STORAGE_APPROVAL_READINESS_STOP_LINE: &str = "Storage approval readiness is approval-chain evidence only: it can bind an external storage approval verdict to cleanup handoff summary, route-owner manifest storage flip, and storage migration ADR references, but it does not transfer storage/artifact ownership, prove live cleanup handoff, broaden /api, complete Phase E, or retire Python.";

const REQUIRED_APPROVED_ARTIFACT_CLASSES: [&str; 4] = [
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
];

const STORAGE_APPROVAL_NON_CLAIMS: [&str; 4] = [
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove live cleanup handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageApprovalVerdict {
    pub external_storage_approver_identity: String,
    pub verdict: String,
    pub verdict_date: String,
    pub approved_artifact_classes: Vec<String>,
    pub cleanup_handoff_summary_ref: String,
    pub route_owner_manifest_storage_flip_ref: String,
    pub storage_migration_adr_approval_ref: String,
    pub remaining_preconditions: Vec<String>,
    pub owner_handoff_claimed: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageApprovalReadinessMaterializeRequest {
    #[serde(default)]
    pub storage_approval_verdict: Option<StorageApprovalVerdict>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageApprovalVerdictGates {
    pub storage_approval_verdict_ready: bool,
    pub storage_approval_verdict_field_shape_ready: bool,
    pub storage_approval_verdict_nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageApprovalReadinessStopLine {
    pub storage_approval_readiness_truth_ready: bool,
    pub storage_approval_verdict_ready: bool,
    pub cleanup_handoff_evidence_summary_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub broad_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageApprovalReadinessSummary {
    pub summary_kind: String,
    pub storage_approval_verdict: Option<StorageApprovalVerdict>,
    pub storage_approval_current_verdict: StorageApprovalVerdictGates,
    pub required_approved_artifact_classes: Vec<String>,
    pub missing_approved_artifact_classes: Vec<String>,
    pub non_claims: Vec<String>,
    pub stop_line: StorageApprovalReadinessStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

fn has_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

fn has_material_evidence(value: &str) -> bool {
    has_evidence(value) && has_identity_material(value)
}

fn storage_approval_dependency_ref_shape_ready(reference: &str) -> bool {
    has_evidence(reference) && restore_artifact_summary_ref_shape_ready(reference)
}

fn required_approved_artifact_classes() -> Vec<String> {
    REQUIRED_APPROVED_ARTIFACT_CLASSES
        .iter()
        .map(|class| (*class).to_string())
        .collect()
}

fn missing_approved_artifact_classes(verdict: Option<&StorageApprovalVerdict>) -> Vec<String> {
    let Some(verdict) = verdict else {
        return required_approved_artifact_classes();
    };

    REQUIRED_APPROVED_ARTIFACT_CLASSES
        .iter()
        .filter(|required| {
            !verdict
                .approved_artifact_classes
                .iter()
                .any(|approved| approved == *required)
        })
        .map(|missing| (*missing).to_string())
        .collect()
}

fn storage_approval_non_claims() -> Vec<String> {
    STORAGE_APPROVAL_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
}

fn storage_approval_nonclaims_preserved(non_claims: &[String]) -> bool {
    STORAGE_APPROVAL_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn storage_approval_verdict_field_shape_ready(
    verdict: Option<&StorageApprovalVerdict>,
    missing_classes: &[String],
) -> bool {
    let Some(verdict) = verdict else {
        return false;
    };

    has_material_evidence(&verdict.external_storage_approver_identity)
        && verdict.verdict == "approved"
        && has_material_evidence(&verdict.verdict_date)
        && missing_classes.is_empty()
        && storage_approval_dependency_ref_shape_ready(&verdict.cleanup_handoff_summary_ref)
        && storage_approval_dependency_ref_shape_ready(
            &verdict.route_owner_manifest_storage_flip_ref,
        )
        && storage_approval_dependency_ref_shape_ready(&verdict.storage_migration_adr_approval_ref)
        && verdict.remaining_preconditions.is_empty()
        && !verdict.owner_handoff_claimed
}

pub fn materialize_storage_approval_readiness_summary(
    request: StorageApprovalReadinessMaterializeRequest,
) -> StorageApprovalReadinessSummary {
    let non_claims = storage_approval_non_claims();
    let missing_classes =
        missing_approved_artifact_classes(request.storage_approval_verdict.as_ref());
    let field_shape_ready = storage_approval_verdict_field_shape_ready(
        request.storage_approval_verdict.as_ref(),
        &missing_classes,
    );
    let nonclaims_preserved = storage_approval_nonclaims_preserved(&non_claims);
    let verdict_ready = field_shape_ready && nonclaims_preserved;
    let conclusion = if verdict_ready {
        "Storage approval verdict is shape-valid and approval-only: it remains separate from storage/artifact ownership handoff, live cleanup handoff, broad /api cutover, and Python retirement."
    } else {
        "Storage approval readiness is still approver-pending or precondition-blocked: no current external storage approval verdict is bound, and storage/artifact ownership remains below handoff."
    };

    StorageApprovalReadinessSummary {
        summary_kind: "storage_approval_readiness".to_string(),
        storage_approval_verdict: request.storage_approval_verdict,
        storage_approval_current_verdict: StorageApprovalVerdictGates {
            storage_approval_verdict_ready: verdict_ready,
            storage_approval_verdict_field_shape_ready: field_shape_ready,
            storage_approval_verdict_nonclaims_preserved: nonclaims_preserved,
        },
        required_approved_artifact_classes: required_approved_artifact_classes(),
        missing_approved_artifact_classes: missing_classes,
        non_claims,
        stop_line: StorageApprovalReadinessStopLine {
            storage_approval_readiness_truth_ready: true,
            storage_approval_verdict_ready: verdict_ready,
            cleanup_handoff_evidence_summary_ready: verdict_ready,
            route_owner_manifest_storage_flip_ready: verdict_ready,
            storage_artifact_handoff_ready: false,
            broad_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Storage approval readiness below storage/artifact handoff authority"
            .to_string(),
        materializer_stop_line: STORAGE_APPROVAL_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        STORAGE_APPROVAL_READINESS_STOP_LINE, StorageApprovalReadinessMaterializeRequest,
        StorageApprovalVerdict, materialize_storage_approval_readiness_summary,
    };

    fn complete_verdict() -> StorageApprovalVerdict {
        StorageApprovalVerdict {
            external_storage_approver_identity: "storage-reviewer".to_string(),
            verdict: "approved".to_string(),
            verdict_date: "2026-06-02".to_string(),
            approved_artifact_classes: vec![
                "backup_artifact".to_string(),
                "export_artifact".to_string(),
                "restore_artifact".to_string(),
                "upload_media_generated_image".to_string(),
            ],
            cleanup_handoff_summary_ref: ".omx/artifacts/cleanup-handoff-current/summary.json"
                .to_string(),
            route_owner_manifest_storage_flip_ref:
                ".omx/artifacts/restore-manifest-storage-flip-current/summary.json".to_string(),
            storage_migration_adr_approval_ref:
                ".omx/artifacts/storage-migration-adr-approval-current/summary.json".to_string(),
            remaining_preconditions: vec![],
            owner_handoff_claimed: false,
        }
    }

    #[test]
    fn storage_approval_readiness_materializes_approver_pending_without_handoff_claims() {
        let summary = materialize_storage_approval_readiness_summary(
            StorageApprovalReadinessMaterializeRequest {
                storage_approval_verdict: None,
            },
        );

        assert_eq!(summary.summary_kind, "storage_approval_readiness");
        assert!(summary.stop_line.storage_approval_readiness_truth_ready);
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(summary.missing_approved_artifact_classes.len(), 4);
        assert!(
            summary
                .storage_approval_current_verdict
                .storage_approval_verdict_nonclaims_preserved
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove storage/artifact ownership handoff.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove Python retirement.".to_string())
        );
        assert_eq!(
            summary.materializer_stop_line,
            STORAGE_APPROVAL_READINESS_STOP_LINE
        );
        assert!(
            summary
                .materializer_stop_line
                .contains("does not transfer storage/artifact ownership")
        );
    }

    #[test]
    fn storage_approval_verdict_ready_stays_approval_only() {
        let summary = materialize_storage_approval_readiness_summary(
            StorageApprovalReadinessMaterializeRequest {
                storage_approval_verdict: Some(complete_verdict()),
            },
        );

        assert!(
            summary
                .storage_approval_current_verdict
                .storage_approval_verdict_ready
        );
        assert!(
            summary
                .storage_approval_current_verdict
                .storage_approval_verdict_field_shape_ready
        );
        assert!(
            summary
                .storage_approval_current_verdict
                .storage_approval_verdict_nonclaims_preserved
        );
        assert!(summary.stop_line.storage_approval_verdict_ready);
        assert!(summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.missing_approved_artifact_classes.is_empty());
        assert!(summary.conclusion.contains("approval-only"));
        assert!(
            summary
                .conclusion
                .contains("separate from storage/artifact ownership handoff")
        );
    }

    #[test]
    fn storage_approval_verdict_rejects_owner_handoff_claim() {
        let mut verdict = complete_verdict();
        verdict.owner_handoff_claimed = true;
        let summary = materialize_storage_approval_readiness_summary(
            StorageApprovalReadinessMaterializeRequest {
                storage_approval_verdict: Some(verdict),
            },
        );

        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_field_shape_ready
        );
        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_ready
        );
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn storage_approval_verdict_rejects_separator_only_material_refs() {
        let mut verdict = complete_verdict();
        verdict.external_storage_approver_identity = "///".to_string();
        verdict.verdict_date = "---".to_string();
        verdict.cleanup_handoff_summary_ref = "   ::   ".to_string();
        verdict.route_owner_manifest_storage_flip_ref = "...".to_string();
        verdict.storage_migration_adr_approval_ref = " /:/ ".to_string();

        let summary = materialize_storage_approval_readiness_summary(
            StorageApprovalReadinessMaterializeRequest {
                storage_approval_verdict: Some(verdict),
            },
        );

        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_field_shape_ready
        );
        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_ready
        );
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn storage_approval_verdict_rejects_docs_path_route_owner_manifest_ref() {
        let mut verdict = complete_verdict();
        verdict.route_owner_manifest_storage_flip_ref =
            "docs/backend-rust/route-owner-manifest-v0.md".to_string();

        let summary = materialize_storage_approval_readiness_summary(
            StorageApprovalReadinessMaterializeRequest {
                storage_approval_verdict: Some(verdict),
            },
        );

        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_field_shape_ready
        );
        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_ready
        );
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn storage_approval_verdict_rejects_placeholder_cleanup_handoff_ref() {
        let mut verdict = complete_verdict();
        verdict.cleanup_handoff_summary_ref = "cleanup-handoff/summary.json".to_string();

        let summary = materialize_storage_approval_readiness_summary(
            StorageApprovalReadinessMaterializeRequest {
                storage_approval_verdict: Some(verdict),
            },
        );

        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_field_shape_ready
        );
        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_ready
        );
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn storage_approval_verdict_rejects_docs_path_storage_migration_adr_ref() {
        let mut verdict = complete_verdict();
        verdict.storage_migration_adr_approval_ref =
            "docs/backend-rust/storage-migration-adr-template.md".to_string();

        let summary = materialize_storage_approval_readiness_summary(
            StorageApprovalReadinessMaterializeRequest {
                storage_approval_verdict: Some(verdict),
            },
        );

        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_field_shape_ready
        );
        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_ready
        );
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn storage_approval_verdict_requires_every_artifact_class() {
        let mut verdict = complete_verdict();
        verdict
            .approved_artifact_classes
            .retain(|artifact_class| artifact_class != "restore_artifact");
        let summary = materialize_storage_approval_readiness_summary(
            StorageApprovalReadinessMaterializeRequest {
                storage_approval_verdict: Some(verdict),
            },
        );

        assert_eq!(
            summary.missing_approved_artifact_classes,
            vec!["restore_artifact"]
        );
        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_field_shape_ready
        );
        assert!(
            !summary
                .storage_approval_current_verdict
                .storage_approval_verdict_ready
        );
    }
}
