#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
STORAGE_ARTIFACT_HANDOFF_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
)
RESTORE_HANDOFF_EVIDENCE_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
RESTORE_EXTERNAL_STORAGE_SIGNOFF_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_external_storage_signoff_truth.py"
)
RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
)
BROAD_API_READINESS_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_broad_api_readiness_gate_truth.py"
RESTORE_MANIFEST_STORAGE_FLIP_EVIDENCE = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
RESTORE_MANIFEST_STORAGE_FLIP_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/restore_manifest_storage_flip_readiness.rs"
)
RESTORE_MANIFEST_STORAGE_FLIP_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/restore_manifest_storage_flip_readiness_probe.rs"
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
        / f"backend-rust-restore-manifest-storage-flip-{now_utc_compact()}"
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


def _has_material_evidence(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and any(
        character.isascii() and character.isalnum() for character in value
    )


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


def audit_route_owner_manifest(route_owner_manifest: str) -> dict[str, bool]:
    manifest = _normalize(route_owner_manifest)
    return {
        "manifest_keeps_restore_trigger_storage_owner_python_until_flip": _has_all(
            manifest,
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | production | Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress | Rust emits Python restore_user_task | Python | Python | No mounted Python POST /api/v1/data/restore rollback target; restore reviewed Python route mount or approved restore ingress service before rollback; restore_user_task remains residual runtime service |",
            "POST/OPTIONS /api/v1/data/restore -> RUST_API_UPSTREAM",
            "Python app has no mounted restore public ingress rollback target",
            "Status: Rust-owned exact restore trigger ingress; restore executor and import closeout remain Python-owned below ingress",
            "this is not restore runtime, import closeout, uploads extraction, storage/artifact rollback, broad /api cutover, or Python retirement",
        ),
        "manifest_keeps_restore_import_write_family_fully_python_owned": _has_all(
            manifest,
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions |",
            "Python for restore runtime/status closeout residuals outside exact Rust public import replacement path",
            "public /api/v1/data backup/export/restore/import/read ingress routes are exact Rust exceptions",
            "restore runtime/status closeout, broad archive/import follow-up, and storage/artifact cleanup remain unmigrated below exact Rust public ingress exceptions",
            "Residual restore/import runtime closeout, archive/import follow-up, and storage/artifact cleanup remain Python-owned below exact Rust public ingress exceptions",
        ),
        "manifest_excluded_section_blocks_backup_export_restore_storage_owner_flip": _has_all(
            manifest,
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
            "does not authorize storage/artifact ownership handoff",
            "pending approval means no owner movement",
        ),
    }


def audit_restore_contract_and_handoff(
    *, storage_artifact_handoff_fixture: str, restore_handoff_evidence_rs: str
) -> dict[str, bool]:
    restore = _storage_contract_by_domain(storage_artifact_handoff_fixture, "restore_artifact")
    restore_json = json.dumps(restore, sort_keys=True)
    handoff = _normalize(restore_handoff_evidence_rs)
    return {
        "restore_storage_contract_requires_manifest_flip_and_stays_not_ready": (
            restore.get("handoff_ready") is False
            and restore.get("narrow_acceptance_closed") is False
            and "route_owner_manifest_storage_flip" in restore.get("required_missing_gates", [])
            and "external_storage_signoff_verdict" in restore.get("required_missing_gates", [])
            and _has_all(
                restore_json,
                "route_owner_manifest_storage_flip",
                "Rust exact-match restore trigger plus Rust restore-worker default runtime",
                "Python restore_user_task is opt-in rollback compatibility",
                "storage/artifact owner transfer remains below handoff",
                "uploads extraction and storage/artifact rollback remain below storage handoff",
            )
        ),
        "restore_handoff_evaluator_requires_manifest_flip_evidence_before_ready": _has_all(
            handoff,
            "pub route_owner_manifest_storage_flip_evidence: String",
            "route-owner manifest storage flip evidence is missing",
            "route-owner manifest storage flip evidence before any restore runtime or storage/artifact owner transfer",
            "route-owner manifest storage flip approval",
            "flip route-owner manifest fields",
        ),
    }


def audit_dependency_and_acceptance(
    *, external_storage_signoff_audit: str, acceptance_audit: str, broad_api_readiness_audit: str
) -> dict[str, bool]:
    signoff = _normalize(external_storage_signoff_audit)
    acceptance = _normalize(acceptance_audit)
    broad = _normalize(broad_api_readiness_audit)
    return {
        "external_signoff_shape_keeps_manifest_flip_false_until_signoff": _has_all(
            signoff,
            "route_owner_manifest_restore_storage_flip_ready",
            '"route_owner_manifest_restore_storage_flip_ready": False',
            '"external_storage_signoff_for_restore_transfer_ready": False',
            '"storage_artifact_handoff_ready": False',
            "route_owner_manifest_restore_storage_flip_ref",
        ),
        "external_signoff_shape_inherits_effects_visibility_no_dual_chain": _has_all(
            signoff,
            "restore_signoff_dependency_chain_ready",
            "restore_execution_effects_packet_ref",
            "same_effects_visibility_packet_ref",
            "no_dual_closeout_observation_ref",
            "accepted_upload_effect_paths",
            "fallback_reextraction_observed",
            "orphan_upload_paths_observed",
            "It does not prove a live restore execution effects packet.",
            "It does not prove same-effects Python rollback visibility.",
            "It does not prove no-dual-consumer or duplicate-closeout observation after rollback.",
        ),
        "after_effects_acceptance_requires_restore_manifest_storage_flip_item": _has_all(
            acceptance,
            '"id": "route_owner_manifest_restore_storage_flip"',
            "route-owner manifest must flip restore storage/artifact owner from Python to Rust only after the evidence above is accepted",
            '"storage_artifact_handoff_ready": False',
            '"python_retirement_ready": False',
        ),
        "broad_api_readiness_keeps_storage_handoff_and_cutover_false": _has_all(
            broad,
            "storage_artifact_handoff_ready",
            "broad_api_cutover_ready",
            "python_retirement_ready",
            '"broad_api_cutover_ready": False',
            '"python_retirement_ready": False',
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(
            verification_evidence,
            "## Restore route-owner manifest storage flip proof shape",
        )
    )
    command = (
        "python3 scripts/audit_backend_rust_restore_manifest_storage_flip_truth.py "
        "--artifacts-dir .omx/artifacts/restore-manifest-storage-flip-truth-audit"
    )
    return {
        "readme_indexes_restore_manifest_flip_shape_nonclaim": _has_all(
            readme_section,
            "audit_backend_rust_restore_manifest_storage_flip_truth.py",
            "route-owner manifest restore storage flip proof shape",
            "route_owner_manifest_restore_storage_flip_shape_ready=true",
            "route_owner_manifest_restore_storage_flip_ready=false",
            "partial current dependency rows ready",
            "partial_restore_signoff_dependency_rows_ready=true",
            "restore_manifest_storage_flip_readiness_ready=true",
            "Rust materialized proof-shape",
            "restore execution effects packet",
            "same-effects Python rollback visibility packet",
            "storage_artifact_handoff_ready=false",
            "not route-owner manifest storage flip",
            "not storage/artifact handoff",
            "not broad `/api` cutover",
        ),
        "verification_indexes_restore_manifest_flip_command_and_false_live_gates": _has_all(
            evidence_section,
            command,
            "restore_manifest_storage_flip_truth_ready=true",
            "restore_manifest_storage_flip_readiness_ready=true",
            "route_owner_manifest_restore_storage_flip_shape_ready=true",
            "restore_manifest_storage_flip_readiness.rs",
            "restore_manifest_storage_flip_readiness_probe.rs",
            "route_owner_manifest_restore_storage_flip_ready=false",
            "partial_restore_signoff_dependency_rows_ready=true",
            "rust_restore_execution_effects_packet_ready=true",
            "same_effects_python_rollback_visibility_ready=true",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true",
            "restore_execution_effects_packet_ref",
            "same_effects_visibility_packet_ref",
            "no_dual_closeout_observation_ref",
            "accepted_upload_effect_paths",
            "external_storage_signoff_for_restore_transfer_ready=false",
            "rollback_after_rust_restore_effects_ready=false",
            "restore_runtime_handoff_ready=false",
            "storage_artifact_handoff_ready=false",
            "broad_public_api_cutover_ready=false",
            "python_retirement_ready=false",
            "partial prerequisites only",
            "does **not** prove route-owner manifest storage flip",
            "does **not** prove storage/artifact ownership handoff",
        ),
    }


def required_manifest_flip_fields() -> list[str]:
    return [
        "route_family",
        "traffic_owner",
        "db_write_owner",
        "job_emitter_owner",
        "scheduler_owner",
        "storage_artifact_owner",
        "rollback_target",
        "accepted_evidence_refs",
        "restore_execution_effects_packet_ref",
        "same_effects_visibility_packet_ref",
        "no_dual_closeout_observation_ref",
        "accepted_upload_effect_paths",
        "fallback_reextraction_observed",
        "orphan_upload_paths_observed",
        "approval_ref",
        "audit_command",
        "stop_line",
    ]


def _evidence_refs_contain_required_terms(refs: Any) -> bool:
    if isinstance(refs, dict):
        if not refs or not all(
            _has_material_evidence(value)
            and _artifact_summary_ref_shape_ready(value)
            for value in refs.values()
        ):
            return False
        haystack = " ".join(str(item) for pair in refs.items() for item in pair)
    elif isinstance(refs, list):
        if not refs or not all(
            _has_material_evidence(item) and _artifact_summary_ref_shape_ready(item)
            for item in refs
        ):
            return False
        haystack = " ".join(str(item) for item in refs)
    else:
        return False
    return all(
        term in haystack
        for term in (
            "rust_restore_execution_effects_packet",
            "same_effects_python_rollback_visibility",
            "no_dual_consumer_or_duplicate_closeout_after_rollback",
            "external_storage_signoff_for_restore_transfer",
        )
    )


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


def current_manifest_dependency_rows(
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
        "It does not prove restore executor live handoff.",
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


def _manifest_flip_field_shape_ready(packet: dict[str, Any]) -> bool:
    packet_stop_line = packet.get("stop_line")
    return (
        all(field in packet for field in required_manifest_flip_fields())
        and isinstance(packet.get("route_family"), str)
        and "restore" in packet.get("route_family", "").lower()
        and _has_material_evidence(packet.get("traffic_owner"))
        and _has_material_evidence(packet.get("db_write_owner"))
        and _has_material_evidence(packet.get("job_emitter_owner"))
        and _has_material_evidence(packet.get("scheduler_owner"))
        and packet.get("storage_artifact_owner") == "Rust"
        and packet.get("rollback_target") == "Python"
        and _evidence_refs_contain_required_terms(packet.get("accepted_evidence_refs"))
        and _has_material_evidence(packet.get("restore_execution_effects_packet_ref"))
        and _artifact_summary_ref_shape_ready(
            packet.get("restore_execution_effects_packet_ref")
        )
        and _has_material_evidence(packet.get("same_effects_visibility_packet_ref"))
        and _artifact_summary_ref_shape_ready(
            packet.get("same_effects_visibility_packet_ref")
        )
        and _has_material_evidence(packet.get("no_dual_closeout_observation_ref"))
        and _artifact_summary_ref_shape_ready(
            packet.get("no_dual_closeout_observation_ref")
        )
        and isinstance(packet.get("accepted_upload_effect_paths"), list)
        and len(packet.get("accepted_upload_effect_paths", [])) > 0
        and all(
            _has_material_evidence(path)
            for path in packet.get("accepted_upload_effect_paths", [])
        )
        and packet.get("fallback_reextraction_observed") is False
        and packet.get("orphan_upload_paths_observed") is False
        and _has_material_evidence(packet.get("approval_ref"))
        and _artifact_summary_ref_shape_ready(packet.get("approval_ref"))
        and isinstance(packet.get("audit_command"), str)
        and "audit_backend_rust_restore_manifest_storage_flip_truth.py"
        in packet.get("audit_command", "")
        and isinstance(packet_stop_line, dict)
        and packet_stop_line.get("route_owner_manifest_restore_storage_flip_ready")
        is True
    )


def restore_manifest_storage_flip_evidence_gates(
    restore_manifest_storage_flip_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restore_manifest_storage_flip_summary:
        return {
            "route_owner_manifest_restore_storage_flip_ready": False,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "manifest_flip_dependency_acceptance_ready": False,
            "manifest_flip_field_shape_ready": False,
            "manifest_flip_nonclaims_preserved": False,
        }

    stop_line = restore_manifest_storage_flip_summary.get("stop_line", {})
    packet = restore_manifest_storage_flip_summary.get("manifest_flip_packet")
    if not isinstance(packet, dict):
        packet = restore_manifest_storage_flip_summary.get(
            "route_owner_manifest_storage_flip_packet"
        )
    if not isinstance(packet, dict):
        packet = restore_manifest_storage_flip_summary.get("manifest_flip_evidence")
    if not isinstance(packet, dict):
        packet = {}
    non_claims = " ".join(restore_manifest_storage_flip_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove restore runtime handoff." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    external_signoff_ready = (
        stop_line.get("external_storage_signoff_for_restore_transfer_ready") is True
    )
    rollback_ready = stop_line.get("rollback_after_rust_restore_effects_ready") is True
    dependency_ready = (
        external_signoff_ready
        and rollback_ready
        and stop_line.get("rust_restore_execution_effects_packet_ready") is True
        and stop_line.get("same_effects_python_rollback_visibility_ready") is True
        and stop_line.get(
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
        )
        is True
    )
    manifest_ready = (
        dependency_ready
        and stop_line.get("route_owner_manifest_restore_storage_flip_ready") is True
        and _manifest_flip_field_shape_ready(packet)
        and nonclaims_preserved
    )
    return {
        "route_owner_manifest_restore_storage_flip_ready": manifest_ready,
        "external_storage_signoff_for_restore_transfer_ready": external_signoff_ready,
        "rollback_after_rust_restore_effects_ready": rollback_ready,
        "manifest_flip_dependency_acceptance_ready": dependency_ready,
        "manifest_flip_field_shape_ready": _manifest_flip_field_shape_ready(packet),
        "manifest_flip_nonclaims_preserved": nonclaims_preserved,
    }


def restore_manifest_storage_flip_readiness_gates(
    *,
    restore_manifest_storage_flip_readiness_rs: str,
    restore_manifest_storage_flip_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(restore_manifest_storage_flip_readiness_rs)
    probe_source = _normalize(restore_manifest_storage_flip_readiness_probe_rs)

    manifest_flip_shape_ready = _has_all(
        readiness_source,
        "RestoreManifestStorageFlipDependencyRow",
        "RestoreManifestStorageFlipPacket",
        "RestoreManifestStorageFlipReadinessMaterializeRequest",
        "RestoreManifestStorageFlipReadinessSummary",
        "RestoreManifestStorageFlipDependencyChecks",
        "RestoreManifestStorageFlipPacketChecks",
        "RestoreManifestStorageFlipStopLine",
        "restore_manifest_storage_flip_required_dependency_rows",
        "restore_manifest_storage_flip_required_fields",
        "restore_manifest_storage_flip_non_claims",
        "required_dependency_rows_present",
        "dependency_rows_ready",
        "external_storage_signoff_for_restore_transfer_ready",
        "rollback_after_rust_restore_effects_ready",
        "manifest_flip_dependency_acceptance_ready",
        "manifest_flip_packet_present",
        "manifest_flip_field_shape_ready",
        "manifest_flip_nonclaims_preserved",
        "route_owner_manifest_restore_storage_flip_ready",
    )
    required_fields_ready = _has_all(
        readiness_source,
        '"route_family"',
        '"traffic_owner"',
        '"db_write_owner"',
        '"job_emitter_owner"',
        '"scheduler_owner"',
        '"storage_artifact_owner"',
        '"rollback_target"',
        '"accepted_evidence_refs"',
        '"restore_execution_effects_packet_ref"',
        '"same_effects_visibility_packet_ref"',
        '"no_dual_closeout_observation_ref"',
        '"accepted_upload_effect_paths"',
        '"fallback_reextraction_observed"',
        '"orphan_upload_paths_observed"',
        '"approval_ref"',
        '"audit_command"',
    )
    packet_validation_ready = _has_all(
        readiness_source,
        ".route_family",
        ".to_lowercase()",
        '.contains("restore")',
        "has_material_evidence(&row.evidence_ref)",
        "has_material_evidence(&row.evidence_scope)",
        "has_material_evidence(&packet.traffic_owner)",
        "has_material_evidence(&packet.db_write_owner)",
        "has_material_evidence(&packet.job_emitter_owner)",
        "has_material_evidence(&packet.scheduler_owner)",
        'packet.storage_artifact_owner == "Rust"',
        'packet.rollback_target == "Python"',
        "accepted_evidence_refs_contain_required_terms",
        "has_material_evidence(&packet.restore_execution_effects_packet_ref)",
        "restore_artifact_summary_ref_shape_ready(&packet.restore_execution_effects_packet_ref)",
        "has_material_evidence(&packet.same_effects_visibility_packet_ref)",
        "restore_artifact_summary_ref_shape_ready(&packet.same_effects_visibility_packet_ref)",
        "has_material_evidence(&packet.no_dual_closeout_observation_ref)",
        "restore_artifact_summary_ref_shape_ready(&packet.no_dual_closeout_observation_ref)",
        "!packet.accepted_upload_effect_paths.is_empty()",
        "has_material_evidence(path)",
        "!packet.fallback_reextraction_observed",
        "!packet.orphan_upload_paths_observed",
        "has_material_evidence(&packet.approval_ref)",
        "restore_artifact_summary_ref_shape_ready(&packet.approval_ref)",
        "has_material_evidence(&request.external_storage_signoff_for_restore_transfer_ref)",
        "restore_artifact_summary_ref_shape_ready(",
        "has_material_evidence(rollback_after_rust_restore_effects_ref)",
        "restore_artifact_summary_ref_shape_ready(rollback_after_rust_restore_effects_ref)",
        "dependency_rows_reject_separator_only_refs_without_manifest_or_handoff_claims",
        'contains("audit_backend_rust_restore_manifest_storage_flip_truth.py")',
        "route_owner_manifest_restore_storage_flip_ready",
    )
    dependency_rows_ready = _has_all(
        readiness_source,
        "current_restore_manifest_storage_flip_dependency_rows",
        "restore_manifest_storage_flip_required_dependency_rows",
        "required_dependency_rows_present",
        "dependency_rows_ready",
        "missing_dependency_rows",
        "dependency_row_is_ready",
        '"official_restore_worker_image_proof"',
        '"rust_restore_execution_effects_packet"',
        '"same_effects_python_rollback_visibility"',
        '"no_dual_consumer_or_duplicate_closeout_after_rollback"',
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "restore_runtime_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Restore route-owner manifest storage-flip readiness is Rust materialized proof-shape evidence only",
        "It does not prove route-owner manifest storage flip.",
        "It does not prove external storage sign-off.",
        "It does not prove a live restore execution effects packet.",
        "It does not prove same-effects Python rollback visibility.",
        "It does not prove no-dual-consumer or duplicate-closeout observation after rollback.",
        "It does not prove rollback after Rust restore effects.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "restore_manifest_storage_flip_readiness_probe",
        "--sample-accepted-packet",
        "--external-storage-signoff-ref",
        "--rollback-after-rust-restore-effects-ref",
        "probe_materializes_current_partial_dependency_rows_without_manifest_flip",
        "sample_packet_requires_explicit_signoff_and_rollback_refs",
        "compact_probe_json_round_trips_and_preserves_false_handoff_gates",
        "explicit_sample_refs_can_ready_manifest_flip_but_not_handoff_or_retirement",
        "restore_manifest_storage_flip_readiness",
        "route_owner_manifest_restore_storage_flip_ready",
        "external_storage_signoff_for_restore_transfer_ready",
        "rollback_after_rust_restore_effects_ready",
        "restore_runtime_handoff_ready",
        "storage_artifact_handoff_ready",
        "broad_public_api_cutover_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        manifest_flip_shape_ready
        and required_fields_ready
        and packet_validation_ready
        and dependency_rows_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "restore_manifest_storage_flip_readiness_ready": readiness_ready,
        "manifest_flip_shape_ready": manifest_flip_shape_ready,
        "required_fields_ready": required_fields_ready,
        "packet_validation_ready": packet_validation_ready,
        "dependency_rows_ready": dependency_rows_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(RESTORE_MANIFEST_STORAGE_FLIP_READINESS_RS),
        "probe_ref": display_path(RESTORE_MANIFEST_STORAGE_FLIP_READINESS_PROBE_RS),
        "route_owner_manifest_restore_storage_flip_ready": False,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore route-owner manifest storage-flip readiness is Rust "
            "proof-shape evidence only; it does not prove route-owner "
            "manifest storage flip, external storage sign-off, rollback after "
            "Rust restore effects, restore runtime handoff, storage/artifact "
            "handoff, broad /api, or Python retirement."
        ),
    }


def build_summary(
    *,
    route_owner_manifest: str,
    storage_artifact_handoff_fixture: str,
    restore_handoff_evidence_rs: str,
    external_storage_signoff_audit: str,
    acceptance_audit: str,
    broad_api_readiness_audit: str,
    restore_manifest_storage_flip_readiness_rs: str,
    restore_manifest_storage_flip_readiness_probe_rs: str,
    backend_rust_readme: str,
    verification_evidence: str,
    restore_manifest_storage_flip_summary: dict[str, Any] | None = None,
    restore_execution_effects_packet_summary: dict[str, Any] | None = None,
    same_effects_visibility_packet_summary: dict[str, Any] | None = None,
    no_dual_closeout_observation_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    manifest = audit_route_owner_manifest(route_owner_manifest)
    contract_and_handoff = audit_restore_contract_and_handoff(
        storage_artifact_handoff_fixture=storage_artifact_handoff_fixture,
        restore_handoff_evidence_rs=restore_handoff_evidence_rs,
    )
    dependencies = audit_dependency_and_acceptance(
        external_storage_signoff_audit=external_storage_signoff_audit,
        acceptance_audit=acceptance_audit,
        broad_api_readiness_audit=broad_api_readiness_audit,
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    manifest_flip_evidence = restore_manifest_storage_flip_evidence_gates(
        restore_manifest_storage_flip_summary
    )
    readiness = restore_manifest_storage_flip_readiness_gates(
        restore_manifest_storage_flip_readiness_rs=(
            restore_manifest_storage_flip_readiness_rs
        ),
        restore_manifest_storage_flip_readiness_probe_rs=(
            restore_manifest_storage_flip_readiness_probe_rs
        ),
    )
    current_dependencies = current_manifest_dependency_rows(
        restore_execution_effects_packet_summary=restore_execution_effects_packet_summary,
        same_effects_visibility_packet_summary=same_effects_visibility_packet_summary,
        no_dual_closeout_observation_summary=no_dual_closeout_observation_summary,
    )
    partial_dependency_rows_ready = all(
        row["ready"] for row in current_dependencies.values()
    )

    stop_line = {
        "route_owner_manifest_restore_storage_owner_current_truth_ready": all(manifest.values()),
        "restore_contract_and_handoff_manifest_flip_gate_ready": all(
            contract_and_handoff.values()
        ),
        "manifest_flip_dependency_chain_ready": all(dependencies.values()),
        "restore_manifest_storage_flip_readiness_ready": readiness[
            "restore_manifest_storage_flip_readiness_ready"
        ],
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_manifest_storage_flip_truth_ready"] = all(stop_line.values())

    return {
        "files": {
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "storage_artifact_handoff_fixture": display_path(STORAGE_ARTIFACT_HANDOFF_FIXTURE),
            "restore_handoff_evidence_rs": display_path(RESTORE_HANDOFF_EVIDENCE_RS),
            "restore_external_storage_signoff_audit": display_path(
                RESTORE_EXTERNAL_STORAGE_SIGNOFF_AUDIT
            ),
            "restore_after_effects_acceptance_audit": display_path(
                RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT
            ),
            "broad_api_readiness_audit": display_path(BROAD_API_READINESS_AUDIT),
            "restore_manifest_storage_flip_evidence": display_path(
                RESTORE_MANIFEST_STORAGE_FLIP_EVIDENCE
            ),
            "restore_manifest_storage_flip_readiness_rs": display_path(
                RESTORE_MANIFEST_STORAGE_FLIP_READINESS_RS
            ),
            "restore_manifest_storage_flip_readiness_probe_rs": display_path(
                RESTORE_MANIFEST_STORAGE_FLIP_READINESS_PROBE_RS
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
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "route_owner_manifest": manifest,
            "contract_and_handoff": contract_and_handoff,
            "dependencies": dependencies,
            "manifest_flip_evidence": manifest_flip_evidence,
            "restore_manifest_storage_flip_readiness": readiness,
            "current_manifest_dependency_rows": current_dependencies,
            "docs": docs,
        },
        "current_manifest_dependency_rows": current_dependencies,
        "restore_manifest_storage_flip_readiness": readiness,
        "stop_line": stop_line,
        "restore_manifest_storage_flip_gates": {
            "restore_manifest_storage_flip_truth_ready": stop_line[
                "restore_manifest_storage_flip_truth_ready"
            ],
            "restore_manifest_storage_flip_readiness_ready": readiness[
                "restore_manifest_storage_flip_readiness_ready"
            ],
            "route_owner_manifest_restore_storage_flip_shape_ready": stop_line[
                "restore_manifest_storage_flip_truth_ready"
            ],
            # Default is
            # `"route_owner_manifest_restore_storage_flip_ready": False`;
            # a current accepted manifest flip summary can flip only this
            # manifest gate and its upstream dependency visibility, not restore
            # runtime handoff, storage/artifact handoff, broad /api, or Python
            # retirement.
            "route_owner_manifest_restore_storage_flip_ready": manifest_flip_evidence[
                "route_owner_manifest_restore_storage_flip_ready"
            ],
            "external_storage_signoff_for_restore_transfer_ready": manifest_flip_evidence[
                "external_storage_signoff_for_restore_transfer_ready"
            ],
            "rollback_after_rust_restore_effects_ready": manifest_flip_evidence[
                "rollback_after_rust_restore_effects_ready"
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
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "required_manifest_flip_fields": required_manifest_flip_fields(),
        "non_claims": [
            "This audit defines the restore route-owner manifest storage flip proof shape only.",
            "Current ready dependency rows are partial prerequisites only, not route-owner manifest storage flip.",
            "It does not prove route-owner manifest storage flip.",
            "It does not prove external storage sign-off.",
            "It does not prove a live restore execution effects packet.",
            "It does not prove same-effects Python rollback visibility.",
            "It does not prove no-dual-consumer or duplicate-closeout observation after rollback.",
            "It does not prove rollback after Rust restore effects.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
        "conclusion": (
            "Restore route-owner manifest storage flip proof shape is explicit: the "
            "current manifest keeps restore trigger storage and restore/import writes "
            "Python-owned, while future flip evidence must update the route family, "
            "owner dimensions, rollback target, accepted evidence refs, approval ref, "
            "audit command, stop-line, and the same restore execution effects, visibility, "
            "no-dual, accepted upload effect paths, and fallback/orphan observations accepted "
            "by external storage sign-off after rollback/sign-off gates close. Current "
            "repo truth can bind current prerequisite rows and a valid accepted "
            "manifest flip summary, but storage/"
            "artifact handoff, broad /api cutover, and Python retirement remain false."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit restore route-owner manifest storage flip proof shape without "
            "claiming the manifest flip or storage/artifact handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        storage_artifact_handoff_fixture=_read(STORAGE_ARTIFACT_HANDOFF_FIXTURE),
        restore_handoff_evidence_rs=_read(RESTORE_HANDOFF_EVIDENCE_RS),
        external_storage_signoff_audit=_read(RESTORE_EXTERNAL_STORAGE_SIGNOFF_AUDIT),
        acceptance_audit=_read(RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT),
        broad_api_readiness_audit=_read(BROAD_API_READINESS_AUDIT),
        restore_manifest_storage_flip_readiness_rs=_read(
            RESTORE_MANIFEST_STORAGE_FLIP_READINESS_RS
        ),
        restore_manifest_storage_flip_readiness_probe_rs=_read(
            RESTORE_MANIFEST_STORAGE_FLIP_READINESS_PROBE_RS
        ),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        restore_manifest_storage_flip_summary=_read_json_if_exists(
            RESTORE_MANIFEST_STORAGE_FLIP_EVIDENCE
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
    print(f"[restore-manifest-storage-flip-truth] wrote {display_path(summary_path)}")
    print(
        json.dumps(
            summary["restore_manifest_storage_flip_gates"],
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["stop_line"]["restore_manifest_storage_flip_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
