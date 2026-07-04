#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/long-tail-crud-current/summary.json"

LONG_TAIL_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_long_tail_crud_owner_truth.py"
PUBLIC_ROUTE_FAMILY_MATRIX_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_public_route_family_matrix_truth.py"
)
ROUTE_OWNER_MANIFEST_SCHEMA_CURRENT = (
    REPO_ROOT / ".omx/artifacts/route-owner-manifest-schema-current/summary.json"
)
PHASE5_COMPLETION_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
)
ERROR_REPORT_CURRENT_MATERIALIZER = (
    REPO_ROOT / "scripts/materialize_backend_rust_error_report_current.py"
)

MAIN_APP = REPO_ROOT / "backend/app/main.py"
CHARACTERS_ROUTER = REPO_ROOT / "backend/app/routers/characters.py"
CALENDAR_ROUTER = REPO_ROOT / "backend/app/routers/calendar.py"
STICKERS_ROUTER = REPO_ROOT / "backend/app/routers/stickers.py"
USER_PROFILES_ROUTER = REPO_ROOT / "backend/app/routers/user_profiles.py"
PROMPTS_ROUTER = REPO_ROOT / "backend/app/routers/prompts.py"
PROMPT_SCHEMES_ROUTER = REPO_ROOT / "backend/app/routers/prompt_schemes.py"
MODEL_PRESETS_ROUTER = REPO_ROOT / "backend/app/routers/model_presets.py"
MODEL_CONFIG_ROUTER = REPO_ROOT / "backend/app/routers/model_config.py"
ERROR_REPORTS_ROUTER = REPO_ROOT / "backend/app/routers/error_reports.py"
CHARACTER_SERVICE = REPO_ROOT / "backend/app/services/character.py"
STICKER_SERVICE = REPO_ROOT / "backend/app/services/sticker.py"
USER_PROFILE_SERVICE = REPO_ROOT / "backend/app/services/user_profile.py"
PROMPT_SERVICE = REPO_ROOT / "backend/app/services/prompt.py"
MODEL_PRESET_SERVICE = REPO_ROOT / "backend/app/services/model_preset.py"
MODEL_CONFIG_SERVICE = REPO_ROOT / "backend/app/services/model_config.py"
ERROR_LOG_SERVICE = REPO_ROOT / "backend/app/services/error_log.py"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    "It does not prove generated-image/media Vision or broad storage/artifact ownership handoff.",
    "It does not prove cron/TaskIQ diary or moments runtime handoff.",
    "It does not prove auto_fill_if_due/table_fill-all/writeback finalize ownership transfer.",
    "It does not prove approval/review closure.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_long_tail_truth_summary() -> dict[str, Any]:
    audit = _load_module(LONG_TAIL_AUDIT, "audit_backend_rust_long_tail_crud_owner_truth")
    return audit.build_summary(
        main_app=MAIN_APP.read_text(),
        characters_router=CHARACTERS_ROUTER.read_text(),
        calendar_router=CALENDAR_ROUTER.read_text(),
        stickers_router=STICKERS_ROUTER.read_text(),
        user_profiles_router=USER_PROFILES_ROUTER.read_text(),
        prompts_router=PROMPTS_ROUTER.read_text(),
        prompt_schemes_router=PROMPT_SCHEMES_ROUTER.read_text(),
        model_presets_router=MODEL_PRESETS_ROUTER.read_text(),
        model_config_router=MODEL_CONFIG_ROUTER.read_text(),
        error_reports_router=ERROR_REPORTS_ROUTER.read_text(),
        character_service=CHARACTER_SERVICE.read_text(),
        sticker_service=STICKER_SERVICE.read_text(),
        user_profile_service=USER_PROFILE_SERVICE.read_text(),
        prompt_service=PROMPT_SERVICE.read_text(),
        model_preset_service=MODEL_PRESET_SERVICE.read_text(),
        model_config_service=MODEL_CONFIG_SERVICE.read_text(),
        error_log_service=ERROR_LOG_SERVICE.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        phase3_execution_plan=PHASE3_EXECUTION_PLAN.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        long_tail_summary=None,
    )


