#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/full-replacement-current-plan-current/summary.json"
CURRENT_PLAN_TRUTH = (
    REPO_ROOT / ".omx/artifacts/full-replacement-current-plan-after-phase-d-current/summary.json"
)
PUBLIC_ROUTE_FAMILY_MATRIX = (
    REPO_ROOT
    / ".omx/artifacts/public-route-family-matrix-current/public-route-family-matrix-truth-summary.json"
)
ROUTE_OWNER_SCHEMA = (
    REPO_ROOT
    / ".omx/artifacts/route-owner-manifest-schema-current-binding/route-owner-manifest-schema-truth-summary.json"
)
STORAGE_ARTIFACT_BLOCKER = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-after-phase-d-current-rerun/summary.json"
)
BROAD_API_READINESS = (
    REPO_ROOT
    / ".omx/artifacts/broad-api-readiness-after-broad-public-blocker-fields-v4/broad-api-readiness-gate-truth-summary.json"
)
PHASE5_COMPLETION = (
    REPO_ROOT / ".omx/artifacts/phase5-readiness-after-phase-d-current-rerun/summary.json"
)
FULL_REPLACEMENT_CURRENT_PLAN_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_full_replacement_current_plan_truth.py"
)
PUBLIC_ROUTE_FAMILY_MATRIX_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_public_route_family_matrix_truth.py"
)
ROUTE_OWNER_SCHEMA_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py"
)
STORAGE_ARTIFACT_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
)
BROAD_API_READINESS_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_broad_api_readiness_gate_truth.py"
)
PHASE5_COMPLETION_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
)
STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS = (
    REPO_ROOT
    / ".omx/artifacts"
    / "storage-artifact-handoff-matrix-current-restore-prereqs"
    / "storage-artifact-handoff-matrix-truth-summary.json"
)
RESTORE_AFTER_EFFECTS_CURRENT_BOUND_PROOF_ROWS = (
    REPO_ROOT / ".omx/artifacts/restore-after-effects-current-bound-proof-rows/summary.json"
)
RESTORE_AFTER_EFFECTS_ROLLBACK_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
)

