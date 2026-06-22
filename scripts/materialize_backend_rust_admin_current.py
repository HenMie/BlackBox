#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/admin-current/summary.json"
ADMIN_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_admin_owner_truth.py"

RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
RUST_PUBLIC_ADMIN = REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs"
MAIN_APP = REPO_ROOT / "backend/app/main.py"
NGINX_CONF = REPO_ROOT / "nginx.conf"
BACKEND_CONFIG = REPO_ROOT / "backend/app/config.py"
ADMIN_ROUTER = REPO_ROOT / "backend/app/routers/admin.py"
ADMIN_MODEL_PRESETS_ROUTER = REPO_ROOT / "backend/app/routers/admin_model_presets.py"
ADMIN_MODEL_TASK_DEFAULTS_ROUTER = (
    REPO_ROOT / "backend/app/routers/admin_model_task_defaults.py"
)
ADMIN_SYSTEM_SETTINGS_ROUTER = (
    REPO_ROOT / "backend/app/routers/admin_system_settings.py"
)
ADMIN_SERVICE = REPO_ROOT / "backend/app/services/admin.py"
ADMIN_MODEL_TASK_DEFAULT_SERVICE = (
    REPO_ROOT / "backend/app/services/admin_model_task_default.py"
)
ERROR_LOG_SERVICE = REPO_ROOT / "backend/app/services/error_log.py"
SYSTEM_SETTINGS_SERVICE = REPO_ROOT / "backend/app/services/system_settings.py"
ADMIN_MODEL_PRESETS_TEST = (
    REPO_ROOT / "backend/tests/api/test_admin_model_presets_router.py"
)
ADMIN_MODEL_TASK_DEFAULTS_TEST = (
    REPO_ROOT / "backend/tests/api/test_admin_model_task_defaults_router.py"
)
ADMIN_SYSTEM_SETTINGS_TEST = (
    REPO_ROOT / "backend/tests/api/test_admin_system_settings_router.py"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    "It does not prove broad Rust admin write/runtime cutover.",
    "It does not prove broad Rust admin runtime transfer beyond maintenance cleanup.",
    "It does not restore a mounted Python admin rollback target.",
    "It does not prove error-log cleanup emitter shutdown.",
    "It does not prove admin/auth boundary merge.",
    "It does not prove broader remaining-domain migration claim.",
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


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_admin_owner_truth", ADMIN_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {ADMIN_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        rust_public_api_mod=RUST_PUBLIC_API_MOD.read_text(),
        rust_public_admin=RUST_PUBLIC_ADMIN.read_text(),
        main_app=MAIN_APP.read_text(),
        nginx_conf=NGINX_CONF.read_text(),
        backend_config=BACKEND_CONFIG.read_text(),
        admin_router=ADMIN_ROUTER.read_text(),
        admin_model_presets_router=ADMIN_MODEL_PRESETS_ROUTER.read_text(),
        admin_model_task_defaults_router=ADMIN_MODEL_TASK_DEFAULTS_ROUTER.read_text(),
        admin_system_settings_router=ADMIN_SYSTEM_SETTINGS_ROUTER.read_text(),
        admin_service=ADMIN_SERVICE.read_text(),
        admin_model_task_default_service=ADMIN_MODEL_TASK_DEFAULT_SERVICE.read_text(),
        error_log_service=ERROR_LOG_SERVICE.read_text(),
        system_settings_service=SYSTEM_SETTINGS_SERVICE.read_text(),
        admin_model_presets_test=ADMIN_MODEL_PRESETS_TEST.read_text(),
        admin_model_task_defaults_test=ADMIN_MODEL_TASK_DEFAULTS_TEST.read_text(),
        admin_system_settings_test=ADMIN_SYSTEM_SETTINGS_TEST.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        phase3_execution_plan=PHASE3_EXECUTION_PLAN.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        admin_summary=None,
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    admin_owner_truth_ready = stop_line.get("admin_owner_truth_ready") is True
    gateway_ready = stop_line.get("nginx_gateway_ready") is True
    sidecar_ready = stop_line.get("rust_admin_sidecars_ready") is True
    main_app_ready = stop_line.get("main_app_ready") is True
    routers_ready = stop_line.get("routers_ready") is True
    services_ready = stop_line.get("services_ready") is True
    manifest_ready = stop_line.get("route_owner_manifest_ready") is True
    tests_ready = stop_line.get("tests_ready") is True

    broad_api_default_unchanged = gateway_ready and main_app_ready and manifest_ready
    cleanup_runtime_fallback_preserved = services_ready and tests_ready
    admin_python_rollback_unmounted = main_app_ready and routers_ready and manifest_ready
    dependency_ready = (
        admin_owner_truth_ready
        and broad_api_default_unchanged
        and cleanup_runtime_fallback_preserved
        and admin_python_rollback_unmounted
    )
    nonclaims_ready = dependency_ready
    current_ready = gateway_ready and sidecar_ready and cleanup_runtime_fallback_preserved and dependency_ready

    return {
        "summary_kind": "admin_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "admin_owner_audit": _display(ADMIN_AUDIT),
            "rust_public_api_mod": _display(RUST_PUBLIC_API_MOD),
            "rust_public_admin": _display(RUST_PUBLIC_ADMIN),
            "nginx_conf": _display(NGINX_CONF),
            "main_app": _display(MAIN_APP),
            "admin_router": _display(ADMIN_ROUTER),
            "admin_model_presets_router": _display(ADMIN_MODEL_PRESETS_ROUTER),
            "admin_model_task_defaults_router": _display(
                ADMIN_MODEL_TASK_DEFAULTS_ROUTER
            ),
            "admin_system_settings_router": _display(ADMIN_SYSTEM_SETTINGS_ROUTER),
            "admin_service": _display(ADMIN_SERVICE),
            "error_log_service": _display(ERROR_LOG_SERVICE),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "phase3_execution_plan": _display(PHASE3_EXECUTION_PLAN),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "admin_owner_truth_ready": admin_owner_truth_ready,
            "nginx_gateway_ready": gateway_ready,
            "rust_admin_sidecars_ready": sidecar_ready,
            "main_app_ready": main_app_ready,
            "routers_ready": routers_ready,
            "services_ready": services_ready,
            "route_owner_manifest_ready": manifest_ready,
            "tests_ready": tests_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "cleanup_runtime_fallback_preserved": cleanup_runtime_fallback_preserved,
            "admin_python_rollback_unmounted": admin_python_rollback_unmounted,
            "admin_dependency_chain_ready": dependency_ready,
            "admin_nonclaims_preserved": nonclaims_ready,
        },
        "admin_gateway_exception": _ready_ref(
            gateway_ready,
            _display(NGINX_CONF),
            (
                "Admin GET/OPTIONS plus narrow system-settings PATCH, task-default "
                "PATCH, error-log DELETE, and cleanup trigger POST can route to Rust "
                "with Python fallback; this is not broad admin cutover."
            ),
        ),
        "admin_sidecar_boundary": _ready_ref(
            sidecar_ready,
            _display(RUST_PUBLIC_ADMIN),
            "Rust admin sidecars are bounded to the audited current exception surface.",
        ),
        "cleanup_runtime_boundary": _ready_ref(
            cleanup_runtime_fallback_preserved,
            _display(ERROR_LOG_SERVICE),
            "Rust maintenance-worker cleanup runtime is owned narrowly; Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target.",
        ),
        "stop_line": {
            "admin_owner_truth_ready": admin_owner_truth_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "cleanup_runtime_fallback_preserved": cleanup_runtime_fallback_preserved,
            "admin_python_rollback_unmounted": admin_python_rollback_unmounted,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Admin current evidence is source-bound to the Rust-owned admin route-family "
            "exception set with no mounted Python admin rollback target. Python admin "
            "routers remain compatibility/reference only, cleanup fallback is not a mounted "
            "route target, and this does not prove scheduler, non-maintenance runtime, "
            "storage/artifact handoff, broad /api cutover, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize admin current evidence without claiming broad admin write/"
            "runtime cutover beyond maintenance cleanup, or Python retirement."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/admin-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[admin-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
