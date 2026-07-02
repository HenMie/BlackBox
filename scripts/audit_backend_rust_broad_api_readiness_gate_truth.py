#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

DB_OWNERSHIP_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_db_migration_ownership_truth.py"
RUNTIME_SCHEDULER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
ROUTE_OWNER_SCHEMA_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py"
ROUTE_FAMILY_FLIP_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_route_family_flip_gate_truth.py"
STORAGE_SPLIT_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_split_gate_truth.py"
OBSERVABILITY_SECURITY_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_observability_security_gate_truth.py"
BROAD_API_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
PUBLIC_ROUTE_FAMILY_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_public_route_family_matrix_truth.py"
BROAD_API_CUTOVER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/broad-api-cutover-current/summary.json"
)
BROAD_PUBLIC_API_BLOCKER_CURRENT_PARTIAL_PROGRESS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "broad-public-api-after-p0-p3-blocker-fields-v3"
    / "summary.json"
)

PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

EXPECTED_PREREQUISITE_AUDITS = {
    "phase1_db_migration": "audit_backend_rust_db_migration_ownership_truth.py",
    "phase2_runtime_scheduler": "audit_backend_rust_runtime_scheduler_blocker_truth.py",
    "phase3_route_owner_schema": "audit_backend_rust_route_owner_manifest_schema_truth.py",
    "phase4_route_family_flip_gate": "audit_backend_rust_route_family_flip_gate_truth.py",
    "phase5_storage_artifact_split_gate": "audit_backend_rust_storage_artifact_split_gate_truth.py",
    "phase6_observability_security_gate": "audit_backend_rust_observability_security_gate_truth.py",
}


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
        / f"backend-rust-broad-api-readiness-gate-truth-{now_utc_compact()}"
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


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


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


def _location_block(nginx_conf: str, location_line: str) -> str:
    lines = nginx_conf.splitlines()
    for idx, line in enumerate(lines):
        if line.strip() != location_line:
            continue
        block_lines = [line]
        depth = line.count("{") - line.count("}")
        for block_line in lines[idx + 1 :]:
            block_lines.append(block_line)
            depth += block_line.count("{") - block_line.count("}")
            if depth == 0:
                break
        return "\n".join(block_lines)
    return ""


def audit_prerequisite_truth_sources(
    *,
    db_ownership_audit: str,
    runtime_scheduler_audit: str,
    route_owner_schema_audit: str,
    route_family_flip_audit: str,
    storage_split_audit: str,
    observability_security_audit: str,
) -> dict[str, bool]:
    return {
        "phase1_db_migration_gate_is_truth_only_not_schema_cutover": _has_all(
            _normalize(db_ownership_audit),
            "db_migration_ownership_truth_ready",
            "schema_cutover_ready",
            "Alembic",
            "Python SQLAlchemy",
            "SQLx",
            "rollback-compatible schema policy evidence",
        ),
        "phase2_runtime_scheduler_gate_remains_blocker_truth": _has_all(
            _normalize(runtime_scheduler_audit),
            "runtime_scheduler_blocker_truth_ready",
            "runtime/scheduler handoff is now a completed source-bound readiness dependency for the runtime/scheduler lane only",
            "**not** storage/artifact handoff",
            "**not** completed Python retirement",
            "Python TaskIQ files remain rollback/reference and historical evidence",
        ),
        "phase3_route_owner_schema_gate_is_machine_verifiable_schema_only": _has_all(
            _normalize(route_owner_schema_audit),
            "route_owner_manifest_schema_truth_ready",
            "route_family",
            "traffic_owner",
            "rollback_target",
            "nginx_env_knob",
            "audit_command",
            "phase_gate",
            "stop_line",
            "does not authorize broad public `/api` cutover",
        ),
        "phase4_route_family_flip_gate_keeps_all_rows_cutover_false": _has_all(
            _normalize(route_family_flip_audit),
            "route_family_flip_gate_truth_ready",
            "every route-family row stays cutover_ready=false",
            "an explicit G-coded family gate plus stop-line blockers",
            "job/scheduler-sensitive rows preserve runtime boundary language",
            "Broad /api still routes through DEFAULT_API_UPSTREAM",
            "defaults to Rust",
            "not route-family owner transfer",
            "Phase 5 completion",
            "Python retirement",
        ),
        "phase5_storage_split_gate_is_ready_but_handoff_blocked": _has_all(
            _normalize(storage_split_audit),
            "storage_artifact_split_gate_truth_ready",
            "storage_artifact_handoff_ready",
            "cleanup_ownership_ready",
            "external_storage_signoff_ready",
            "restore_artifact_partial_prerequisites_ready",
            "not storage/artifact ownership handoff",
            "not broad public `/api` cutover",
            "not Python retirement",
        ),
        "phase6_observability_security_gate_is_ready_but_not_signoff": _has_all(
            _normalize(observability_security_audit),
            "observability_security_gate_truth_ready",
            "production_security_signoff_ready",
            "broad_api_cutover_ready",
            "python_retirement_ready",
            "not production security sign-off",
            "not broad public `/api` cutover",
            "not Python retirement",
        ),
    }


