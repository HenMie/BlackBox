#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

MIDDLEWARE = REPO_ROOT / "backend/app/middleware.py"
ERROR_REPORTS_ROUTER = REPO_ROOT / "backend/app/routers/error_reports.py"
ERROR_LOG_SERVICE = REPO_ROOT / "backend/app/services/error_log.py"
ERROR_LOG_MODEL = REPO_ROOT / "backend/app/models/error_log.py"
ERROR_REPORT_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/error_report_contracts.json"
ERROR_REPORT_CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/error_report_contracts.rs"
RUST_PUBLIC_ERROR_REPORTS = REPO_ROOT / "rust/crates/api-shell/src/public_api/error_reports.rs"
RUST_OBSERVABILITY = REPO_ROOT / "rust/crates/api-shell/src/observability.rs"
RUST_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
RUNTIME_OBSERVABILITY_PROBE = (
    REPO_ROOT / "rust/crates/api-shell/src/bin/runtime_observability_probe.rs"
)

ADMIN_AUDIT_SCRIPT = REPO_ROOT / "scripts/audit_backend_rust_admin_owner_truth.py"
ERROR_REPORT_AUDIT_SCRIPT = REPO_ROOT / "scripts/audit_backend_rust_error_report_contract_truth.py"
PROVIDER_CREDENTIALS_AUDIT_SCRIPT = REPO_ROOT / "scripts/audit_backend_rust_provider_credentials_owner_truth.py"
PROVIDER_MODEL_PROMPT_AUDIT_SCRIPT = REPO_ROOT / "scripts/audit_backend_rust_provider_model_prompt_contract_truth.py"

PROVIDER_VALIDATION_SERVICE = REPO_ROOT / "backend/app/services/provider_validation.py"
PROVIDER_VALIDATION_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/provider_validation_contracts.json"
RUST_PROVIDER_GATEWAY_VALIDATION = REPO_ROOT / "rust/crates/provider-gateway/src/validation.rs"
RUST_API_SHELL_PROVIDER_VALIDATION = REPO_ROOT / "rust/crates/api-shell/src/provider_validation.rs"
PROVIDER_MODEL_PROMPT_CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/provider_model_prompt_contracts.rs"
PROVIDERS_ROUTER = REPO_ROOT / "backend/app/routers/providers.py"
RUST_PUBLIC_PROVIDERS = REPO_ROOT / "rust/crates/api-shell/src/public_api/providers.rs"

PYTHON_CRYPTO = REPO_ROOT / "backend/app/services/crypto.py"
RUST_AUTH_LIB = REPO_ROOT / "rust/crates/auth/src/lib.rs"
RUST_AUTH_CRYPTO = REPO_ROOT / "rust/crates/auth/src/crypto.rs"
AUTH_COMPAT_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/auth_compat_contracts.json"
AUTH_COMPAT_TEST = REPO_ROOT / "backend/tests/contracts/test_auth_compat_contracts.py"
CRYPTO_SERVICE_TEST = REPO_ROOT / "backend/tests/unit/services/test_crypto_service.py"

ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PRODUCTION_SECURITY_SIGNOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/production-security-signoff-current/summary.json"
)

OBSERVABILITY_ROUTE_FAMILIES = {
    "/api/v1/auth",
    "/api/v1/error-reports",
    "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models",
    "/api/v1/admin*",
}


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
        / f"backend-rust-observability-security-gate-truth-{now_utc_compact()}"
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


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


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


