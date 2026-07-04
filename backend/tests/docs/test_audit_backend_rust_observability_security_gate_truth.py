from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_observability_security_gate_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_observability_security_gate_truth",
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
        "middleware": (REPO_ROOT / "backend/app/middleware.py").read_text(),
        "error_reports_router": (
            REPO_ROOT / "backend/app/routers/error_reports.py"
        ).read_text(),
        "error_log_service": (
            REPO_ROOT / "backend/app/services/error_log.py"
        ).read_text(),
        "error_log_model": (REPO_ROOT / "backend/app/models/error_log.py").read_text(),
        "error_report_fixture": module._read_json(
            REPO_ROOT / "backend/tests/fixtures/rust_parity/error_report_contracts.json"
        ),
        "error_report_contracts_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/error_report_contracts.rs"
        ).read_text(),
        "rust_public_error_reports": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/error_reports.rs"
        ).read_text(),
        "rust_observability": (
            REPO_ROOT / "rust/crates/api-shell/src/observability.rs"
        ).read_text(),
        "rust_app": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "runtime_observability_probe": (
            REPO_ROOT / "rust/crates/api-shell/src/bin/runtime_observability_probe.rs"
        ).read_text(),
        "admin_audit_script": (
            REPO_ROOT / "scripts/audit_backend_rust_admin_owner_truth.py"
        ).read_text(),
        "error_report_audit_script": (
            REPO_ROOT / "scripts/audit_backend_rust_error_report_contract_truth.py"
        ).read_text(),
        "provider_credentials_audit_script": (
            REPO_ROOT / "scripts/audit_backend_rust_provider_credentials_owner_truth.py"
        ).read_text(),
        "provider_model_prompt_audit_script": (
            REPO_ROOT
            / "scripts/audit_backend_rust_provider_model_prompt_contract_truth.py"
        ).read_text(),
        "provider_validation_service": (
            REPO_ROOT / "backend/app/services/provider_validation.py"
        ).read_text(),
        "provider_validation_fixture": module._read_json(
            REPO_ROOT / "backend/tests/fixtures/rust_parity/provider_validation_contracts.json"
        ),
        "rust_gateway_validation": (
            REPO_ROOT / "rust/crates/provider-gateway/src/validation.rs"
        ).read_text(),
        "rust_api_shell_provider_validation": (
            REPO_ROOT / "rust/crates/api-shell/src/provider_validation.rs"
        ).read_text(),
        "provider_model_prompt_contracts_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/provider_model_prompt_contracts.rs"
        ).read_text(),
        "providers_router": (
            REPO_ROOT / "backend/app/routers/providers.py"
        ).read_text(),
        "rust_public_providers": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/providers.rs"
        ).read_text(),
        "python_crypto": (REPO_ROOT / "backend/app/services/crypto.py").read_text(),
        "rust_auth_lib": (REPO_ROOT / "rust/crates/auth/src/lib.rs").read_text(),
        "rust_auth_crypto": (
            REPO_ROOT / "rust/crates/auth/src/crypto.rs"
        ).read_text(),
        "auth_fixture": module._read_json(
            REPO_ROOT / "backend/tests/fixtures/rust_parity/auth_compat_contracts.json"
        ),
        "auth_compat_test": (
            REPO_ROOT / "backend/tests/contracts/test_auth_compat_contracts.py"
        ).read_text(),
        "crypto_service_test": (
            REPO_ROOT / "backend/tests/unit/services/test_crypto_service.py"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "public_route_family_fixture": module._read_json(
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_observability_security_gate_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "request_id_error_logging_ready": True,
        "admin_audit_error_log_surface_ready": True,
        "provider_base_url_security_ready": True,
        "credential_crypto_parity_ready": True,
        "runtime_state_storage_owner_shape_ready": True,
        "route_owner_observability_security_boundaries_ready": True,
        "existing_audit_chain_ready": True,
        "docs_index_ready": True,
        "observability_security_gate_truth_ready": True,
        "production_security_signoff_ready": False,
        "broad_api_cutover_ready": False,
        "python_retirement_ready": False,
    }
    assert "gate proof only" in summary["conclusion"]
    assert "no production security sign-off" in summary["conclusion"].lower()
    assert summary["production_security_signoff_current"] == {
        "observability_security_signoff_current_ready": False,
        "approved_security_signoff_ready": False,
        "reviewed_gate_domains_ready": False,
        "observability_security_dependency_chain_ready": False,
        "observability_security_nonclaims_preserved": False,
    }


def _production_security_signoff_summary(
    *,
    security_signoff: dict | None = None,
    reviewed_gate_domains: list[str] | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "security_signoff": security_signoff
        or {
            "ready": True,
            "approver": "external-security-reviewer",
            "verdict": "approved",
            "evidence_ref": "security/signoff.json",
        },
        "reviewed_gate_domains": reviewed_gate_domains
        if reviewed_gate_domains is not None
        else [
            "request_id_error_logging",
            "admin_audit_error_log_surface",
            "provider_base_url_security",
            "credential_crypto_parity",
            "route_owner_observability_security_boundaries",
        ],
        "stop_line": stop_line
        or {
            "request_id_error_logging_ready": True,
            "admin_audit_error_log_surface_ready": True,
            "provider_base_url_security_ready": True,
            "credential_crypto_parity_ready": True,
            "route_owner_observability_security_boundaries_ready": True,
            "existing_audit_chain_ready": True,
            "docs_index_ready": True,
            "observability_security_gate_truth_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove full provider/model/prompt/settings cutover.",
            "It does not prove broad admin/runtime transfer beyond maintenance cleanup.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_production_security_signoff_summary_can_satisfy_signoff_only():
    module = _load_module()
    summary = _summary(
        module,
        production_security_signoff_summary=_production_security_signoff_summary(),
    )

    assert summary["production_security_signoff_current"] == {
        "observability_security_signoff_current_ready": True,
        "approved_security_signoff_ready": True,
        "reviewed_gate_domains_ready": True,
        "observability_security_dependency_chain_ready": True,
        "observability_security_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["production_security_signoff_ready"] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is True


def test_production_security_signoff_summary_rejects_missing_approver():
    module = _load_module()
    summary = _summary(
        module,
        production_security_signoff_summary=_production_security_signoff_summary(
            security_signoff={
                "ready": True,
                "approver": "",
                "verdict": "approved",
                "evidence_ref": "security/signoff.json",
            },
        ),
    )

    assert summary["production_security_signoff_current"][
        "approved_security_signoff_ready"
    ] is False
    assert summary["production_security_signoff_current"][
        "observability_security_signoff_current_ready"
    ] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is True


def test_production_security_signoff_summary_rejects_missing_reviewed_domain():
    module = _load_module()
    summary = _summary(
        module,
        production_security_signoff_summary=_production_security_signoff_summary(
            reviewed_gate_domains=[
                "request_id_error_logging",
                "admin_audit_error_log_surface",
                "provider_base_url_security",
                "credential_crypto_parity",
            ],
        ),
    )

    assert summary["production_security_signoff_current"][
        "reviewed_gate_domains_ready"
    ] is False
    assert summary["production_security_signoff_current"][
        "observability_security_signoff_current_ready"
    ] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is True


def test_production_security_signoff_summary_rejects_missing_gate_dependency():
    module = _load_module()
    summary = _summary(
        module,
        production_security_signoff_summary=_production_security_signoff_summary(
            stop_line={
                "request_id_error_logging_ready": True,
                "admin_audit_error_log_surface_ready": True,
                "provider_base_url_security_ready": True,
                "credential_crypto_parity_ready": True,
                "route_owner_observability_security_boundaries_ready": True,
                "existing_audit_chain_ready": True,
                "docs_index_ready": True,
                "observability_security_gate_truth_ready": False,
            },
        ),
    )

    assert summary["production_security_signoff_current"][
        "observability_security_dependency_chain_ready"
    ] is False
    assert summary["production_security_signoff_current"][
        "observability_security_signoff_current_ready"
    ] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is True


def test_production_security_signoff_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        production_security_signoff_summary=_production_security_signoff_summary(
            non_claims=["Security signoff proves broad public /api cutover."],
        ),
    )

    assert summary["production_security_signoff_current"][
        "observability_security_nonclaims_preserved"
    ] is False
    assert summary["production_security_signoff_current"][
        "observability_security_signoff_current_ready"
    ] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is True


def test_readme_missing_observability_gate_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_observability_security_gate_truth.py`",
            "`removed_observability_gate_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is False


def test_admin_route_row_missing_maintenance_cleanup_boundary_fails_audit():
    module = _load_module()
    route_fixture = module._read_json(
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
    )
    for row in route_fixture["contracts"]:
        if row["route_family"] == "/api/v1/admin*":
            row["stop_line"] = row["stop_line"].replace(
                "maintenance-worker cleanup runtime is Rust-owned",
                "maintenance cleanup runtime ownership remains pending",
            )
            break

    summary = _summary(module, public_route_family_fixture=route_fixture)

    assert summary["details"]["admin_audit_error_log_surface"][
        "route_family_admin_row_keeps_cleanup_runtime_and_broad_admin_blocked"
    ] is False
    assert summary["details"]["route_owner_observability_security_boundaries"][
        "route_family_rows_keep_stop_lines_for_security_observability_scope"
    ] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is False


def test_provider_validation_must_keep_public_https_only_failure_surface():
    module = _load_module()
    validation = (REPO_ROOT / "backend/app/services/provider_validation.py").read_text()
    summary = _summary(
        module,
        provider_validation_service=validation.replace(
            "Custom base_url validation requires an HTTPS URL",
            "Custom base_url validation allows any URL",
            1,
        ),
    )

    assert summary["stop_line"]["provider_base_url_security_ready"] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is False


def test_crypto_parity_fixture_drift_fails_audit():
    module = _load_module()
    crypto = (REPO_ROOT / "backend/app/services/crypto.py").read_text()
    summary = _summary(
        module,
        python_crypto=crypto.replace(
            "_NONCE_SIZE = 12",
            "_NONCE_SIZE = 13",
            1,
        ),
    )

    assert summary["stop_line"]["credential_crypto_parity_ready"] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is False


def test_runtime_auth_config_metadata_drift_fails_audit():
    module = _load_module()
    observability = (
        REPO_ROOT / "rust/crates/api-shell/src/observability.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_observability=observability.replace(
            "pub auth_config: RuntimeAuthConfigSummary,",
            "pub auth_runtime_config: RuntimeAuthConfigSummary,",
            1,
        ),
    )

    assert summary["details"]["runtime_state_storage_owner_shape"][
        "runtime_state_payload_exposes_safe_auth_config_summary"
    ] is False
    assert summary["stop_line"]["runtime_state_storage_owner_shape_ready"] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is False


def test_runtime_fallback_route_count_drift_fails_audit():
    module = _load_module()
    observability = (
        REPO_ROOT / "rust/crates/api-shell/src/observability.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_observability=observability.replace(
            "pub python_fallback_usage_route_count: usize,",
            "pub python_fallback_route_total: usize,",
            1,
        ),
    )

    assert summary["details"]["runtime_state_storage_owner_shape"][
        "runtime_state_payload_exposes_explicit_storage_owner_field"
    ] is False
    assert summary["stop_line"]["runtime_state_storage_owner_shape_ready"] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is False


def test_runtime_job_owner_mode_must_use_ownership_surfaces():
    module = _load_module()
    observability = (
        REPO_ROOT / "rust/crates/api-shell/src/observability.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_observability=observability.replace(
            "job_owner_mode: summarize_owner_values(",
            "job_owner_mode: write_owner.to_string(/* stale global owner */",
            1,
        ),
    )

    assert summary["details"]["runtime_state_storage_owner_shape"][
        "runtime_state_payload_exposes_explicit_storage_owner_field"
    ] is False
    assert summary["stop_line"]["runtime_state_storage_owner_shape_ready"] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is False


def test_runtime_auth_config_secret_exposure_guard_drift_fails_audit():
    module = _load_module()
    rust_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        rust_app=rust_app.replace(
            'assert!(json["production_config"].get("auth_secret").is_none());',
            'assert!(json["production_config"].get("auth_secret").is_some());',
            1,
        ),
    )

    assert summary["details"]["runtime_state_storage_owner_shape"][
        "runtime_state_endpoint_keeps_safe_auth_config_live_without_secrets"
    ] is False
    assert summary["stop_line"]["runtime_state_storage_owner_shape_ready"] is False
    assert summary["stop_line"]["observability_security_gate_truth_ready"] is False
