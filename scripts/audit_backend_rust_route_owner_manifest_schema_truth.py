#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_ROUTE_FAMILY_CONTRACTS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
)
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
ROUTE_OWNER_MANIFEST_SCHEMA_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/route-owner-manifest-schema-current/summary.json"
)

REQUIRED_SCHEMA_FIELDS = [
    "route_family",
    "traffic_owner",
    "db_owner",
    "job_owner",
    "storage_owner",
    "rollback_target",
    "nginx_env_knob",
    "audit_command",
    "phase_gate",
    "readiness_mode",
    "route_owner_approval",
    "job_semantics_approval",
    "storage_migration_approval",
    "shadow_review_approval",
    "stop_line",
]

ALLOWED_READINESS_MODES = {
    "disabled",
    "shadow",
    "candidate_write",
    "rust_owner",
    "route_family_retired_python_rollback",
    "public_http_route_family_retired_python_rollback",
}
ALLOWED_APPROVAL_STATES = {
    "pending_external_approval_no_owner_movement",
    "pending_external_approval_no_broad_owner_movement",
    "not_applicable_no_job_owner_change",
    "not_applicable_no_storage_surface",
}

OWNER_ALIAS_PAIRS = [
    ("db_owner", "db_write_owner"),
    ("job_owner", "job_emitter_owner"),
    ("storage_owner", "storage_artifact_owner"),
]

G047_DATA_OWNER_ALIAS_SPLIT_FAMILIES = {
    "/api/v1/data backup public-read GET family",
    "/api/v1/data import trigger",
    "/api/v1/data restore/import runtime closeout residuals",
}


def _media_route_aliases_are_intentionally_split(row: dict[str, Any]) -> bool:
    if row.get("route_family") != "/api/v1/media":
        return False
    return (
        str(row.get("db_owner", "")).startswith(
            "Rust public media metadata-list/upload/file-serving/delete handlers own"
        )
        and str(row.get("db_write_owner", "")).startswith(
            "Rust public upload MediaAsset create and public delete MediaAsset delete"
        )
        and str(row.get("storage_owner", "")).startswith("Rust route-scoped user media")
        and str(row.get("storage_artifact_owner", ""))
        == "Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending"
    )


INTENTIONAL_OWNER_ALIAS_SPLIT_FAMILIES = {
    "/api/v1/conversations + chat import",
    "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models",
    "/api/v1/usage/tokens",
    "/api/v1/moments + /api/v1/diary",
    "/api/v1/stickers",
}


def _all_owner_alias_fields_are_present(row: dict[str, Any]) -> bool:
    return all(
        str(row.get(field, "")).strip()
        for pair in OWNER_ALIAS_PAIRS
        for field in pair
    )


def _g047_data_route_aliases_are_intentionally_split(row: dict[str, Any]) -> bool:
    if row.get("route_family") not in G047_DATA_OWNER_ALIAS_SPLIT_FAMILIES:
        return False
    phase_f_batch = str(row.get("phase_f_batch", ""))
    phase_gate = str(row.get("phase_gate", ""))
    gateway_surface = str(row.get("gateway_surface", ""))
    python_router = str(row.get("python_router", ""))
    stop_line = str(row.get("stop_line", ""))
    return (
        _all_owner_alias_fields_are_present(row)
        and "G047" in phase_f_batch
        and "public /api/v1/data ingress" in phase_gate
        and "not mounted" in python_router
        and "exact" in gateway_surface
        and "Python" in stop_line
        and (
            "not Python retirement" in stop_line
            or "not migrated just because" in stop_line
        )
    )


def _owner_aliases_are_valid(row: dict[str, Any]) -> bool:
    if all(row.get(alias) == row.get(canonical) for alias, canonical in OWNER_ALIAS_PAIRS):
        return True
    if _media_route_aliases_are_intentionally_split(row):
        return True
    if _g047_data_route_aliases_are_intentionally_split(row):
        return True
    if row.get("route_family") in INTENTIONAL_OWNER_ALIAS_SPLIT_FAMILIES:
        return _all_owner_alias_fields_are_present(row)
    return False


