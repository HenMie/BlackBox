#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
STORAGE_HANDOFF_CONTRACTS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs"
)
STORAGE_HANDOFF_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
)
STORAGE_HANDOFF_CURRENT_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
)
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE_E_PLAN = REPO_ROOT / ".omx/plans/phase-e-storage-artifact-handoff-20260411.md"
PHASE_E_EXECUTION_BOARD = (
    REPO_ROOT
    / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
STORAGE_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
)
CLEANUP_MISSING_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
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

EXPECTED_DOMAINS = [
    "export_artifact",
    "backup_artifact",
    "restore_artifact",
    "upload_media_generated_image",
    "cleanup_authority",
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
        / f"backend-rust-storage-artifact-handoff-matrix-truth-{now_utc_compact()}"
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


def _read_optional(path: Path) -> str:
    if path.exists():
        return path.read_text()
    return f"[missing optional legacy plan: {display_path(path)}]"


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


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    try:
        start = lines.index(heading)
    except ValueError:
        return []
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    if table_start >= len(lines):
        return []
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def _fixture_rows(fixture_json: str) -> list[dict[str, Any]]:
    return json.loads(fixture_json)["contracts"]


def _rows_by_domain(fixture_json: str) -> dict[str, dict[str, Any]]:
    return {row["domain"]: row for row in _fixture_rows(fixture_json)}


def audit_contract_catalog(source: str, fixture_json: str) -> dict[str, bool]:
    rows = _fixture_rows(fixture_json)
    by_domain = _rows_by_domain(fixture_json)
    export = by_domain.get("export_artifact", {})
    backup = by_domain.get("backup_artifact", {})
    restore = by_domain.get("restore_artifact", {})
    media = by_domain.get("upload_media_generated_image", {})
    cleanup = by_domain.get("cleanup_authority", {})
    serialized = json.dumps(rows, sort_keys=True)

    return {
        "has_expected_handoff_domains": [row["domain"] for row in rows]
        == EXPECTED_DOMAINS,
        "source_exports_handoff_payload": _has_all(
            source,
            "pub struct StorageArtifactHandoffContract",
            "pub struct StorageArtifactHandoffContracts",
            "pub fn storage_artifact_handoff_contracts() -> StorageArtifactHandoffContracts",
            "required_missing_gates",
            "narrow_acceptance_closed",
            "handoff_ready",
        ),
        "all_domains_remain_handoff_blocked": all(
            row["handoff_ready"] is False for row in rows
        ),
        "export_backup_are_narrow_acceptance_not_handoff": all(
            row.get("narrow_acceptance_closed") is True
            and "storage/artifact owner remains Python" in row.get("current_owner", "")
            and "external_storage_signoff_verdict"
            in row.get("required_missing_gates", [])
            and "route_owner_manifest_storage_flip"
            in row.get("required_missing_gates", [])
            and row.get("handoff_ready") is False
            for row in [export, backup]
        ),
        "restore_keeps_executor_import_uploads_stop_lines": _has_all(
            json.dumps(restore, sort_keys=True),
            "restore_executor_live_handoff_evidence",
            "python_old_restore_consumer_shutdown_proof",
            "queue_drain_no_dual_consumer_observation",
            "stage_and_swap_parity",
            "import_restore_closeout_handoff",
            "uploads_extraction_owner_transfer",
            "rollback_after_rust_restore_effects",
            "restore_user_task",
            "uploads extraction",
            "rollback/reference paths only",
            "storage/artifact rollback remain below storage handoff",
        ),
        "media_keeps_public_route_and_generated_image_stop_lines": _has_all(
            json.dumps(media, sort_keys=True),
            "Rust public media route ownership for list/upload/file-serving/delete",
            "generated_image_runtime_owner_transfer",
            "generated-image rollback visibility prepare evidence",
            "generated_image_storage_handoff",
            "rollback_visibility_after_media_handoff",
            "generated-image runtime/storage side effects remain rollback/reference paths only",
        ),
        "cleanup_keeps_missing_primitives_and_signoff_stop_lines": _has_all(
            json.dumps(cleanup, sort_keys=True),
            "retention preview route",
            "candidate-write-gated retention-execute route for scoped backup/export deletion",
            "restore staging",
            "generated-image retention candidates",
            "new_owner_writes_every_artifact_class",
            "old_owner_stops_creating_new_artifacts",
            "old_cleanup_path_disabled",
            "rollback_discoverability_after_real_handoff",
            "external_storage_signoff_verdict",
            "cleanup-handoff proof runner is unsupported",
        ),
        "fixture_never_claims_phase_e_completion": _has_all(
            serialized,
            "storage/artifact owner remains Python",
            "handoff_ready",
        )
        and "Phase E complete" not in serialized
        and '"handoff_ready": true' not in serialized,
    }


def audit_rust_parity_surface(app_rs: str, lib_rs: str) -> dict[str, bool]:
    return {
        "lib_exports_storage_artifact_handoff_contracts": _has_all(
            lib_rs,
            "pub mod storage_artifact_handoff_contracts;",
            "StorageArtifactHandoffContract",
            "StorageArtifactHandoffContracts",
            "storage_artifact_handoff_contracts",
        ),
        "parity_payload_exposes_storage_artifact_handoff_contracts": _has_all(
            app_rs,
            "pub storage_artifact_handoff_contracts: StorageArtifactHandoffContracts",
            "storage_artifact_handoff_contracts: storage_artifact_handoff_contracts()",
            "parity_contracts_payload_reports_storage_artifact_handoff_boundaries",
            "storage_artifact_handoff_contracts",
        ),
        "api_shell_json_payload_keeps_handoff_blocked": _has_all(
            app_rs,
            'storage_export["handoff_ready"]',
            'storage_cleanup["required_missing_gates"]',
            "old_cleanup_path_disabled",
        ),
    }


def audit_storage_truth_documents(
    phase5_blockers: str,
    route_owner_manifest: str,
    phase_e_plan: str,
    phase_e_execution_board: str,
    storage_blocker_audit: str,
    cleanup_missing_audit: str,
) -> dict[str, bool]:
    phase5_normalized = _normalize(phase5_blockers)
    manifest_normalized = _normalize(route_owner_manifest)
    phase_e_truth = _normalize(f"{phase_e_plan}\n{phase_e_execution_board}")
    storage_rows = _table_rows(route_owner_manifest, "## Domain manifest v0")
    manifest_storage_rows = [
        row
        for row in storage_rows
        if any(
            token in row.get("Route prefix / domain", "")
            for token in ["/api/v1/data", "/api/v1/media"]
        )
    ]
    return {
        "phase5_keeps_storage_artifact_blocker_open": _has_all(
            phase5_normalized,
            "Storage / artifact ownership still remains Python",
            "Python still owns discoverability, archive layout, restore safety, cleanup, generated-image runtime/storage side effects, and broad storage/artifact authority for storage-backed artifacts",
            "helper materializers",
            "do not equal owner transfer",
            "exact import trigger routing plus Rust public media list/upload/file-serving/delete routing are route-scoped Rust exceptions only",
            "scripts/audit_backend_rust_storage_artifact_blocker_truth.py",
            "scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py",
        ),
        "manifest_keeps_storage_and_rollback_targets_python": _has_all(
            manifest_normalized,
            "storage/artifact owner = Python",
            "storage/artifact ownership remains Python until storage ADR approval",
        )
        and all(
            (
                row.get("Storage / artifact owner", "").startswith("Python")
                or (
                    "broad storage/artifact ownership handoff remains Python/pending"
                    in row.get("Storage / artifact owner", "")
                )
            )
            and (
                row.get("Rollback target", "").startswith("Python")
                or row.get("Rollback target", "").strip().lower() in {"n/a", "na"}
                or "No mounted Python" in row.get("Rollback target", "")
            )
            for row in manifest_storage_rows
        ),
        "phase_e_plans_keep_handoff_incomplete": _has_all(
            phase_e_truth,
            "storage/artifact handoff",
            "external sign-off",
            "restore trigger",
            "cleanup authority",
            "full storage/artifact handoff",
        ),
        "existing_storage_blocker_audit_remains_top_level_guard": _has_all(
            _normalize(storage_blocker_audit),
            "storage_artifact_blocker_truth_ready",
            "storage/artifact ownership handoff",
            "Python retirement",
        ),
        "existing_cleanup_missing_primitives_audit_remains_guard": _has_all(
            _normalize(cleanup_missing_audit),
            "build_missing_primitives",
            "old-cleaner-disablement proof",
            "storage/artifact handoff",
            "phase5_decommission",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_storage_artifact_handoff_matrix_truth": _has_all(
            execution_addendum,
            "`storage_artifact_handoff_contracts.rs`",
            "`storage_artifact_handoff_contracts.json`",
            "`storage_artifact_handoff_current_summary_probe.rs`",
            "`audit_backend_rust_storage_artifact_handoff_matrix_truth.py`",
            "storage_artifact_handoff_current_rust_binding_ready=true",
            "Phase E storage/artifact handoff matrix executable",
            "export/backup narrow acceptance progress below storage/artifact handoff",
            "restore_artifact_partial_prerequisites_ready=true",
            "partial restore prerequisites only",
            "generated-image rollback visibility prepare evidence",
            "restore, upload/media/generated-image, and cleanup authority remain Python-owned",
        ),
        "keeps_storage_artifact_handoff_matrix_nonclaims_explicit": _has_all(
            normalized,
            "storage/artifact handoff matrix truth audit is **not** Phase E completion",
            "**not** storage/artifact ownership handoff",
            "**not** route-owner manifest storage flip",
            "**not** broad public `/api` cutover",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Storage/artifact handoff matrix truth audit")
    normalized = _normalize(section)
    return {
        "indexes_storage_artifact_handoff_matrix_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_storage_artifact_handoff_matrix_truth.py --artifacts-dir .omx/artifacts/storage-artifact-handoff-matrix-truth-audit",
            "storage_artifact_handoff_contracts.rs",
            "storage_artifact_handoff_contracts.json",
            "storage_artifact_handoff_current_summary_probe.rs",
            "storage_artifact_handoff_current_rust_binding_ready=true",
            "phase5-decommission-blockers-20260329.md",
            "route-owner-manifest-v0.md",
            "phase-e-storage-artifact-handoff-20260411.md",
            "audit_backend_rust_storage_artifact_blocker_truth.py",
            "audit_backend_rust_cleanup_handoff_missing_primitives.py",
            "restore_artifact_partial_prerequisites_ready=true",
            "rust_restore_execution_effects_packet_ready=true",
            "same_effects_python_rollback_visibility_ready=true",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true",
            "partial restore prerequisites only",
            "generated-image rollback visibility prepare evidence",
        ),
        "keeps_storage_artifact_handoff_matrix_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove Phase E completion",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove route-owner manifest storage flip",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Python retirement",
        ),
    }


def storage_artifact_handoff_current_rust_binding_gates(
    *,
    storage_handoff_contracts_rs: str,
    storage_handoff_current_probe_rs: str,
) -> dict[str, Any]:
    source = _normalize(storage_handoff_contracts_rs)
    probe = _normalize(storage_handoff_current_probe_rs)

    materializer_shape_ready = _has_all(
        source,
        "STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY_STOP_LINE",
        "StorageArtifactHandoffCurrentSummaryRequest",
        "StorageArtifactHandoffCurrentDomainStatus",
        "StorageArtifactHandoffCurrentChecks",
        "StorageArtifactHandoffCurrentStopLine",
        "StorageArtifactHandoffCurrentSummary",
        "materialize_storage_artifact_handoff_current_summary",
        "materialize_storage_artifact_handoff_current_summary_from_current_contracts",
        "default_storage_artifact_handoff_current_source_refs",
        "storage_artifact_current_non_claims",
        "current_binding_ready",
    )
    blocked_checks_ready = _has_all(
        source,
        "contracts_match_current_truth",
        "contracts_cover_expected_domains",
        "all_storage_domains_still_below_handoff",
        "cleanup_authority_missing_primitives_preserved",
        "restore_handoff_still_blocked",
        "media_generated_image_handoff_still_blocked",
        "non_claims_preserved",
    )
    false_handoff_gates_preserved = _has_all(
        source,
        "storage_artifact_handoff_ready: false",
        "cleanup_handoff_evidence_summary_ready: false",
        "external_storage_signoff_verdict_ready: false",
        "route_owner_manifest_storage_flip_ready: false",
        "storage_approval_verdict_ready: false",
        "rollback_discoverability_ready: false",
    )
    nonclaims_preserved = _has_all(
        source,
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove external storage sign-off.",
        "It does not prove route-owner manifest storage flip.",
        "It does not prove Phase E completion.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe,
        "storage_artifact_handoff_current_summary_probe",
        '"--compact" => compact = true',
        "materialize_probe_summary",
        "materialize_storage_artifact_handoff_current_summary",
        "storage_artifact_handoff_contracts",
        "probe_materializes_blocked_storage_artifact_summary",
        "compact_probe_json_round_trips_and_preserves_nonclaims",
        "storage_artifact_handoff_current",
        "storage_artifact_handoff_ready",
        "external_storage_signoff_verdict_ready",
        "rollback_discoverability_ready",
        "not a handoff authorization",
    )
    binding_ready = (
        materializer_shape_ready
        and blocked_checks_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "storage_artifact_handoff_current_rust_binding_ready": binding_ready,
        "materializer_shape_ready": materializer_shape_ready,
        "blocked_checks_ready": blocked_checks_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "materializer_ref": display_path(STORAGE_HANDOFF_CONTRACTS_RS),
        "probe_ref": display_path(STORAGE_HANDOFF_CURRENT_PROBE_RS),
        "storage_artifact_handoff_ready": False,
        "cleanup_handoff_evidence_summary_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_approval_verdict_ready": False,
        "rollback_discoverability_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Storage/artifact handoff current Rust binding is blocked-current "
            "evidence only; it does not prove storage/artifact ownership "
            "handoff, cleanup handoff, route-owner manifest storage flip, "
            "external storage sign-off, rollback discoverability after real "
            "handoff, broad /api cutover, or Python retirement."
        ),
    }


