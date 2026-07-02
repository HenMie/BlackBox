from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_provider_credentials_owner_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_provider_credentials_owner_truth",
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
        "providers_router": (REPO_ROOT / "backend/app/routers/providers.py").read_text(),
        "provider_validation_service": (
            REPO_ROOT / "backend/app/services/provider_validation.py"
        ).read_text(),
        "providers_api_test": (
            REPO_ROOT / "backend/tests/api/test_providers_router.py"
        ).read_text(),
        "provider_validation_test": (
            REPO_ROOT / "backend/tests/contracts/test_provider_validation_contracts.py"
        ).read_text(),
        "provider_validation_fixture": (
            REPO_ROOT / "backend/tests/fixtures/rust_parity/provider_validation_contracts.json"
        ).read_text(),
        "rust_validation_helper": (
            REPO_ROOT / "rust/crates/provider-gateway/src/validation.rs"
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


def test_repo_provider_credentials_owner_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "main_app_ready": True,
        "providers_router_ready": True,
        "provider_validation_service_ready": True,
        "tests_ready": True,
        "rust_validation_helper_ready": True,
        "route_owner_manifest_ready": True,
        "phase3_execution_plan_ready": True,
        "backend_rust_readme_ready": True,
        "verification_evidence_ready": True,
        "provider_credentials_owner_truth_ready": True,
    }
    assert (
        "provider credentials / validation owner-boundary truth is explicit and executable"
        in summary["conclusion"].lower()
    )
    assert summary["provider_credentials_current"] == {
        "provider_credentials_current_ready": False,
        "provider_gateway_exception_ready": False,
        "stored_validation_boundary_ready": False,
        "custom_base_url_security_boundary_ready": False,
        "provider_credentials_dependency_chain_ready": False,
        "provider_credentials_nonclaims_preserved": False,
    }


