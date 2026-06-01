from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_long_tail_crud_owner_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_long_tail_crud_owner_truth",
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
        "main_app": (REPO_ROOT / "backend/app/main.py").read_text(),
        "characters_router": (REPO_ROOT / "backend/app/routers/characters.py").read_text(),
        "calendar_router": (REPO_ROOT / "backend/app/routers/calendar.py").read_text(),
        "stickers_router": (REPO_ROOT / "backend/app/routers/stickers.py").read_text(),
        "user_profiles_router": (REPO_ROOT / "backend/app/routers/user_profiles.py").read_text(),
        "prompts_router": (REPO_ROOT / "backend/app/routers/prompts.py").read_text(),
        "prompt_schemes_router": (
            REPO_ROOT / "backend/app/routers/prompt_schemes.py"
        ).read_text(),
        "model_presets_router": (
            REPO_ROOT / "backend/app/routers/model_presets.py"
        ).read_text(),
        "model_config_router": (
            REPO_ROOT / "backend/app/routers/model_config.py"
        ).read_text(),
        "error_reports_router": (
            REPO_ROOT / "backend/app/routers/error_reports.py"
        ).read_text(),
        "character_service": (
            REPO_ROOT / "backend/app/services/character.py"
        ).read_text(),
        "sticker_service": (REPO_ROOT / "backend/app/services/sticker.py").read_text(),
        "user_profile_service": (
            REPO_ROOT / "backend/app/services/user_profile.py"
        ).read_text(),
        "prompt_service": (REPO_ROOT / "backend/app/services/prompt.py").read_text(),
        "model_preset_service": (
            REPO_ROOT / "backend/app/services/model_preset.py"
        ).read_text(),
        "model_config_service": (
            REPO_ROOT / "backend/app/services/model_config.py"
        ).read_text(),
        "error_log_service": (
            REPO_ROOT / "backend/app/services/error_log.py"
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


def test_repo_long_tail_crud_owner_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "main_app_ready": True,
        "routers_ready": True,
        "services_ready": True,
        "route_owner_manifest_ready": True,
        "phase3_execution_plan_ready": True,
        "backend_rust_readme_ready": True,
        "verification_evidence_ready": True,
        "long_tail_crud_owner_truth_ready": True,
    }
    assert (
        "long-tail crud owner-boundary truth is explicit and executable"
        in summary["conclusion"].lower()
    )
    assert summary["long_tail_crud_current"] == {
        "long_tail_crud_current_ready": False,
        "python_long_tail_router_boundary_ready": False,
        "exact_error_report_exception_ready": False,
        "cleanup_task_boundary_ready": False,
        "long_tail_crud_dependency_chain_ready": False,
        "long_tail_crud_nonclaims_preserved": False,
    }


