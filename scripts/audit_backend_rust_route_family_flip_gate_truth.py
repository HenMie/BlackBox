#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
DB_MIGRATION_ADR = REPO_ROOT / "docs/backend-rust/db-migration-ownership-adr-20260517.md"
RUNTIME_JOB_QUEUE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_runtime_job_queue_contract_truth.py"
)
RUNTIME_SCHEDULER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
)
ROUTE_OWNER_SCHEMA_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
ROUTE_FAMILY_OWNER_TRANSFER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/route-family-owner-transfer-current/summary.json"
)

JOB_DEPENDENT_KEYWORDS = (
    "task",
    "job",
    "cron",
    "sse",
    "generation",
    "generate",
    "cleanup",
    "rebuild",
    "table_fill",
    "backup",
    "export",
    "restore",
    "emission",
    "producer",
    "side effect",
    "worker",
    "runtime",
    "follow-up",
)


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
        / f"backend-rust-route-family-flip-gate-truth-{now_utc_compact()}"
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




def _location_block(nginx_conf: str, location: str) -> str:
    marker = f"location {location} {{"
    start = nginx_conf.find(marker)
    if start == -1:
        return ""
    brace_start = nginx_conf.find("{", start)
    depth = 0
    for idx in range(brace_start, len(nginx_conf)):
        char = nginx_conf[idx]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return nginx_conf[start : idx + 1]
    return ""

def _fixture_rows(fixture_json: str) -> list[dict[str, Any]]:
    payload = json.loads(fixture_json)
    contracts = payload.get("contracts")
    if not isinstance(contracts, list):
        return []
    return [row for row in contracts if isinstance(row, dict)]


def _row_is_job_dependent(row: dict[str, Any]) -> bool:
    scheduler = str(row.get("scheduler_owner", "")).strip().lower()
    if scheduler and scheduler != "n/a":
        return True
    job_owner = str(row.get("job_owner") or row.get("job_emitter_owner") or "").lower()
    if not job_owner or job_owner == "n/a":
        return False
    return any(keyword in job_owner for keyword in JOB_DEPENDENT_KEYWORDS)


def _row_text(row: dict[str, Any]) -> str:
    return _normalize(
        " ".join(
            str(row.get(key, ""))
            for key in (
                "phase_gate",
                "gateway_surface",
                "job_owner",
                "job_emitter_owner",
                "scheduler_owner",
                "storage_owner",
                "storage_artifact_owner",
                "stop_line",
            )
        )
    )


def _has_blocking_language(text: str) -> bool:
    normalized = text.lower()
    return any(
        phrase in normalized
        for phrase in (
            "remain blocked",
            "remain separate",
            "remain required",
            "remains blocked",
            "remains separate",
            "remains required",
            "not ",
            "does not",
            "no broad",
            "separate gate",
            "separate gates",
            "outside",
            "compatibility",
            "fallback",
        )
    )


def audit_fixture_flip_gates(fixture_json: str) -> dict[str, bool]:
    rows = _fixture_rows(fixture_json)
    row_texts = [_row_text(row) for row in rows]
    job_or_scheduler_rows = [
        row
        for row in rows
        if _row_is_job_dependent(row)
        or str(row.get("scheduler_owner", "")).strip().lower() not in {"", "n/a"}
    ]
    broad_default_rows = [
        row
        for row in rows
        if "DEFAULT_API_UPSTREAM" in str(row.get("gateway_surface", ""))
    ]

    return {
        "rows_exist_and_remain_not_cutover_ready": bool(rows)
        and all(row.get("cutover_ready") is False for row in rows),
        "all_rows_have_explicit_route_family_gate": bool(rows)
        and all(
            re.search(r"\bG\d{3}\b", str(row.get("phase_gate", "")))
            and (
                "gate" in str(row.get("phase_gate", "")).lower()
                or "separate gates" in str(row.get("phase_gate", "")).lower()
            )
            for row in rows
        ),
        "row_gates_preserve_current_blockers": bool(rows)
        and all(_has_blocking_language(text) for text in row_texts)
        and any("Python retirement" in text for text in row_texts)
        and any("storage/artifact" in text for text in row_texts)
        and any(
            "runtime/scheduler" in text or "scheduler/runtime" in text
            for text in row_texts
        ),
        "job_or_scheduler_rows_keep_runtime_boundary_language": bool(
            job_or_scheduler_rows
        )
        and all(
            any(
                phrase in _row_text(row).lower()
                for phrase in (
                    "runtime",
                    "scheduler",
                    "worker",
                    "taskiq",
                    "job emission",
                    "job emitter",
                    "enqueue",
                    "cron",
                )
            )
            and _has_blocking_language(_row_text(row))
            for row in job_or_scheduler_rows
        ),
        "gateway_surfaces_keep_default_api_fallback_or_default_owner": bool(broad_default_rows)
        and len(broad_default_rows) == len(rows),
        "stop_lines_keep_no_overclaim_nonclaims": bool(rows)
        and all(
            (
                "not " in str(row.get("stop_line", "")).lower()
                or "remain" in str(row.get("stop_line", "")).lower()
            )
            and row.get("cutover_ready") is False
            for row in rows
        ),
    }


