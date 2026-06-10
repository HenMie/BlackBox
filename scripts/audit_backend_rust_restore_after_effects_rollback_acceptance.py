#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RESTORE_HANDOFF_EVIDENCE_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
RESTORE_WORKER_REPO_TARGET_RUNNER = (
    REPO_ROOT / "scripts/run_backend_rust_restore_worker_repo_target_probe.py"
)
RESTORE_ROLLBACK_POLICY_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_rollback_policy_truth.py"
)
RESTORE_STAGE_SWAP_PARITY_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_stage_swap_parity_truth.py"
)
RESTORE_CLOSEOUT_PARITY_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_closeout_plan_parity_truth.py"
)
RESTORE_WORKER_REPO_TARGET_TRUTH_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_worker_repo_target_probe_truth.py"
)
RESTORE_EXECUTION_EFFECTS_PACKET_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_execution_effects_packet_truth.py"
)
RESTORE_SAME_EFFECTS_ROLLBACK_VISIBILITY_AUDIT = (
    REPO_ROOT
    / "scripts/audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py"
)
RESTORE_NO_DUAL_CLOSEOUT_AFTER_ROLLBACK_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py"
)
RESTORE_EXTERNAL_STORAGE_SIGNOFF_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_external_storage_signoff_truth.py"
)
RESTORE_MANIFEST_STORAGE_FLIP_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_manifest_storage_flip_truth.py"
)
RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/restore_after_effects_acceptance_readiness.rs"
)
RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/restore_after_effects_acceptance_readiness_probe.rs"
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
RESTORE_EXTERNAL_STORAGE_SIGNOFF_VERDICT = (
    REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
)
RESTORE_MANIFEST_STORAGE_FLIP_PACKET = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

PROOF_SHAPE_AUDITS = [
    {
        "id": "official_restore_worker_image_proof",
        "audit_script": RESTORE_WORKER_REPO_TARGET_TRUTH_AUDIT,
        "test_file": REPO_ROOT
        / "backend/tests/docs/test_audit_backend_rust_restore_worker_repo_target_probe_truth.py",
        "truth_ready_key": "restore_worker_repo_target_probe_truth_ready",
        "shape_ready_key": "repo_target_runtime_shape_ready",
        "live_ready_key": "official_restore_worker_image_proof_ready",
        "required_source_terms": [
            "restore_worker_repo_target_probe_truth_ready",
            "official_restore_worker_image_proof_ready",
            "repo_target_build_ready",
            "repo_target_live_handoff_ready",
            "blocked before Docker build",
        ],
    },
    {
        "id": "rust_restore_execution_effects_packet",
        "audit_script": RESTORE_EXECUTION_EFFECTS_PACKET_AUDIT,
        "test_file": REPO_ROOT
        / "backend/tests/docs/test_audit_backend_rust_restore_execution_effects_packet_truth.py",
        "truth_ready_key": "restore_execution_effects_packet_truth_ready",
        "shape_ready_key": "rust_restore_execution_effects_packet_shape_ready",
        "live_ready_key": "rust_restore_execution_effects_packet_ready",
        "required_source_terms": [
            "user_id",
            "job_id",
            "filename",
            "staged_upload_files",
            "replaced_existing_uploads",
            "queued_rebuild_jobs",
            "closeout_result",
            "closeout_error_message",
        ],
    },
    {
        "id": "same_effects_python_rollback_visibility",
        "audit_script": RESTORE_SAME_EFFECTS_ROLLBACK_VISIBILITY_AUDIT,
        "test_file": REPO_ROOT
        / "backend/tests/docs/test_audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py",
        "truth_ready_key": "restore_same_effects_python_rollback_visibility_truth_ready",
        "shape_ready_key": "same_effects_python_rollback_visibility_shape_ready",
        "live_ready_key": "same_effects_python_rollback_visibility_ready",
        "required_source_terms": [
            "rust_restore_execution_effects_packet_ready",
            "python_visible_upload_paths",
            "fallback_reextraction_observed",
            "orphan_upload_paths_observed",
            "without fallback re-extraction or orphaned upload paths",
        ],
    },
    {
        "id": "no_dual_consumer_or_duplicate_closeout_after_rollback",
        "audit_script": RESTORE_NO_DUAL_CLOSEOUT_AFTER_ROLLBACK_AUDIT,
        "test_file": REPO_ROOT
        / "backend/tests/docs/test_audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py",
        "truth_ready_key": "restore_no_dual_closeout_after_rollback_truth_ready",
        "shape_ready_key": "no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready",
        "live_ready_key": "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
        "required_source_terms": [
            "same_effects_visibility_packet_ref",
            "python_visible_upload_paths",
            "async_job_closeout_writer",
            "async_job_closeout_count",
        ],
    },
    {
        "id": "external_storage_signoff_for_restore_transfer",
        "audit_script": RESTORE_EXTERNAL_STORAGE_SIGNOFF_AUDIT,
        "test_file": REPO_ROOT
        / "backend/tests/docs/test_audit_backend_rust_restore_external_storage_signoff_truth.py",
        "truth_ready_key": "restore_external_storage_signoff_truth_ready",
        "shape_ready_key": "external_storage_signoff_for_restore_transfer_shape_ready",
        "live_ready_key": "external_storage_signoff_for_restore_transfer_ready",
        "required_source_terms": [
            "restore_signoff_dependency_chain_ready",
            "restore_execution_effects_packet_ref",
            "same_effects_visibility_packet_ref",
            "no_dual_closeout_observation_ref",
            "accepted_upload_effect_paths",
            "fallback_reextraction_observed",
            "orphan_upload_paths_observed",
        ],
    },
    {
        "id": "route_owner_manifest_restore_storage_flip",
        "audit_script": RESTORE_MANIFEST_STORAGE_FLIP_AUDIT,
        "test_file": REPO_ROOT
        / "backend/tests/docs/test_audit_backend_rust_restore_manifest_storage_flip_truth.py",
        "truth_ready_key": "restore_manifest_storage_flip_truth_ready",
        "shape_ready_key": "route_owner_manifest_restore_storage_flip_shape_ready",
        "live_ready_key": "route_owner_manifest_restore_storage_flip_ready",
        "required_source_terms": [
            "restore_execution_effects_packet_ref",
            "same_effects_visibility_packet_ref",
            "no_dual_closeout_observation_ref",
            "accepted_upload_effect_paths",
            "fallback_reextraction_observed",
            "orphan_upload_paths_observed",
        ],
    },
]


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
        / f"backend-rust-restore-after-effects-rollback-acceptance-{now_utc_compact()}"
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