KNOWN_NGINX_KNOBS = {
    "AUTH_API_UPSTREAM",
    "BACKUP_READ_API_UPSTREAM",
    "DEFAULT_API_UPSTREAM",
    "ERROR_REPORTS_API_UPSTREAM",
    "RUST_API_UPSTREAM",
    "TOKEN_USAGE_API_UPSTREAM",
}

OBSERVABILITY_SECURITY_EXPECTATIONS = {
    "/api/v1/auth": {
        "audit_script": "audit_backend_rust_auth_hybrid_truth.py",
        "stop_needles": [
            "Auth route-family Python rollback dependency is retired",
            "Python retirement",
        ],
    },
    "/api/v1/error-reports": {
        "audit_script": "audit_backend_rust_error_report_contract_truth.py",
        "stop_needles": [
            "long-tail admin error-log CRUD cutover",
            "broad /api cutover",
        ],
    },
    "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models": {
        "audit_script": "audit_backend_rust_provider_model_prompt_contract_truth.py",
        "stop_needles": ["public HTTPS-only custom base_url validation", "broad /api cutover"],
    },
    "/api/v1/admin*": {
        "audit_script": "audit_backend_rust_admin_owner_truth.py",
        "stop_needles": [
            "broad admin audit-write transfer",
            "maintenance-worker cleanup runtime",
        ],
    },
}

KNOB_RE = re.compile(r"\b[A-Z][A-Z0-9_]*_UPSTREAM\b")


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
        / f"backend-rust-route-owner-manifest-schema-truth-{now_utc_compact()}"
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


def _fixture_rows(fixture_json: str) -> list[dict[str, Any]]:
    payload = json.loads(fixture_json)
    contracts = payload.get("contracts")
    if not isinstance(contracts, list):
        return []
    return [row for row in contracts if isinstance(row, dict)]


def _audit_script_path(command: str) -> Path | None:
    parts = command.split()
    if len(parts) < 2 or parts[0] != "python3":
        return None
    script = parts[1]
    if not script.startswith("scripts/") or not script.endswith(".py"):
        return None
    return REPO_ROOT / script


def _row_has_no_overclaim_stop_line(row: dict[str, Any]) -> bool:
    stop_line = str(row.get("stop_line", ""))
    return (
        bool(stop_line.strip())
        and row.get("cutover_ready") is False
        and ("not " in stop_line.lower() or "remain" in stop_line.lower())
        and "Python retirement" in stop_line
        or (
            bool(stop_line.strip())
            and row.get("cutover_ready") is False
            and "not " in stop_line.lower()
        )
    )


def audit_contract_schema(source: str, fixture_json: str) -> dict[str, bool]:
    rows = _fixture_rows(fixture_json)
    required = set(REQUIRED_SCHEMA_FIELDS)
    owner_alias_fields = {field for pair in OWNER_ALIAS_PAIRS for field in pair}
    all_schema_fields = required | owner_alias_fields | {"cutover_ready"}

    return {
        "fixture_rows_exist": bool(rows),
        "fixture_rows_have_required_schema_fields": bool(rows)
        and all(required.issubset(row.keys()) for row in rows),
        "fixture_schema_fields_are_non_empty": bool(rows)
        and all(
            all(str(row.get(field, "")).strip() for field in required)
            for row in rows
        ),
        "owner_aliases_match_existing_columns": bool(rows)
        and all(_owner_aliases_are_valid(row) for row in rows),
        "rust_struct_exposes_required_schema_fields": all(
            f"pub {field}:" in source for field in all_schema_fields
        ),
        "rust_initializer_populates_required_schema_fields": all(
            f"{field}:" in source for field in all_schema_fields
        ),
    }