def _build_public_route_family_matrix_summary() -> dict[str, Any]:
    audit = _load_module(
        PUBLIC_ROUTE_FAMILY_MATRIX_AUDIT,
        "audit_backend_rust_public_route_family_matrix_truth",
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
        python_main=MAIN_APP.read_text(),
        nginx_conf=(REPO_ROOT / "nginx.conf").read_text(),
        entrypoint=(REPO_ROOT / "docker-entrypoint.sh").read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        broad_public_api_audit=(
            REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
        ).read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        route_family_owner_transfer_summary=None,
    )


def _build_route_owner_manifest_schema_summary() -> dict[str, Any]:
    current = _read_json_if_exists(ROUTE_OWNER_MANIFEST_SCHEMA_CURRENT)
    if current is not None:
        return current
    audit = _load_module(
        REPO_ROOT / "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py",
        "audit_backend_rust_route_owner_manifest_schema_truth",
    )
    return audit.build_summary(
        public_route_family_contracts_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
        ).read_text(),
        public_route_family_fixture=(
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        nginx_conf=(REPO_ROOT / "nginx.conf").read_text(),
        entrypoint=(REPO_ROOT / "docker-entrypoint.sh").read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        route_owner_manifest_schema_summary=None,
    )


def _build_phase5_completion_summary() -> dict[str, Any]:
    audit = _load_module(
        PHASE5_COMPLETION_AUDIT,
        "audit_backend_rust_phase5_completion_readiness_truth",
    )
    return audit.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        phase_e_g_gap_audit=(
            REPO_ROOT / "scripts/audit_backend_rust_phase_e_g_gap_truth.py"
        ).read_text(),
        route_owner_readiness_audit=(
            REPO_ROOT
            / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
        ).read_text(),
        phase5_blocker_audit=(
            REPO_ROOT / "scripts/audit_backend_rust_phase5_blocker_truth.py"
        ).read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        phase5_completion_summary=_read_json_if_exists(
            REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
        ),
        phase_e_g_gap_partial_progress_summary=_read_json_if_exists(
            REPO_ROOT
            / ".omx/artifacts/phase-e-g-after-remaining-flow-blocker-fields-v3/summary.json"
        ),
        storage_artifact_blocker_summary=_read_json_if_exists(
            REPO_ROOT
            / ".omx/artifacts/storage-artifact-blocker-after-restore-prereqs-binding/summary.json"
        ),
    )