def audit_restore_handoff_evaluator(restore_handoff_evidence_rs: str) -> dict[str, bool]:
    source = _normalize(restore_handoff_evidence_rs)
    return {
        "restore_handoff_evaluator_requires_after_effects_and_upload_owner_evidence": _has_all(
            source,
            "uploads_extraction_owner_transfer_evidence",
            "rollback_after_rust_restore_effects_evidence",
            "external_storage_signoff_evidence",
            "route_owner_manifest_storage_flip_evidence",
            "uploads extraction owner transfer evidence is missing",
            "rollback after Rust restore effects evidence is missing",
            "external storage sign-off verdict is missing",
            "route-owner manifest storage flip evidence is missing",
        ),
        "restore_handoff_stop_line_keeps_restore_artifact_below_owner_transfer": _has_all(
            source,
            "Restore handoff evidence is Phase 3 decision evidence only",
            "does not stop Python workers",
            "does not stop Python workers, drain queues, run restore/import, mutate uploads",
            "complete storage/artifact handoff, broaden /api, or retire Python",
        ),
    }


def audit_prerequisite_proof_surfaces(
    *,
    restore_worker_repo_target_runner: str,
    restore_rollback_policy_audit: str,
    restore_stage_swap_parity_audit: str,
    restore_closeout_parity_audit: str,
) -> dict[str, bool]:
    runner = _normalize(restore_worker_repo_target_runner)
    rollback = _normalize(restore_rollback_policy_audit)
    stage_swap = _normalize(restore_stage_swap_parity_audit)
    closeout = _normalize(restore_closeout_parity_audit)
    return {
        "repo_target_runner_can_close_official_restore_worker_image_proof_only": _has_all(
            runner,
            "official_restore_worker_image_proof_ready",
            "repo_target_build_ready",
            "repo_target_live_probe_ready",
            "restore_runtime_handoff_ready",
            '"It does not execute restore/import work."',
            '"It does not prove rollback after Rust restore effects."',
        ),
        "rollback_policy_audit_preserves_effect_inputs_for_future_drill": _has_all(
            rollback,
            "restore_after_effects_input_evidence_ready",
            "rollback_after_rust_restore_effects_ready",
            "restore_execute_response_carries_upload_effect_inputs_for_later_rollback",
            "the restore execute response and closeout path preserve upload-stage effect",
            "live rollback-after-Rust-effects evidence",
        ),
        "stage_swap_audit_keeps_upload_transfer_false_until_live_handoff": _has_all(
            stage_swap,
            "stage_and_swap_parity_plan_ready",
            "stage_and_swap_parity_ready",
            "uploads_extraction_owner_transfer_ready",
            "live uploads extraction owner transfer",
        ),
        "closeout_audit_keeps_status_closeout_false_until_live_handoff": _has_all(
            closeout,
            "restore_status_closeout_parity_plan_ready",
            "restore_status_closeout_parity_ready",
            "not live restore/import status closeout handoff",
        ),
    }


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