REQUIRED_NON_CLAIMS = [
    "not broad public `/api` cutover",
    "not storage/artifact ownership handoff",
    "not runtime/scheduler handoff",
    "not route-family migration completion",
    "not Phase 5 decommission",
    "not Python retirement",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return _read_json(path)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _ready_ref(ready: bool, evidence_ref: str) -> dict[str, Any]:
    return {"ready": bool(ready), "evidence_ref": evidence_ref if ready else ""}


def _stop_line(summary: dict[str, Any]) -> dict[str, Any]:
    return _dict(summary.get("stop_line"))


def _current_plan_truth_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    partial = _dict(summary.get("full_replacement_current_plan_partial_progress"))
    storage = _dict(summary.get("storage_artifact_partial_progress"))
    broad = _dict(summary.get("broad_api_readiness_current_partial_progress"))
    current_plan_truth_ready = (
        stop_line.get("full_replacement_current_plan_truth_ready") is True
    )
    storage_still_blocked = (
        storage.get("storage_artifact_handoff_still_blocked") is True
    )
    broad_cutover_still_blocked = (
        broad.get("broad_api_cutover_still_blocked") is True
        or broad.get("broad_public_api_cutover_still_blocked") is True
    )
    route_family_transfer_still_blocked = (
        broad.get("route_family_owner_transfer_still_blocked") is True
        or broad.get("leader_only_f3_cutover_still_blocked") is True
    )
    python_retirement_still_blocked = (
        broad.get("python_retirement_still_blocked") is True
        or storage.get("python_retirement_still_blocked") is True
    )
    safe_bounded_prep = (
        partial.get("safe_current_lane_still_bounded_prep") is True
        or broad.get("safe_current_lane_still_bounded_prep") is True
        or (
            current_plan_truth_ready
            and storage_still_blocked
            and broad_cutover_still_blocked
            and route_family_transfer_still_blocked
            and python_retirement_still_blocked
        )
    )
    approval_first = (
        partial.get("remaining_flow_plan_still_approval_first_only") is True
        or broad.get("remaining_flow_plan_still_approval_first_only") is True
        or current_plan_truth_ready
    )
    return {
        "full_replacement_current_plan_truth_ready": current_plan_truth_ready,
        "bounded_partial_progress_or_source_truth_ready": (
            partial.get("full_replacement_current_plan_partial_progress_ready") is True
            or current_plan_truth_ready
        ),
        "safe_lane_still_bounded_prep": safe_bounded_prep,
        "remaining_flow_still_approval_first": approval_first,
        "storage_partial_progress_still_blocked": storage_still_blocked,
        "broad_api_partial_progress_still_blocked": (
            broad_cutover_still_blocked
            and route_family_transfer_still_blocked
            and python_retirement_still_blocked
        ),
    }


def _public_route_family_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    row_summary = _dict(summary.get("row_summary"))
    return {
        "public_route_family_matrix_truth_ready": stop_line.get(
            "public_route_family_matrix_truth_ready"
        )
        is True,
        "route_family_cutover_rows_still_empty_or_absent": row_summary.get(
            "cutover_ready_true_rows", []
        )
        == [],
    }


def _route_owner_schema_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    return {
        "route_owner_manifest_schema_truth_ready": stop_line.get(
            "route_owner_manifest_schema_truth_ready"
        )
        is True
        or stop_line.get("g004_schema_gate_ready") is True,
    }


def _storage_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    storage_current = _dict(summary.get("storage_artifact_handoff_current"))
    storage_partial = _dict(summary.get("restore_artifact_partial_prerequisites_current"))
    return {
        "storage_artifact_blocker_truth_ready": stop_line.get(
            "storage_artifact_blocker_truth_ready"
        )
        is True,
        "storage_artifact_handoff_still_blocked": storage_current.get(
            "storage_artifact_handoff_current_ready"
        )
        is False,
        "restore_artifact_partial_prerequisites_ready": storage_partial.get(
            "restore_artifact_partial_prerequisites_ready"
        )
        is True,
    }


def _broad_api_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    current = _dict(summary.get("broad_api_cutover_current"))
    progress = _dict(summary.get("broad_public_api_blocker_current_partial_progress"))
    stop_line_blocks_cutover = (
        stop_line.get("broad_api_cutover_ready") is False
        and stop_line.get("route_family_owner_transfer_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )
    bounded_progress = (
        progress.get("phase_f_broad_cutover_still_blocked") is True
        and progress.get("leader_only_f3_cutover_still_blocked") is True
    ) or stop_line_blocks_cutover
    return {
        "broad_api_readiness_gate_truth_ready": stop_line.get(
            "broad_api_readiness_gate_truth_ready"
        )
        is True,
        "broad_api_cutover_ready_false": stop_line.get("broad_api_cutover_ready")
        is False,
        "route_family_owner_transfer_ready_false": stop_line.get(
            "route_family_owner_transfer_ready"
        )
        is False,
        "python_retirement_ready_false": stop_line.get("python_retirement_ready")
        is False,
        "broad_api_cutover_current_not_ready": current.get(
            "broad_api_cutover_current_ready"
        )
        is False,
        "partial_progress_keeps_owner_transfer_blocked": bounded_progress,
    }


def _phase5_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    readiness = _dict(summary.get("readiness"))
    storage_partial = _dict(summary.get("storage_artifact_partial_progress"))
    return {
        "phase5_completion_truth_ready": stop_line.get(
            "phase5_completion_truth_ready"
        )
        is True,
        "storage_artifact_handoff_still_false": readiness.get(
            "storage_artifact_handoff_ready"
        )
        is False,
        "approval_review_closure_still_false": readiness.get(
            "approval_review_closure_ready"
        )
        is False,
        "python_retirement_still_false": readiness.get("python_retirement_ready")
        is False,
        "restore_storage_partial_progress_ready": storage_partial.get(
            "restore_artifact_partial_prerequisites_ready"
        )
        is True,
    }


def _build_public_route_family_matrix_summary() -> dict[str, Any]:
    audit = _load_module(
        PUBLIC_ROUTE_FAMILY_MATRIX_AUDIT,
        "audit_backend_rust_public_route_family_matrix_truth_for_current_plan",
    )
    return audit.build_summary(
        public_route_family_contracts_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
        ).read_text(),
        public_route_family_fixture=(
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text(),
        app_rs=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        lib_rs=(REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        rust_public_api_mod=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        rust_public_auth=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/auth.rs"
        ).read_text(),
        rust_public_backup=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
        ).read_text(),
        rust_public_error_reports=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/error_reports.rs"
        ).read_text(),
        rust_public_token_usage=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/token_usage.rs"
        ).read_text(),
        rust_public_user_profiles=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/user_profiles.rs"
        ).read_text(),
        rust_public_media=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
        ).read_text(),
        rust_public_diary=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
        ).read_text(),
        rust_public_moments=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
        ).read_text(),
        rust_public_admin=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs"
        ).read_text(),
        rust_public_conversations=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/conversations.rs"
        ).read_text(),
        rust_public_calendar=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/calendar.rs"
        ).read_text(),
        python_main=(REPO_ROOT / "backend/app/main.py").read_text(),
        nginx_conf=(REPO_ROOT / "nginx.conf").read_text(),
        entrypoint=(REPO_ROOT / "docker-entrypoint.sh").read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        broad_public_api_audit=(
            REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        route_family_owner_transfer_summary=None,
    )