def _rows_by_route_family(fixture: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {row["route_family"]: row for row in fixture["contracts"]}


def audit_request_id_error_logging(
    *,
    middleware: str,
    error_reports_router: str,
    error_log_service: str,
    error_log_model: str,
    error_report_fixture: dict[str, Any],
    error_report_contracts_rs: str,
    rust_public_error_reports: str,
) -> dict[str, bool]:
    normalized_middleware = _normalize(middleware)
    normalized_router = _normalize(error_reports_router)
    normalized_service = _normalize(error_log_service)
    normalized_model = _normalize(error_log_model)
    normalized_contracts = _normalize(error_report_contracts_rs)
    normalized_rust_public = _normalize(rust_public_error_reports)
    return {
        "python_middleware_propagates_request_id_and_persists_unhandled_errors": _has_all(
            normalized_middleware,
            "request_id_var: ContextVar[str] = ContextVar(\"request_id\", default=\"\")",
            "class RequestContextMiddleware:",
            "if header_name == b\"x-request-id\":",
            "req_id = str(uuid.uuid4())",
            "token = request_id_var.set(req_id)",
            "headers.append((b\"x-request-id\", req_id.encode(\"latin-1\")))",
            "await _persist_error_inline(",
            "level=ErrorLevel.ERROR",
            "source=ErrorSource.BACKEND",
            "status_code=500",
            "request_id=req_id",
            "scope.setdefault(\"state\", {})[\"error_logged\"] = True",
            "\"request_id\": req_id",
            "request_id_var.reset(token)",
        ),
        "python_frontend_error_report_router_uses_request_context_and_error_log_service": _has_all(
            normalized_router,
            'router = APIRouter(prefix="/api/v1/error-reports", tags=["error-reports"])',
            '@router.post("", status_code=201)',
            "await report_error(",
            "source=ErrorSource.FRONTEND",
            "request_id=request_id_var.get(\"\")",
            'return {"status": "reported"}',
        )
        and _has_all(
            normalized_service,
            "async def report_error(",
            "message=message[:2000]",
            "stack_trace=stack_trace[:10000] if stack_trace else None",
            "path=path[:500] if path else None",
            "user_agent=user_agent[:500] if user_agent else None",
            "async def cleanup_error_logs_task(retention_days: int = 30)",
        )
        and _has_all(
            normalized_model,
            "class ErrorLog(IDMixin, CreatedAtMixin, Base):",
            "request_id: Mapped[str | None] = mapped_column(String(36), index=True)",
            "status_code: Mapped[int | None] = mapped_column(Integer, index=True)",
            "ip_address: Mapped[str | None] = mapped_column(String(45))",
            "user_agent: Mapped[str | None] = mapped_column(String(500))",
        ),
        "rust_error_report_contract_locks_request_id_header_and_bounded_create_exception": error_report_fixture.get(
            "success", {}
        ).get("request_id_header")
        == "x-request-id"
        and error_report_fixture.get("persistence", {}).get("cleanup_owner")
        == "Rust maintenance-worker cleanup runtime owns cleanup; Python cleanup_error_logs_task remains compatibility/reference only and is not a mounted public error-report rollback route target"
        and _has_all(
            normalized_contracts,
            "request_id_header: \"x-request-id\".to_string()",
            "cleanup_owner: \"Rust maintenance-worker cleanup runtime owns cleanup; Python cleanup_error_logs_task remains compatibility/reference only and is not a mounted public error-report rollback route target\".to_string()",
            "error_report_contracts_match_shared_truth_source",
            "Rust-owned exact frontend create route-family only",
        )
        and _has_all(
            normalized_rust_public,
            "pub async fn create_error_report(",
            "header_value(headers, \"x-request-id\")",
            "const FRONTEND_SOURCE: &str = \"frontend\";",
            "message must be at most 2000 characters",
            "Failed to persist error report",
            "HeaderName::from_static(\"x-request-id\")",
        ),
    }


def audit_admin_error_log_surfaces(
    *,
    admin_audit_script: str,
    route_fixture: dict[str, Any],
    route_owner_manifest: str,
) -> dict[str, bool]:
    normalized_script = _normalize(admin_audit_script)
    normalized_manifest = _normalize(route_owner_manifest)
    admin_row = _rows_by_route_family(route_fixture)["/api/v1/admin*"]
    return {
        "admin_audit_script_tracks_read_and_error_log_sidecars": _has_all(
            normalized_script,
            "pub async fn read_admin_audit_logs(",
            "pub async fn read_error_log_stats(",
            "pub async fn read_error_logs(",
            "pub async fn delete_error_logs(",
            "pub async fn cleanup_error_logs(",
            "ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME",
            "error_log_cleanup_public_handler_prep_matches_taskiq_payload_shape",
            "maintenance cleanup nuance is now narrow Rust maintenance-worker ownership below scheduler handoff",
            "Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target",
            "no broad Rust admin write/runtime cutover",
            "no broad Rust admin runtime transfer beyond maintenance cleanup",
        ),
        "route_family_admin_row_keeps_cleanup_runtime_and_broad_admin_blocked": admin_row.get(
            "cutover_ready"
        )
        is False
        and admin_row.get("audit_command")
        == "python3 scripts/audit_backend_rust_admin_owner_truth.py --artifacts-dir .omx/artifacts/admin-owner-truth-audit"
        and _has_all(
            admin_row.get("phase_gate", ""),
            "G032 admin route-family Python rollback retirement gate",
            "broad public /api",
            "non-maintenance worker/runtime transfer",
            "Python retirement remain blocked",
        )
        and _has_all(
            admin_row.get("stop_line", ""),
            "Admin route-family Python rollback dependency is retired",
            "maintenance-worker cleanup runtime is Rust-owned",
            "Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target",
            "not non-maintenance worker/runtime transfer",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "manifest_keeps_admin_audit_error_log_boundary_explicit": _has_all(
            normalized_manifest,
            "admin audit/error-log",
            "audit-logs",
            "error-logs/stats",
            "error-logs/cleanup",
            "Rust for admin reads, admin user create/update/delete, system-settings PATCH, admin model-preset create/update/delete/validation/decrypt, token usage reprice on preset mutations, error-log delete, task-default assignment PATCH, cleanup trigger enqueue, and maintenance-worker cleanup deletes",
            "Python cleanup_error_logs_task compatibility/reference fallback only, not a mounted admin rollback route target",
            "without widening into broad admin audit-write transfer beyond system-settings/admin-user/admin-model-preset/task-default side effects, scheduler ownership transfer, non-maintenance worker/runtime transfer, admin/auth boundary merge, broad `/api` cutover, or Python retirement",
        ),
    }


def audit_provider_base_url_security(
    *,
    provider_validation_service: str,
    rust_gateway_validation: str,
    rust_api_shell_provider_validation: str,
    provider_model_prompt_contracts_rs: str,
    provider_validation_fixture: dict[str, Any],
    providers_router: str,
    rust_public_providers: str,
) -> dict[str, bool]:
    normalized_python = _normalize(provider_validation_service)
    normalized_rust_gateway = _normalize(rust_gateway_validation)
    normalized_rust_api_shell = _normalize(rust_api_shell_provider_validation)
    normalized_contracts = _normalize(provider_model_prompt_contracts_rs)
    normalized_providers_router = _normalize(providers_router)
    normalized_rust_public_providers = _normalize(rust_public_providers)
    fixture_cases = {case["name"]: case for case in provider_validation_fixture["cases"]}
    return {
        "python_provider_validation_enforces_public_https_only_probe_semantics": _has_all(
            normalized_python,
            '_ALLOWED_SCHEMES = {"https"}',
            "_VALIDATION_SUCCESS_CODES = {200}",
            "def _is_forbidden_host(host: str) -> bool:",
            "if normalized_host == 'localhost':",
            "return not ip.is_global",
            "def _validate_custom_base_url(base_url: str) -> tuple[bool, str | None]:",
            "Custom base_url validation requires an HTTPS URL",
            "Custom base_url validation blocks localhost and private network targets",
            "Custom base_url validation does not allow embedded credentials",
            "httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS, follow_redirects=False)",
            "if resp.status_code in {401, 403}:",
            "return False, f'API key is invalid: HTTP {resp.status_code}'",
            "return False, f'Validation failed: HTTP {resp.status_code}'",
        ),
        "rust_provider_gateway_mirrors_public_https_only_probe_semantics": _has_all(
            normalized_rust_gateway,
            "pub enum ValidationError",
            '#[error("Custom base_url validation requires an HTTPS URL")]',
            '#[error("Custom base_url validation blocks localhost and private network targets")]',
            '#[error("Custom base_url validation does not allow embedded credentials")]',
            "matches!(status, 401 | 403)",
            "ip.is_private()",
            "ip.is_loopback()",
            "ip.is_link_local()",
            "normalized.is_empty() || normalized == \"localhost\"",
            "pub fn validate_custom_base_url(base_url: &str) -> Result<(), ValidationError>",
            "parsed.scheme() != \"https\"",
            "!parsed.username().is_empty() || parsed.password().is_some()",
            "validates_custom_base_url_security_before_network_probe",
            "provider_validation_contracts_match_shared_truth_source",
        ),
        "shared_fixture_locks_rejection_and_success_cases": fixture_cases.get("block_private_host", {}).get(
            "message_contains"
        )
        == "private network"
        and fixture_cases.get("block_non_https", {}).get("message_contains") == "HTTPS"
        and fixture_cases.get("block_embedded_credentials", {}).get("message_contains")
        == "embedded credentials"
        and fixture_cases.get("official_openai_401", {}).get("message_equals")
        == "API key is invalid: HTTP 401"
        and fixture_cases.get("custom_openai_success", {}).get("ok") is True,
        "provider_credential_validation_uses_stored_credentials_while_custom_base_url_stays_model_preset_scoped": _has_all(
            normalized_contracts,
            "provider credential validation gateway exception uses stored credentials with base_url=None",
            "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards",
            "custom base_url validation blocks localhost/private-network targets",
            "custom base_url validation rejects embedded credentials",
            "model preset validation gateway exception enforces public HTTPS-only custom base_url guards without DB writeback",
        )
        and _has_all(
            normalized_rust_api_shell,
            "pub base_url: Option<String>",
            "validate_custom_base_url(base_url)",
            "custom_base_url_allowed: false",
            "materialize_provider_validation_result(401)",
        )
        and _has_all(
            normalized_providers_router,
            "api_key = decrypt_api_key(credential.encrypted_key)",
            "is_valid, message = await validate_api_key(credential.provider, api_key)",
            "materialize_candidate_provider_validation_plan",
        )
        and _has_all(
            normalized_rust_public_providers,
            "validate_credential(",
            "provider_credential_validate_sidecar_preserves_secret_status_write_shape",
            "validate_provider_api_key(&credential.provider, &api_key, None)",
            "assert!(!joined.contains(\"base_url\"))",
        ),
    }


def audit_credential_crypto_parity(
    *,
    python_crypto: str,
    rust_auth_lib: str,
    rust_auth_crypto: str,
    auth_fixture: dict[str, Any],
    auth_compat_test: str,
    crypto_service_test: str,
) -> dict[str, bool]:
    normalized_python = _normalize(python_crypto)
    normalized_lib = _normalize(rust_auth_lib)
    normalized_rust = _normalize(rust_auth_crypto)
    normalized_auth_test = _normalize(auth_compat_test)
    normalized_crypto_test = _normalize(crypto_service_test)
    key_b64 = auth_fixture.get("encryption_key_b64", "")
    return {
        "python_crypto_uses_aes_256_gcm_nonce_ciphertext_tag_and_key_hint": _has_all(
            normalized_python,
            "from cryptography.hazmat.primitives.ciphers.aead import AESGCM",
            "_NONCE_SIZE = 12",
            "key = base64.b64decode(raw)",
            "if len(key) != 32:",
            "ENCRYPTION_KEY must decode to exactly 32 bytes (AES-256)",
            "nonce = os.urandom(_NONCE_SIZE)",
            "ciphertext = aesgcm.encrypt(nonce, plaintext.encode(), None)",
            "return base64.b64encode(nonce + ciphertext).decode()",
            "return aesgcm.decrypt(nonce, ciphertext, None).decode()",
            "def make_key_hint(api_key: str) -> str:",
            "return f\"{api_key[:4]}...{api_key[-4:]}\"",
        ),
        "rust_auth_crypto_exposes_matching_aes_256_gcm_contract": _has_all(
            normalized_lib,
            "AuthCryptoError, decrypt_api_key, encrypt_api_key, key_hint, validate_encryption_key",
        )
        and _has_all(
            normalized_rust,
            "Aes256Gcm",
            "const NONCE_SIZE: usize = 12;",
            "InvalidKeyLength",
            "ShortCiphertext",
            "fn decode_key(encryption_key_b64: &str) -> Result<[u8; 32], AuthCryptoError>",
            "STANDARD.decode(encryption_key_b64)",
            "let nonce_bytes: [u8; NONCE_SIZE] = rand::rng().random();",
            "combined.extend(ciphertext);",
            "Ok(STANDARD.encode(combined))",
            "let (nonce_bytes, ciphertext) = raw.split_at(NONCE_SIZE);",
            "aes_gcm_roundtrip_matches_python_contract",
            "key_hint_contracts_match_shared_truth_source",
        ),
        "shared_auth_fixture_and_python_tests_lock_crypto_parity": key_b64
        == "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
        and auth_fixture.get("aes_roundtrip_plaintext") == "sk-secret"
        and auth_fixture.get("key_hints")
        == [
            {"api_key": "short", "expected_hint": "****"},
            {"api_key": "sk-test-1234", "expected_hint": "sk-t...1234"},
        ]
        and _has_all(
            normalized_auth_test,
            "from app.services.crypto import decrypt_api_key, encrypt_api_key, make_key_hint",
            'AUTH_FIXTURE = json.loads((FIXTURES_DIR / "auth_compat_contracts.json").read_text())',
            "test_key_hint_contracts_match_fixture",
            "test_encrypted_provider_credential_contract_matches_fixture",
        )
        and _has_all(
            normalized_crypto_test,
            "A valid 32-byte key, base64-encoded, for testing.",
            "Each encryption should use a random nonce, producing different ciphertext.",
            "Data shorter than nonce (12 bytes) should fail.",
            "with pytest.raises(ValueError, match=\"32 bytes\")",
        ),
    }


def audit_route_owner_observability_security_boundaries(
    *,
    route_fixture: dict[str, Any],
    route_owner_manifest: str,
) -> dict[str, bool]:
    rows = _rows_by_route_family(route_fixture)
    selected = {name: rows[name] for name in OBSERVABILITY_ROUTE_FAMILIES}
    normalized_manifest = _normalize(route_owner_manifest)
    return {
        "route_family_rows_keep_retirement_gate_and_cutover_false": all(
            row.get("cutover_ready") is False
            and row.get("audit_command")
            and "route-family" in row.get("phase_gate", "")
            and "broad public /api" in row.get("phase_gate", "")
            and "Python retirement remain blocked" in row.get("phase_gate", "")
            for row in selected.values()
        )
        and _has_all(
            selected["/api/v1/auth"].get("phase_gate", ""),
            "G024 auth route-family retirement gate",
        )
        and _has_all(
            selected["/api/v1/error-reports"].get("phase_gate", ""),
            "G029 error-report route-family Python rollback retirement gate",
        )
        and _has_all(
            selected[
                "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
            ].get("phase_gate", ""),
            "G028 provider/model/prompt/settings route-family retirement gate",
        )
        and _has_all(
            selected["/api/v1/admin*"].get("phase_gate", ""),
            "G032 admin route-family Python rollback retirement gate",
        ),
        "route_family_rows_keep_stop_lines_for_security_observability_scope": _has_all(
            selected["/api/v1/auth"].get("stop_line", ""),
            "Auth route-family Python rollback dependency is retired",
            "not broad /api cutover",
            "Python retirement",
        )
        and _has_all(
            selected["/api/v1/error-reports"].get("stop_line", ""),
            "Error-report route-family Python rollback dependency is retired",
            "not long-tail admin error-log CRUD cutover",
            "not broad admin/runtime transfer beyond maintenance cleanup",
            "broad /api cutover",
            "Python retirement",
        )
        and _has_all(
            selected[
                "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
            ].get("stop_line", ""),
            "not public HTTPS-only custom base_url validation weakening",
            "not broad /api cutover",
        )
        and _has_all(
            selected["/api/v1/admin*"].get("stop_line", ""),
            "Admin route-family Python rollback dependency is retired",
            "maintenance-worker cleanup runtime is Rust-owned",
            "Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target",
            "not broad admin audit-write transfer",
            "not non-maintenance worker/runtime transfer",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "manifest_declares_observability_security_rows_as_audit_only_not_signoff": _has_all(
            normalized_manifest,
            "Observability/security rows must carry row-level `audit_command` and",
            "`stop_line` evidence for auth, error-report, admin audit/error-log, and provider",
            "validation boundaries. A row-level command can prove only the listed boundary",
            "it must not be reframed as production security sign-off, broad route ownership",
            "or Python retirement.",
        ),
    }


def audit_existing_audit_chain(
    *,
    error_report_audit_script: str,
    admin_audit_script: str,
    provider_credentials_audit_script: str,
    provider_model_prompt_audit_script: str,
) -> dict[str, bool]:
    return {
        "error_report_audit_keeps_request_id_and_cleanup_boundary": _has_all(
            _normalize(error_report_audit_script),
            "\"request_id_header\": \"x-request-id\"",
            "Rust maintenance-worker cleanup runtime owns cleanup; Python cleanup_error_logs_task remains compatibility/reference only and is not a mounted public error-report rollback route target",
            "long-tail admin error-log CRUD cutover",
            "Python retirement",
        ),
        "admin_audit_keeps_audit_error_log_sidecars_below_runtime_transfer": _has_all(
            _normalize(admin_audit_script),
            "read_admin_audit_logs",
            "read_error_logs",
            "cleanup_error_logs",
            "maintenance cleanup nuance is now narrow Rust maintenance-worker ownership below scheduler handoff",
            "Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target",
            "no broad Rust admin write/runtime cutover",
            "no broad Rust admin runtime transfer beyond maintenance cleanup",
            "Python retirement",
        ),
        "provider_audits_keep_base_url_security_and_scope_boundaries": _has_all(
            _normalize(provider_credentials_audit_script),
            'mock_plan.assert_awaited_once_with(provider="openai", base_url=None)',
            "provider credential CRUD and official stored-credential",
            "validation as a Rust-owned public route-family",
            "HTTPS-only enforcement",
            "localhost/private-network blocking",
            "embedded",
            "provider credential CRUD/official-validation exception into full provider runtime migration",
        )
        and _has_all(
            _normalize(provider_model_prompt_audit_script),
            "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards",
            "custom base_url validation blocks localhost/private-network targets",
            "custom base_url validation rejects embedded credentials",
            "not provider/model/prompt/settings full cutover",
            "not broad public /api cutover",
        ),
    }


def audit_runtime_state_storage_owner_shape(
    *,
    rust_observability: str,
    rust_app: str,
    runtime_observability_probe: str,
) -> dict[str, bool]:
    normalized_observability = _normalize(rust_observability)
    normalized_app = _normalize(rust_app)
    normalized_probe = _normalize(runtime_observability_probe)
    return {
        "runtime_state_payload_exposes_explicit_storage_owner_field": _has_all(
            normalized_observability,
            "pub struct RuntimeRouteFamilyReadiness {",
            "pub storage_owner: String,",
            "pub python_fallback_usage_routes: Vec<String>,",
            "pub python_fallback_usage_route_count: usize,",
            "pub python_fallback_usage_routes: Vec<String>, pub python_fallback_usage_route_count: usize, pub expected_python_fallback_usage_routes: Vec<String>,",
            "pub expected_python_fallback_usage_routes: Vec<String>,",
            "pub expected_python_fallback_usage_route_count: usize,",
            "pub unexpected_python_fallback_usage_routes: Vec<String>,",
            "pub unexpected_python_fallback_usage_route_count: usize,",
            "pub unexpected_python_fallback_usage_status: &'static str,",
            "RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE",
            "storage_owner: contract.storage_owner,",
            "RUNTIME_STORAGE_OWNER_MODE: &str = \"route_family_readiness.storage_owner\"",
            "let ownership_surfaces = runtime_state_ownership_surfaces(production_write_allowed);",
            "runtime_owner_mode_summary( mode, &ownership_surfaces, &route_family_readiness, python_fallback_usage_route_count, )",
            "ownership_surfaces, route_family_readiness,",
            "ownership_surfaces: &[RuntimeDomainOwnershipSurface]",
            "job_owner_mode: summarize_owner_values( ownership_surfaces .iter() .map(|surface| surface.owner.as_str()), )",
            "runtime_unexpected_python_fallback_usage_routes(&route_family_readiness)",
            "unexpected_python_fallback_usage_route_count",
            "\"none_declared_by_route_contracts\"",
            "runtime_state_payload_exposes_explicit_storage_owner_field",
            "runtime_owner_mode_summary_exposes_current_owner_values_without_transfer_claims",
            "assert_eq!(summary.job_owner_mode, \"rust\");",
            "runtime_python_fallback_usage_routes(&route_family_readiness)",
            "payload.python_fallback_usage_routes.len(), 0",
            "payload.python_fallback_usage_route_count, 0",
            "payload.unexpected_python_fallback_usage_routes.len(), 0",
            "payload.unexpected_python_fallback_usage_route_count, 0",
            "assert_eq!(payload.owner_modes.job_owner_mode, \"rust\");",
            "assert_eq!(export_trigger.storage_owner, \"Python\");",
            "assert_eq!(backup_trigger.storage_owner, \"Python\");",
        ),
        "runtime_state_endpoint_keeps_storage_owner_shape_live": _has_all(
            normalized_app,
            "async fn runtime_state_endpoint(State(state): State<AppState>) -> Json<RuntimeStatePayload>",
            "runtime_state_payload_with_config(",
            "route_family_readiness",
            "python_fallback_usage_routes",
            "json[\"python_fallback_usage_routes\"]",
            "json[\"python_fallback_usage_route_count\"]",
            "json[\"expected_python_fallback_usage_route_count\"]",
            "json[\"unexpected_python_fallback_usage_route_count\"]",
            "json[\"unexpected_python_fallback_usage_status\"]",
            "RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE",
            "backup_trigger[\"storage_owner\"]",
            "serde_json::to_value(expected).expect(\"expected state payload should serialize\")",
            "assert_eq!(backup_trigger[\"storage_owner\"], \"Python\");",
        ),
        "runtime_state_payload_exposes_runtime_queue_config_summary": _has_all(
            normalized_observability,
            "pub runtime_queue_names: RuntimeQueueConfigSummary,",
            "pub struct RuntimeQueueConfigSummary {",
            "pub memory_writeback_queue_name: String,",
            "pub moments_dead_letter_queue_name: String,",
            "pub error_log_cleanup_dead_letter_queue_name: String,",
            "runtime_queue_names: RuntimeQueueConfigSummary::from(",
            "default_runtime_job_queue_metric_names()",
            "RuntimeQueueConfigSummary::from(",
        ),
        "runtime_state_endpoint_keeps_runtime_queue_names_live": _has_all(
            normalized_app,
            "RuntimeQueueConfigSummary {",
            "task_queue_name: state.task_queue_name.clone()",
            "memory_writeback_queue_name: state.memory_writeback_queue_name.clone()",
            "moments_dead_letter_queue_name: state.moments_dead_letter_queue_name.clone()",
            "error_log_cleanup_dead_letter_queue_name: state",
            "runtime_state_endpoint_uses_live_app_state_config_summary",
            "json[\"production_config\"][\"database_configured\"]",
        ),
        "runtime_observability_probe_keeps_runtime_queue_names_materialized": _has_all(
            normalized_probe,
            "--task-queue-name <name>",
            "runtime_queue_names: RuntimeQueueConfigSummary::from(",
            "materialize_runtime_job_queue_metric_names(options)",
            "bundle_output_materializes_custom_job_queue_names",
            ".production_config",
            ".runtime_queue_names",
            ".task_queue_name",
            "state_only_output_materializes_state_shape",
        ),
        "runtime_job_queue_metrics_expose_moments_diary_claim_lanes": _has_all(
            normalized_observability,
            'domain: "moments_publish_ai_reply"',
            '"{}-processing", names.moments_queue_name',
            '"{}-processing-deadline", names.moments_queue_name',
            'domain: "diary_generation"',
            '"{}-processing", names.diary_queue_name',
            '"{}-processing-deadline", names.diary_queue_name',
            "claim-cycle observation only",
            "rust-moments-worker-processing-deadline",
            "rust-diary-worker-processing-deadline",
        )
        and _has_all(
            normalized_app,
            "runtime_metrics_endpoint_uses_api_shell_runtime_queue_config",
            "moments-custom-processing",
            "moments-custom-processing-deadline",
            "diary-custom-processing",
            "diary-custom-processing-deadline",
            "claim-cycle observation only",
        )
        and _has_all(
            normalized_probe,
            "bundle_output_materializes_custom_job_queue_names",
            "moments-custom-processing",
            "moments-custom-processing-deadline",
            "diary-custom-processing",
            "diary-custom-processing-deadline",
            "claim-cycle observation only",
        ),
        "runtime_state_payload_exposes_safe_auth_config_summary": _has_all(
            normalized_observability,
            "pub auth_config: RuntimeAuthConfigSummary,",
            "pub struct RuntimeAuthConfigSummary {",
            "pub jwt_algorithm: String,",
            "pub access_ttl_minutes: i64,",
            "pub refresh_ttl_days: i64,",
            "pub bcrypt_cost: u32,",
            "jwt_algorithm: crate::config::DEFAULT_JWT_ALGORITHM.to_string()",
            "bcrypt_cost: crate::config::DEFAULT_BCRYPT_COST",
        ),
        "runtime_state_endpoint_keeps_safe_auth_config_live_without_secrets": _has_all(
            normalized_app,
            "auth_secret_configured: state.auth_settings.is_some()",
            "encryption_key_configured: state.encryption_key_b64.is_some()",
            "auth_config: state",
            ".auth_settings",
            "jwt_algorithm: format!(\"{:?}\", settings.algorithm)",
            "access_ttl_minutes: settings.access_ttl_minutes",
            "refresh_ttl_days: settings.refresh_ttl_days",
            "bcrypt_cost: state.bcrypt_cost",
            "assert!(json[\"production_config\"].get(\"auth_secret\").is_none());",
            "assert!(json[\"production_config\"].get(\"encryption_key\").is_none());",
        ),
        "runtime_observability_probe_keeps_safe_auth_config_materialized": _has_all(
            normalized_probe,
            "--jwt-algorithm <name>",
            "--auth-access-ttl-minutes <n>",
            "--auth-refresh-ttl-days <n>",
            "--bcrypt-cost <n>",
            "RuntimeAuthConfigSummary {",
            "jwt_algorithm: options.jwt_algorithm.clone()",
            "access_ttl_minutes: options.auth_access_ttl_minutes",
            "refresh_ttl_days: options.auth_refresh_ttl_days",
            "bcrypt_cost: options.bcrypt_cost",
            "bundle.state.production_config.auth_config.jwt_algorithm",
            "bundle.state.production_config.auth_config.bcrypt_cost",
        ),
        "runtime_observability_probe_keeps_storage_owner_mode_mapped_to_route_family_readiness": _has_all(
            normalized_probe,
            '"storage_owner_mode": "route_family_readiness.storage_owner"',
            '"rollback_mode": "route_family_readiness.rollback_target"',
            '"python_fallback_usage_routes"',
            '"python_fallback_usage_route_count"',
            '"expected_python_fallback_usage_route_count"',
            '"unexpected_python_fallback_usage_route_count"',
            '"unexpected_python_fallback_usage_status"',
            "RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE",
            "python_fallback_usage_routes.len(), 0",
            "unexpected_python_fallback_usage_routes.len(), 0",
            "runtime_state_payload_with_config(",
        ),
    }


def audit_docs_index(*, backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    verification_section = _section(
        verification_evidence,
        "## Observability/security gate truth audit",
    )
    verification_normalized = _normalize(verification_section)
    return {
        "readme_indexes_observability_security_gate_truth_audit": _has_all(
            readme_section,
            "`audit_backend_rust_observability_security_gate_truth.py`",
            "G007 observability/security gate truth executable",
            "request-id propagation and unhandled-error persistence",
            "runtime-state `storage_owner` shape",
            "runtime expected/unexpected fallback-route counts",
            "runtime queue-name visibility",
            "safe auth config metadata",
            "admin audit/error-log sidecars",
            "public HTTPS-only custom `base_url` validation",
            "AES-256-GCM credential crypto parity",
            "not auth route-family owner transfer",
            "not production security sign-off",
            "not broad public `/api` cutover",
            "not Python retirement",
        ),
        "verification_indexes_observability_security_gate_truth_command": _has_all(
            verification_normalized,
            "python3 scripts/audit_backend_rust_observability_security_gate_truth.py --artifacts-dir .omx/artifacts/observability-security-gate-truth-audit",
            "request-id propagation and unhandled-error persistence stay machine-verifiable through",
            "runtime-state `storage_owner` shape, runtime expected/unexpected fallback-route counts, runtime queue-name visibility, safe auth config metadata, and exact error-report create contracts",
            "admin audit/error-log surfaces remain bounded hybrid sidecars below broad runtime transfer beyond maintenance cleanup",
            "provider custom `base_url` validation stays public HTTPS-only",
            "credential crypto parity stays locked to AES-256-GCM",
        ),
        "verification_keeps_observability_security_nonclaims_explicit": _has_all(
            verification_section,
            "does **not** prove production security sign-off",
            "does **not** prove auth route-family owner transfer",
            "does **not** prove full provider/model/prompt/settings cutover",
            "does **not** prove broad admin/runtime transfer beyond maintenance cleanup",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Python retirement",
        ),
    }


def _ready(results: dict[str, bool]) -> bool:
    return all(results.values())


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


def observability_security_signoff_current_summary_gates(
    signoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not signoff_summary:
        return {
            "observability_security_signoff_current_ready": False,
            "approved_security_signoff_ready": False,
            "reviewed_gate_domains_ready": False,
            "observability_security_dependency_chain_ready": False,
            "observability_security_nonclaims_preserved": False,
        }

    signoff_ready = _approval_ref_ready(signoff_summary.get("security_signoff"))

    required_domains = {
        "request_id_error_logging",
        "admin_audit_error_log_surface",
        "provider_base_url_security",
        "credential_crypto_parity",
        "route_owner_observability_security_boundaries",
    }
    reviewed_domains = signoff_summary.get("reviewed_gate_domains")
    domains_ready = (
        isinstance(reviewed_domains, list)
        and required_domains.issubset(
            {domain for domain in reviewed_domains if isinstance(domain, str)}
        )
    )

    stop_line = signoff_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("request_id_error_logging_ready") is True
        and stop_line.get("admin_audit_error_log_surface_ready") is True
        and stop_line.get("provider_base_url_security_ready") is True
        and stop_line.get("credential_crypto_parity_ready") is True
        and stop_line.get("route_owner_observability_security_boundaries_ready") is True
        and stop_line.get("existing_audit_chain_ready") is True
        and stop_line.get("docs_index_ready") is True
        and stop_line.get("observability_security_gate_truth_ready") is True
    )

    non_claims = " ".join(signoff_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove full provider/model/prompt/settings cutover." in non_claims
        and "It does not prove broad admin/runtime transfer beyond maintenance cleanup." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        signoff_ready
        and domains_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "observability_security_signoff_current_ready": current_ready,
        "approved_security_signoff_ready": signoff_ready,
        "reviewed_gate_domains_ready": domains_ready,
        "observability_security_dependency_chain_ready": dependency_ready,
        "observability_security_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    middleware: str,
    error_reports_router: str,
    error_log_service: str,
    error_log_model: str,
    error_report_fixture: dict[str, Any],
    error_report_contracts_rs: str,
    rust_public_error_reports: str,
    rust_observability: str,
    rust_app: str,
    runtime_observability_probe: str,
    admin_audit_script: str,
    error_report_audit_script: str,
    provider_credentials_audit_script: str,
    provider_model_prompt_audit_script: str,
    provider_validation_service: str,
    provider_validation_fixture: dict[str, Any],
    rust_gateway_validation: str,
    rust_api_shell_provider_validation: str,
    provider_model_prompt_contracts_rs: str,
    providers_router: str,
    rust_public_providers: str,
    python_crypto: str,
    rust_auth_lib: str,
    rust_auth_crypto: str,
    auth_fixture: dict[str, Any],
    auth_compat_test: str,
    crypto_service_test: str,
    route_owner_manifest: str,
    public_route_family_fixture: dict[str, Any],
    backend_rust_readme: str,
    verification_evidence: str,
    production_security_signoff_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    request_id_error_logging = audit_request_id_error_logging(
        middleware=middleware,
        error_reports_router=error_reports_router,
        error_log_service=error_log_service,
        error_log_model=error_log_model,
        error_report_fixture=error_report_fixture,
        error_report_contracts_rs=error_report_contracts_rs,
        rust_public_error_reports=rust_public_error_reports,
    )
    admin_error_log = audit_admin_error_log_surfaces(
        admin_audit_script=admin_audit_script,
        route_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
    )
    provider_security = audit_provider_base_url_security(
        provider_validation_service=provider_validation_service,
        rust_gateway_validation=rust_gateway_validation,
        rust_api_shell_provider_validation=rust_api_shell_provider_validation,
        provider_model_prompt_contracts_rs=provider_model_prompt_contracts_rs,
        provider_validation_fixture=provider_validation_fixture,
        providers_router=providers_router,
        rust_public_providers=rust_public_providers,
    )
    credential_crypto = audit_credential_crypto_parity(
        python_crypto=python_crypto,
        rust_auth_lib=rust_auth_lib,
        rust_auth_crypto=rust_auth_crypto,
        auth_fixture=auth_fixture,
        auth_compat_test=auth_compat_test,
        crypto_service_test=crypto_service_test,
    )
    runtime_state_storage_owner = audit_runtime_state_storage_owner_shape(
        rust_observability=rust_observability,
        rust_app=rust_app,
        runtime_observability_probe=runtime_observability_probe,
    )
    route_boundaries = audit_route_owner_observability_security_boundaries(
        route_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
    )
    existing_chain = audit_existing_audit_chain(
        error_report_audit_script=error_report_audit_script,
        admin_audit_script=admin_audit_script,
        provider_credentials_audit_script=provider_credentials_audit_script,
        provider_model_prompt_audit_script=provider_model_prompt_audit_script,
    )
    docs_index = audit_docs_index(
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    production_security_signoff_current = (
        observability_security_signoff_current_summary_gates(
            production_security_signoff_summary
        )
    )

    stop_line = {
        "request_id_error_logging_ready": _ready(request_id_error_logging),
        "admin_audit_error_log_surface_ready": _ready(admin_error_log),
        "provider_base_url_security_ready": _ready(provider_security),
        "credential_crypto_parity_ready": _ready(credential_crypto),
        "runtime_state_storage_owner_shape_ready": _ready(
            runtime_state_storage_owner
        ),
        "route_owner_observability_security_boundaries_ready": _ready(route_boundaries),
        "existing_audit_chain_ready": _ready(existing_chain),
        "docs_index_ready": _ready(docs_index),
        "observability_security_gate_truth_ready": False,
        "production_security_signoff_ready": False,
        "broad_api_cutover_ready": False,
        "python_retirement_ready": False,
    }
    stop_line["observability_security_gate_truth_ready"] = all(
        [
            stop_line["request_id_error_logging_ready"],
            stop_line["admin_audit_error_log_surface_ready"],
            stop_line["provider_base_url_security_ready"],
            stop_line["credential_crypto_parity_ready"],
            stop_line["runtime_state_storage_owner_shape_ready"],
            stop_line["route_owner_observability_security_boundaries_ready"],
            stop_line["existing_audit_chain_ready"],
            stop_line["docs_index_ready"],
            not stop_line["production_security_signoff_ready"],
            not stop_line["broad_api_cutover_ready"],
            not stop_line["python_retirement_ready"],
        ]
    )

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            "middleware": display_path(MIDDLEWARE),
            "error_reports_router": display_path(ERROR_REPORTS_ROUTER),
            "error_log_service": display_path(ERROR_LOG_SERVICE),
            "error_log_model": display_path(ERROR_LOG_MODEL),
            "error_report_fixture": display_path(ERROR_REPORT_FIXTURE),
            "error_report_contracts_rs": display_path(ERROR_REPORT_CONTRACTS_RS),
            "rust_public_error_reports": display_path(RUST_PUBLIC_ERROR_REPORTS),
            "admin_audit_script": display_path(ADMIN_AUDIT_SCRIPT),
            "error_report_audit_script": display_path(ERROR_REPORT_AUDIT_SCRIPT),
            "provider_credentials_audit_script": display_path(PROVIDER_CREDENTIALS_AUDIT_SCRIPT),
            "provider_model_prompt_audit_script": display_path(PROVIDER_MODEL_PROMPT_AUDIT_SCRIPT),
            "provider_validation_service": display_path(PROVIDER_VALIDATION_SERVICE),
            "provider_validation_fixture": display_path(PROVIDER_VALIDATION_FIXTURE),
            "rust_gateway_validation": display_path(RUST_PROVIDER_GATEWAY_VALIDATION),
            "rust_api_shell_provider_validation": display_path(RUST_API_SHELL_PROVIDER_VALIDATION),
            "provider_model_prompt_contracts_rs": display_path(PROVIDER_MODEL_PROMPT_CONTRACTS_RS),
            "providers_router": display_path(PROVIDERS_ROUTER),
            "rust_public_providers": display_path(RUST_PUBLIC_PROVIDERS),
            "python_crypto": display_path(PYTHON_CRYPTO),
            "rust_auth_lib": display_path(RUST_AUTH_LIB),
            "rust_auth_crypto": display_path(RUST_AUTH_CRYPTO),
            "auth_compat_fixture": display_path(AUTH_COMPAT_FIXTURE),
            "auth_compat_test": display_path(AUTH_COMPAT_TEST),
            "crypto_service_test": display_path(CRYPTO_SERVICE_TEST),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "production_security_signoff_current_summary": display_path(
                PRODUCTION_SECURITY_SIGNOFF_CURRENT_SUMMARY
            ),
        },
        "details": {
            "request_id_error_logging": request_id_error_logging,
            "admin_audit_error_log_surface": admin_error_log,
            "provider_base_url_security": provider_security,
            "credential_crypto_parity": credential_crypto,
            "runtime_state_storage_owner_shape": runtime_state_storage_owner,
            "route_owner_observability_security_boundaries": route_boundaries,
            "existing_audit_chain": existing_chain,
            "docs_index": docs_index,
            "production_security_signoff_current": production_security_signoff_current,
        },
        "production_security_signoff_current": production_security_signoff_current,
        "stop_line": stop_line,
        "conclusion": (
            "G007 observability/security gate truth is executable: request-id "
            "propagation and unhandled-error persistence, runtime-state "
            "storage_owner shape, runtime expected/unexpected fallback-route counts, runtime queue-name "
            "visibility, safe auth config "
            "metadata, bounded admin audit/error-log surfaces, public HTTPS-only "
            "provider custom base_url validation, and AES-256-GCM credential crypto "
            "parity are machine-verifiable. This remains a gate proof only: no "
            "production security sign-off, auth route-family owner transfer, full "
            "provider/model/prompt/settings cutover, broad admin/runtime transfer "
            "beyond maintenance cleanup, broad /api cutover, or Python retirement is claimed."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit backend-rust G007 observability/security gate truth without "
            "claiming production security sign-off or broad /api cutover."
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
        middleware=_read(MIDDLEWARE),
        error_reports_router=_read(ERROR_REPORTS_ROUTER),
        error_log_service=_read(ERROR_LOG_SERVICE),
        error_log_model=_read(ERROR_LOG_MODEL),
        error_report_fixture=_read_json(ERROR_REPORT_FIXTURE),
        error_report_contracts_rs=_read(ERROR_REPORT_CONTRACTS_RS),
        rust_public_error_reports=_read(RUST_PUBLIC_ERROR_REPORTS),
        rust_observability=_read(RUST_OBSERVABILITY),
        rust_app=_read(RUST_APP),
        runtime_observability_probe=_read(RUNTIME_OBSERVABILITY_PROBE),
        admin_audit_script=_read(ADMIN_AUDIT_SCRIPT),
        error_report_audit_script=_read(ERROR_REPORT_AUDIT_SCRIPT),
        provider_credentials_audit_script=_read(PROVIDER_CREDENTIALS_AUDIT_SCRIPT),
        provider_model_prompt_audit_script=_read(PROVIDER_MODEL_PROMPT_AUDIT_SCRIPT),
        provider_validation_service=_read(PROVIDER_VALIDATION_SERVICE),
        provider_validation_fixture=_read_json(PROVIDER_VALIDATION_FIXTURE),
        rust_gateway_validation=_read(RUST_PROVIDER_GATEWAY_VALIDATION),
        rust_api_shell_provider_validation=_read(RUST_API_SHELL_PROVIDER_VALIDATION),
        provider_model_prompt_contracts_rs=_read(PROVIDER_MODEL_PROMPT_CONTRACTS_RS),
        providers_router=_read(PROVIDERS_ROUTER),
        rust_public_providers=_read(RUST_PUBLIC_PROVIDERS),
        python_crypto=_read(PYTHON_CRYPTO),
        rust_auth_lib=_read(RUST_AUTH_LIB),
        rust_auth_crypto=_read(RUST_AUTH_CRYPTO),
        auth_fixture=_read_json(AUTH_COMPAT_FIXTURE),
        auth_compat_test=_read(AUTH_COMPAT_TEST),
        crypto_service_test=_read(CRYPTO_SERVICE_TEST),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        public_route_family_fixture=_read_json(PUBLIC_ROUTE_FAMILY_FIXTURE),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        production_security_signoff_summary=_read_json_if_exists(
            PRODUCTION_SECURITY_SIGNOFF_CURRENT_SUMMARY
        ),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "observability-security-gate-truth-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["observability_security_gate_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