def _current_evidence_row(
    *,
    ready: bool,
    evidence_ref: Path,
    ready_key: str,
    evidence_scope: str,
    status_reason: str,
) -> dict[str, Any]:
    return {
        "status": "ready" if ready else "missing",
        "ready": ready,
        "ready_key": ready_key,
        "evidence_ref": display_path(evidence_ref),
        "evidence_scope": evidence_scope,
        "status_reason": status_reason,
    }


def current_proof_evidence(
    *,
    restore_execution_effects_packet_summary: dict[str, Any] | None = None,
    same_effects_visibility_packet_summary: dict[str, Any] | None = None,
    no_dual_closeout_observation_summary: dict[str, Any] | None = None,
    external_storage_signoff_summary: dict[str, Any] | None = None,
    restore_manifest_storage_flip_summary: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    common_nonclaims = (
        "It does not prove rollback after Rust restore effects.",
        "It does not prove uploads extraction owner transfer.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove Python retirement.",
    )
    no_dual_nonclaims = (
        "It does not prove rollback after Rust restore effects.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove Python retirement.",
    )
    signoff_nonclaims = (
        "It does not prove route-owner manifest storage flip.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove Python retirement.",
    )
    manifest_nonclaims = (
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove Python retirement.",
    )
    return {
        "official_restore_worker_image_proof": _current_evidence_row(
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
            status_reason=(
                "ready only when the current execution packet preserves non-claims "
                "and sets official_restore_worker_image_proof_ready=true"
            ),
        ),
        "rust_restore_execution_effects_packet": _current_evidence_row(
            ready=_summary_gate_ready(
                restore_execution_effects_packet_summary,
                "rust_restore_execution_effects_packet_ready",
                required_nonclaims=common_nonclaims,
            ),
            evidence_ref=RESTORE_EXECUTION_EFFECTS_LIVE_PACKET,
            ready_key="rust_restore_execution_effects_packet_ready",
            evidence_scope="current Rust restore execution-effects packet only",
            status_reason=(
                "ready only when the current execution packet preserves non-claims "
                "and sets rust_restore_execution_effects_packet_ready=true"
            ),
        ),
        "same_effects_python_rollback_visibility": _current_evidence_row(
            ready=_summary_gate_ready(
                same_effects_visibility_packet_summary,
                "same_effects_python_rollback_visibility_ready",
                required_nonclaims=common_nonclaims,
            ),
            evidence_ref=RESTORE_SAME_EFFECTS_VISIBILITY_PACKET,
            ready_key="same_effects_python_rollback_visibility_ready",
            evidence_scope="current same-effects Python rollback visibility packet only",
            status_reason=(
                "ready only when the current visibility packet preserves non-claims "
                "and sets same_effects_python_rollback_visibility_ready=true"
            ),
        ),
        "no_dual_consumer_or_duplicate_closeout_after_rollback": _current_evidence_row(
            ready=_summary_gate_ready(
                no_dual_closeout_observation_summary,
                "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
                required_nonclaims=no_dual_nonclaims,
            ),
            evidence_ref=RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION,
            ready_key="no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
            evidence_scope="current no-dual / duplicate-closeout observation only",
            status_reason=(
                "ready only when the current no-dual observation preserves non-claims "
                "and sets no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true"
            ),
        ),
        "external_storage_signoff_for_restore_transfer": _current_evidence_row(
            ready=_summary_gate_ready(
                external_storage_signoff_summary,
                "external_storage_signoff_for_restore_transfer_ready",
                required_nonclaims=signoff_nonclaims,
            ),
            evidence_ref=RESTORE_EXTERNAL_STORAGE_SIGNOFF_VERDICT,
            ready_key="external_storage_signoff_for_restore_transfer_ready",
            evidence_scope="external storage approver sign-off verdict",
            status_reason=(
                "missing until an external sign-off verdict preserves non-claims "
                "and sets external_storage_signoff_for_restore_transfer_ready=true"
            ),
        ),
        "route_owner_manifest_restore_storage_flip": _current_evidence_row(
            ready=_summary_gate_ready(
                restore_manifest_storage_flip_summary,
                "route_owner_manifest_restore_storage_flip_ready",
                required_nonclaims=manifest_nonclaims,
            ),
            evidence_ref=RESTORE_MANIFEST_STORAGE_FLIP_PACKET,
            ready_key="route_owner_manifest_restore_storage_flip_ready",
            evidence_scope="accepted route-owner manifest storage-owner flip",
            status_reason=(
                "missing until an accepted manifest flip preserves non-claims and "
                "sets route_owner_manifest_restore_storage_flip_ready=true"
            ),
        ),
    }


def required_proof_shape(
    current_evidence: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    proof_shape = [
        {
            "id": "official_restore_worker_image_proof",
            "status_kind": "live_evidence",
            "proof_shape_audit_status": "indexed",
            "evidence": "run_backend_rust_restore_worker_repo_target_probe.py must pass build, stack selection, compose start, and live restore-worker probe with official_restore_worker_image_proof_ready=true",
        },
        {
            "id": "rust_restore_execution_effects_packet",
            "status": "missing",
            "status_kind": "live_evidence",
            "proof_shape_audit_status": "indexed",
            "evidence": "same live Rust restore execution must record user_id, job_id, archive filename, staged_upload_files, replaced_existing_uploads, queued rebuild jobs, and closeout result/error payload",
        },
        {
            "id": "same_effects_python_rollback_visibility",
            "status": "missing",
            "status_kind": "live_evidence",
            "proof_shape_audit_status": "indexed",
            "evidence": "after route-specific rollback to Python, the same Rust-affected restore artifacts/uploads must remain visible without fallback re-extraction or orphaned upload paths",
        },
        {
            "id": "no_dual_consumer_or_duplicate_closeout_after_rollback",
            "status": "missing",
            "status_kind": "live_evidence",
            "proof_shape_audit_status": "indexed",
            "evidence": "queue drain/no-dual-consumer observation must stay true through rollback, and AsyncJob closeout must not be duplicated by Python and Rust",
        },
        {
            "id": "external_storage_signoff_for_restore_transfer",
            "status": "missing",
            "status_kind": "live_evidence",
            "proof_shape_audit_status": "indexed",
            "evidence": "storage approver must sign off restore/upload extraction transfer scope after the live rollback-after-effects drill",
        },
        {
            "id": "route_owner_manifest_restore_storage_flip",
            "status": "missing",
            "status_kind": "live_evidence",
            "proof_shape_audit_status": "indexed",
            "evidence": "route-owner manifest must flip restore storage/artifact owner from Python to Rust only after the evidence above is accepted",
        },
    ]
    current_evidence = current_evidence or {}
    for item in proof_shape:
        evidence = current_evidence.get(item["id"], {})
        item["status"] = evidence.get("status", "missing")
        item["ready_key"] = evidence.get("ready_key")
        item["current_evidence_ref"] = evidence.get("evidence_ref")
        item["evidence_scope"] = evidence.get("evidence_scope")
        item["status_reason"] = evidence.get("status_reason")
    return proof_shape


def audit_proof_shape_audit_coverage(
    current_evidence: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    coverage: list[dict[str, Any]] = []
    current_evidence = current_evidence or {}
    for item in PROOF_SHAPE_AUDITS:
        audit_script = item["audit_script"]
        test_file = item["test_file"]
        required_source_terms = item.get("required_source_terms", [])
        audit_source = _normalize(_read(audit_script)) if audit_script.exists() else ""
        test_source = _normalize(_read(test_file)) if test_file.exists() else ""
        live_evidence = current_evidence.get(item["id"], {})
        coverage.append(
            {
                "id": item["id"],
                "audit_script": display_path(audit_script),
                "test_file": display_path(test_file),
                "audit_script_exists": audit_script.exists(),
                "test_file_exists": test_file.exists(),
                "audit_indexes_required_id": item["id"] in audit_source,
                "audit_indexes_truth_ready_key": item["truth_ready_key"] in audit_source,
                "audit_indexes_shape_ready_key": item["shape_ready_key"] in audit_source,
                "required_source_terms": required_source_terms,
                "audit_indexes_required_dependency_terms": all(
                    term in audit_source for term in required_source_terms
                ),
                "audit_indexes_live_ready_false": (
                    item["live_ready_key"] in audit_source
                    and (
                        f'"{item["live_ready_key"]}": False' in audit_source
                        or f'"{item["live_ready_key"]}_ready": false' in audit_source
                        or f"`{item['live_ready_key']}=false`" in audit_source
                        or f"`{item['live_ready_key']}`" in audit_source
                    )
                ),
                "test_indexes_truth_ready_key": item["truth_ready_key"] in test_source,
                "proof_shape_audit_indexed": False,
                "live_evidence_ready": live_evidence.get("ready") is True,
                "live_evidence_ref": live_evidence.get("evidence_ref"),
                "live_evidence_scope": live_evidence.get("evidence_scope"),
            }
        )

    for row in coverage:
        row["proof_shape_audit_indexed"] = all(
            row[key]
            for key in (
                "audit_script_exists",
                "test_file_exists",
                "audit_indexes_required_id",
                "audit_indexes_truth_ready_key",
                "audit_indexes_shape_ready_key",
                "audit_indexes_required_dependency_terms",
                "audit_indexes_live_ready_false",
                "test_indexes_truth_ready_key",
            )
        )
    return coverage


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(verification_evidence, "## Restore after-effects rollback acceptance proof shape")
    )
    command = (
        "python3 scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py "
        "--artifacts-dir .omx/artifacts/restore-after-effects-rollback-acceptance-shape"
    )
    return {
        "readme_indexes_restore_after_effects_acceptance_shape_without_claim": _has_all(
            readme_section,
            "audit_backend_rust_restore_after_effects_rollback_acceptance.py",
            "restore after-effects rollback acceptance proof shape",
            "official_restore_worker_image_proof",
            "rust_restore_execution_effects_packet",
            "same_effects_python_rollback_visibility",
            "Current packets can mark narrow prerequisite rows ready",
            "external_storage_signoff_for_restore_transfer",
            "route_owner_manifest_restore_storage_flip",
            "rollback_after_rust_restore_effects_ready=false",
            "uploads_extraction_owner_transfer_ready=false",
            "proof-shape audit scripts/tests are indexed",
            "required dependency terms",
            "not restore runtime handoff",
            "not storage/artifact ownership handoff",
        ),
        "verification_indexes_restore_after_effects_command_and_missing_items": _has_all(
            evidence_section,
            command,
            "restore_after_effects_rollback_acceptance_shape_ready=true",
            "official_restore_worker_image_proof_ready=true",
            "rust_restore_execution_effects_packet_ready=true",
            "same_effects_python_rollback_visibility_ready=true",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true",
            "external_storage_signoff_for_restore_transfer_ready=false",
            "route_owner_manifest_restore_storage_flip_ready=false",
            "rollback_after_rust_restore_effects_ready=false",
            "uploads_extraction_owner_transfer_ready=false",
            "proof_shape_audit_coverage_ready=true",
            "proof-shape audit coverage is indexed",
            "required dependency terms",
            "partial prerequisites only",
            "does **not** prove rollback after Rust restore effects",
            "does **not** prove uploads extraction owner transfer",
            "does **not** prove storage/artifact ownership handoff",
        ),
    }


def restore_after_effects_acceptance_readiness_gates(
    *,
    restore_after_effects_acceptance_readiness_rs: str,
    restore_after_effects_acceptance_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(restore_after_effects_acceptance_readiness_rs)
    probe_source = _normalize(restore_after_effects_acceptance_readiness_probe_rs)

    proof_row_shape_ready = _has_all(
        readiness_source,
        "RestoreAfterEffectsAcceptanceProofRow",
        "RestoreAfterEffectsAcceptanceReadinessMaterializeRequest",
        "RestoreAfterEffectsAcceptanceReadinessSummary",
        "RestoreAfterEffectsAcceptanceProofChecks",
        "RestoreAfterEffectsAcceptanceStopLine",
        "required_proof_rows",
        "missing_proof_rows",
        "proof_shape_audit_coverage_ready",
    )
    required_rows_ready = _has_all(
        readiness_source,
        "official_restore_worker_image_proof",
        "rust_restore_execution_effects_packet",
        "same_effects_python_rollback_visibility",
        "no_dual_consumer_or_duplicate_closeout_after_rollback",
        "external_storage_signoff_for_restore_transfer",
        "route_owner_manifest_restore_storage_flip",
        "current_prerequisite_rows_ready",
        "required_acceptance_rows_ready",
        "has_material_evidence(&row.evidence_ref)",
        "has_material_evidence(&row.evidence_scope)",
        "ready_rows_reject_separator_only_refs_without_acceptance_or_handoff_claims",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "rollback_after_rust_restore_effects_ready: false",
        "uploads_extraction_owner_transfer_ready: false",
        "restore_runtime_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Restore after-effects rollback acceptance readiness is Rust materialized proof-shape evidence only",
        "It does not prove rollback after Rust restore effects.",
        "It does not prove uploads extraction owner transfer.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
        "Current ready rows are partial prerequisites only, not final restore after-effects acceptance.",
    )
    probe_ready = _has_all(
        probe_source,
        "restore_after_effects_acceptance_readiness_probe",
        "--sample-all-rows-ready",
        "--no-proof-shape-audit-coverage",
        "sample_all_rows_ready_stays_below_live_handoff_and_retirement",
        "compact_probe_json_round_trips_and_preserves_false_handoff_gates",
        "restore_after_effects_acceptance_readiness",
        "rollback_after_rust_restore_effects_ready",
        "uploads_extraction_owner_transfer_ready",
        "storage_artifact_handoff_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        proof_row_shape_ready
        and required_rows_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "restore_after_effects_acceptance_readiness_ready": readiness_ready,
        "proof_row_shape_ready": proof_row_shape_ready,
        "required_rows_ready": required_rows_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_RS),
        "probe_ref": display_path(
            RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_PROBE_RS
        ),
        "rollback_after_rust_restore_effects_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore after-effects acceptance readiness is Rust proof-shape "
            "evidence only; it does not prove rollback after Rust restore "
            "effects, uploads extraction owner transfer, restore runtime handoff, "
            "storage/artifact handoff, broad /api, or Python retirement."
        ),
    }


def build_summary(
    *,
    restore_handoff_evidence_rs: str,
    restore_worker_repo_target_runner: str,
    restore_rollback_policy_audit: str,
    restore_stage_swap_parity_audit: str,
    restore_closeout_parity_audit: str,
    restore_after_effects_acceptance_readiness_rs: str,
    restore_after_effects_acceptance_readiness_probe_rs: str,
    backend_rust_readme: str,
    verification_evidence: str,
    restore_execution_effects_packet_summary: dict[str, Any] | None = None,
    same_effects_visibility_packet_summary: dict[str, Any] | None = None,
    no_dual_closeout_observation_summary: dict[str, Any] | None = None,
    external_storage_signoff_summary: dict[str, Any] | None = None,
    restore_manifest_storage_flip_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    evaluator = audit_restore_handoff_evaluator(restore_handoff_evidence_rs)
    prerequisites = audit_prerequisite_proof_surfaces(
        restore_worker_repo_target_runner=restore_worker_repo_target_runner,
        restore_rollback_policy_audit=restore_rollback_policy_audit,
        restore_stage_swap_parity_audit=restore_stage_swap_parity_audit,
        restore_closeout_parity_audit=restore_closeout_parity_audit,
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    current_evidence = current_proof_evidence(
        restore_execution_effects_packet_summary=restore_execution_effects_packet_summary,
        same_effects_visibility_packet_summary=same_effects_visibility_packet_summary,
        no_dual_closeout_observation_summary=no_dual_closeout_observation_summary,
        external_storage_signoff_summary=external_storage_signoff_summary,
        restore_manifest_storage_flip_summary=restore_manifest_storage_flip_summary,
    )
    proof_shape = required_proof_shape(current_evidence)
    proof_shape_coverage = audit_proof_shape_audit_coverage(current_evidence)
    readiness = restore_after_effects_acceptance_readiness_gates(
        restore_after_effects_acceptance_readiness_rs=(
            restore_after_effects_acceptance_readiness_rs
        ),
        restore_after_effects_acceptance_readiness_probe_rs=(
            restore_after_effects_acceptance_readiness_probe_rs
        ),
    )

    stop_line = {
        "restore_handoff_evaluator_requires_after_effects_acceptance": all(
            evaluator.values()
        ),
        "restore_prerequisite_proof_surfaces_ready": all(prerequisites.values()),
        "restore_after_effects_required_proof_shape_ready": all(
            item["status"] in {"ready", "missing"} for item in proof_shape
        ),
        "restore_after_effects_proof_shape_audit_coverage_ready": all(
            row["proof_shape_audit_indexed"] for row in proof_shape_coverage
        ),
        "restore_after_effects_acceptance_readiness_ready": readiness[
            "restore_after_effects_acceptance_readiness_ready"
        ],
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_after_effects_rollback_acceptance_shape_ready"] = all(
        stop_line.values()
    )

    return {
        "files": {
            "restore_handoff_evidence": display_path(RESTORE_HANDOFF_EVIDENCE_RS),
            "restore_worker_repo_target_runner": display_path(
                RESTORE_WORKER_REPO_TARGET_RUNNER
            ),
            "restore_rollback_policy_audit": display_path(RESTORE_ROLLBACK_POLICY_AUDIT),
            "restore_stage_swap_parity_audit": display_path(
                RESTORE_STAGE_SWAP_PARITY_AUDIT
            ),
            "restore_closeout_parity_audit": display_path(RESTORE_CLOSEOUT_PARITY_AUDIT),
            "restore_worker_repo_target_truth_audit": display_path(
                RESTORE_WORKER_REPO_TARGET_TRUTH_AUDIT
            ),
            "restore_execution_effects_packet_audit": display_path(
                RESTORE_EXECUTION_EFFECTS_PACKET_AUDIT
            ),
            "restore_same_effects_rollback_visibility_audit": display_path(
                RESTORE_SAME_EFFECTS_ROLLBACK_VISIBILITY_AUDIT
            ),
            "restore_no_dual_closeout_after_rollback_audit": display_path(
                RESTORE_NO_DUAL_CLOSEOUT_AFTER_ROLLBACK_AUDIT
            ),
            "restore_external_storage_signoff_audit": display_path(
                RESTORE_EXTERNAL_STORAGE_SIGNOFF_AUDIT
            ),
            "restore_manifest_storage_flip_audit": display_path(
                RESTORE_MANIFEST_STORAGE_FLIP_AUDIT
            ),
            "restore_after_effects_acceptance_readiness_rs": display_path(
                RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_RS
            ),
            "restore_after_effects_acceptance_readiness_probe_rs": display_path(
                RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_PROBE_RS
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
            "restore_external_storage_signoff_verdict": display_path(
                RESTORE_EXTERNAL_STORAGE_SIGNOFF_VERDICT
            ),
            "restore_manifest_storage_flip_packet": display_path(
                RESTORE_MANIFEST_STORAGE_FLIP_PACKET
            ),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "restore_handoff_evaluator": evaluator,
            "prerequisite_proof_surfaces": prerequisites,
            "proof_shape_audit_coverage": proof_shape_coverage,
            "restore_after_effects_acceptance_readiness": readiness,
            "docs": docs,
        },
        "restore_after_effects_acceptance_readiness": readiness,
        "current_proof_evidence": current_evidence,
        "required_proof_shape": proof_shape,
        "stop_line": stop_line,
        "restore_after_effects_gates": {
            "restore_after_effects_rollback_acceptance_shape_ready": stop_line[
                "restore_after_effects_rollback_acceptance_shape_ready"
            ],
            "proof_shape_audit_coverage_ready": stop_line[
                "restore_after_effects_proof_shape_audit_coverage_ready"
            ],
            "official_restore_worker_image_proof_ready": current_evidence[
                "official_restore_worker_image_proof"
            ]["ready"],
            "rust_restore_execution_effects_packet_ready": current_evidence[
                "rust_restore_execution_effects_packet"
            ]["ready"],
            "same_effects_python_rollback_visibility_ready": current_evidence[
                "same_effects_python_rollback_visibility"
            ]["ready"],
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": current_evidence[
                "no_dual_consumer_or_duplicate_closeout_after_rollback"
            ]["ready"],
            "external_storage_signoff_for_restore_transfer_ready": current_evidence[
                "external_storage_signoff_for_restore_transfer"
            ]["ready"],
            "route_owner_manifest_restore_storage_flip_ready": current_evidence[
                "route_owner_manifest_restore_storage_flip"
            ]["ready"],
            "rollback_after_rust_restore_effects_ready": False,
            "uploads_extraction_owner_transfer_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": [
            "This audit defines the accepted restore after-effects proof shape only.",
            "It indexes the required proof-shape audits/tests and dependency terms and can mark narrow current evidence rows ready.",
            "Rust restore after-effects acceptance readiness is proof-shape evidence only.",
            "Current ready rows are partial prerequisites only, not final restore after-effects acceptance.",
            "It does not prove rollback after Rust restore effects.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Python retirement.",
        ],
        "conclusion": (
            "Restore after-effects rollback acceptance shape is explicit: future owner "
            "transfer must combine official restore-worker image proof, same live Rust "
            "restore effects, Python rollback visibility for those same effects, no "
            "dual-consumer/duplicate-closeout observation, external storage sign-off, "
            "and route-owner manifest storage flip. Current repo truth defines this "
            "proof shape and indexes the matching proof-shape audits; "
            "coverage now also requires those audits to carry the dependency terms "
            "needed to bind execution effects, rollback visibility, sign-off, and manifest flip; "
            "Rust restore after-effects acceptance readiness is bound as proof-shape evidence only; "
            "current packets can close partial prerequisite rows only; "
            "rollback-after-effects, uploads extraction owner transfer, "
            "storage/artifact handoff, broad /api, and Python retirement remain false."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit the restore after-effects rollback acceptance proof shape without "
            "claiming live rollback, upload extraction owner transfer, or storage handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        restore_handoff_evidence_rs=_read(RESTORE_HANDOFF_EVIDENCE_RS),
        restore_worker_repo_target_runner=_read(RESTORE_WORKER_REPO_TARGET_RUNNER),
        restore_rollback_policy_audit=_read(RESTORE_ROLLBACK_POLICY_AUDIT),
        restore_stage_swap_parity_audit=_read(RESTORE_STAGE_SWAP_PARITY_AUDIT),
        restore_closeout_parity_audit=_read(RESTORE_CLOSEOUT_PARITY_AUDIT),
        restore_after_effects_acceptance_readiness_rs=_read(
            RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_RS
        ),
        restore_after_effects_acceptance_readiness_probe_rs=_read(
            RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_PROBE_RS
        ),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        restore_execution_effects_packet_summary=_read_json_if_exists(
            RESTORE_EXECUTION_EFFECTS_LIVE_PACKET
        ),
        same_effects_visibility_packet_summary=_read_json_if_exists(
            RESTORE_SAME_EFFECTS_VISIBILITY_PACKET
        ),
        no_dual_closeout_observation_summary=_read_json_if_exists(
            RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION
        ),
        external_storage_signoff_summary=_read_json_if_exists(
            RESTORE_EXTERNAL_STORAGE_SIGNOFF_VERDICT
        ),
        restore_manifest_storage_flip_summary=_read_json_if_exists(
            RESTORE_MANIFEST_STORAGE_FLIP_PACKET
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[restore-after-effects-rollback-acceptance] wrote {display_path(summary_path)}")
    print(json.dumps(summary["restore_after_effects_gates"], indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["restore_after_effects_rollback_acceptance_shape_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
