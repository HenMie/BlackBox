from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_admin_owner_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_admin_owner_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "rust_public_api_mod": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "rust_public_admin": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs"
        ).read_text(),
        "main_app": (REPO_ROOT / "backend/app/main.py").read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "backend_config": (REPO_ROOT / "backend/app/config.py").read_text(),
        "admin_router": (REPO_ROOT / "backend/app/routers/admin.py").read_text(),
        "admin_model_presets_router": (
            REPO_ROOT / "backend/app/routers/admin_model_presets.py"
        ).read_text(),
        "admin_model_task_defaults_router": (
            REPO_ROOT / "backend/app/routers/admin_model_task_defaults.py"
        ).read_text(),
        "admin_system_settings_router": (
            REPO_ROOT / "backend/app/routers/admin_system_settings.py"
        ).read_text(),
        "admin_service": (REPO_ROOT / "backend/app/services/admin.py").read_text(),
        "admin_model_task_default_service": (
            REPO_ROOT / "backend/app/services/admin_model_task_default.py"
        ).read_text(),
        "error_log_service": (
            REPO_ROOT / "backend/app/services/error_log.py"
        ).read_text(),
        "system_settings_service": (
            REPO_ROOT / "backend/app/services/system_settings.py"
        ).read_text(),
        "admin_model_presets_test": (
            REPO_ROOT / "backend/tests/api/test_admin_model_presets_router.py"
        ).read_text(),
        "admin_model_task_defaults_test": (
            REPO_ROOT / "backend/tests/api/test_admin_model_task_defaults_router.py"
        ).read_text(),
        "admin_system_settings_test": (
            REPO_ROOT / "backend/tests/api/test_admin_system_settings_router.py"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase3_execution_plan": (
            REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_admin_owner_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "rust_admin_sidecars_ready": True,
        "main_app_ready": True,
        "nginx_gateway_ready": True,
        "routers_ready": True,
        "services_ready": True,
        "tests_ready": True,
        "route_owner_manifest_ready": True,
        "phase3_execution_plan_ready": True,
        "backend_rust_readme_ready": True,
        "verification_evidence_ready": True,
        "admin_owner_truth_ready": True,
    }
    assert "admin route-family rollback retirement truth is explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["admin_current"] == {
        "admin_current_ready": False,
        "admin_gateway_exception_ready": False,
        "admin_sidecar_boundary_ready": False,
        "cleanup_runtime_boundary_ready": False,
        "admin_dependency_chain_ready": False,
        "admin_nonclaims_preserved": False,
    }


