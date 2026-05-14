#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MAIN_APP = REPO_ROOT / "backend/app/main.py"
PROVIDERS_ROUTER = REPO_ROOT / "backend/app/routers/providers.py"
PROVIDER_VALIDATION_SERVICE = REPO_ROOT / "backend/app/services/provider_validation.py"
PROVIDERS_API_TEST = REPO_ROOT / "backend/tests/api/test_providers_router.py"
PROVIDER_VALIDATION_TEST = (
    REPO_ROOT / "backend/tests/contracts/test_provider_validation_contracts.py"
)
PROVIDER_VALIDATION_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/provider_validation_contracts.json"
)
RUST_PROVIDER_VALIDATION = REPO_ROOT / "rust/crates/provider-gateway/src/validation.rs"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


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
        / f"backend-rust-provider-credentials-owner-truth-{now_utc_compact()}"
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


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def audit_main_app(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "main_app_mounts_providers_router_on_python": _has_all(
            normalized,
            "app.include_router(providers.router)",
        ),
    }


def audit_providers_router(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "providers_router_keeps_python_credential_crud_and_validation_side_effects": _has_all(
            normalized,
            'router = APIRouter(prefix="/api/v1/providers/credentials", tags=["providers"])',
            "existing.encrypted_key = encrypt_api_key(body.api_key)",
            "existing.key_hint = make_key_hint(body.api_key)",
            "encrypted_key=encrypt_api_key(body.api_key)",
            "key_hint=make_key_hint(body.api_key)",
            "credential = await _get_owned_credential_or_404(",
            "api_key = decrypt_api_key(credential.encrypted_key)",
            "is_valid, message = await validate_api_key(credential.provider, api_key)",
            "credential.is_valid = is_valid",
            "await db.commit()",
        ),
        "providers_router_keeps_rust_usage_as_internal_helper_only": _has_all(
            normalized,
            "materialize_candidate_provider_credential_not_found_detail",
            "materialize_candidate_provider_validation_plan",
            "materialize_candidate_provider_validation_result",
            "rust_candidate_write_enabled",
            "_raise_provider_control_plane_error",
        ),
    }


def audit_provider_validation_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "provider_validation_service_keeps_python_safety_and_probe_semantics": _has_all(
            normalized,
            "def _validate_custom_base_url(base_url: str) -> tuple[bool, str | None]:",
            "Custom base_url validation requires an HTTPS URL",
            "Custom base_url validation blocks localhost and private network targets",
            "Custom base_url validation does not allow embedded credentials",
            "def _custom_validation_candidates(provider: str, base_url: str) -> list[dict]:",
            "async def validate_api_key(provider: str, api_key: str, base_url: str | None = None)",
            "return False, f'API key is invalid: HTTP {resp.status_code}'",
            "return False, f'Validation failed: HTTP {resp.status_code}'",
            "return True, 'Validation not supported for this provider'",
        ),
    }


def audit_tests(
    *,
    providers_api_test: str,
    provider_validation_test: str,
    provider_validation_fixture: str,
) -> dict[str, bool]:
    return {
        "python_tests_freeze_provider_credential_and_validation_truth": all(
            [
                _has_all(
                    _normalize(providers_api_test),
                    '"/api/v1/providers/credentials"',
                    "encrypt_api_key",
                    "decrypt_api_key",
                    "validate_api_key",
                    'assert resp.json()["detail"] == "User Provider Credential not found"',
                    '"Rust control-plane request failed"',
                    'mock_plan.assert_awaited_once_with(provider="openai", base_url=None)',
                ),
                _has_all(
                    _normalize(provider_validation_test),
                    "from app.services.provider_validation import validate_api_key",
                    'FIXTURES_DIR / "provider_validation_contracts.json"',
                    "return await validate_api_key(",
                ),
                _has_all(
                    _normalize(provider_validation_fixture),
                    '"name":',
                    '"provider":',
                    '"ok":',
                ),
            ]
        ),
    }


