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