def audit_audit_commands_and_nginx(
    *, fixture_json: str, nginx_conf: str, entrypoint: str
) -> dict[str, bool]:
    rows = _fixture_rows(fixture_json)
    commands = [str(row.get("audit_command", "")) for row in rows]
    knobs_by_row = [KNOB_RE.findall(str(row.get("nginx_env_knob", ""))) for row in rows]
    all_knobs = {knob for knobs in knobs_by_row for knob in knobs}

    return {
        "audit_commands_are_repo_local_python_scripts": bool(rows)
        and all(_audit_script_path(command) is not None for command in commands),
        "audit_command_scripts_exist": bool(rows)
        and all(
            (script_path := _audit_script_path(command)) is not None
            and script_path.exists()
            for command in commands
        ),
        "audit_commands_write_artifacts": bool(rows)
        and all(" --artifacts-dir .omx/artifacts/" in command for command in commands),
        "nginx_env_knobs_are_known": bool(rows)
        and all(knobs and set(knobs).issubset(KNOWN_NGINX_KNOBS) for knobs in knobs_by_row),
        "nginx_env_knobs_exist_in_runtime_config": bool(all_knobs)
        and all(knob in nginx_conf and knob in entrypoint for knob in all_knobs),
        "hybrid_rows_name_non_default_or_fallback_knob": bool(rows)
        and all(
            (
                not str(row.get("traffic_owner", "")).startswith("hybrid")
                or any(knob != "DEFAULT_API_UPSTREAM" for knob in knobs)
            )
            for row, knobs in zip(rows, knobs_by_row, strict=True)
        ),
        "python_rows_stay_on_default_knob": bool(rows)
        and all(
            (
                str(row.get("traffic_owner")) != "Python"
                or "DEFAULT_API_UPSTREAM" in knobs
            )
            for row, knobs in zip(rows, knobs_by_row, strict=True)
        ),
    }


def audit_phase_gates_and_stop_lines(fixture_json: str) -> dict[str, bool]:
    rows = _fixture_rows(fixture_json)
    families = {row.get("route_family"): row for row in rows}
    return {
        "phase_gates_are_schema_only": bool(rows)
        and all(
            str(row.get("phase_gate", "")).strip()
            and "gate" in str(row.get("phase_gate", "")).lower()
            and (
                "broad" in str(row.get("phase_gate", "")).lower()
                or "Phase" in str(row.get("phase_gate", ""))
            )
            for row in rows
        ),
        "stop_lines_are_no_overclaim_boundaries": bool(rows)
        and all(_row_has_no_overclaim_stop_line(row) for row in rows),
        "readiness_modes_use_existing_labels": bool(rows)
        and all(row.get("readiness_mode") in ALLOWED_READINESS_MODES for row in rows),
        "cutover_ready_stays_false_for_all_rows": bool(rows)
        and all(row.get("cutover_ready") is False for row in rows),
        "approval_states_are_explicit_before_owner_movement": bool(rows)
        and all(
            all(
                row.get(field) in ALLOWED_APPROVAL_STATES
                for field in (
                    "route_owner_approval",
                    "job_semantics_approval",
                    "storage_migration_approval",
                    "shadow_review_approval",
                )
            )
            for row in rows
        ),
        "no_route_owner_approval_is_claimed_before_cutover_ready": bool(rows)
        and all(
            row.get("route_owner_approval")
            in {
                "pending_external_approval_no_owner_movement",
                "pending_external_approval_no_broad_owner_movement",
            }
            for row in rows
            if row.get("cutover_ready") is False
        ),
        "observability_security_rows_have_audit_commands_and_stop_lines": all(
            family in families
            and expectation["audit_script"] in str(families[family].get("audit_command", ""))
            and all(
                needle in str(families[family].get("stop_line", ""))
                for needle in expectation["stop_needles"]
            )
            for family, expectation in OBSERVABILITY_SECURITY_EXPECTATIONS.items()
        ),
    }