def _build_route_owner_manifest_schema_summary() -> dict[str, Any]:
    audit = _load_module(
        ROUTE_OWNER_SCHEMA_AUDIT,
        "audit_backend_rust_route_owner_manifest_schema_truth_for_current_plan",
    )
    return audit.build_summary(
        public_route_family_contracts_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
        ).read_text(),
        public_route_family_fixture=(
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        nginx_conf=(REPO_ROOT / "nginx.conf").read_text(),
        entrypoint=(REPO_ROOT / "docker-entrypoint.sh").read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        route_owner_manifest_schema_summary=None,
    )


def _build_storage_artifact_blocker_summary() -> dict[str, Any]:
    audit = _load_module(
        STORAGE_ARTIFACT_BLOCKER_AUDIT,
        "audit_backend_rust_storage_artifact_blocker_truth_for_current_plan",
    )
    return audit.build_summary(
        phase5_blockers=audit._read(audit.PHASE5_BLOCKERS),
        route_owner_manifest=audit._read(audit.ROUTE_OWNER_MANIFEST),
        backend_rust_readme=audit._read(audit.BACKEND_RUST_README),
        verification_evidence=audit._read(audit.VERIFICATION_EVIDENCE),
        storage_artifact_handoff_current_summary_probe_rs=audit._read(
            audit.STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY_PROBE_RS
        ),
        backup_export_archive_storage_readiness_rs=audit._read(
            audit.BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_RS
        ),
        backup_export_archive_storage_readiness_probe_rs=audit._read(
            audit.BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_PROBE_RS
        ),
        media_generated_image_storage_readiness_rs=audit._read(
            audit.MEDIA_GENERATED_IMAGE_STORAGE_READINESS_RS
        ),
        media_generated_image_storage_readiness_probe_rs=audit._read(
            audit.MEDIA_GENERATED_IMAGE_STORAGE_READINESS_PROBE_RS
        ),
        storage_artifact_blocker_readiness_rs=audit._read(
            audit.STORAGE_ARTIFACT_BLOCKER_READINESS_RS
        ),
        storage_artifact_blocker_readiness_probe_rs=audit._read(
            audit.STORAGE_ARTIFACT_BLOCKER_READINESS_PROBE_RS
        ),
        storage_artifact_handoff_summary=None,
        handoff_matrix_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS
        ),
        restore_after_effects_summary=_read_json_if_exists(
            RESTORE_AFTER_EFFECTS_CURRENT_BOUND_PROOF_ROWS
        ),
        restore_after_effects_rollback_summary=_read_json_if_exists(
            RESTORE_AFTER_EFFECTS_ROLLBACK_CURRENT
        ),
    )


def _build_phase5_completion_summary(
    storage_artifact_blocker: dict[str, Any],
) -> dict[str, Any]:
    audit = _load_module(
        PHASE5_COMPLETION_AUDIT,
        "audit_backend_rust_phase5_completion_readiness_truth_for_current_plan",
    )
    return audit.build_summary(
        phase5_blockers=audit._read(audit.PHASE5_BLOCKERS),
        route_owner_manifest=audit._read(audit.ROUTE_OWNER_MANIFEST),
        phase_e_g_gap_audit=audit._read(audit.PHASE_E_G_GAP_AUDIT),
        route_owner_readiness_audit=audit._read(audit.ROUTE_OWNER_READINESS_AUDIT),
        phase5_blocker_audit=audit._read(audit.PHASE5_BLOCKER_AUDIT),
        backend_rust_readme=audit._read(audit.BACKEND_RUST_README),
        verification_evidence=audit._read(audit.VERIFICATION_EVIDENCE),
        phase5_completion_summary=None,
        phase_e_g_gap_partial_progress_summary=audit._read_json_if_exists(
            audit.PHASE_E_G_GAP_CURRENT_PARTIAL_PROGRESS_SUMMARY
        ),
        storage_artifact_blocker_summary=storage_artifact_blocker,
        restore_external_storage_signoff_current_summary=None,
        restore_manifest_storage_flip_current_summary=None,
        storage_approval_current_summary=None,
        cleanup_handoff_current_summary=None,
        approval_review_closure_current_summary=None,
        rust_only_production_verification_current_summary=None,
    )