def _admin_summary(
    *,
    admin_gateway_exception: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "admin_gateway_exception": admin_gateway_exception
        or {
            "ready": True,
            "evidence_ref": "admin/gateway-exception.json",
        },
        "admin_sidecar_boundary": {
            "ready": True,
            "evidence_ref": "admin/sidecar-boundary.json",
        },
        "cleanup_runtime_boundary": {
            "ready": True,
            "evidence_ref": "admin/cleanup-runtime-fallback-boundary.json",
        },
        "stop_line": stop_line
        or {
            "admin_owner_truth_ready": True,
            "broad_api_default_unchanged": True,
            "cleanup_runtime_fallback_preserved": True,
            "admin_python_rollback_unmounted": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad Rust admin write/runtime cutover.",
            "It does not prove broad Rust admin runtime transfer beyond maintenance cleanup.",
            "It does not restore a mounted Python admin rollback target.",
            "It does not prove error-log cleanup emitter shutdown.",
            "It does not prove admin/auth boundary merge.",
            "It does not prove broader remaining-domain migration claim.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_admin_summary_can_satisfy_current_gateway_sidecars_only():
    module = _load_module()
    summary = _summary(module, admin_summary=_admin_summary())

    assert summary["admin_current"] == {
        "admin_current_ready": True,
        "admin_gateway_exception_ready": True,
        "admin_sidecar_boundary_ready": True,
        "cleanup_runtime_boundary_ready": True,
        "admin_dependency_chain_ready": True,
        "admin_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["admin_owner_truth_ready"] is True
    assert "compatibility/reference fallback" in summary["conclusion"]


def test_admin_summary_rejects_missing_gateway_evidence():
    module = _load_module()
    summary = _summary(
        module,
        admin_summary=_admin_summary(
            admin_gateway_exception={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["admin_current"]["admin_gateway_exception_ready"] is False
    assert summary["admin_current"]["admin_current_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is True


def test_admin_summary_rejects_missing_cleanup_fallback_dependency():
    module = _load_module()
    summary = _summary(
        module,
        admin_summary=_admin_summary(
            stop_line={
                "admin_owner_truth_ready": True,
                "broad_api_default_unchanged": True,
                "cleanup_runtime_fallback_preserved": False,
                "admin_python_rollback_unmounted": True,
            },
        ),
    )

    assert summary["admin_current"]["admin_dependency_chain_ready"] is False
    assert summary["admin_current"]["admin_current_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is True


def test_admin_summary_rejects_broad_runtime_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        admin_summary=_admin_summary(
            non_claims=[
                "Admin sidecar evidence proves broad Rust admin runtime transfer beyond maintenance cleanup."
            ],
        ),
    )

    assert summary["admin_current"]["admin_nonclaims_preserved"] is False
    assert summary["admin_current"]["admin_current_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is True



def test_missing_rust_admin_sidecar_registration_fails_audit():
    module = _load_module()
    public_mod = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod.replace(
            '"/api/v1/admin/system-settings"',
            '"/api/v1/admin/system-settings-removed"',
            1,
        ),
    )

    assert summary["stop_line"]["rust_admin_sidecars_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False

def test_main_app_restored_admin_router_mount_fails_audit():
    module = _load_module()
    main_app = (REPO_ROOT / "backend/app/main.py").read_text()
    summary = _summary(
        module,
        main_app=f"{main_app}\napp.include_router(admin.router)\n",
    )

    assert summary["stop_line"]["main_app_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_router_missing_cleanup_schedule_fails_audit():
    module = _load_module()
    admin_router = (REPO_ROOT / "backend/app/routers/admin.py").read_text()
    summary = _summary(
        module,
        admin_router=admin_router.replace(
            "await error_log_service.cleanup_error_logs_task.kiq(",
            "await error_log_service.cleanup_old_error_logs(",
            1,
        ),
    )

    assert summary["stop_line"]["routers_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_backend_config_reenables_cleanup_emitter_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED: bool = False",
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["routers_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_router_missing_cleanup_emitter_gate_fails_audit():
    module = _load_module()
    admin_router = (REPO_ROOT / "backend/app/routers/admin.py").read_text()
    summary = _summary(
        module,
        admin_router=admin_router.replace(
            "if not get_settings().PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["routers_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_service_missing_python_cleanup_fallback_nuance_fails_audit():
    module = _load_module()
    error_log_service = (REPO_ROOT / "backend/app/services/error_log.py").read_text()
    summary = _summary(
        module,
        error_log_service=error_log_service.replace(
            "@broker.task\nasync def cleanup_error_logs_task(",
            "async def cleanup_error_logs_task(",
            1,
        ),
    )

    assert summary["stop_line"]["services_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_service_missing_cleanup_worker_gate_fails_audit():
    module = _load_module()
    error_log_service = (REPO_ROOT / "backend/app/services/error_log.py").read_text()
    summary = _summary(
        module,
        error_log_service=error_log_service.replace(
            "if not settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["services_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_service_missing_candidate_write_cleanup_worker_skip_fails_audit():
    module = _load_module()
    error_log_service = (REPO_ROOT / "backend/app/services/error_log.py").read_text()
    summary = _summary(
        module,
        error_log_service=error_log_service.replace(
            "if rust_candidate_write_enabled():",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["services_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_tests_missing_system_settings_audit_assertion_fails_audit():
    module = _load_module()
    admin_system_settings_test = (
        REPO_ROOT / "backend/tests/api/test_admin_system_settings_router.py"
    ).read_text()
    summary = _summary(
        module,
        admin_system_settings_test=admin_system_settings_test.replace(
            'assert audit_log.action == "system_settings.update"',
            'assert audit_log.action == "noop"',
            1,
        ),
    )

    assert summary["stop_line"]["tests_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_nginx_missing_admin_gateway_exception_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "location = /api/v1/admin/system-settings {",
            "location = /api/v1/admin/system-settings-removed {",
            1,
        ),
    )

    assert summary["stop_line"]["nginx_gateway_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_route_owner_manifest_missing_rust_owned_admin_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python admin rollback target)",
            "`/api/v1/admin*` admin surfaces",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_phase3_execution_plan_missing_nonclaim_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "no broad Rust admin runtime transfer beyond maintenance cleanup",
            "Rust admin cleanup runtime migrated",
            1,
        ),
    )

    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_readme_missing_admin_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_admin_owner_truth.py`",
            "`removed_admin_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["backend_rust_readme_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False


def test_verification_missing_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target",
            "does **not** prove runtime state",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["admin_owner_truth_ready"] is False