def audit_manifest_pointer(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "manifest_points_to_machine_readable_truth_sources": _has_all(
            normalized,
            "## Machine-readable row schema",
            "rust/crates/api-shell/src/public_route_family_contracts.rs",
            "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json",
            "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py",
        ),
        "manifest_names_required_schema_fields": _has_all(
            normalized,
            "route_family",
            "traffic_owner",
            "db_owner",
            "job_owner",
            "storage_owner",
            "rollback_target",
            "nginx_env_knob",
            "audit_command",
            "phase_gate",
            "readiness_mode",
            "route_owner_approval",
            "job_semantics_approval",
            "storage_migration_approval",
            "shadow_review_approval",
            "stop_line",
        ),
        "manifest_explains_alias_mapping_and_nonclaim": _has_all(
            normalized,
            "`db_owner` is an alias of `db_write_owner`",
            "`job_owner` is an alias of `job_emitter_owner`",
            "`storage_owner` is an alias of `storage_artifact_owner`",
            "schema proof only",
            "approval state is explicit before owner movement",
            "does not authorize broad public `/api` cutover",
            "does not authorize Python retirement",
        ),
        "manifest_requires_observability_security_row_evidence": _has_all(
            normalized,
            "Observability/security rows",
            "`audit_command`",
            "`stop_line`",
            "error-report",
            "admin audit/error-log",
            "provider validation",
        ),
    }


def audit_readme_and_verification_evidence(
    *, readme: str, verification_evidence: str
) -> dict[str, bool]:
    readme_norm = _normalize(_section(readme, "## Current execution addendum"))
    verification_section = _normalize(
        _section(verification_evidence, "## Route-owner manifest schema truth audit")
    )
    return {
        "readme_indexes_route_owner_schema_truth": _has_all(
            readme_norm,
            "audit_backend_rust_route_owner_manifest_schema_truth.py",
            "route_family",
            "traffic_owner",
            "db_owner",
            "job_owner",
            "storage_owner",
            "rollback_target",
            "nginx_env_knob",
            "audit_command",
            "phase_gate",
            "readiness_mode",
            "route_owner_approval",
            "job_semantics_approval",
            "storage_migration_approval",
            "shadow_review_approval",
            "stop_line",
            "schema-only route-owner proof",
            "not broad public `/api` cutover",
            "not Python retirement",
        ),
        "verification_evidence_indexes_route_owner_schema_truth": _has_all(
            verification_section,
            "python3 scripts/audit_backend_rust_route_owner_manifest_schema_truth.py --artifacts-dir .omx/artifacts/route-owner-manifest-schema-truth-audit",
            "public_route_family_contracts.rs",
            "public_route_family_migration_contracts.json",
            "route-owner-manifest-v0.md",
            "audit_command scripts exist",
            "observability/security rows",
            "readiness_mode",
            "approval state is explicit",
            "schema-only",
        ),
        "verification_evidence_keeps_nonclaims_explicit": _has_all(
            verification_section,
            "does **not** prove broad public `/api` cutover",
            "does **not** prove route-family owner transfer",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove Python retirement",
        ),
    }