def audit_gateway_default_truth(*, nginx_conf: str, entrypoint: str) -> dict[str, bool]:
    broad_api_block = _normalize(_location_block(nginx_conf, "/api/"))
    normalized_entrypoint = _normalize(entrypoint)
    return {
        "nginx_broad_api_uses_default_api_upstream_variable": _has_all(
            broad_api_block,
            "location /api/",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
        )
        and "proxy_pass http://${RUST_API_UPSTREAM};" not in broad_api_block,
        "entrypoint_defaults_default_api_upstream_to_rust": _has_all(
            normalized_entrypoint,
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'default_api_upstream="127.0.0.1:${RUST_API_PORT:-8080}"',
            'default_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"',
        ),
        "entrypoint_marks_python_paths_rollback_profile_only": _has_all(
            normalized_entrypoint,
            "Legacy Python launch paths in this file are rollback-profile compatibility",
            "The default production Rust/web runtimes use docker-entrypoint-rust.sh",
            'PYTHON_ROLLBACK_ENTRYPOINT="${PYTHON_ROLLBACK_ENTRYPOINT:-1}"',
        ),
    }


def audit_prerequisite_truth_sources(
    *,
    db_migration_adr: str,
    route_owner_manifest: str,
    runtime_job_queue_audit: str,
    runtime_scheduler_audit: str,
    route_owner_schema_audit: str,
) -> dict[str, bool]:
    return {
        "phase1_db_gate_keeps_schema_owner_python_until_approved": _has_all(
            _normalize(db_migration_adr),
            "Alembic + Python SQLAlchemy models remain the authoritative schema migration source",
            "SQLx drift check required",
            "Route-owner coupling",
        ),
        "phase3_schema_gate_is_available_and_schema_only": _has_all(
            route_owner_schema_audit,
            "route_owner_manifest_schema_truth_ready",
            "schema-only G004 proof",
            "does not authorize broad public `/api` cutover",
        ),
        "phase2_runtime_gate_exists_for_job_dependent_rows": _has_all(
            runtime_job_queue_audit,
            "runtime_job_queue_contract_truth_ready",
            "Python TaskIQ scheduler",
        )
        and _has_all(
            runtime_scheduler_audit,
            "runtime_scheduler_blocker_truth_ready",
            "still-Python-owned runtime/scheduler stop lines",
        ),
        "manifest_documents_phase_gated_row_schema_not_cutover": _has_all(
            _normalize(route_owner_manifest),
            "## Machine-readable row schema",
            "This is a schema proof only.",
            "does not authorize broad public `/api` cutover",
            "does not authorize Python retirement",
        ),
    }


def audit_docs(*, readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(readme, "## Current execution addendum"))
    verification_section = _normalize(
        _section(verification_evidence, "## Route-family production flip gate truth audit")
    )
    return {
        "readme_indexes_g005_gate_truth": _has_all(
            readme_section,
            "audit_backend_rust_route_family_flip_gate_truth.py",
            "G048",
            "route-family production flip gate",
            "Phase 2 runtime/scheduler gate",
            "cutover_ready=false",
            "DEFAULT_API_UPSTREAM now defaults to Rust",
        ),
        "verification_evidence_indexes_g005_gate_truth": _has_all(
            verification_section,
            "python3 scripts/audit_backend_rust_route_family_flip_gate_truth.py --artifacts-dir .omx/artifacts/route-family-flip-gate-truth-audit",
            "per-family flip gate",
            "cutover_ready=false",
            "broad public `/api` remains on `DEFAULT_API_UPSTREAM`",
        ),
        "verification_evidence_keeps_nonclaims_explicit": _has_all(
            verification_section,
            "does **not** prove route-family owner transfer",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove Python retirement",
        ),
    }


def _ready(results: dict[str, bool]) -> bool:
    return all(results.values())