def _provider_credentials_summary(
    *,
    provider_gateway_exception: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "provider_gateway_exception": provider_gateway_exception
        or {
            "ready": True,
            "evidence_ref": "provider-credentials/gateway-exception.json",
        },
        "stored_validation_boundary": {
            "ready": True,
            "evidence_ref": "provider-credentials/stored-validation-boundary.json",
        },
        "custom_base_url_security_boundary": {
            "ready": True,
            "evidence_ref": "provider-credentials/custom-base-url-security.json",
        },
        "stop_line": stop_line
        or {
            "provider_credentials_owner_truth_ready": True,
            "provider_model_prompt_contract_truth_ready": True,
            "broad_api_default_unchanged": True,
            "residual_prompt_model_writes_python_owned": True,
        },
        "non_claims": non_claims
        or [
            (
                "It does not prove provider credential CRUD/official-validation "
                "exception into full provider runtime migration."
            ),
            "It does not prove Rust provider runtime migration.",
            "It does not prove provider/auth boundary merge.",
            "It does not prove broader remaining-domain migration claim.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_provider_credentials_summary_can_satisfy_current_exception_only():
    module = _load_module()
    summary = _summary(
        module,
        provider_credentials_summary=_provider_credentials_summary(),
    )

    assert summary["provider_credentials_current"] == {
        "provider_credentials_current_ready": True,
        "provider_gateway_exception_ready": True,
        "stored_validation_boundary_ready": True,
        "custom_base_url_security_boundary_ready": True,
        "provider_credentials_dependency_chain_ready": True,
        "provider_credentials_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is True
    assert "custom base_url probing" in summary["conclusion"]


def test_provider_credentials_summary_rejects_missing_gateway_evidence():
    module = _load_module()
    summary = _summary(
        module,
        provider_credentials_summary=_provider_credentials_summary(
            provider_gateway_exception={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["provider_credentials_current"][
        "provider_gateway_exception_ready"
    ] is False
    assert summary["provider_credentials_current"][
        "provider_credentials_current_ready"
    ] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is True


def test_provider_credentials_summary_rejects_missing_prompt_model_dependency():
    module = _load_module()
    summary = _summary(
        module,
        provider_credentials_summary=_provider_credentials_summary(
            stop_line={
                "provider_credentials_owner_truth_ready": True,
                "provider_model_prompt_contract_truth_ready": False,
                "broad_api_default_unchanged": True,
                "residual_prompt_model_writes_python_owned": True,
            },
        ),
    )

    assert summary["provider_credentials_current"][
        "provider_credentials_dependency_chain_ready"
    ] is False
    assert summary["provider_credentials_current"][
        "provider_credentials_current_ready"
    ] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is True


def test_provider_credentials_summary_rejects_runtime_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        provider_credentials_summary=_provider_credentials_summary(
            non_claims=[
                "Provider credential evidence proves full provider runtime migration."
            ],
        ),
    )

    assert summary["provider_credentials_current"][
        "provider_credentials_nonclaims_preserved"
    ] is False
    assert summary["provider_credentials_current"][
        "provider_credentials_current_ready"
    ] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is True


def test_main_app_remounting_providers_router_fails_audit():
    module = _load_module()
    main_app = (REPO_ROOT / "backend/app/main.py").read_text()
    summary = _summary(
        module,
        main_app=main_app + "\nfrom app.routers import providers\napp.include_router(providers.router)\n",
    )

    assert summary["stop_line"]["main_app_ready"] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is False


def test_router_missing_encrypt_side_effect_fails_audit():
    module = _load_module()
    providers_router = (REPO_ROOT / "backend/app/routers/providers.py").read_text()
    summary = _summary(
        module,
        providers_router=providers_router.replace(
            "existing.encrypted_key = encrypt_api_key(body.api_key)",
            "existing.encrypted_key = body.api_key",
            1,
        ),
    )

    assert summary["stop_line"]["providers_router_ready"] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is False


def test_provider_validation_service_missing_https_guard_fails_audit():
    module = _load_module()
    validation_service = (
        REPO_ROOT / "backend/app/services/provider_validation.py"
    ).read_text()
    summary = _summary(
        module,
        provider_validation_service=validation_service.replace(
            "Custom base_url validation requires an HTTPS URL",
            "Custom base_url validation requires any URL",
            1,
        ),
    )

    assert summary["stop_line"]["provider_validation_service_ready"] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is False


def test_tests_missing_not_found_contract_fails_audit():
    module = _load_module()
    providers_api_test = (
        REPO_ROOT / "backend/tests/api/test_providers_router.py"
    ).read_text()
    summary = _summary(
        module,
        providers_api_test=providers_api_test.replace(
            'mock_plan.assert_awaited_once_with(provider="openai", base_url=None)',
            'mock_plan.assert_not_awaited()',
            1,
        ),
    )

    assert summary["stop_line"]["tests_ready"] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is False


def test_rust_helper_missing_parity_fixture_binding_fails_audit():
    module = _load_module()
    rust_helper = (
        REPO_ROOT / "rust/crates/provider-gateway/src/validation.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_validation_helper=rust_helper.replace(
            "fn provider_validation_contracts_match_shared_truth_source() {",
            "fn provider_validation_contracts_match_local_truth_source() {",
            1,
        ),
    )

    assert summary["stop_line"]["rust_validation_helper_ready"] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is False


def test_route_owner_manifest_remounting_python_rollback_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/providers/credentials` provider credential CRUD + official validation | Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target) | production provider/model/prompt/settings route-family retirement | Rust public provider credential create/delete/is_valid status writes; Python providers router not mounted | n/a | n/a | n/a | n/a |",
            "| `/api/v1/providers/credentials` provider credential CRUD + official validation | hybrid (gateway exact/regex -> Rust for provider credential CRUD/official-validation) | production provider-credential exception | hybrid (Rust for provider credential create/delete/is_valid status writes; Python rollback router remains mounted) | Python | n/a | Python | Python |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is False


def test_phase3_execution_plan_missing_nonclaim_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "no Rust provider runtime migration",
            "Rust provider runtime migrated",
            1,
        ),
    )

    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is False


def test_readme_missing_provider_credentials_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_provider_credentials_owner_truth.py`",
            "`removed_provider_credentials_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["backend_rust_readme_ready"] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is False


def test_verification_missing_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove Rust provider runtime migration",
            "does **not** prove runtime state",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["provider_credentials_owner_truth_ready"] is False
