#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
STORAGE_ARTIFACT_HANDOFF_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
)
RESTORE_HANDOFF_EVIDENCE_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
STORAGE_MIGRATION_ADR = REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
ROUTE_OWNER_APPROVAL_PACKET = REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
)
RESTORE_EXECUTION_EFFECTS_PACKET_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_execution_effects_packet_truth.py"
)
RESTORE_SAME_EFFECTS_VISIBILITY_AUDIT = (
    REPO_ROOT
    / "scripts/audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py"
)
RESTORE_NO_DUAL_CLOSEOUT_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py"
)
RESTORE_EXTERNAL_STORAGE_SIGNOFF_VERDICT = (
    REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
)
RESTORE_EXECUTION_EFFECTS_LIVE_PACKET = (
    REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
)
RESTORE_SAME_EFFECTS_VISIBILITY_PACKET = (
    REPO_ROOT
    / ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
)
RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION = (
    REPO_ROOT
    / ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
)
RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/restore_external_storage_signoff_readiness.rs"
)
RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/restore_external_storage_signoff_readiness_probe.rs"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-restore-external-storage-signoff-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text())


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    try:
        start = lines.index(heading) + 1
    except ValueError:
        return ""
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _storage_contract_by_domain(fixture_json: str, domain: str) -> dict[str, Any]:
    for row in json.loads(fixture_json)["contracts"]:
        if row["domain"] == domain:
            return row
    raise AssertionError(f"missing storage handoff domain: {domain}")


def audit_restore_storage_contract(storage_artifact_handoff_fixture: str) -> dict[str, bool]:
    restore = _storage_contract_by_domain(storage_artifact_handoff_fixture, "restore_artifact")
    restore_json = json.dumps(restore, sort_keys=True)
    return {
        "restore_contract_keeps_external_signoff_and_manifest_flip_missing": (
            restore.get("handoff_ready") is False
            and restore.get("narrow_acceptance_closed") is False
            and "external_storage_signoff_verdict" in restore.get("required_missing_gates", [])
            and "route_owner_manifest_storage_flip" in restore.get("required_missing_gates", [])
            and "rollback_after_rust_restore_effects" in restore.get("required_missing_gates", [])
            and _has_all(
                restore_json,
                "restore/import/uploads extraction",
                "Rust exact-match restore trigger plus Rust restore-worker default runtime",
                "Python restore_user_task is opt-in rollback compatibility",
                "storage/artifact owner transfer remains below handoff",
                "restore handoff evidence proof-gate",
                "uploads extraction and storage/artifact rollback remain below storage handoff",
            )
        )
    }


def audit_restore_handoff_signoff_boundary(restore_handoff_evidence_rs: str) -> dict[str, bool]:
    source = _normalize(restore_handoff_evidence_rs)
    return {
        "restore_handoff_packet_requires_external_storage_signoff_before_transfer": _has_all(
            source,
            "pub external_storage_signoff_evidence: String",
            "external storage sign-off verdict is missing",
            "external storage sign-off, and route-owner manifest storage flip evidence before any restore runtime or storage/artifact owner transfer",
            "external_storage_signoff_evidence: \"external storage sign-off\".to_string()",
            "complete storage/artifact handoff",
        ),
        "restore_handoff_keeps_python_owner_until_signoff_and_manifest_flip": _has_all(
            source,
            "Python restore_user_task, restore/import closeout, uploads extraction, and storage/artifact rollback",
            "without dual consumers, duplicate closeout, or orphaned uploads",
            "route-owner manifest storage flip evidence is missing",
            "restore_handoff_evidence_ready: missing_evidence.is_empty()",
        ),
    }