def _long_tail_summary(
    *,
    python_long_tail_router_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "python_long_tail_router_boundary": python_long_tail_router_boundary
        or {
            "ready": True,
            "evidence_ref": "long-tail-crud/python-router-boundary.json",
        },
        "exact_error_report_exception": {
            "ready": True,
            "evidence_ref": "long-tail-crud/exact-error-report-exception.json",
        },
        "cleanup_task_boundary": {
            "ready": True,
            "evidence_ref": "long-tail-crud/cleanup-task-boundary.json",
        },
        "stop_line": stop_line
        or {
            "long_tail_crud_owner_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "broad_api_default_unchanged": True,
        },
        "non_claims": non_claims
        or [
            (
                "It does not prove Rust long-tail CRUD route cutover beyond exact "
                "error-report create."
            ),
            "It does not prove Rust long-tail CRUD runtime migration.",
            "It does not prove public/admin boundary merge.",
            "It does not prove broader remaining-domain migration claim.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_long_tail_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(module, long_tail_summary=_long_tail_summary())

    assert summary["long_tail_crud_current"] == {
        "long_tail_crud_current_ready": True,
        "python_long_tail_router_boundary_ready": True,
        "exact_error_report_exception_ready": True,
        "cleanup_task_boundary_ready": True,
        "long_tail_crud_dependency_chain_ready": True,
        "long_tail_crud_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is True


def test_long_tail_summary_rejects_missing_router_evidence():
    module = _load_module()
    summary = _summary(
        module,
        long_tail_summary=_long_tail_summary(
            python_long_tail_router_boundary={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["long_tail_crud_current"][
        "python_long_tail_router_boundary_ready"
    ] is False
    assert summary["long_tail_crud_current"]["long_tail_crud_current_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is True


def test_long_tail_summary_rejects_missing_route_matrix_dependency():
    module = _load_module()
    summary = _summary(
        module,
        long_tail_summary=_long_tail_summary(
            stop_line={
                "long_tail_crud_owner_truth_ready": True,
                "public_route_family_matrix_truth_ready": False,
                "route_owner_manifest_schema_truth_ready": True,
                "phase5_completion_truth_ready": True,
                "broad_api_default_unchanged": True,
            },
        ),
    )

    assert summary["long_tail_crud_current"][
        "long_tail_crud_dependency_chain_ready"
    ] is False
    assert summary["long_tail_crud_current"]["long_tail_crud_current_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is True


def test_long_tail_summary_rejects_runtime_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        long_tail_summary=_long_tail_summary(
            non_claims=[
                "Long-tail CRUD evidence proves Rust long-tail CRUD runtime migration."
            ],
        ),
    )

    assert summary["long_tail_crud_current"][
        "long_tail_crud_nonclaims_preserved"
    ] is False
    assert summary["long_tail_crud_current"]["long_tail_crud_current_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is True


def test_main_app_missing_router_mount_fails_audit():
    module = _load_module()
    main_app = (REPO_ROOT / "backend/app/main.py").read_text()
    summary = _summary(
        module,
        main_app=main_app.replace("app.include_router(error_reports.router)\n", "", 1),
    )

    assert summary["stop_line"]["main_app_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is False


def test_router_missing_error_report_ingress_fails_audit():
    module = _load_module()
    error_reports_router = (
        REPO_ROOT / "backend/app/routers/error_reports.py"
    ).read_text()
    summary = _summary(
        module,
        error_reports_router=error_reports_router.replace(
            "await report_error(",
            "reported = True",
            1,
        ),
    )

    assert summary["stop_line"]["routers_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is False


def test_service_missing_cleanup_task_nuance_fails_audit():
    module = _load_module()
    error_log_service = (
        REPO_ROOT / "backend/app/services/error_log.py"
    ).read_text()
    summary = _summary(
        module,
        error_log_service=error_log_service.replace(
            "@broker.task\nasync def cleanup_error_logs_task(",
            "async def cleanup_error_logs_task(",
            1,
        ),
    )

    assert summary["stop_line"]["services_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is False


def test_service_missing_cleanup_worker_gate_fails_audit():
    module = _load_module()
    error_log_service = (
        REPO_ROOT / "backend/app/services/error_log.py"
    ).read_text()
    summary = _summary(
        module,
        error_log_service=error_log_service.replace(
            "if not settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["services_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is False


def test_route_owner_manifest_missing_python_owned_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/characters` create/update residual except memory toggles, `/api/v1/prompts` residual except variables catalog, `/api/v1/prompt-schemes`, and model-preset CRUD writes outside the validation/settings assignment exceptions | Python | production | Python | Python | Python where background tasks are referenced indirectly; otherwise n/a | Python | Python |",
            "| `/api/v1/characters` create/update residual except memory toggles, `/api/v1/prompts` residual except variables catalog, `/api/v1/prompt-schemes`, and model-preset CRUD writes outside the validation/settings assignment exceptions | Rust | production | Rust | Rust | n/a | Rust | Rust |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is False


def test_phase3_execution_plan_missing_nonclaim_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "no Rust long-tail CRUD runtime migration",
            "Rust long-tail CRUD runtime migrated",
            1,
        ),
    )

    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is False


def test_readme_missing_long_tail_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_long_tail_crud_owner_truth.py`",
            "`removed_long_tail_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["backend_rust_readme_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is False


def test_verification_missing_phase5_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove Rust long-tail CRUD runtime migration",
            "does **not** prove runtime state",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["long_tail_crud_owner_truth_ready"] is False