def audit_route_family_rows_and_rollback_evidence(
    *,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
    broad_api_blocker_audit: str,
    public_route_family_audit: str,
) -> tuple[dict[str, bool], dict[str, Any]]:
    rows = public_route_family_fixture["contracts"]
    route_rows = {row["route_family"]: row for row in rows}
    manifest_normalized = _normalize(route_owner_manifest)
    broad_audit_normalized = _normalize(broad_api_blocker_audit)
    matrix_audit_normalized = _normalize(public_route_family_audit)

    row_summary = {
        "total_rows": len(rows),
        "cutover_ready_true_rows": [row["route_family"] for row in rows if row.get("cutover_ready")],
        "rows_missing_rollback": [row["route_family"] for row in rows if not row.get("rollback_target")],
        "rows_missing_audit_command": [row["route_family"] for row in rows if not row.get("audit_command")],
        "rows_missing_stop_line": [row["route_family"] for row in rows if not row.get("stop_line")],
        "rows_without_default_api_fallback": [
            row["route_family"]
            for row in rows
            if "DEFAULT_API_UPSTREAM" not in row.get("gateway_surface", "")
        ],
        "python_owned_or_hybrid_rows": [
            row["route_family"]
            for row in rows
            if row.get("traffic_owner", "").startswith("Python")
            or row.get("traffic_owner", "").startswith("hybrid")
        ],
        "rust_owned_rows": [
            row["route_family"]
            for row in rows
            if row.get("traffic_owner", "").startswith("Rust")
        ],
        "non_rust_residual_rows": [
            row["route_family"]
            for row in rows
            if not row.get("traffic_owner", "").startswith("Rust")
        ],
        "rows_with_unclassified_owner": [
            row["route_family"]
            for row in rows
            if not (
                row.get("traffic_owner", "").startswith("Rust")
                or row.get("traffic_owner", "").startswith("Python")
                or row.get("traffic_owner", "").startswith("hybrid")
            )
        ],
    }

    required_rows = {
        "/api/v1/auth",
        "/api/v1/error-reports",
        "/api/v1/data backup public-read GET family",
        "/api/v1/data export trigger + download",
        "/api/v1/data backup trigger",
        "/api/v1/data restore trigger",
        "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models",
        "/api/v1/admin*",
        "/api/v1/conversations + chat import",
        "/api/v1/memory",
        "/api/v1/media",
    }

    return {
        "route_family_fixture_has_expected_rows_and_all_cutover_blocked": len(rows) >= 21
        and required_rows.issubset(route_rows)
        and row_summary["cutover_ready_true_rows"] == [],
        "route_family_rows_have_rollback_audit_stop_lines_and_default_fallbacks": row_summary[
            "rows_missing_rollback"
        ]
        == []
        and row_summary["rows_missing_audit_command"] == []
        and row_summary["rows_missing_stop_line"] == []
        and row_summary["rows_without_default_api_fallback"] == [],
        "route_family_rows_are_rust_owned_or_explicit_residual_not_cutover": len(
            row_summary["rust_owned_rows"]
        )
        > 0
        and row_summary["rows_with_unclassified_owner"] == []
        and row_summary["cutover_ready_true_rows"] == []
        and all(
            "residual" in row.get("traffic_owner", "").lower()
            or "residual" in row.get("route_family", "").lower()
            or "residual" in row.get("stop_line", "").lower()
            for row in rows
            if not row.get("traffic_owner", "").startswith("Rust")
        ),
        "manifest_and_existing_matrix_audits_keep_broad_api_blocked": _has_all(
            manifest_normalized,
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "does not authorize broad public `/api` cutover",
            "does not authorize Python retirement",
        )
        and _has_all(
            broad_audit_normalized,
            "phase_f_broad_cutover_ready",
            "leader_only_f3_cutover_allowed_now",
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
            "storage/artifact",
            "Python retirement",
        )
        and _has_all(
            matrix_audit_normalized,
            "public_route_family_matrix_truth_ready",
            "broad public `/api` now lands on Rust through `DEFAULT_API_UPSTREAM`",
            "route-family exact/regex exceptions remain executable beneath the Rust default",
            "restore/import runtime closeout beyond those routes, scheduler/runtime, storage/artifact handoff, approval/review closure, and Python retirement remain nonclaims",
        ),
    }, row_summary