def audit_storage_approval_boundary(
    *, storage_migration_adr: str, route_owner_approval_packet: str
) -> dict[str, bool]:
    adr = _normalize(storage_migration_adr)
    packet = _normalize(route_owner_approval_packet)
    return {
        "storage_adr_excludes_restore_from_current_signoff_scope": _has_all(
            adr,
            "approval owner: external approver (name not yet recorded in repo)",
            "sign-off record to capture: approver name, verdict, date, approved artifact classes",
            "current reviewed scope: storage ownership mapping, compatibility rules, and mixed old/new compatibility evidence only; no artifact-class owner handoff is currently ready for sign-off",
            "keep backup/export/restore artifact classes excluded from any current sign-off",
            "approver names and sign-off recorded",
        ),
        "route_owner_packet_keeps_storage_migration_external_verdict_pending": _has_all(
            packet,
            "Status: approval-ready packet (external sign-off pending)",
            "Storage migration ADR",
            "External approver (name not yet recorded in repo)",
            "approver name, verdict, date, approved artifact classes",
            "keeps the ADR pending until cleaner-handoff proof exists",
            "Until the sign-off fields above are filled with a real approver name, verdict, and date, this packet is only **approval-ready**",
        ),
    }


def audit_acceptance_and_dependency_shape(
    *,
    acceptance_audit: str,
    restore_execution_effects_packet_audit: str,
    same_effects_visibility_audit: str,
    no_dual_closeout_audit: str,
) -> dict[str, bool]:
    acceptance = _normalize(acceptance_audit)
    execution = _normalize(restore_execution_effects_packet_audit)
    same_effects = _normalize(same_effects_visibility_audit)
    no_dual = _normalize(no_dual_closeout_audit)
    return {
        "after_effects_acceptance_requires_external_storage_signoff_for_restore_transfer": _has_all(
            acceptance,
            '"id": "external_storage_signoff_for_restore_transfer"',
            "storage approver must sign off restore/upload extraction transfer scope after the live rollback-after-effects drill",
            '"id": "route_owner_manifest_restore_storage_flip"',
            '"rollback_after_rust_restore_effects_ready": False',
            '"storage_artifact_handoff_ready": False',
            '"python_retirement_ready": False',
        ),
        "signoff_shape_depends_on_restore_execution_effects_packet": _has_all(
            execution,
            "restore_execution_effects_packet_truth_ready",
            "rust_restore_execution_effects_packet_shape_ready",
            '"rust_restore_execution_effects_packet_ready": False',
            '"user_id"',
            '"job_id"',
            '"filename"',
            '"staged_upload_files"',
            '"replaced_existing_uploads"',
            '"queued_rebuild_jobs"',
            '"closeout_result"',
            '"closeout_error_message"',
            "It does not prove live Rust restore execution.",
        ),
        "signoff_shape_depends_on_same_effects_visibility_packet": _has_all(
            same_effects,
            "restore_same_effects_python_rollback_visibility_truth_ready",
            "same_effects_python_rollback_visibility_shape_ready",
            '"same_effects_python_rollback_visibility_ready": False',
            '"rust_restore_execution_effects_packet_ready": False',
            '"python_visible_upload_paths"',
            '"fallback_reextraction_observed"',
            '"orphan_upload_paths_observed"',
            "without fallback re-extraction or orphaned upload paths",
            "It does not prove same-effects Python rollback visibility.",
        ),
        "signoff_shape_depends_on_no_dual_closeout_observation_remaining_live_false": _has_all(
            no_dual,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready",
            '"no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False',
            "same_effects_visibility_packet_ref",
            "python_visible_upload_paths",
            "async_job_closeout_count",
            '"rollback_after_rust_restore_effects_ready": False',
            '"storage_artifact_handoff_ready": False',
            "does not prove storage/artifact ownership handoff",
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(
            verification_evidence,
            "## Restore external storage sign-off proof shape",
        )
    )
    command = (
        "python3 scripts/audit_backend_rust_restore_external_storage_signoff_truth.py "
        "--artifacts-dir .omx/artifacts/restore-external-storage-signoff-truth-audit"
    )
    return {
        "readme_indexes_restore_external_signoff_shape_nonclaim": _has_all(
            readme_section,
            "audit_backend_rust_restore_external_storage_signoff_truth.py",
            "external storage sign-off proof shape",
            "restore execution effects packet",
            "same-effects Python rollback visibility packet",
            "external_storage_signoff_for_restore_transfer_shape_ready=true",
            "external_storage_signoff_for_restore_transfer_ready=false",
            "external_storage_signoff_verdict_ready=false",
            "partial current dependency rows ready",
            "partial_restore_signoff_dependency_rows_ready=true",
            "route_owner_manifest_restore_storage_flip_ready=false",
            "not external approver sign-off",
            "not storage/artifact handoff",
            "not broad `/api` cutover",
        ),
        "verification_indexes_restore_external_signoff_command_and_false_live_gates": _has_all(
            evidence_section,
            command,
            "restore_external_storage_signoff_truth_ready=true",
            "external_storage_signoff_for_restore_transfer_shape_ready=true",
            "restore_execution_effects_packet_ref",
            "same_effects_visibility_packet_ref",
            "no_dual_closeout_observation_ref",
            "accepted_upload_effect_paths",
            "external_storage_signoff_for_restore_transfer_ready=false",
            "external_storage_signoff_verdict_ready=false",
            "partial_restore_signoff_dependency_rows_ready=true",
            "rust_restore_execution_effects_packet_ready=true",
            "same_effects_python_rollback_visibility_ready=true",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true",
            "route_owner_manifest_restore_storage_flip_ready=false",
            "rollback_after_rust_restore_effects_ready=false",
            "restore_runtime_handoff_ready=false",
            "storage_artifact_handoff_ready=false",
            "broad_public_api_cutover_ready=false",
            "python_retirement_ready=false",
            "partial prerequisites only",
            "does **not** prove external approver sign-off",
            "does **not** prove restore storage/artifact owner transfer",
            "does **not** prove broad public `/api` cutover",
        ),
    }


def required_signoff_fields() -> list[str]:
    return [
        "external_storage_approver_identity",
        "verdict",
        "verdict_date",
        "approved_restore_transfer_boundary",
        "accepted_restore_artifact_classes",
        "accepted_upload_effect_paths",
        "restore_execution_effects_packet_ref",
        "same_effects_visibility_packet_ref",
        "no_dual_closeout_observation_ref",
        "fallback_reextraction_observed",
        "orphan_upload_paths_observed",
        "remaining_preconditions",
        "route_owner_manifest_restore_storage_flip_ref",
    ]


def _summary_nonclaims_include(
    summary: dict[str, Any] | None,
    *required_nonclaims: str,
) -> bool:
    if not isinstance(summary, dict):
        return False
    non_claims = " ".join(summary.get("non_claims", []))
    return all(nonclaim in non_claims for nonclaim in required_nonclaims)


def _summary_gate_ready(
    summary: dict[str, Any] | None,
    gate: str,
    *,
    required_nonclaims: tuple[str, ...],
) -> bool:
    if not isinstance(summary, dict):
        return False
    stop_line = summary.get("stop_line", {})
    return (
        isinstance(stop_line, dict)
        and stop_line.get(gate) is True
        and _summary_nonclaims_include(summary, *required_nonclaims)
    )


def _has_identity_material(value: str) -> bool:
    return any(character.isascii() and character.isalnum() for character in value)


def _has_material_value(value: Any) -> bool:
    return isinstance(value, str) and bool(value) and _has_identity_material(value)


def _artifact_summary_ref_shape_ready(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    prefix = ".omx/artifacts/"
    if not value.startswith(prefix) or "\\" in value or not value.endswith("/summary.json"):
        return False
    relative = value[len(prefix) :]
    if not relative:
        return False
    return all(
        segment
        and segment not in {".", ".."}
        and all(
            character.isascii()
            and (character.isalnum() or character in {"-", "_", "."})
            for character in segment
        )
        for segment in relative.split("/")
    )


def _dependency_row(
    *,
    ready: bool,
    evidence_ref: Path,
    ready_key: str,
    evidence_scope: str,
) -> dict[str, Any]:
    return {
        "ready": ready,
        "status": "ready" if ready else "missing",
        "ready_key": ready_key,
        "evidence_ref": display_path(evidence_ref),
        "evidence_scope": evidence_scope,
    }


def current_signoff_dependency_rows(
    *,
    restore_execution_effects_packet_summary: dict[str, Any] | None = None,
    same_effects_visibility_packet_summary: dict[str, Any] | None = None,
    no_dual_closeout_observation_summary: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    common_nonclaims = (
        "It does not prove rollback after Rust restore effects.",
        "It does not prove uploads extraction owner transfer.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    no_dual_nonclaims = (
        "It does not prove rollback after Rust restore effects.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    return {
        "official_restore_worker_image_proof": _dependency_row(
            ready=_summary_gate_ready(
                restore_execution_effects_packet_summary,
                "official_restore_worker_image_proof_ready",
                required_nonclaims=common_nonclaims,
            ),
            evidence_ref=RESTORE_EXECUTION_EFFECTS_LIVE_PACKET,
            ready_key="official_restore_worker_image_proof_ready",
            evidence_scope=(
                "current live restore-worker image/process proof from the execution "
                "packet; not repo-target build/registry proof"
            ),
        ),
        "rust_restore_execution_effects_packet": _dependency_row(
            ready=_summary_gate_ready(
                restore_execution_effects_packet_summary,
                "rust_restore_execution_effects_packet_ready",
                required_nonclaims=common_nonclaims,
            ),
            evidence_ref=RESTORE_EXECUTION_EFFECTS_LIVE_PACKET,
            ready_key="rust_restore_execution_effects_packet_ready",
            evidence_scope="current Rust restore execution-effects packet only",
        ),
        "same_effects_python_rollback_visibility": _dependency_row(
            ready=_summary_gate_ready(
                same_effects_visibility_packet_summary,
                "same_effects_python_rollback_visibility_ready",
                required_nonclaims=common_nonclaims,
            ),
            evidence_ref=RESTORE_SAME_EFFECTS_VISIBILITY_PACKET,
            ready_key="same_effects_python_rollback_visibility_ready",
            evidence_scope="current same-effects Python rollback visibility packet only",
        ),
        "no_dual_consumer_or_duplicate_closeout_after_rollback": _dependency_row(
            ready=_summary_gate_ready(
                no_dual_closeout_observation_summary,
                "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
                required_nonclaims=no_dual_nonclaims,
            ),
            evidence_ref=RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION,
            ready_key="no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
            evidence_scope="current no-dual / duplicate-closeout observation only",
        ),
    }


def _signoff_field_shape_ready(verdict: dict[str, Any]) -> bool:
    route_owner_manifest_restore_storage_flip_ref = verdict.get(
        "route_owner_manifest_restore_storage_flip_ref"
    )
    return (
        all(field in verdict for field in required_signoff_fields())
        and _has_material_value(verdict.get("external_storage_approver_identity"))
        and verdict.get("verdict") == "approved"
        and _has_material_value(verdict.get("verdict_date"))
        and _has_material_value(verdict.get("approved_restore_transfer_boundary"))
        and "restore" in verdict.get("approved_restore_transfer_boundary", "").lower()
        and isinstance(verdict.get("accepted_restore_artifact_classes"), list)
        and "restore_artifact" in verdict.get("accepted_restore_artifact_classes", [])
        and isinstance(verdict.get("accepted_upload_effect_paths"), list)
        and len(verdict.get("accepted_upload_effect_paths", [])) > 0
        and all(
            _has_material_value(path)
            for path in verdict.get("accepted_upload_effect_paths", [])
        )
        and _has_material_value(verdict.get("restore_execution_effects_packet_ref"))
        and _artifact_summary_ref_shape_ready(
            verdict.get("restore_execution_effects_packet_ref")
        )
        and _has_material_value(verdict.get("same_effects_visibility_packet_ref"))
        and _artifact_summary_ref_shape_ready(
            verdict.get("same_effects_visibility_packet_ref")
        )
        and _has_material_value(verdict.get("no_dual_closeout_observation_ref"))
        and _artifact_summary_ref_shape_ready(
            verdict.get("no_dual_closeout_observation_ref")
        )
        and verdict.get("fallback_reextraction_observed") is False
        and verdict.get("orphan_upload_paths_observed") is False
        and verdict.get("remaining_preconditions") == []
        and isinstance(route_owner_manifest_restore_storage_flip_ref, str)
        and _has_material_value(route_owner_manifest_restore_storage_flip_ref)
        and _artifact_summary_ref_shape_ready(
            route_owner_manifest_restore_storage_flip_ref
        )
    )


def external_storage_signoff_verdict_gates(
    external_storage_signoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not external_storage_signoff_summary:
        return {
            "external_storage_signoff_for_restore_transfer_ready": False,
            "external_storage_signoff_verdict_ready": False,
            "signoff_verdict_field_shape_ready": False,
            "signoff_verdict_nonclaims_preserved": False,
        }

    stop_line = external_storage_signoff_summary.get("stop_line", {})
    verdict = external_storage_signoff_summary.get("signoff_verdict")
    if not isinstance(verdict, dict):
        verdict = external_storage_signoff_summary.get("verdict_packet")
    if not isinstance(verdict, dict):
        verdict = {}
    non_claims = " ".join(external_storage_signoff_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove route-owner manifest storage flip." in non_claims
        and "It does not prove restore runtime handoff." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    verdict_ready = (
        stop_line.get("external_storage_signoff_verdict_ready") is True
        and _signoff_field_shape_ready(verdict)
        and nonclaims_preserved
    )
    transfer_ready = (
        verdict_ready
        and stop_line.get("external_storage_signoff_for_restore_transfer_ready") is True
    )
    return {
        "external_storage_signoff_for_restore_transfer_ready": transfer_ready,
        "external_storage_signoff_verdict_ready": verdict_ready,
        "signoff_verdict_field_shape_ready": _signoff_field_shape_ready(verdict),
        "signoff_verdict_nonclaims_preserved": nonclaims_preserved,
    }


def restore_external_storage_signoff_readiness_gates(
    *,
    restore_external_storage_signoff_readiness_rs: str,
    restore_external_storage_signoff_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(restore_external_storage_signoff_readiness_rs)
    probe_source = _normalize(restore_external_storage_signoff_readiness_probe_rs)

    verdict_shape_ready = _has_all(
        readiness_source,
        "RestoreExternalStorageSignoffVerdict",
        "RestoreExternalStorageSignoffReadinessMaterializeRequest",
        "RestoreExternalStorageSignoffReadinessSummary",
        "RestoreExternalStorageSignoffDependencyChecks",
        "RestoreExternalStorageSignoffVerdictChecks",
        "RestoreExternalStorageSignoffStopLine",
        "restore_external_storage_signoff_required_fields",
        "restore_external_storage_signoff_non_claims",
        "signoff_verdict_present",
        "signoff_verdict_field_shape_ready",
        "signoff_verdict_nonclaims_preserved",
        "external_storage_signoff_for_restore_transfer_ready",
        "external_storage_signoff_verdict_ready",
        "partial_restore_signoff_dependency_rows_ready",
    )
    required_fields_ready = _has_all(
        readiness_source,
        '"external_storage_approver_identity"',
        '"verdict"',
        '"verdict_date"',
        '"approved_restore_transfer_boundary"',
        '"accepted_restore_artifact_classes"',
        '"accepted_upload_effect_paths"',
        '"restore_execution_effects_packet_ref"',
        '"same_effects_visibility_packet_ref"',
        '"no_dual_closeout_observation_ref"',
        '"fallback_reextraction_observed"',
        '"orphan_upload_paths_observed"',
        '"remaining_preconditions"',
        '"route_owner_manifest_restore_storage_flip_ref"',
    )
    verdict_validation_ready = _has_all(
        readiness_source,
        "has_evidence(&verdict.external_storage_approver_identity)",
        'verdict.verdict == "approved"',
        "has_evidence(&verdict.verdict_date)",
        ".approved_restore_transfer_boundary",
        ".to_lowercase()",
        '.contains("restore")',
        'artifact_class == "restore_artifact"',
        "!verdict.accepted_upload_effect_paths.is_empty()",
        "has_evidence(&verdict.restore_execution_effects_packet_ref)",
        "restore_artifact_summary_ref_shape_ready(&verdict.restore_execution_effects_packet_ref)",
        "has_evidence(&verdict.same_effects_visibility_packet_ref)",
        "restore_artifact_summary_ref_shape_ready(&verdict.same_effects_visibility_packet_ref)",
        "has_evidence(&verdict.no_dual_closeout_observation_ref)",
        "restore_artifact_summary_ref_shape_ready(&verdict.no_dual_closeout_observation_ref)",
        "!verdict.fallback_reextraction_observed",
        "!verdict.orphan_upload_paths_observed",
        "verdict.remaining_preconditions.is_empty()",
        "has_evidence(&verdict.route_owner_manifest_restore_storage_flip_ref)",
        "restore_artifact_summary_ref_shape_ready(",
    )
    dependency_rows_ready = _has_all(
        readiness_source,
        "RestoreManifestStorageFlipDependencyRow",
        "current_restore_manifest_storage_flip_dependency_rows",
        "restore_manifest_storage_flip_required_dependency_rows",
        "required_dependency_rows_present",
        "dependency_rows_ready",
        "missing_dependency_rows",
        "dependency_row_ready",
        "has_material_evidence(&row.evidence_ref)",
        "has_material_evidence(&row.evidence_scope)",
        "dependency_rows_reject_separator_only_refs_without_signoff_or_handoff_claims",
        '"official_restore_worker_image_proof"',
        '"rust_restore_execution_effects_packet"',
        '"same_effects_python_rollback_visibility"',
        '"no_dual_consumer_or_duplicate_closeout_after_rollback"',
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "route_owner_manifest_restore_storage_flip_ready: false",
        "rollback_after_rust_restore_effects_ready",
        "restore_runtime_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Restore external storage sign-off readiness is Rust materialized proof-shape evidence only",
        "It does not prove external approver sign-off.",
        "It does not prove a live restore execution effects packet.",
        "It does not prove same-effects Python rollback visibility.",
        "It does not prove no-dual-consumer or duplicate-closeout observation after rollback.",
        "It does not prove restore storage/artifact owner transfer.",
        "It does not prove rollback after Rust restore effects.",
        "It does not prove restore runtime handoff.",
        "It does not prove route-owner manifest storage flip.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "restore_external_storage_signoff_readiness_probe",
        "--sample-verdict",
        "sample_verdict_probe_stays_below_manifest_and_handoff",
        "compact_probe_json_round_trips_and_preserves_nonclaims",
        "restore_external_storage_signoff_readiness",
        "external_storage_signoff_for_restore_transfer_ready",
        "external_storage_signoff_verdict_ready",
        "partial_restore_signoff_dependency_rows_ready",
        "route_owner_manifest_restore_storage_flip_ready",
        "rollback_after_rust_restore_effects_ready",
        "restore_runtime_handoff_ready",
        "storage_artifact_handoff_ready",
        "broad_public_api_cutover_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        verdict_shape_ready
        and required_fields_ready
        and verdict_validation_ready
        and dependency_rows_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "restore_external_storage_signoff_readiness_ready": readiness_ready,
        "verdict_shape_ready": verdict_shape_ready,
        "required_fields_ready": required_fields_ready,
        "verdict_validation_ready": verdict_validation_ready,
        "dependency_rows_ready": dependency_rows_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_RS),
        "probe_ref": display_path(RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_PROBE_RS),
        "route_owner_manifest_restore_storage_flip_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore external storage sign-off readiness is Rust proof-shape "
            "evidence only; it does not prove external approver sign-off, "
            "route-owner manifest storage flip, rollback after Rust restore "
            "effects, restore runtime handoff, storage/artifact handoff, "
            "broad /api, or Python retirement."
        ),
    }


def build_summary(
    *,
    storage_artifact_handoff_fixture: str,
    restore_handoff_evidence_rs: str,
    storage_migration_adr: str,
    route_owner_approval_packet: str,
    acceptance_audit: str,
    restore_execution_effects_packet_audit: str,
    same_effects_visibility_audit: str,
    no_dual_closeout_audit: str,
    restore_external_storage_signoff_readiness_rs: str,
    restore_external_storage_signoff_readiness_probe_rs: str,
    backend_rust_readme: str,
    verification_evidence: str,
    external_storage_signoff_summary: dict[str, Any] | None = None,
    restore_execution_effects_packet_summary: dict[str, Any] | None = None,
    same_effects_visibility_packet_summary: dict[str, Any] | None = None,
    no_dual_closeout_observation_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    restore_contract = audit_restore_storage_contract(storage_artifact_handoff_fixture)
    restore_handoff = audit_restore_handoff_signoff_boundary(restore_handoff_evidence_rs)
    approval_boundary = audit_storage_approval_boundary(
        storage_migration_adr=storage_migration_adr,
        route_owner_approval_packet=route_owner_approval_packet,
    )
    acceptance = audit_acceptance_and_dependency_shape(
        acceptance_audit=acceptance_audit,
        restore_execution_effects_packet_audit=restore_execution_effects_packet_audit,
        same_effects_visibility_audit=same_effects_visibility_audit,
        no_dual_closeout_audit=no_dual_closeout_audit,
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    signoff_verdict = external_storage_signoff_verdict_gates(
        external_storage_signoff_summary
    )
    current_dependencies = current_signoff_dependency_rows(
        restore_execution_effects_packet_summary=restore_execution_effects_packet_summary,
        same_effects_visibility_packet_summary=same_effects_visibility_packet_summary,
        no_dual_closeout_observation_summary=no_dual_closeout_observation_summary,
    )
    readiness = restore_external_storage_signoff_readiness_gates(
        restore_external_storage_signoff_readiness_rs=(
            restore_external_storage_signoff_readiness_rs
        ),
        restore_external_storage_signoff_readiness_probe_rs=(
            restore_external_storage_signoff_readiness_probe_rs
        ),
    )
    partial_dependency_rows_ready = all(
        row["ready"] for row in current_dependencies.values()
    )

    stop_line = {
        "restore_storage_contract_signoff_gate_ready": all(restore_contract.values()),
        "restore_handoff_signoff_boundary_ready": all(restore_handoff.values()),
        "storage_approval_boundary_ready": all(approval_boundary.values()),
        "restore_signoff_dependency_chain_ready": all(acceptance.values()),
        "restore_external_storage_signoff_readiness_ready": readiness[
            "restore_external_storage_signoff_readiness_ready"
        ],
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_external_storage_signoff_truth_ready"] = all(stop_line.values())

    return {
        "files": {
            "storage_artifact_handoff_fixture": display_path(STORAGE_ARTIFACT_HANDOFF_FIXTURE),
            "restore_handoff_evidence_rs": display_path(RESTORE_HANDOFF_EVIDENCE_RS),
            "storage_migration_adr": display_path(STORAGE_MIGRATION_ADR),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "restore_after_effects_acceptance_audit": display_path(
                RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT
            ),
            "restore_execution_effects_packet_audit": display_path(
                RESTORE_EXECUTION_EFFECTS_PACKET_AUDIT
            ),
            "restore_same_effects_visibility_audit": display_path(
                RESTORE_SAME_EFFECTS_VISIBILITY_AUDIT
            ),
            "restore_no_dual_closeout_audit": display_path(RESTORE_NO_DUAL_CLOSEOUT_AUDIT),
            "restore_external_storage_signoff_verdict": display_path(
                RESTORE_EXTERNAL_STORAGE_SIGNOFF_VERDICT
            ),
            "restore_execution_effects_live_packet": display_path(
                RESTORE_EXECUTION_EFFECTS_LIVE_PACKET
            ),
            "restore_same_effects_visibility_packet": display_path(
                RESTORE_SAME_EFFECTS_VISIBILITY_PACKET
            ),
            "restore_no_dual_closeout_observation": display_path(
                RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION
            ),
            "restore_external_storage_signoff_readiness_rs": display_path(
                RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_RS
            ),
            "restore_external_storage_signoff_readiness_probe_rs": display_path(
                RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_PROBE_RS
            ),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "restore_contract": restore_contract,
            "restore_handoff": restore_handoff,
            "approval_boundary": approval_boundary,
            "acceptance_shape": acceptance,
            "signoff_verdict": signoff_verdict,
            "current_signoff_dependency_rows": current_dependencies,
            "restore_external_storage_signoff_readiness": readiness,
            "docs": docs,
        },
        "current_signoff_dependency_rows": current_dependencies,
        "restore_external_storage_signoff_readiness": readiness,
        "stop_line": stop_line,
        "restore_external_storage_signoff_gates": {
            "restore_external_storage_signoff_truth_ready": stop_line[
                "restore_external_storage_signoff_truth_ready"
            ],
            "restore_external_storage_signoff_readiness_ready": readiness[
                "restore_external_storage_signoff_readiness_ready"
            ],
            "external_storage_signoff_for_restore_transfer_shape_ready": stop_line[
                "restore_external_storage_signoff_truth_ready"
            ],
            # Default is
            # `"external_storage_signoff_for_restore_transfer_ready": False`;
            # a real approver verdict can flip sign-off only, not manifest flip
            # or storage handoff.
            "external_storage_signoff_for_restore_transfer_ready": signoff_verdict[
                "external_storage_signoff_for_restore_transfer_ready"
            ],
            "external_storage_signoff_verdict_ready": signoff_verdict[
                "external_storage_signoff_verdict_ready"
            ],
            "partial_restore_signoff_dependency_rows_ready": partial_dependency_rows_ready,
            "official_restore_worker_image_proof_ready": current_dependencies[
                "official_restore_worker_image_proof"
            ]["ready"],
            "rust_restore_execution_effects_packet_ready": current_dependencies[
                "rust_restore_execution_effects_packet"
            ]["ready"],
            "same_effects_python_rollback_visibility_ready": current_dependencies[
                "same_effects_python_rollback_visibility"
            ]["ready"],
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": current_dependencies[
                "no_dual_consumer_or_duplicate_closeout_after_rollback"
            ]["ready"],
            "route_owner_manifest_restore_storage_flip_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "required_signoff_fields": required_signoff_fields(),
        "non_claims": [
            "This audit defines the restore external storage sign-off proof shape only.",
            "Current ready dependency rows are partial prerequisites only, not external approver sign-off.",
            "It does not prove external approver sign-off.",
            "It does not prove a live restore execution effects packet.",
            "It does not prove same-effects Python rollback visibility.",
            "It does not prove no-dual-consumer or duplicate-closeout observation after rollback.",
            "It does not prove restore storage/artifact owner transfer.",
            "It does not prove rollback after Rust restore effects.",
            "It does not prove restore runtime handoff.",
            "It does not prove route-owner manifest storage flip.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
        "conclusion": (
            "Restore external storage sign-off proof shape is explicit: a future "
            "approver verdict must name the restore/upload extraction transfer boundary, "
            "accepted artifact classes, accepted upload effect paths, restore execution "
            "effects packet, same-effects Python rollback visibility packet, no-dual/"
            "duplicate-closeout observation, fallback/orphan observations, remaining "
            "preconditions, and the route-owner manifest flip reference. Current repo "
            "truth can bind current prerequisite rows and a real external verdict summary "
            "but keeps restore storage "
            "handoff, route-owner manifest flip, and Python retirement false until "
            "those later gates are separately accepted."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit restore external storage sign-off proof shape without claiming "
            "live approver sign-off or storage/artifact handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        storage_artifact_handoff_fixture=_read(STORAGE_ARTIFACT_HANDOFF_FIXTURE),
        restore_handoff_evidence_rs=_read(RESTORE_HANDOFF_EVIDENCE_RS),
        storage_migration_adr=_read(STORAGE_MIGRATION_ADR),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        acceptance_audit=_read(RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT),
        restore_execution_effects_packet_audit=_read(
            RESTORE_EXECUTION_EFFECTS_PACKET_AUDIT
        ),
        same_effects_visibility_audit=_read(RESTORE_SAME_EFFECTS_VISIBILITY_AUDIT),
        no_dual_closeout_audit=_read(RESTORE_NO_DUAL_CLOSEOUT_AUDIT),
        restore_external_storage_signoff_readiness_rs=_read(
            RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_RS
        ),
        restore_external_storage_signoff_readiness_probe_rs=_read(
            RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_PROBE_RS
        ),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        external_storage_signoff_summary=_read_json_if_exists(
            RESTORE_EXTERNAL_STORAGE_SIGNOFF_VERDICT
        ),
        restore_execution_effects_packet_summary=_read_json_if_exists(
            RESTORE_EXECUTION_EFFECTS_LIVE_PACKET
        ),
        same_effects_visibility_packet_summary=_read_json_if_exists(
            RESTORE_SAME_EFFECTS_VISIBILITY_PACKET
        ),
        no_dual_closeout_observation_summary=_read_json_if_exists(
            RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[restore-external-storage-signoff-truth] wrote {display_path(summary_path)}")
    print(
        json.dumps(
            summary["restore_external_storage_signoff_gates"],
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["stop_line"]["restore_external_storage_signoff_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