def audit_rust_validation_helper(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "rust_validation_helper_stays_parity_only_without_public_route": _has_all(
            normalized,
            "pub fn validate_custom_base_url(base_url: &str) -> Result<(), ValidationError>",
            '#[error("Custom base_url validation blocks localhost and private network targets")]',
            "pub fn custom_validation_candidates(provider: &str, base_url: &str) -> Vec<ValidationProbe>",
            'fn provider_validation_contracts_match_shared_truth_source()',
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "manifest_keeps_provider_credentials_rust_exception_bounded": _has_all(
            normalized,
            "| `/api/v1/providers/credentials` provider credential CRUD + official validation | hybrid (gateway exact/regex → Rust for provider credential CRUD/official-validation) | production provider-credential exception | hybrid (Rust for provider credential create/delete/is_valid status writes; Python rollback router remains mounted) | Python | n/a | Python | Python |",
            "GET/POST/OPTIONS /api/v1/providers/credentials",
            "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}",
            "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate",
            "provider credential validation uses stored credentials with `base_url=None`",
            "model-preset custom `base_url` validation/probing",
            "`backend/app/main.py:76`, `backend/app/routers/providers.py`, `backend/app/services/provider_validation.py`",
            "without widening into model-preset custom `base_url` probing ownership, prompt/model/settings writes, broad `/api` cutover, storage/artifact ownership, or Python retirement",
        ),
    }


def audit_phase3_execution_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase3_execution_plan_closes_provider_credentials_as_python_stop_line": _has_all(
            normalized,
            "**provider credentials / validation owner-boundary re-evaluation** is now treated as closed",
            "`/api/v1/providers/credentials` remains explicitly Python-owned",
            "`backend/app/main.py` still mounts `providers.router`",
            "`encrypt_api_key` / `decrypt_api_key` / `make_key_hint`",
            "HTTPS-only enforcement, localhost/private-network blocking, embedded",
            "Rust currently has matching public read-only",
            "write/validation route ownership transfer",
            "route ownership transfer",
            "no Rust provider runtime migration",
            "no provider/auth boundary merge",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_provider_credentials_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_provider_credentials_owner_truth.py`",
            "`backend/app/main.py`",
            "`backend/app/routers/providers.py`",
            "`backend/app/services/provider_validation.py`",
            "`backend/tests/api/test_providers_router.py`",
            "`backend/tests/contracts/test_provider_validation_contracts.py`",
            "`backend/tests/fixtures/rust_parity/provider_validation_contracts.json`",
            "`rust/crates/provider-gateway/src/validation.rs`",
            "`route-owner-manifest-v0.md`",
            "`phase3-prereq-execution-plan.md`",
        ),
        "readme_keeps_provider_credentials_nonclaims_explicit": _has_all(
            normalized,
            "The provider credentials / validation owner-boundary truth audit is **not** provider credential CRUD/official-validation exception into full provider runtime migration",
            "**not** Rust provider runtime migration",
            "**not** provider/auth boundary merge",
            "**not** broader remaining-domain migration claim",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(
        content,
        "## Provider credentials / validation owner-boundary truth audit",
    )
    normalized = _normalize(section)
    return {
        "verification_indexes_provider_credentials_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_provider_credentials_owner_truth.py --artifacts-dir .omx/artifacts/provider-credentials-owner-truth-audit",
            "backend/app/main.py",
            "backend/app/routers/providers.py",
            "backend/app/services/provider_validation.py",
            "backend/tests/api/test_providers_router.py",
            "backend/tests/contracts/test_provider_validation_contracts.py",
            "backend/tests/fixtures/rust_parity/provider_validation_contracts.json",
            "rust/crates/provider-gateway/src/validation.rs",
            "route-owner-manifest-v0.md",
            "phase3-prereq-execution-plan.md",
        ),
        "verification_keeps_provider_credentials_stop_line": _has_all(
            section,
            "does **not** prove provider credential CRUD/official-validation exception into full provider runtime migration",
            "does **not** prove Rust provider runtime migration",
            "does **not** prove provider/auth boundary merge",
            "does **not** prove broader remaining-domain migration claim",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    main_app: str,
    providers_router: str,
    provider_validation_service: str,
    providers_api_test: str,
    provider_validation_test: str,
    provider_validation_fixture: str,
    rust_validation_helper: str,
    route_owner_manifest: str,
    phase3_execution_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    main_app_checks = audit_main_app(main_app)
    router_checks = audit_providers_router(providers_router)
    service_checks = audit_provider_validation_service(provider_validation_service)
    test_checks = audit_tests(
        providers_api_test=providers_api_test,
        provider_validation_test=provider_validation_test,
        provider_validation_fixture=provider_validation_fixture,
    )
    rust_checks = audit_rust_validation_helper(rust_validation_helper)
    manifest_checks = audit_route_owner_manifest(route_owner_manifest)
    phase3_checks = audit_phase3_execution_plan(phase3_execution_plan)
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)

    stop_line = {
        "main_app_ready": all(main_app_checks.values()),
        "providers_router_ready": all(router_checks.values()),
        "provider_validation_service_ready": all(service_checks.values()),
        "tests_ready": all(test_checks.values()),
        "rust_validation_helper_ready": all(rust_checks.values()),
        "route_owner_manifest_ready": all(manifest_checks.values()),
        "phase3_execution_plan_ready": all(phase3_checks.values()),
        "backend_rust_readme_ready": all(readme_checks.values()),
        "verification_evidence_ready": all(verification_checks.values()),
    }
    stop_line["provider_credentials_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "provider_credentials_owner_truth_ready" and not ok
    ]
    if stop_line["provider_credentials_owner_truth_ready"]:
        conclusion = (
            "Provider credentials / validation owner-boundary truth is explicit "
            "and executable across the Python providers router, the Python "
            "validation service, the current API/contract tests, the shared "
            "validation fixture, the Rust parity helper, the route-owner "
            "manifest, the Phase 3 stop-line, the README index, and the "
            "verification map. The repo keeps provider credential CRUD and official "
            "stored-credential validation as a narrow Rust gateway exception while "
            "custom base_url probing, provider runtime migration, prompt/model/settings "
            "residual writes, broad /api cutover, and Python retirement remain out of scope."
        )
    else:
        conclusion = (
            "Provider credentials / validation owner-boundary truth still "
            "drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "main_app": display_path(MAIN_APP),
            "providers_router": display_path(PROVIDERS_ROUTER),
            "provider_validation_service": display_path(PROVIDER_VALIDATION_SERVICE),
            "providers_api_test": display_path(PROVIDERS_API_TEST),
            "provider_validation_test": display_path(PROVIDER_VALIDATION_TEST),
            "provider_validation_fixture": display_path(PROVIDER_VALIDATION_FIXTURE),
            "rust_validation_helper": display_path(RUST_PROVIDER_VALIDATION),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase3_execution_plan": display_path(PHASE3_EXECUTION_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "main_app": main_app_checks,
            "providers_router": router_checks,
            "provider_validation_service": service_checks,
            "tests": test_checks,
            "rust_validation_helper": rust_checks,
            "route_owner_manifest": manifest_checks,
            "phase3_execution_plan": phase3_checks,
            "backend_rust_readme": readme_checks,
            "verification_evidence": verification_checks,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether provider credentials / validation owner-boundary "
            "truth stays explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        main_app=_read(MAIN_APP),
        providers_router=_read(PROVIDERS_ROUTER),
        provider_validation_service=_read(PROVIDER_VALIDATION_SERVICE),
        providers_api_test=_read(PROVIDERS_API_TEST),
        provider_validation_test=_read(PROVIDER_VALIDATION_TEST),
        provider_validation_fixture=_read(PROVIDER_VALIDATION_FIXTURE),
        rust_validation_helper=_read(RUST_PROVIDER_VALIDATION),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase3_execution_plan=_read(PHASE3_EXECUTION_PLAN),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[provider-credentials-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["provider_credentials_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