def _route_family_transfer_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def route_family_owner_transfer_summary_gates(
    route_family_owner_transfer_summary: dict[str, Any] | None,
    public_route_family_fixture: str,
) -> dict[str, bool]:
    if not route_family_owner_transfer_summary:
        return {
            "route_family_owner_transfer_current_ready": False,
            "all_route_families_transfer_ready": False,
            "route_family_dependency_chain_ready": False,
            "route_family_rollback_ready": False,
            "route_family_nonclaims_preserved": False,
        }

    route_families = route_family_owner_transfer_summary.get("route_families")
    if not isinstance(route_families, dict):
        route_families = route_family_owner_transfer_summary.get("families")
    if not isinstance(route_families, dict):
        route_families = {}
    expected_route_families = [
        str(row.get("route_family", "")) for row in _fixture_rows(public_route_family_fixture)
    ]
    all_families_ready = bool(expected_route_families) and all(
        _route_family_transfer_ready(route_families.get(route_family))
        for route_family in expected_route_families
    )

    stop_line = route_family_owner_transfer_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    rollback_ready = stop_line.get("route_family_rollback_drill_ready") is True
    dependency_ready = (
        stop_line.get("route_family_owner_transfer_ready") is True
        and stop_line.get("public_route_family_matrix_ready") is True
        and stop_line.get("route_family_flip_gate_ready") is True
        and stop_line.get("route_owner_manifest_approval_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("shadow_review_approval_ready") is True
        and rollback_ready
    )

    non_claims = " ".join(route_family_owner_transfer_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        all_families_ready
        and dependency_ready
        and rollback_ready
        and nonclaims_preserved
    )

    return {
        "route_family_owner_transfer_current_ready": current_ready,
        "all_route_families_transfer_ready": all_families_ready,
        "route_family_dependency_chain_ready": dependency_ready,
        "route_family_rollback_ready": rollback_ready,
        "route_family_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    public_route_family_fixture: str,
    route_owner_manifest: str,
    nginx_conf: str,
    entrypoint: str,
    db_migration_adr: str,
    runtime_job_queue_audit: str,
    runtime_scheduler_audit: str,
    route_owner_schema_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    route_family_owner_transfer_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fixture_audit = audit_fixture_flip_gates(public_route_family_fixture)
    gateway_audit = audit_gateway_default_truth(
        nginx_conf=nginx_conf,
        entrypoint=entrypoint,
    )
    prerequisite_audit = audit_prerequisite_truth_sources(
        db_migration_adr=db_migration_adr,
        route_owner_manifest=route_owner_manifest,
        runtime_job_queue_audit=runtime_job_queue_audit,
        runtime_scheduler_audit=runtime_scheduler_audit,
        route_owner_schema_audit=route_owner_schema_audit,
    )
    docs_audit = audit_docs(
        readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    route_family_owner_transfer_current = route_family_owner_transfer_summary_gates(
        route_family_owner_transfer_summary,
        public_route_family_fixture,
    )

    stop_line = {
        "fixture_flip_gates_ready": _ready(fixture_audit),
        "gateway_default_truth_ready": _ready(gateway_audit),
        "prerequisite_truth_sources_ready": _ready(prerequisite_audit),
        "docs_index_ready": _ready(docs_audit),
    }
    stop_line["route_family_flip_gate_truth_ready"] = all(stop_line.values())

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "nginx_conf": display_path(NGINX_CONF),
            "entrypoint": display_path(DOCKER_ENTRYPOINT),
            "db_migration_adr": display_path(DB_MIGRATION_ADR),
            "runtime_job_queue_audit": display_path(RUNTIME_JOB_QUEUE_AUDIT),
            "runtime_scheduler_audit": display_path(RUNTIME_SCHEDULER_AUDIT),
            "route_owner_schema_audit": display_path(ROUTE_OWNER_SCHEMA_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "route_family_owner_transfer_current_summary": display_path(
                ROUTE_FAMILY_OWNER_TRANSFER_CURRENT_SUMMARY
            ),
        },
        "details": {
            "fixture_flip_gates": fixture_audit,
            "gateway_default_truth": gateway_audit,
            "prerequisite_truth_sources": prerequisite_audit,
            "docs_index": docs_audit,
            "route_family_owner_transfer_current": route_family_owner_transfer_current,
        },
        "route_family_owner_transfer_current": route_family_owner_transfer_current,
        "stop_line": stop_line,
        "conclusion": (
            "Route-family production flip gate truth is machine-verifiable: "
            "every route-family row stays cutover_ready=false, every row keeps "
            "an explicit G-coded family gate plus stop-line blockers, and "
            "job/scheduler-sensitive rows preserve runtime boundary language. "
            "Broad /api still routes through DEFAULT_API_UPSTREAM, which now "
            "defaults to Rust; this is public ingress truth and a gate proof, "
            "not route-family owner transfer, Phase 5 completion, or Python "
            "retirement."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit backend-rust route-family production flip gates without "
            "overclaiming route-family transfer or Python retirement."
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
        public_route_family_fixture=_read(PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        db_migration_adr=_read(DB_MIGRATION_ADR),
        runtime_job_queue_audit=_read(RUNTIME_JOB_QUEUE_AUDIT),
        runtime_scheduler_audit=_read(RUNTIME_SCHEDULER_AUDIT),
        route_owner_schema_audit=_read(ROUTE_OWNER_SCHEMA_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        route_family_owner_transfer_summary=_read_json_if_exists(
            ROUTE_FAMILY_OWNER_TRANSFER_CURRENT_SUMMARY
        ),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "route-family-flip-gate-truth-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["route_family_flip_gate_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