def _build_broad_api_readiness_summary() -> dict[str, Any]:
    audit = _load_module(
        BROAD_API_READINESS_AUDIT,
        "audit_backend_rust_broad_api_readiness_gate_truth_for_current_plan",
    )
    return audit.build_summary(
        db_ownership_audit=audit._read(audit.DB_OWNERSHIP_AUDIT),
        runtime_scheduler_audit=audit._read(audit.RUNTIME_SCHEDULER_AUDIT),
        route_owner_schema_audit=audit._read(audit.ROUTE_OWNER_SCHEMA_AUDIT),
        route_family_flip_audit=audit._read(audit.ROUTE_FAMILY_FLIP_AUDIT),
        storage_split_audit=audit._read(audit.STORAGE_SPLIT_AUDIT),
        observability_security_audit=audit._read(audit.OBSERVABILITY_SECURITY_AUDIT),
        broad_api_blocker_audit=audit._read(audit.BROAD_API_BLOCKER_AUDIT),
        public_route_family_audit=audit._read(audit.PUBLIC_ROUTE_FAMILY_AUDIT),
        public_route_family_fixture=audit._read_json(audit.PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=audit._read(audit.ROUTE_OWNER_MANIFEST),
        nginx_conf=audit._read(audit.NGINX_CONF),
        entrypoint=audit._read(audit.DOCKER_ENTRYPOINT),
        phase5_blockers=audit._read(audit.PHASE5_BLOCKERS),
        backend_rust_readme=audit._read(audit.BACKEND_RUST_README),
        verification_evidence=audit._read(audit.VERIFICATION_EVIDENCE),
        broad_api_cutover_summary=None,
        broad_public_api_blocker_partial_progress_summary=None,
    )


def _build_current_plan_truth_summary(
    *,
    broad_api_readiness: dict[str, Any],
    phase5_completion: dict[str, Any],
) -> dict[str, Any]:
    audit = _load_module(
        FULL_REPLACEMENT_CURRENT_PLAN_AUDIT,
        "audit_backend_rust_full_replacement_current_plan_truth_for_current_plan",
    )
    return audit.build_summary(
        current_plan=audit._read(audit.CURRENT_PLAN),
        route_owner_manifest=audit._read(audit.ROUTE_OWNER_MANIFEST),
        phase5_blockers=audit._read(audit.PHASE5_BLOCKERS),
        phase_e_board=audit._read(audit.PHASE_E_BOARD),
        nginx_conf=audit._read(audit.NGINX_CONF),
        docker_entrypoint=audit._read(audit.DOCKER_ENTRYPOINT),
        docker_compose=audit._read(audit.DOCKER_COMPOSE),
        python_main=audit._read(audit.PYTHON_MAIN),
        taskiq_broker=audit._read(audit.TASKIQ_BROKER),
        taskiq_scheduler=audit._read(audit.TASKIQ_SCHEDULER),
        rust_cargo=audit._read(audit.RUST_CARGO),
        rust_api_main=audit._read(audit.RUST_API_MAIN),
        rust_api_app=audit._read(audit.RUST_API_APP),
        broad_public_api_audit=audit._read(audit.BROAD_PUBLIC_API_AUDIT),
        broad_api_readiness_audit=audit._read(audit.BROAD_API_READINESS_AUDIT),
        phase5_completion_audit=audit._read(audit.PHASE5_COMPLETION_AUDIT),
        backend_rust_readme=audit._read(audit.BACKEND_RUST_README),
        verification_evidence=audit._read(audit.VERIFICATION_EVIDENCE),
        current_plan_summary=None,
        broad_api_readiness_summary=broad_api_readiness,
        phase5_completion_summary=phase5_completion,
    )


def _load_or_build(
    path: Path, builder, source_built_ref: str
) -> tuple[dict[str, Any], str]:
    current = _read_json_if_exists(path)
    if current is not None:
        return current, _display(path)
    built = builder()
    return built, source_built_ref


def _build_payload(paths: dict[str, Path]) -> dict[str, Any]:
    storage_artifact_blocker, storage_ref = _load_or_build(
        paths["storage_artifact_blocker"],
        _build_storage_artifact_blocker_summary,
        f"{_display(STORAGE_ARTIFACT_BLOCKER_AUDIT)}#build_summary",
    )
    phase5_completion, phase5_ref = _load_or_build(
        paths["phase5_completion"],
        lambda: _build_phase5_completion_summary(storage_artifact_blocker),
        f"{_display(PHASE5_COMPLETION_AUDIT)}#build_summary",
    )
    broad_api_readiness, broad_ref = _load_or_build(
        paths["broad_api_readiness"],
        _build_broad_api_readiness_summary,
        f"{_display(BROAD_API_READINESS_AUDIT)}#build_summary",
    )
    current_plan_truth, current_ref = _load_or_build(
        paths["current_plan_truth"],
        lambda: _build_current_plan_truth_summary(
            broad_api_readiness=broad_api_readiness,
            phase5_completion=phase5_completion,
        ),
        f"{_display(FULL_REPLACEMENT_CURRENT_PLAN_AUDIT)}#build_summary",
    )
    public_route_family_matrix, matrix_ref = _load_or_build(
        paths["public_route_family_matrix"],
        _build_public_route_family_matrix_summary,
        f"{_display(PUBLIC_ROUTE_FAMILY_MATRIX_AUDIT)}#build_summary",
    )
    route_owner_schema, schema_ref = _load_or_build(
        paths["route_owner_schema"],
        _build_route_owner_manifest_schema_summary,
        f"{_display(ROUTE_OWNER_SCHEMA_AUDIT)}#build_summary",
    )
    return {
        "current_plan_truth": current_plan_truth,
        "public_route_family_matrix": public_route_family_matrix,
        "route_owner_schema": route_owner_schema,
        "storage_artifact_blocker": storage_artifact_blocker,
        "broad_api_readiness": broad_api_readiness,
        "phase5_completion": phase5_completion,
        "source_refs": {
            "current_plan_truth": current_ref,
            "public_route_family_matrix": matrix_ref,
            "route_owner_schema": schema_ref,
            "storage_artifact_blocker": storage_ref,
            "broad_api_readiness": broad_ref,
            "phase5_completion": phase5_ref,
        },
    }


def build_summary(
    *,
    current_plan_truth: dict[str, Any],
    public_route_family_matrix: dict[str, Any],
    route_owner_schema: dict[str, Any],
    storage_artifact_blocker: dict[str, Any],
    broad_api_readiness: dict[str, Any],
    phase5_completion: dict[str, Any],
    source_refs: dict[str, str],
) -> dict[str, Any]:
    current_plan_checks = _current_plan_truth_checks(current_plan_truth)
    route_family_checks = _public_route_family_checks(public_route_family_matrix)
    route_owner_checks = _route_owner_schema_checks(route_owner_schema)
    storage_checks = _storage_checks(storage_artifact_blocker)
    broad_api_checks = _broad_api_checks(broad_api_readiness)
    phase5_checks = _phase5_checks(phase5_completion)

    phase0_ready = all(current_plan_checks.values()) and all(route_owner_checks.values())
    prep_ready = all(storage_checks.values()) and all(route_family_checks.values())
    broad_api_stop_ready = all(broad_api_checks.values())
    python_retirement_stop_ready = all(phase5_checks.values())

    stop_line = {
        "full_replacement_current_plan_truth_ready": all(current_plan_checks.values()),
        "public_route_family_matrix_truth_ready": route_family_checks[
            "public_route_family_matrix_truth_ready"
        ],
        "route_owner_manifest_schema_truth_ready": route_owner_checks[
            "route_owner_manifest_schema_truth_ready"
        ],
        "storage_artifact_blocker_truth_ready": storage_checks[
            "storage_artifact_blocker_truth_ready"
        ],
        "phase5_completion_truth_ready": phase5_checks[
            "phase5_completion_truth_ready"
        ],
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }

    return {
        "generated_at": _now_utc(),
        "summary_kind": "full_replacement_current_plan_current",
        "scope": "Full replacement current evidence summary; bounded prep only, no cutover authorization",
        "source_refs": source_refs,
        "phase0_truth_freeze_evidence": _ready_ref(
            phase0_ready,
            f"{source_refs['current_plan_truth']}#stop_line.full_replacement_current_plan_truth_ready;"
            f"{source_refs['route_owner_schema']}#stop_line.route_owner_manifest_schema_truth_ready",
        ),
        "runtime_storage_route_prep_evidence": _ready_ref(
            prep_ready,
            f"{source_refs['storage_artifact_blocker']}#restore_artifact_partial_prerequisites_current;"
            f"{source_refs['public_route_family_matrix']}#stop_line.public_route_family_matrix_truth_ready",
        ),
        "broad_api_stop_line_evidence": _ready_ref(
            broad_api_stop_ready,
            f"{source_refs['broad_api_readiness']}#stop_line.broad_api_cutover_ready=false",
        ),
        "python_retirement_stop_line_evidence": _ready_ref(
            python_retirement_stop_ready,
            f"{source_refs['phase5_completion']}#readiness.python_retirement_ready=false",
        ),
        "checks": {
            "current_plan_truth": current_plan_checks,
            "public_route_family_matrix": route_family_checks,
            "route_owner_schema": route_owner_checks,
            "storage_artifact_blocker": storage_checks,
            "broad_api_readiness": broad_api_checks,
            "phase5_completion": phase5_checks,
        },
        "stop_line": stop_line,
        "non_claims": REQUIRED_NON_CLAIMS,
        "conclusion": (
            "Full replacement current-plan evidence is bound for bounded prep only: "
            "Phase 0 truth freeze, runtime/storage/route-family prep context, broad API stop-line, "
            "and Python-retirement stop-line are ready as evidence, while broad /api cutover, "
            "storage/artifact handoff, runtime/scheduler handoff, route-family migration completion, "
            "Phase 5 decommission, and Python retirement remain non-claims."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the full replacement current-plan current summary from existing "
            "truth/partial-progress artifacts without authorizing broad /api cutover."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--current-plan-truth", type=Path, default=CURRENT_PLAN_TRUTH)
    parser.add_argument("--public-route-family-matrix", type=Path, default=PUBLIC_ROUTE_FAMILY_MATRIX)
    parser.add_argument("--route-owner-schema", type=Path, default=ROUTE_OWNER_SCHEMA)
    parser.add_argument("--storage-artifact-blocker", type=Path, default=STORAGE_ARTIFACT_BLOCKER)
    parser.add_argument("--broad-api-readiness", type=Path, default=BROAD_API_READINESS)
    parser.add_argument("--phase5-completion", type=Path, default=PHASE5_COMPLETION)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    paths = {
        "current_plan_truth": args.current_plan_truth,
        "public_route_family_matrix": args.public_route_family_matrix,
        "route_owner_schema": args.route_owner_schema,
        "storage_artifact_blocker": args.storage_artifact_blocker,
        "broad_api_readiness": args.broad_api_readiness,
        "phase5_completion": args.phase5_completion,
    }
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    payload = build_summary(**_build_payload(paths))
    _write_json(output, payload)
    phase0_ready = payload["phase0_truth_freeze_evidence"]["ready"]
    prep_ready = payload["runtime_storage_route_prep_evidence"]["ready"]
    broad_api_stop_ready = payload["broad_api_stop_line_evidence"]["ready"]
    python_stop_ready = payload["python_retirement_stop_line_evidence"]["ready"]
    current_ready = all(
        [phase0_ready, prep_ready, broad_api_stop_ready, python_stop_ready]
    )
    print(f"[full-replacement-current-plan-current] wrote {_display(output)}")
    print(
        json.dumps(
            {
                "phase0_truth_freeze_evidence_ready": phase0_ready,
                "runtime_storage_route_prep_evidence_ready": prep_ready,
                "broad_api_stop_line_evidence_ready": broad_api_stop_ready,
                "python_retirement_stop_line_evidence_ready": python_stop_ready,
                "full_replacement_plan_current_evidence_ready": current_ready,
            },
            indent=2,
        )
    )
    return 0 if current_ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