def _route_family_cutover_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("owner_transfer_ready") is True
        and status.get("cutover_ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def _gateway_default_cutover_ready(summary: dict[str, Any]) -> bool:
    gateway = summary.get("gateway_default_cutover")
    if not isinstance(gateway, dict):
        gateway = summary.get("gateway")
    if not isinstance(gateway, dict):
        return False
    default_points_to_rust = (
        gateway.get("default_api_upstream_flipped_to_rust") is True
        or gateway.get("default_api_upstream") == "RUST_API_UPSTREAM"
        or gateway.get("default_api_upstream_points_to") == "RUST_API_UPSTREAM"
        or gateway.get("default_api_upstream_points_to") == "rust"
    )
    return (
        default_points_to_rust
        and isinstance(gateway.get("evidence_ref"), str)
        and bool(gateway.get("evidence_ref"))
    )


def broad_api_cutover_summary_gates(
    broad_api_cutover_summary: dict[str, Any] | None,
    *,
    expected_route_families: list[str],
) -> dict[str, bool]:
    if not broad_api_cutover_summary:
        return {
            "broad_api_cutover_current_ready": False,
            "all_route_families_owner_transfer_ready": False,
            "gateway_default_cutover_ready": False,
            "cutover_dependency_chain_ready": False,
            "broad_api_cutover_nonclaims_preserved": False,
        }

    route_families = broad_api_cutover_summary.get("route_families")
    if not isinstance(route_families, dict):
        route_families = broad_api_cutover_summary.get("domains")
    if not isinstance(route_families, dict):
        route_families = {}

    all_route_families_ready = all(
        _route_family_cutover_ready(route_families.get(route_family))
        for route_family in expected_route_families
    )
    gateway_ready = _gateway_default_cutover_ready(broad_api_cutover_summary)

    stop_line = broad_api_cutover_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("broad_api_cutover_ready") is True
        and stop_line.get("route_family_owner_transfer_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is True
        and stop_line.get("production_security_signoff_ready") is True
    )

    non_claims = " ".join(broad_api_cutover_summary.get("non_claims", []))
    nonclaims_preserved = "It does not prove Python retirement." in non_claims
    cutover_ready = (
        all_route_families_ready
        and gateway_ready
        and dependency_ready
        and nonclaims_preserved
    )
    return {
        "broad_api_cutover_current_ready": cutover_ready,
        "all_route_families_owner_transfer_ready": all_route_families_ready,
        "gateway_default_cutover_ready": gateway_ready,
        "cutover_dependency_chain_ready": dependency_ready,
        "broad_api_cutover_nonclaims_preserved": nonclaims_preserved,
    }


def broad_public_api_blocker_current_partial_progress_from_summary(
    broad_public_api_blocker_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(broad_public_api_blocker_summary, dict):
        return {
            "broad_public_api_blocker_current_partial_progress_ready": False,
            "broad_public_api_blocker_truth_ready": False,
            "p0_p3_status_current_partial_progress_ready": False,
            "p0_p3_status_truth_ready": False,
            "phase5_blocker_current_partial_progress_ready": False,
            "phase5_blocker_truth_ready": False,
            "phase5_completion_still_blocked": False,
            "storage_artifact_partial_progress_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "broad_public_api_cutover_still_blocked": False,
            "python_retirement_still_blocked": False,
            "safe_current_lane_still_bounded_prep": False,
            "remaining_flow_plan_still_approval_first_only": False,
            "phase_e_g_gap_closure_still_blocked": False,
            "broad_api_readiness_current_partial_progress_ready": False,
            "broad_api_readiness_gate_truth_ready": False,
            "phase_f_broad_cutover_still_blocked": False,
            "leader_only_f3_cutover_still_blocked": False,
        }

    stop_line = broad_public_api_blocker_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    progress = broad_public_api_blocker_summary.get(
        "p0_p3_status_current_partial_progress"
    )
    if not isinstance(progress, dict):
        progress = {}
    phase_f = broad_public_api_blocker_summary.get("phase_f_readiness")
    if not isinstance(phase_f, dict):
        phase_f = {}

    broad_public_api_blocker_truth_ready = (
        stop_line.get("broad_public_api_blocker_truth_ready") is True
    )
    p0_p3_status_current_partial_progress_ready = (
        progress.get("p0_p3_status_current_partial_progress_ready") is True
    )
    p0_p3_status_truth_ready = progress.get("p0_p3_status_truth_ready") is True
    phase5_blocker_current_partial_progress_ready = (
        progress.get("phase5_blocker_current_partial_progress_ready") is True
    )
    phase5_blocker_truth_ready = progress.get("phase5_blocker_truth_ready") is True
    phase5_completion_still_blocked = (
        progress.get("phase5_completion_still_blocked") is True
    )
    storage_artifact_partial_progress_ready = (
        progress.get("storage_artifact_partial_progress_ready") is True
    )
    storage_artifact_handoff_still_blocked = (
        progress.get("storage_artifact_handoff_still_blocked") is True
    )
    broad_public_api_cutover_still_blocked = (
        progress.get("broad_public_api_cutover_still_blocked") is True
    )
    python_retirement_still_blocked = (
        progress.get("python_retirement_still_blocked") is True
    )
    safe_current_lane_still_bounded_prep = (
        progress.get("safe_current_lane_still_bounded_prep") is True
    )
    remaining_flow_plan_still_approval_first_only = (
        progress.get("remaining_flow_plan_still_approval_first_only") is True
    )
    phase_e_g_gap_closure_still_blocked = (
        progress.get("phase_e_g_gap_closure_still_blocked") is True
    )
    broad_api_readiness_current_partial_progress_ready = (
        progress.get("broad_api_readiness_current_partial_progress_ready") is True
    )
    broad_api_readiness_gate_truth_ready = (
        progress.get("broad_api_readiness_gate_truth_ready") is True
    )
    phase_f_broad_cutover_still_blocked = (
        progress.get("phase_f_broad_cutover_still_blocked") is True
        and phase_f.get("phase_f_broad_cutover_ready") is False
    )
    leader_only_f3_cutover_still_blocked = (
        progress.get("leader_only_f3_cutover_still_blocked") is True
        and phase_f.get("leader_only_f3_cutover_allowed_now") is False
    )

    partial_progress_ready = (
        broad_public_api_blocker_truth_ready
        and p0_p3_status_current_partial_progress_ready
        and p0_p3_status_truth_ready
        and phase5_blocker_current_partial_progress_ready
        and phase5_blocker_truth_ready
        and phase5_completion_still_blocked
        and storage_artifact_partial_progress_ready
        and storage_artifact_handoff_still_blocked
        and broad_public_api_cutover_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane_still_bounded_prep
        and remaining_flow_plan_still_approval_first_only
        and phase_e_g_gap_closure_still_blocked
        and broad_api_readiness_current_partial_progress_ready
        and broad_api_readiness_gate_truth_ready
        and phase_f_broad_cutover_still_blocked
        and leader_only_f3_cutover_still_blocked
    )
    return {
        "broad_public_api_blocker_current_partial_progress_ready": (
            partial_progress_ready
        ),
        "broad_public_api_blocker_truth_ready": (
            broad_public_api_blocker_truth_ready
        ),
        "p0_p3_status_current_partial_progress_ready": (
            p0_p3_status_current_partial_progress_ready
        ),
        "p0_p3_status_truth_ready": p0_p3_status_truth_ready,
        "phase5_blocker_current_partial_progress_ready": (
            phase5_blocker_current_partial_progress_ready
        ),
        "phase5_blocker_truth_ready": phase5_blocker_truth_ready,
        "phase5_completion_still_blocked": phase5_completion_still_blocked,
        "storage_artifact_partial_progress_ready": (
            storage_artifact_partial_progress_ready
        ),
        "storage_artifact_handoff_still_blocked": (
            storage_artifact_handoff_still_blocked
        ),
        "broad_public_api_cutover_still_blocked": (
            broad_public_api_cutover_still_blocked
        ),
        "python_retirement_still_blocked": python_retirement_still_blocked,
        "safe_current_lane_still_bounded_prep": (
            safe_current_lane_still_bounded_prep
        ),
        "remaining_flow_plan_still_approval_first_only": (
            remaining_flow_plan_still_approval_first_only
        ),
        "phase_e_g_gap_closure_still_blocked": (
            phase_e_g_gap_closure_still_blocked
        ),
        "broad_api_readiness_current_partial_progress_ready": (
            broad_api_readiness_current_partial_progress_ready
        ),
        "broad_api_readiness_gate_truth_ready": broad_api_readiness_gate_truth_ready,
        "phase_f_broad_cutover_still_blocked": (
            phase_f_broad_cutover_still_blocked
        ),
        "leader_only_f3_cutover_still_blocked": (
            leader_only_f3_cutover_still_blocked
        ),
    }


def audit_gateway_default_and_blocker_truth(
    *,
    nginx_conf: str,
    entrypoint: str,
    phase5_blockers: str,
) -> dict[str, bool]:
    normalized_nginx = _normalize(nginx_conf)
    normalized_entrypoint = _normalize(entrypoint)
    broad_api_block = _location_block(nginx_conf, "location /api/ {")
    default_fallback_block = _location_block(nginx_conf, "location @default_api_upstream {")
    blocker_rows = _table_rows(phase5_blockers, "## Current blocker matrix")
    broad_row = next(
        (
            row
            for row in blocker_rows
            if row.get("Blocker") == "Broad public `/api` route ownership now defaults to Rust"
        ),
        {},
    )
    return {
        "nginx_broad_api_uses_default_api_upstream_indirection": _has_all(
            normalized_nginx,
            "env DEFAULT_API_UPSTREAM;",
            "location /api/ {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
        )
        and "proxy_pass http://${DEFAULT_API_UPSTREAM};" in broad_api_block
        and "proxy_pass http://${DEFAULT_API_UPSTREAM};" in default_fallback_block,
        "entrypoint_default_api_upstream_defaults_to_rust_with_override": _has_all(
            normalized_entrypoint,
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-$rust_api_upstream}"',
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export TOKEN_USAGE_API_UPSTREAM="${TOKEN_USAGE_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export ERROR_REPORTS_API_UPSTREAM="${ERROR_REPORTS_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
        )
        and 'default_api_upstream="127.0.0.1:${RUST_API_PORT:-8080}"'
        in normalized_entrypoint
        and 'default_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"'
        in normalized_entrypoint,
        "phase5_blocker_matrix_keeps_rust_ingress_downstream_nonclaims": _has_all(
            broad_row.get("Current ownership truth", ""),
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "public ingress only",
            "restore/import runtime closeout",
            "storage/artifact ownership",
            "scheduler/runtime handoff",
            "approval/review closure",
            "Rust-only production verification",
            "Python retirement",
        )
        and _has_all(
            broad_row.get("Why Phase 5 is still blocked", ""),
            "Broad public `/api` ingress no longer blocks Phase 5",
            "does not prove restore/import runtime closeout",
            "does not prove storage/artifact handoff",
            "does not prove scheduler/runtime handoff",
            "does not prove approval/review closure",
            "does not prove Rust-only production verification",
            "does not prove Python retirement",
        ),
    }


def audit_docs_index(*, backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    verification_section = _section(
        verification_evidence,
        "## Broad API readiness gate truth audit",
    )
    verification_normalized = _normalize(verification_section)
    return {
        "readme_indexes_broad_api_readiness_gate_truth_audit": _has_all(
            readme_section,
            "`audit_backend_rust_broad_api_readiness_gate_truth.py`",
            "G008 broad `/api` readiness gate truth executable",
            "Phase 1-6 prerequisite gates are now machine-verifiable",
            "all route-family rows still keep `cutover_ready=false`",
            "broad public `/api` remains on `DEFAULT_API_UPSTREAM`",
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "public ingress only",
            "not route-family owner transfer",
            "not Python retirement",
            "broad public API blocker current partial-progress context",
            "p0_p3_status_current_partial_progress",
            "broad_api_readiness_current_partial_progress_ready=true",
            "broad_api_readiness_gate_truth_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "storage/artifact ownership handoff, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked",
        ),
        "verification_indexes_broad_api_readiness_gate_truth_command": _has_all(
            verification_normalized,
            "python3 scripts/audit_backend_rust_broad_api_readiness_gate_truth.py --artifacts-dir .omx/artifacts/broad-api-readiness-gate-truth-audit",
            "Phase 1-6 prerequisite gate artifacts are present and machine-verifiable",
            "all route-family rows keep rollback evidence, audit commands, stop-lines, and `cutover_ready=false`",
            "broad public `/api` remains on `DEFAULT_API_UPSTREAM` while DEFAULT_API_UPSTREAM now defaults to Rust",
        ),
        "verification_keeps_broad_api_readiness_nonclaims_explicit": _has_all(
            verification_section,
            "does **not** prove broad public `/api` ingress is enough for Phase 5 completion",
            "does **not** prove route-family owner transfer",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove Python retirement",
        ),
        "verification_indexes_broad_public_api_blocker_partial_progress_context": _has_all(
            verification_normalized,
            "broad public API blocker current partial-progress context",
            "p0_p3_status_current_partial_progress",
            "broad_api_readiness_current_partial_progress_ready=true",
            "broad_api_readiness_gate_truth_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "storage/artifact ownership handoff, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked",
        ),
    }


def _ready(results: dict[str, bool]) -> bool:
    return all(results.values())


def build_summary(
    *,
    db_ownership_audit: str,
    runtime_scheduler_audit: str,
    route_owner_schema_audit: str,
    route_family_flip_audit: str,
    storage_split_audit: str,
    observability_security_audit: str,
    broad_api_blocker_audit: str,
    public_route_family_audit: str,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
    nginx_conf: str,
    entrypoint: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    broad_api_cutover_summary: dict[str, Any] | None = None,
    broad_public_api_blocker_partial_progress_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    prerequisites = audit_prerequisite_truth_sources(
        db_ownership_audit=db_ownership_audit,
        runtime_scheduler_audit=runtime_scheduler_audit,
        route_owner_schema_audit=route_owner_schema_audit,
        route_family_flip_audit=route_family_flip_audit,
        storage_split_audit=storage_split_audit,
        observability_security_audit=observability_security_audit,
    )
    route_rows, row_summary = audit_route_family_rows_and_rollback_evidence(
        public_route_family_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
        broad_api_blocker_audit=broad_api_blocker_audit,
        public_route_family_audit=public_route_family_audit,
    )
    gateway_default = audit_gateway_default_and_blocker_truth(
        nginx_conf=nginx_conf,
        entrypoint=entrypoint,
        phase5_blockers=phase5_blockers,
    )
    docs_index = audit_docs_index(
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    broad_api_cutover_current = broad_api_cutover_summary_gates(
        broad_api_cutover_summary,
        expected_route_families=[
            row["route_family"] for row in public_route_family_fixture["contracts"]
        ],
    )
    broad_public_api_blocker_current_partial_progress = (
        broad_public_api_blocker_current_partial_progress_from_summary(
            broad_public_api_blocker_partial_progress_summary
        )
    )

    stop_line = {
        "phase1_6_prerequisite_truth_ready": _ready(prerequisites),
        "route_family_rows_machine_pass_with_rollback_evidence": _ready(route_rows),
        "gateway_default_rust_ingress_nonclaim_ready": _ready(gateway_default),
        "docs_index_ready": _ready(docs_index),
        "broad_api_readiness_gate_truth_ready": False,
        "broad_api_cutover_ready": False,
        "route_family_owner_transfer_ready": False,
        "python_retirement_ready": False,
    }
    stop_line["broad_api_readiness_gate_truth_ready"] = all(
        [
            stop_line["phase1_6_prerequisite_truth_ready"],
            stop_line["route_family_rows_machine_pass_with_rollback_evidence"],
            stop_line["gateway_default_rust_ingress_nonclaim_ready"],
            stop_line["docs_index_ready"],
            not stop_line["broad_api_cutover_ready"],
            not stop_line["route_family_owner_transfer_ready"],
            not stop_line["python_retirement_ready"],
        ]
    )

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            "db_ownership_audit": display_path(DB_OWNERSHIP_AUDIT),
            "runtime_scheduler_audit": display_path(RUNTIME_SCHEDULER_AUDIT),
            "route_owner_schema_audit": display_path(ROUTE_OWNER_SCHEMA_AUDIT),
            "route_family_flip_audit": display_path(ROUTE_FAMILY_FLIP_AUDIT),
            "storage_split_audit": display_path(STORAGE_SPLIT_AUDIT),
            "observability_security_audit": display_path(OBSERVABILITY_SECURITY_AUDIT),
            "broad_api_blocker_audit": display_path(BROAD_API_BLOCKER_AUDIT),
            "public_route_family_audit": display_path(PUBLIC_ROUTE_FAMILY_AUDIT),
            "broad_api_cutover_current_summary": display_path(
                BROAD_API_CUTOVER_CURRENT_SUMMARY
            ),
            "broad_public_api_blocker_current_partial_progress_summary": display_path(
                BROAD_PUBLIC_API_BLOCKER_CURRENT_PARTIAL_PROGRESS_SUMMARY
            ),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "nginx_conf": display_path(NGINX_CONF),
            "docker_entrypoint": display_path(DOCKER_ENTRYPOINT),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "details": {
            "phase1_6_prerequisite_truth": prerequisites,
            "route_family_rows_and_rollback_evidence": route_rows,
            "gateway_default_and_blocker_truth": gateway_default,
            "docs_index": docs_index,
            "broad_api_cutover_current": broad_api_cutover_current,
            "broad_public_api_blocker_current_partial_progress": (
                broad_public_api_blocker_current_partial_progress
            ),
        },
        "row_summary": row_summary,
        "broad_api_cutover_current": broad_api_cutover_current,
        "broad_public_api_blocker_current_partial_progress": (
            broad_public_api_blocker_current_partial_progress
        ),
        "stop_line": stop_line,
        "conclusion": (
            "G008 broad /api readiness gate truth is executable: Phase 1-6 "
            "prerequisite gates are machine-verifiable and every route-family row "
            "has rollback/audit/stop-line evidence while remaining cutover_ready=false. "
            "The broad public /api location still uses DEFAULT_API_UPSTREAM, and "
            "DEFAULT_API_UPSTREAM now defaults to Rust while preserving explicit "
            "override as the rollback knob. This is public ingress readiness proof "
            "only, not route-family owner transfer, storage/artifact handoff, "
            "runtime/scheduler handoff, approval/review closure, Phase 5 "
            "decommission, or Python retirement."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit backend-rust G008 broad /api readiness gate truth without "
            "flipping broad /api or claiming Python retirement."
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
        db_ownership_audit=_read(DB_OWNERSHIP_AUDIT),
        runtime_scheduler_audit=_read(RUNTIME_SCHEDULER_AUDIT),
        route_owner_schema_audit=_read(ROUTE_OWNER_SCHEMA_AUDIT),
        route_family_flip_audit=_read(ROUTE_FAMILY_FLIP_AUDIT),
        storage_split_audit=_read(STORAGE_SPLIT_AUDIT),
        observability_security_audit=_read(OBSERVABILITY_SECURITY_AUDIT),
        broad_api_blocker_audit=_read(BROAD_API_BLOCKER_AUDIT),
        public_route_family_audit=_read(PUBLIC_ROUTE_FAMILY_AUDIT),
        public_route_family_fixture=_read_json(PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        broad_api_cutover_summary=_read_json_if_exists(
            BROAD_API_CUTOVER_CURRENT_SUMMARY
        ),
        broad_public_api_blocker_partial_progress_summary=_read_json_if_exists(
            BROAD_PUBLIC_API_BLOCKER_CURRENT_PARTIAL_PROGRESS_SUMMARY
        ),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "broad-api-readiness-gate-truth-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["broad_api_readiness_gate_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