def _build_error_report_current_summary() -> dict[str, Any]:
    materializer = _load_module(
        ERROR_REPORT_CURRENT_MATERIALIZER,
        "materialize_backend_rust_error_report_current",
    )
    return materializer.build_summary(truth_summary=materializer._build_truth_summary())


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(
    *,
    long_tail_truth_summary: dict[str, Any],
    public_route_family_matrix_summary: dict[str, Any],
    route_owner_manifest_schema_summary: dict[str, Any],
    phase5_completion_summary: dict[str, Any],
    error_report_current_summary: dict[str, Any],
) -> dict[str, Any]:
    long_tail_stop = long_tail_truth_summary.get("stop_line")
    if not isinstance(long_tail_stop, dict):
        long_tail_stop = {}
    route_stop = public_route_family_matrix_summary.get("stop_line")
    if not isinstance(route_stop, dict):
        route_stop = {}
    schema_stop = route_owner_manifest_schema_summary.get("stop_line")
    if not isinstance(schema_stop, dict):
        schema_stop = {}
    phase5_stop = phase5_completion_summary.get("stop_line")
    if not isinstance(phase5_stop, dict):
        phase5_stop = {}
    error_checks = error_report_current_summary.get("checks")
    if not isinstance(error_checks, dict):
        error_checks = {}

    long_tail_truth_ready = long_tail_stop.get("long_tail_crud_owner_truth_ready") is True
    route_matrix_ready = route_stop.get("public_route_family_matrix_truth_ready") is True
    schema_ready = schema_stop.get("g004_schema_gate_ready") is True
    phase5_ready = phase5_stop.get("phase5_completion_truth_ready") is True
    broad_api_default_unchanged = route_stop.get("python_gateway_truth_ready") is True
    exact_error_report_ready = (
        error_report_current_summary.get("current_binding_ready") is True
        and error_checks.get("route_family_retirement_current_ready") is True
    )

    route_family_retirement_ready = long_tail_truth_ready
    cleanup_runtime_ready = long_tail_truth_ready and (
        error_checks.get("maintenance_cleanup_boundary_preserved") is True
    )
    dependency_ready = (
        long_tail_truth_ready
        and route_matrix_ready
        and schema_ready
        and phase5_ready
        and broad_api_default_unchanged
    )
    nonclaims_ready = dependency_ready
    current_ready = (
        route_family_retirement_ready
        and exact_error_report_ready
        and cleanup_runtime_ready
        and dependency_ready
        and nonclaims_ready
    )

    stop_line = {
        "long_tail_crud_owner_truth_ready": long_tail_truth_ready,
        "public_route_family_matrix_truth_ready": route_matrix_ready,
        "route_owner_manifest_schema_truth_ready": schema_ready,
        "phase5_completion_truth_ready": phase5_ready,
        "broad_api_default_unchanged": broad_api_default_unchanged,
    }

    return {
        "summary_kind": "long_tail_crud_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "long_tail_crud_audit": _display(LONG_TAIL_AUDIT),
            "public_route_family_matrix_audit": _display(PUBLIC_ROUTE_FAMILY_MATRIX_AUDIT),
            "route_owner_manifest_schema_current": _display(
                ROUTE_OWNER_MANIFEST_SCHEMA_CURRENT
            ),
            "phase5_completion_audit": _display(PHASE5_COMPLETION_AUDIT),
            "error_report_current_materializer": _display(
                ERROR_REPORT_CURRENT_MATERIALIZER
            ),
            "main_app": _display(MAIN_APP),
            "error_log_service": _display(ERROR_LOG_SERVICE),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "phase3_execution_plan": _display(PHASE3_EXECUTION_PLAN),
        },
        "checks": {
            "long_tail_crud_owner_truth_ready": long_tail_truth_ready,
            "public_route_family_matrix_truth_ready": route_matrix_ready,
            "route_owner_manifest_schema_truth_ready": schema_ready,
            "phase5_completion_truth_ready": phase5_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "long_tail_route_family_retirement_ready": route_family_retirement_ready,
            "exact_error_report_route_family_ready": exact_error_report_ready,
            "cleanup_runtime_boundary_ready": cleanup_runtime_ready,
            "long_tail_crud_dependency_chain_ready": dependency_ready,
            "long_tail_crud_nonclaims_preserved": nonclaims_ready,
        },
        "long_tail_route_family_retirement": _ready_ref(
            route_family_retirement_ready,
            _display(MAIN_APP),
            (
                "Python FastAPI has no mounted long-tail public router rollback target; "
                "characters, calendar, stickers, user-profiles, provider/model/prompt/settings, "
                "and exact error-report create are Rust-owned public route families."
            ),
        ),
        "exact_error_report_route_family": _ready_ref(
            exact_error_report_ready,
            _display(ERROR_REPORT_CURRENT_MATERIALIZER),
            (
                "Exact /api/v1/error-reports frontend create is a Rust-owned route-family "
                "with no mounted Python error-report rollback target."
            ),
        ),
        "cleanup_runtime_boundary": _ready_ref(
            cleanup_runtime_ready,
            _display(ERROR_LOG_SERVICE),
            "Error-log cleanup runtime remains separate from frontend error-report create route ownership.",
        ),
        "stop_line": stop_line,
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_stop_line": long_tail_stop,
        "conclusion": (
            "Long-tail CRUD current evidence is source-bound to Rust-owned public "
            "route-family retirement with no mounted Python rollback targets for "
            "characters, calendar, stickers, user-profiles, provider/model/prompt/settings, "
            "and exact error-report create. It preserves non-claims for generated-image/media "
            "Vision and broad storage/artifact ownership, cron/TaskIQ diary or moments runtime, "
            "auto_fill_if_due/table_fill-all/writeback finalize ownership, approval/review "
            "closure, Phase 5 decommission, and Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize long-tail CRUD current evidence without claiming storage, "
            "cron/runtime, approval, Phase 5, or Python retirement closure."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/long-tail-crud-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(
        long_tail_truth_summary=_build_long_tail_truth_summary(),
        public_route_family_matrix_summary=_build_public_route_family_matrix_summary(),
        route_owner_manifest_schema_summary=_build_route_owner_manifest_schema_summary(),
        phase5_completion_summary=_build_phase5_completion_summary(),
        error_report_current_summary=_build_error_report_current_summary(),
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[long-tail-crud-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