def _ready(results: dict[str, bool]) -> bool:
    return all(results.values())


def _artifact_domain_handoff_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("handoff_ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def storage_artifact_handoff_summary_gates(
    storage_artifact_handoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not storage_artifact_handoff_summary:
        return {
            "storage_artifact_handoff_current_ready": False,
            "all_storage_domains_handoff_ready": False,
            "handoff_dependency_chain_ready": False,
            "storage_artifact_handoff_nonclaims_preserved": False,
        }

    stop_line = storage_artifact_handoff_summary.get("stop_line", {})
    domains = storage_artifact_handoff_summary.get("domains")
    if not isinstance(domains, dict):
        domains = storage_artifact_handoff_summary.get("artifact_domains")
    if not isinstance(domains, dict):
        domains = {}
    all_domains_ready = all(
        _artifact_domain_handoff_ready(domains.get(domain))
        for domain in EXPECTED_DOMAINS
    )
    dependency_ready = (
        stop_line.get("storage_approval_verdict_ready") is True
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is True
        and stop_line.get("route_owner_manifest_storage_flip_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
    )
    non_claims = " ".join(storage_artifact_handoff_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    handoff_ready = (
        all_domains_ready
        and dependency_ready
        and nonclaims_preserved
        and isinstance(storage_artifact_handoff_summary.get("approval_ref"), str)
        and bool(storage_artifact_handoff_summary.get("approval_ref"))
        and isinstance(storage_artifact_handoff_summary.get("manifest_ref"), str)
        and bool(storage_artifact_handoff_summary.get("manifest_ref"))
    )
    return {
        "storage_artifact_handoff_current_ready": handoff_ready,
        "all_storage_domains_handoff_ready": all_domains_ready,
        "handoff_dependency_chain_ready": dependency_ready,
        "storage_artifact_handoff_nonclaims_preserved": nonclaims_preserved,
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


def _summary_gate_bound(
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
        and gate in stop_line
        and _summary_nonclaims_include(summary, *required_nonclaims)
    )


def _restore_prerequisite_row(
    *,
    ready: bool,
    current_bound: bool,
    evidence_ref: Path,
    ready_key: str,
    evidence_scope: str,
) -> dict[str, Any]:
    if ready:
        status = "ready"
    elif current_bound:
        status = "blocked_current"
    else:
        status = "missing"
    return {
        "ready": ready,
        "status": status,
        "ready_key": ready_key,
        "evidence_ref": display_path(evidence_ref),
        "evidence_scope": evidence_scope,
    }


def restore_artifact_partial_prerequisite_rows(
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
        "It does not prove Python retirement.",
    )
    no_dual_nonclaims = (
        "It does not prove rollback after Rust restore effects.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove Python retirement.",
    )
    return {
        "rust_restore_execution_effects_packet": _restore_prerequisite_row(
            ready=_summary_gate_ready(
                restore_execution_effects_packet_summary,
                "rust_restore_execution_effects_packet_ready",
                required_nonclaims=common_nonclaims,
            ),
            current_bound=_summary_gate_bound(
                restore_execution_effects_packet_summary,
                "rust_restore_execution_effects_packet_ready",
                required_nonclaims=common_nonclaims,
            ),
            evidence_ref=RESTORE_EXECUTION_EFFECTS_LIVE_PACKET,
            ready_key="rust_restore_execution_effects_packet_ready",
            evidence_scope="current Rust restore execution-effects packet only",
        ),
        "same_effects_python_rollback_visibility": _restore_prerequisite_row(
            ready=_summary_gate_ready(
                same_effects_visibility_packet_summary,
                "same_effects_python_rollback_visibility_ready",
                required_nonclaims=common_nonclaims,
            ),
            current_bound=_summary_gate_bound(
                same_effects_visibility_packet_summary,
                "same_effects_python_rollback_visibility_ready",
                required_nonclaims=common_nonclaims,
            ),
            evidence_ref=RESTORE_SAME_EFFECTS_VISIBILITY_PACKET,
            ready_key="same_effects_python_rollback_visibility_ready",
            evidence_scope="current same-effects Python rollback visibility packet only",
        ),
        "no_dual_consumer_or_duplicate_closeout_after_rollback": _restore_prerequisite_row(
            ready=_summary_gate_ready(
                no_dual_closeout_observation_summary,
                "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
                required_nonclaims=no_dual_nonclaims,
            ),
            current_bound=_summary_gate_bound(
                no_dual_closeout_observation_summary,
                "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
                required_nonclaims=no_dual_nonclaims,
            ),
            evidence_ref=RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION,
            ready_key="no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
            evidence_scope="current no-dual / duplicate-closeout observation only",
        ),
    }


def build_summary(
    *,
    storage_handoff_contracts_rs: str,
    storage_handoff_fixture: str,
    storage_handoff_current_probe_rs: str,
    app_rs: str,
    lib_rs: str,
    phase5_blockers: str,
    route_owner_manifest: str,
    phase_e_plan: str,
    phase_e_execution_board: str,
    storage_blocker_audit: str,
    cleanup_missing_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    storage_artifact_handoff_summary: dict[str, Any] | None = None,
    restore_execution_effects_packet_summary: dict[str, Any] | None = None,
    same_effects_visibility_packet_summary: dict[str, Any] | None = None,
    no_dual_closeout_observation_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    contract_audit = audit_contract_catalog(
        storage_handoff_contracts_rs,
        storage_handoff_fixture,
    )
    handoff_current_rust_binding = storage_artifact_handoff_current_rust_binding_gates(
        storage_handoff_contracts_rs=storage_handoff_contracts_rs,
        storage_handoff_current_probe_rs=storage_handoff_current_probe_rs,
    )
    rust_parity_audit = audit_rust_parity_surface(app_rs, lib_rs)
    storage_truth_audit = audit_storage_truth_documents(
        phase5_blockers,
        route_owner_manifest,
        phase_e_plan,
        phase_e_execution_board,
        storage_blocker_audit,
        cleanup_missing_audit,
    )
    readme_audit = audit_readme(backend_rust_readme)
    verification_audit = audit_verification_evidence(verification_evidence)
    storage_artifact_handoff_current = storage_artifact_handoff_summary_gates(
        storage_artifact_handoff_summary
    )
    restore_partial_rows = restore_artifact_partial_prerequisite_rows(
        restore_execution_effects_packet_summary=restore_execution_effects_packet_summary,
        same_effects_visibility_packet_summary=same_effects_visibility_packet_summary,
        no_dual_closeout_observation_summary=no_dual_closeout_observation_summary,
    )
    restore_partial_ready = all(row["ready"] for row in restore_partial_rows.values())

    stop_line = {
        "storage_artifact_handoff_contract_catalog_ready": _ready(contract_audit),
        "storage_artifact_handoff_current_rust_binding_ready": handoff_current_rust_binding[
            "storage_artifact_handoff_current_rust_binding_ready"
        ],
        "rust_parity_surface_ready": _ready(rust_parity_audit),
        "storage_truth_documents_ready": _ready(storage_truth_audit),
        "readme_ready": _ready(readme_audit),
        "verification_evidence_ready": _ready(verification_audit),
    }
    stop_line["storage_artifact_handoff_matrix_truth_ready"] = all(stop_line.values())

    if storage_artifact_handoff_current["storage_artifact_handoff_current_ready"]:
        conclusion = (
            "Storage/artifact handoff matrix truth is explicit and a current "
            "storage/artifact handoff summary is bound. This still does not prove "
            "broad /api cutover or Python retirement."
        )
    else:
        conclusion = (
            "Storage/artifact handoff matrix truth is explicit and executable for "
            "Phase E prep only: export/backup narrow acceptance progress remains "
            "below storage/artifact handoff, restore/generated-image "
            "runtime-storage/cleanup remain Python-owned beyond route-scoped Rust "
            "media evidence and prep helpers, and this does not prove Phase E "
            "completion, route-owner manifest storage flip, broad /api cutover, or "
            "Python retirement."
        )

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            "storage_handoff_contracts_rs": display_path(STORAGE_HANDOFF_CONTRACTS_RS),
            "storage_handoff_fixture": display_path(STORAGE_HANDOFF_FIXTURE),
            "storage_handoff_current_probe_rs": display_path(
                STORAGE_HANDOFF_CURRENT_PROBE_RS
            ),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase_e_plan": display_path(PHASE_E_PLAN),
            "phase_e_execution_board": display_path(PHASE_E_EXECUTION_BOARD),
            "storage_blocker_audit": display_path(STORAGE_BLOCKER_AUDIT),
            "cleanup_missing_audit": display_path(CLEANUP_MISSING_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "storage_artifact_handoff_current_summary": display_path(
                STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY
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
        },
        "details": {
            "storage_artifact_handoff_contract_catalog": contract_audit,
            "storage_artifact_handoff_current_rust_binding": handoff_current_rust_binding,
            "rust_parity_surface": rust_parity_audit,
            "storage_truth_documents": storage_truth_audit,
            "readme": readme_audit,
            "verification_evidence": verification_audit,
            "storage_artifact_handoff_current": storage_artifact_handoff_current,
            "restore_artifact_partial_prerequisites": restore_partial_rows,
        },
        "stop_line": stop_line,
        "storage_artifact_handoff_current_rust_binding": handoff_current_rust_binding,
        "storage_artifact_handoff_current": storage_artifact_handoff_current,
        "restore_artifact_partial_prerequisites": {
            "restore_artifact_partial_prerequisites_ready": restore_partial_ready,
            "rows": restore_partial_rows,
            "non_claims": [
                "Partial restore prerequisites do not prove storage/artifact handoff.",
                "Partial restore prerequisites do not prove route-owner manifest storage flip.",
                "Partial restore prerequisites do not prove Python retirement.",
            ],
        },
        "conclusion": conclusion,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit backend-rust Phase E storage/artifact handoff matrix truth "
            "without claiming owner transfer."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Directory for JSON evidence output. Defaults under .omx/artifacts/.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = build_summary(
        storage_handoff_contracts_rs=_read(STORAGE_HANDOFF_CONTRACTS_RS),
        storage_handoff_fixture=_read(STORAGE_HANDOFF_FIXTURE),
        storage_handoff_current_probe_rs=_read(STORAGE_HANDOFF_CURRENT_PROBE_RS),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase_e_plan=_read_optional(PHASE_E_PLAN),
        phase_e_execution_board=_read(PHASE_E_EXECUTION_BOARD),
        storage_blocker_audit=_read(STORAGE_BLOCKER_AUDIT),
        cleanup_missing_audit=_read(CLEANUP_MISSING_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        storage_artifact_handoff_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY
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
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary_json = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (artifact_dir / "storage-artifact-handoff-matrix-truth-summary.json").write_text(
        summary_json
    )
    (artifact_dir / "summary.json").write_text(summary_json)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return (
        0 if summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