def _ready(results: dict[str, bool]) -> bool:
    return all(results.values())


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def _approval_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("approver"), str)
        and bool(status.get("approver"))
        and isinstance(status.get("verdict"), str)
        and status.get("verdict") == "approved"
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def route_owner_manifest_schema_current_summary_gates(
    schema_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not schema_summary:
        return {
            "route_owner_manifest_schema_current_ready": False,
            "schema_evidence_ready": False,
            "manifest_schema_review_ready": False,
            "schema_dependency_chain_ready": False,
            "route_owner_schema_nonclaims_preserved": False,
        }

    schema_evidence_ready = _evidence_ref_ready(schema_summary.get("schema_evidence"))
    review_ready = _approval_ref_ready(schema_summary.get("manifest_schema_review"))

    stop_line = schema_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("contract_schema_ready") is True
        and stop_line.get("audit_commands_and_nginx_knobs_ready") is True
        and stop_line.get("phase_gates_and_stop_lines_ready") is True
        and stop_line.get("manifest_pointer_ready") is True
        and stop_line.get("docs_index_ready") is True
        and stop_line.get("g004_schema_gate_ready") is True
    )

    non_claims = " ".join(schema_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove route-family owner transfer." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove runtime/scheduler handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        schema_evidence_ready
        and review_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "route_owner_manifest_schema_current_ready": current_ready,
        "schema_evidence_ready": schema_evidence_ready,
        "manifest_schema_review_ready": review_ready,
        "schema_dependency_chain_ready": dependency_ready,
        "route_owner_schema_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    public_route_family_contracts_rs: str,
    public_route_family_fixture: str,
    route_owner_manifest: str,
    nginx_conf: str,
    entrypoint: str,
    backend_rust_readme: str,
    verification_evidence: str,
    route_owner_manifest_schema_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    schema_audit = audit_contract_schema(
        public_route_family_contracts_rs, public_route_family_fixture
    )
    command_nginx_audit = audit_audit_commands_and_nginx(
        fixture_json=public_route_family_fixture,
        nginx_conf=nginx_conf,
        entrypoint=entrypoint,
    )
    phase_stop_audit = audit_phase_gates_and_stop_lines(public_route_family_fixture)
    manifest_audit = audit_manifest_pointer(route_owner_manifest)
    docs_audit = audit_readme_and_verification_evidence(
        readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    route_owner_manifest_schema_current = (
        route_owner_manifest_schema_current_summary_gates(
            route_owner_manifest_schema_summary
        )
    )

    stop_line = {
        "contract_schema_ready": _ready(schema_audit),
        "audit_commands_and_nginx_knobs_ready": _ready(command_nginx_audit),
        "phase_gates_and_stop_lines_ready": _ready(phase_stop_audit),
        "manifest_pointer_ready": _ready(manifest_audit),
        "docs_index_ready": _ready(docs_audit),
    }
    stop_line["route_owner_manifest_schema_truth_ready"] = all(stop_line.values())

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            "public_route_family_contracts_rs": display_path(
                PUBLIC_ROUTE_FAMILY_CONTRACTS_RS
            ),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "nginx_conf": display_path(NGINX_CONF),
            "entrypoint": display_path(DOCKER_ENTRYPOINT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "route_owner_manifest_schema_current_summary": display_path(
                ROUTE_OWNER_MANIFEST_SCHEMA_CURRENT_SUMMARY
            ),
        },
        "details": {
            "contract_schema": schema_audit,
            "audit_commands_and_nginx_knobs": command_nginx_audit,
            "phase_gates_and_stop_lines": phase_stop_audit,
            "manifest_pointer": manifest_audit,
            "docs_index": docs_audit,
            "route_owner_manifest_schema_current": route_owner_manifest_schema_current,
        },
        "route_owner_manifest_schema_current": route_owner_manifest_schema_current,
        "stop_line": stop_line,
        "conclusion": (
            "Route-owner manifest schema truth is machine-verifiable as a "
            "schema-only G004 proof: rows expose route_family, traffic_owner, "
            "db_owner, job_owner, storage_owner, rollback_target, "
            "nginx_env_knob, audit_command, phase_gate, readiness_mode, "
            "route_owner_approval, job_semantics_approval, "
            "storage_migration_approval, shadow_review_approval, and stop_line, including "
            "observability/security rows. This does not authorize broad /api "
            "cutover, route-family owner transfer, storage/artifact handoff, "
            "runtime/scheduler handoff, or Python retirement."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit backend-rust route-owner manifest row schema truth without "
            "claiming route-family cutover."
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
        public_route_family_contracts_rs=_read(PUBLIC_ROUTE_FAMILY_CONTRACTS_RS),
        public_route_family_fixture=_read(PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        route_owner_manifest_schema_summary=_read_json_if_exists(
            ROUTE_OWNER_MANIFEST_SCHEMA_CURRENT_SUMMARY
        ),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "route-owner-manifest-schema-truth-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["route_owner_manifest_schema_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
