#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/provider_model_prompt_contracts.rs"
CONTRACT_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/provider_model_prompt_contracts.json"
)
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
PROMPTS_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs"
PROVIDERS_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/providers.rs"
PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
PROVIDER_VALIDATION_SERVICE = REPO_ROOT / "backend/app/services/provider_validation.py"
RUST_PROVIDER_VALIDATION = REPO_ROOT / "rust/crates/provider-gateway/src/validation.rs"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PROVIDER_MODEL_PROMPT_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/provider-model-prompt-current/summary.json"
)

EXPECTED_ROUTE_FAMILIES = [
    "/api/v1/providers/credentials",
    "/api/v1/prompts + /api/v1/prompt-schemes",
    "/api/v1/model-presets + /api/v1/settings/models",
]

EXPECTED_PUBLIC_SIDECARS = [
    "GET /api/v1/providers/credentials",
    "POST /api/v1/providers/credentials",
    "DELETE /api/v1/providers/credentials/{credential_id}",
    "GET /api/v1/prompts/variables",
    "GET /api/v1/prompts/templates",
    "POST /api/v1/prompts/templates",
    "PATCH /api/v1/prompts/templates/{template_id}",
    "DELETE /api/v1/prompts/templates/{template_id}",
    "POST /api/v1/prompts/templates/{template_id}/duplicate",
    "POST /api/v1/prompts/templates/{template_id}/blocks",
    "PATCH /api/v1/prompts/blocks/{block_id}",
    "DELETE /api/v1/prompts/blocks/{block_id}",
    "POST /api/v1/prompts/templates/{template_id}/blocks/reorder",
    "GET /api/v1/prompt-schemes",
    "POST /api/v1/prompt-schemes",
    "PATCH /api/v1/prompt-schemes/{scheme_id}",
    "DELETE /api/v1/prompt-schemes/{scheme_id}",
    "GET /api/v1/model-presets",
    "GET /api/v1/settings/models",
    "PATCH /api/v1/settings/models/{task_type}",
]

EXPECTED_NON_CLAIMS = [
    "not provider/model/prompt/settings full cutover beyond provider credential CRUD/official-validation, public model-preset validation POST, settings assignment PATCH, and GET/OPTIONS read exceptions",
    "not public /api/v1/prompts route-family cutover beyond variables/template GET/OPTIONS reads plus default scaffolding side effects",
    "not public /api/v1/prompt-schemes write cutover beyond GET/OPTIONS reads plus default scheme scaffolding side effects",
    "not public /api/v1/model-presets or /api/v1/settings/models full cutover beyond model/settings GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH exception",
    "not admin/settings route ownership transfer",
    "not broad public /api cutover",
    "not storage/artifact ownership handoff",
    "not Python retirement",
]

REMAINING_PUBLIC_PREFIXES = [
    "location ^~ /api/v1/providers/credentials",
    "location ^~ /api/v1/prompts {",
    "location ^~ /api/v1/prompts/templates",
    "location ^~ /api/v1/prompt-schemes",
    "location ^~ /api/v1/model-presets",
    "location ^~ /api/v1/settings/models",
]

PROMPT_READ_GATEWAY_SURFACE = (
    "GET/OPTIONS /api/v1/prompts/variables plus GET/OPTIONS /api/v1/prompts/templates, "
    "/api/v1/prompts/templates/{template_id}, "
    "/api/v1/prompts/templates/{template_id}/blocks, "
    "/api/v1/prompts/templates/{template_id}/bound-characters, "
    "/api/v1/prompt-schemes, /api/v1/prompt-schemes/{scheme_id}, and "
    "/api/v1/prompt-schemes/{scheme_id}/bound-characters -> RUST_API_UPSTREAM "
    "exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; "
    "render-preview, prompt template/block/scheme writes, model-preset CRUD writes, "
    "and broad location /api/ remain DEFAULT_API_UPSTREAM; public model-preset "
    "validation and settings assignment PATCH have their own Rust gateway exceptions"
)


PROVIDER_CREDENTIAL_GATEWAY_SURFACE = (
    "GET/POST/OPTIONS /api/v1/providers/credentials, "
    "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and "
    "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate -> "
    "RUST_API_UPSTREAM exact/regex exceptions with non-matching methods falling "
    "back to DEFAULT_API_UPSTREAM; provider credential validation uses stored "
    "credentials with base_url=None; public model-preset validation has its own "
    "Rust gateway exception with public HTTPS-only custom base_url guards, while "
    "prompt templates/render-preview, prompt-schemes, model-preset CRUD writes, "
    "and broad location /api/ remain "
    "DEFAULT_API_UPSTREAM; settings assignment PATCH has its own Rust gateway exception"
)


MODEL_SETTINGS_GATEWAY_SURFACE = (
    "GET/OPTIONS /api/v1/model-presets, "
    "GET/OPTIONS /api/v1/model-presets/{preset_id}, "
    "POST/OPTIONS /api/v1/model-presets/{preset_id}/validate, "
    "GET/OPTIONS /api/v1/settings/models, and "
    "GET/PATCH/OPTIONS /api/v1/settings/models/{task_type} -> RUST_API_UPSTREAM "
    "exact/regex exceptions with non-matching methods falling back to "
    "DEFAULT_API_UPSTREAM; model-preset CRUD writes, prompt templates/render-preview, "
    "prompt-schemes, and broad location /api/ remain DEFAULT_API_UPSTREAM"
)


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
        / f"backend-rust-provider-model-prompt-contract-truth-{now_utc_compact()}"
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


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def _location_block(nginx_conf: str, location_line: str) -> str:
    lines = nginx_conf.splitlines()
    for idx, line in enumerate(lines):
        if line.strip() != location_line:
            continue
        block_lines = [line]
        depth = line.count("{") - line.count("}")
        for block_line in lines[idx + 1 :]:
            block_lines.append(block_line)
            depth += block_line.count("{") - block_line.count("}")
            if depth == 0:
                break
        return "\n".join(block_lines)
    return ""


def _provider_matrix_row(public_route_family_fixture: dict[str, Any]) -> dict[str, Any]:
    return next(
        row
        for row in public_route_family_fixture["contracts"]
        if row["route_family"]
        == "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
    )


def audit_contract_fixture(fixture: dict[str, Any]) -> dict[str, bool]:
    surfaces = fixture.get("surfaces", [])
    provider = surfaces[0] if surfaces else {}
    prompt = surfaces[1] if len(surfaces) > 1 else {}
    model_settings = surfaces[2] if len(surfaces) > 2 else {}
    return {
        "fixture_lists_exact_f_b_surfaces": [
            surface.get("route_family") for surface in surfaces
        ]
        == EXPECTED_ROUTE_FAMILIES,
        "fixture_keeps_f_b_hybrid_surfaces_not_ready": all(
            surface.get("rust_public_router")
            and surface.get("rollback_target", "").startswith("Python")
            and surface.get("cutover_ready") is False
            and surface.get("rust_internal_helpers")
            for surface in surfaces
        )
        and provider.get("phase_f_batch")
        == "F-B provider credential CRUD/official-validation exception with provider/model/prompt/settings residual prep"
        and provider.get("gateway_surface") == PROVIDER_CREDENTIAL_GATEWAY_SURFACE
        and provider.get("traffic_owner")
        == "hybrid (provider credential list/detail/create/delete/official-validation -> Rust; public model-preset validation and settings assignment PATCH are tracked on the model/settings surface; prompt/model residual writes stay Python)"
        and provider.get("db_write_owner")
        == "hybrid (Rust public provider credential create/delete/is_valid status writes; Python rollback router remains mounted)"
        and prompt.get("phase_f_batch") == "F-B provider/model/prompt/settings prep"
        and prompt.get("gateway_surface") == PROMPT_READ_GATEWAY_SURFACE
        and prompt.get("traffic_owner")
        == "hybrid (prompt variable/template/scheme GET/OPTIONS reads -> Rust with default scaffolding auto-create/self-heal side effects; render-preview and prompt template/block/scheme writes stay Python)"
        and prompt.get("db_write_owner") == "hybrid (Rust for default prompt template/scheme scaffolding auto-create/self-heal on GET read paths; Python for residual prompt writes/preview)"
        and model_settings.get("phase_f_batch") == "F-B provider/model/prompt/settings prep"
        and model_settings.get("gateway_surface") == MODEL_SETTINGS_GATEWAY_SURFACE
        and model_settings.get("traffic_owner")
        == "hybrid (model-preset/settings-model GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH -> Rust; model-preset CRUD writes and prompt residual traffic stay Python)"
        and model_settings.get("db_write_owner") == "hybrid (Rust public model-preset validation without DB writeback plus settings assignment PATCH profile writes; Python for model-preset CRUD writes and rollback router remains mounted)",
        "fixture_preserves_provider_validation_security_guards": provider.get(
            "safety_guards"
        )
        == [
            "provider credential validation gateway exception uses stored credentials with base_url=None",
            "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards",
            "custom base_url validation blocks localhost/private-network targets",
            "custom base_url validation rejects embedded credentials",
            "validation success remains limited to explicit trusted HTTP success codes",
            "provider credential non-matching methods fall back to Python through DEFAULT_API_UPSTREAM",
        ]
        and _has_all(
            provider.get("stop_line", ""),
            "Provider credential list/detail/create/delete/official-validation now lands on Rust",
            "does not migrate model-preset CRUD writes",
            "broad /api cutover",
        )
        and "provider credential validation gateway exception uses stored credentials with base_url=None"
        in provider.get("safety_guards", []),
        "fixture_keeps_non_claims_explicit": fixture.get("non_claims")
        == EXPECTED_NON_CLAIMS,
    }


def audit_rust_contract_surface(
    *, contracts_rs: str, app_rs: str, lib_rs: str
) -> dict[str, bool]:
    return {
        "rust_contract_module_matches_fixture_and_stop_lines": _has_all(
            contracts_rs,
            "pub struct ProviderModelPromptSurfaceContract",
            "pub struct ProviderModelPromptContracts",
            "pub fn provider_model_prompt_contracts() -> ProviderModelPromptContracts",
            "provider_model_prompt_contracts_match_shared_truth_source",
            "provider_model_prompt_contracts_keep_f_b_sidecars_below_public_cutover",
            "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards",
            "custom base_url validation blocks localhost/private-network targets",
            "not provider/model/prompt/settings full cutover beyond provider credential CRUD/official-validation, public model-preset validation POST, settings assignment PATCH, and GET/OPTIONS read exceptions",
            "not public /api/v1/model-presets or /api/v1/settings/models full cutover beyond model/settings GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH exception",
            "prompt variables catalog and prompt template/scheme GET/OPTIONS reads are Rust gateway exceptions with default scaffolding auto-create/self-heal side effects",
            "prompt template/block/scheme/bound-character GET/OPTIONS route registration is gateway-routed to Rust, including default scaffolding auto-create/self-heal on the Rust read path; render-preview POST sidecar and prompt template/block/scheme write sidecar registration exist but token metrics and residual writes remain Python production truth",
            "/_internal/prompts/template-blocks/read-prep",
            "/_internal/prompts/bound-characters/read-prep",
            "model preset/settings model GET/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions use non-matching-method fallback to Python",
            "Provider credential list/detail/create/delete/official-validation now lands on Rust",
            "provider credential non-matching methods fall back to Python through DEFAULT_API_UPSTREAM",
            "Prompt variables, prompt template list/detail/blocks/bound-characters, and prompt-scheme list/detail/bound-characters GET/OPTIONS are each a narrow gateway-routed Rust exception for reads",
            "Rust list reads now auto-create missing default templates/schemes and Rust template detail reads self-heal default template blocks",
            "this does not migrate public preset CRUD writes, settings assignment full settings ownership",
        ),
        "rust_parity_payload_and_endpoint_expose_contracts": _has_all(
            app_rs,
            "pub provider_model_prompt_contracts: ProviderModelPromptContracts",
            "provider_model_prompt_contracts: provider_model_prompt_contracts()",
            '"/_internal/provider-model-prompt/contracts"',
            "Json(provider_model_prompt_contracts())",
            "router_serves_internal_provider_model_prompt_contracts",
        )
        and _has_all(
            lib_rs,
            "pub mod provider_model_prompt_contracts;",
            "ProviderModelPromptContracts",
            "ProviderModelPromptSurfaceContract",
            "provider_model_prompt_contracts",
        ),
    }


def audit_python_gateway_boundary(
    *, python_main: str, nginx_conf: str, entrypoint: str, rust_public_api_mod: str
) -> dict[str, bool]:
    normalized_main = _normalize(python_main)
    normalized_nginx = _normalize(nginx_conf)
    normalized_entrypoint = _normalize(entrypoint)
    return {
        "python_main_keeps_f_b_public_routers_mounted": _has_all(
            normalized_main,
            "app.include_router(providers.router)",
            "app.include_router(prompts.router)",
            "app.include_router(prompt_schemes.router)",
            "app.include_router(model_presets.router)",
            "app.include_router(model_config.router)",
        ),
        "gateway_keeps_f_b_traffic_on_default_python_lane": _has_all(
            normalized_nginx,
            "location /api/ {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "location = /api/v1/providers/credentials {",
            "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/prompts/variables {",
            "location = /api/v1/model-presets {",
            "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            "location = /api/v1/settings/models {",
            "location ~ \"^/api/v1/settings/models/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, "location = /api/v1/providers/credentials {"),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(
                nginx_conf,
                "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            ),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(
                nginx_conf,
                "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            ),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and not any(prefix in nginx_conf for prefix in REMAINING_PUBLIC_PREFIXES)
        and all(
            _has_all(
                _location_block(nginx_conf, location),
                "error_page 418 = @default_api_upstream;",
                "if ($request_method !~ ^(GET|OPTIONS)$) {",
                "return 418;",
                "proxy_pass http://${RUST_API_UPSTREAM};",
            )
            for location in [
                "location = /api/v1/prompts/templates {",
                "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {",
                "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
                "location = /api/v1/prompt-schemes {",
                "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
            ]
        ),
        "entrypoint_does_not_create_f_b_rust_upstream_exception": _has_all(
            normalized_entrypoint,
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-$rust_api_upstream}"',
        )
        and not any(
            key in entrypoint
            for key in [
                "PROVIDERS_API_UPSTREAM",
                "PROMPTS_API_UPSTREAM",
                "MODEL_PRESETS_API_UPSTREAM",
                "SETTINGS_MODELS_API_UPSTREAM",
            ]
        ),
        "rust_public_api_registers_f_b_residual_sidecars": _has_all(
            rust_public_api_mod,
            '"/api/v1/providers/credentials"',
            "get(providers::list_credentials).post(providers::create_credential)",
            '"/api/v1/providers/credentials/{credential_id}"',
            "get(providers::get_credential).delete(providers::delete_credential)",
            '"/api/v1/providers/credentials/{credential_id}/validate"',
            "post(providers::validate_credential)",
            '"/api/v1/prompts/variables"',
            "get(prompts::list_variables)",
            '"/api/v1/prompts/render-preview"',
            "post(prompts::render_preview)",
            '"/api/v1/prompts/templates"',
            "get(prompts::list_templates).post(prompts::create_template)",
            '"/api/v1/prompts/templates/{template_id}"',
            "patch(prompts::update_template)",
            "delete(prompts::delete_template)",
            '"/api/v1/prompts/templates/{template_id}/duplicate"',
            "post(prompts::duplicate_template)",
            '"/api/v1/prompts/templates/{template_id}/blocks"',
            "get(prompts::list_template_blocks).post(prompts::create_block)",
            '"/api/v1/prompts/blocks/{block_id}"',
            "patch(prompts::update_block).delete(prompts::delete_block)",
            '"/api/v1/prompts/templates/{template_id}/blocks/reorder"',
            "post(prompts::reorder_blocks)",
            '"/api/v1/prompts/templates/{template_id}/bound-characters"',
            "get(prompts::get_template_bound_characters)",
            '"/api/v1/prompt-schemes"',
            "get(prompts::list_schemes).post(prompts::create_scheme)",
            '"/api/v1/prompt-schemes/{scheme_id}"',
            "get(prompts::get_scheme)",
            "patch(prompts::update_scheme)",
            "delete(prompts::delete_scheme)",
            '"/api/v1/prompt-schemes/{scheme_id}/bound-characters"',
            "get(prompts::get_scheme_bound_characters)",
            '"/api/v1/model-presets"',
            "get(prompts::list_model_presets)",
            '"/api/v1/model-presets/{preset_id}"',
            "get(prompts::get_model_preset)",
            '"/api/v1/model-presets/{preset_id}/validate"',
            "post(prompts::validate_model_preset)",
            '"/api/v1/settings/models"',
            "get(prompts::list_settings_models)",
            '"/api/v1/settings/models/{task_type}"',
            "get(prompts::get_settings_model).patch(prompts::update_settings_model)",
        )
        and "patch(providers::" not in rust_public_api_mod
        and "prompts::validate_model_preset" in rust_public_api_mod
        and "post(prompts::create_template)" in rust_public_api_mod
        and "patch(prompts::update_template)" in rust_public_api_mod
        and "delete(prompts::delete_template)" in rust_public_api_mod
        and "post(prompts::duplicate_template)" in rust_public_api_mod
        and "post(prompts::create_block)" in rust_public_api_mod
        and "patch(prompts::update_block)" in rust_public_api_mod
        and "delete(prompts::delete_block)" in rust_public_api_mod
        and "post(prompts::reorder_blocks)" in rust_public_api_mod
        and "patch(providers::" not in rust_public_api_mod
        and "prompts::create_model_preset" not in rust_public_api_mod
        and "prompts::update_model_preset" not in rust_public_api_mod
        and "prompts::delete_model_preset" not in rust_public_api_mod,
    }



def audit_provider_credentials_public_handler_prep(
    *,
    providers_public_api_rs: str,
    rust_public_api_mod: str,
    nginx_conf: str,
) -> dict[str, bool]:
    return {
        "rust_provider_credentials_public_gateway_slice_is_registered_and_guarded": _has_all(
            providers_public_api_rs,
            "pub struct ProviderCredentialResponse",
            "pub async fn list_credentials(",
            "pub async fn get_credential(",
            "pub async fn create_credential(",
            "pub async fn delete_credential(",
            "pub struct ProviderCredentialValidateResponse",
            "pub async fn validate_credential(",
            "ProviderCredentialCreateRequest",
            "validate_provider_credential_create",
            "provider_credentials_list_query",
            "provider_credential_detail_query",
            "provider_credential_update_query",
            "provider_credential_insert_query",
            "provider_credential_delete_query",
            "provider_credential_validation_query",
            "provider_credential_validation_update_query",
            "encrypt_api_key",
            "decrypt_api_key",
            "key_hint",
            "validate_provider_api_key",
            "response_from_row",
            "User Provider Credential not found",
            "provider_credentials_public_handler_prep_matches_read_contract_shape",
            "provider_credentials_public_handler_prep_is_read_only_query_shape",
            "provider_credential_write_sidecar_validators_match_python_schema_bounds",
            "provider_credential_write_sidecar_preserves_secret_write_shape",
            "provider_credential_validate_sidecar_preserves_secret_status_write_shape",
            "provider_credential_detail_valid_request_reaches_db_pool_boundary",
            "provider_credentials_valid_request_reaches_db_pool_boundary",
            "provider_credential_write_sidecar_valid_requests_reach_db_pool_boundary",
        )
        and "SELECT id, created_at, updated_at, provider, key_hint, is_valid" in providers_public_api_rs
        and "SELECT id, created_at, updated_at, provider, key_hint, is_valid, encrypted_key" not in providers_public_api_rs
        and "SELECT *" not in providers_public_api_rs
        and _has_all(
            rust_public_api_mod,
            '"/api/v1/providers/credentials"',
            "get(providers::list_credentials).post(providers::create_credential)",
            '"/api/v1/providers/credentials/{credential_id}"',
            "get(providers::get_credential).delete(providers::delete_credential)",
            '"/api/v1/providers/credentials/{credential_id}/validate"',
            "post(providers::validate_credential)",
        )
        and "patch(providers::" not in rust_public_api_mod
        and "/api/v1/providers/credentials" not in providers_public_api_rs
        and _has_all(
            _location_block(nginx_conf, "location = /api/v1/providers/credentials {"),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(
                nginx_conf,
                "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            ),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(
                nginx_conf,
                "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            ),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
    }

def audit_prompt_variables_public_handler_prep(
    *,
    prompts_public_api_rs: str,
    rust_public_api_mod: str,
    nginx_conf: str,
) -> dict[str, bool]:
    return {
        "rust_prompt_model_public_sidecars_are_registered_and_guarded": _has_all(
            prompts_public_api_rs,
            "pub struct PromptVariablesQuery",
            "pub async fn list_variables(",
            "prompt_variable_catalog_contracts()",
            "prompt_variables_public_handler_prep_returns_shared_catalog",
            "prompt_variables_public_handler_prep_ignores_legacy_scope_like_python",
            "pub struct PromptTemplatesQuery",
            "pub async fn list_templates(",
            "pub async fn get_template(",
            "response_from_template",
            "count_template_bindings_from_rows",
            "prompt_template_public_handler_prep_matches_read_contract_shape",
            "prompt_template_public_handler_prep_counts_scheme_first_then_legacy_bindings",
            "prompt_template_public_handler_prep_does_not_fallback_when_scheme_mapping_missing",
            "DEFAULT_PROMPT_TEMPLATE_CONFIG_JSON",
            'include_str!("../../../../../backend/app/services/prompt_template_defaults.json")',
            "ensure_default_prompt_templates",
            "ensure_default_prompt_schemes",
            "self_heal_default_prompt_template_blocks",
            "ON CONFLICT DO NOTHING RETURNING id",
            "DELETE FROM prompt_blocks WHERE template_id = $1",
            "UPDATE prompt_templates SET name = $1, updated_at = NOW()",
            "prompt_default_definitions_match_candidate_scaffolding_contracts",
            "pub async fn list_template_blocks(",
            "prompt_template_blocks_valid_request_reaches_db_pool_boundary",
            "PromptTemplateCreateRequest",
            "PromptTemplateUpdateRequest",
            "PromptBlockCreateRequest",
            "PromptBlockUpdateRequest",
            "PromptBlockReorderRequest",
            "pub async fn create_template(",
            "pub async fn update_template(",
            "pub async fn delete_template(",
            "pub async fn duplicate_template(",
            "pub async fn create_block(",
            "pub async fn update_block(",
            "pub async fn delete_block(",
            "pub async fn reorder_blocks(",
            "prompt_template_write_sidecar_validators_match_python_schema_bounds",
            "prompt_default_template_write_sidecar_blocks_identity_fields_only",
            "prompt_block_write_sidecar_validators_match_python_schema_bounds",
            "prompt_template_write_sidecar_valid_requests_reach_db_pool_boundary",
            "prompt_block_write_sidecar_valid_requests_reach_db_pool_boundary",
            "pub async fn get_template_bound_characters(",
            "response_from_bound_character",
            "prompt_bound_character_public_handler_prep_matches_character_response_shape",
            "prompt_template_bound_characters_valid_request_reaches_db_pool_boundary",
            "prompt_templates_valid_request_reaches_db_pool_boundary",
            "pub struct PromptSchemesQuery",
            "pub struct PromptSchemeResponse",
            "PromptSchemeCreateRequest",
            "PromptSchemeUpdateRequest",
            "pub async fn list_schemes(",
            "pub async fn get_scheme(",
            "pub async fn create_scheme(",
            "pub async fn update_scheme(",
            "pub async fn delete_scheme(",
            "validate_prompt_scheme_create",
            "validate_prompt_scheme_update",
            "response_from_scheme",
            "count_scheme_bindings_from_rows",
            "prompt_scheme_public_handler_prep_matches_read_contract_shape",
            "prompt_scheme_public_handler_prep_counts_scheme_bindings_by_scope_columns",
            "prompt_scheme_write_sidecar_validators_match_python_schema_bounds",
            "prompt_scheme_write_sidecar_valid_requests_reach_db_pool_boundary",
            "pub async fn get_scheme_bound_characters(",
            "scheme_scope_field",
            "prompt_bound_character_public_handler_prep_uses_scope_specific_scheme_columns",
            "prompt_scheme_bound_characters_valid_request_reaches_db_pool_boundary",
            "prompt_schemes_valid_request_reaches_db_pool_boundary",
            "pub struct ModelPresetsQuery",
            "pub struct ModelPresetResponse",
            "pub struct ModelPresetValidateResponse",
            "pub async fn list_model_presets(",
            "pub async fn get_model_preset(",
            "pub async fn validate_model_preset(",
            "validate_model_preset_key",
            "response_from_model_preset",
            "model_preset_public_handler_prep_matches_read_contract_shape",
            "model_preset_public_handler_prep_marks_user_owned_rows_non_global",
            "model_preset_validate_gateway_preserves_security_plan_semantics",
            "model_preset_validate_gateway_valid_request_reaches_db_pool_boundary",
            "model_presets_valid_request_reaches_db_pool_boundary",
            "pub struct SettingsModelsPath",
            "pub struct SettingsModelResponse",
            "pub async fn list_settings_models(",
            "pub async fn get_settings_model(",
            "pub async fn update_settings_model(",
            "validate_settings_model_assignment",
            "validate_settings_model_preset_matches_task",
            "attach_embedding_warning",
            "response_from_settings_model",
            "settings_model_public_handler_prep_matches_follow_admin_shape",
            "settings_model_public_handler_prep_matches_custom_preset_shape",
            "settings_model_write_sidecar_validators_match_python_schema_bounds",
            "settings_model_write_sidecar_validates_task_preset_compatibility",
            "settings_models_valid_request_reaches_db_pool_boundary",
            "settings_model_write_sidecar_valid_request_reaches_db_pool_boundary",
            "pub struct RenderPreviewInputBlock",
            "pub struct RenderPreviewPrepResponse",
            "pub struct RenderPreviewRequest",
            "pub struct RenderPreviewResponse",
            "pub fn render_preview_prep_response(",
            "pub async fn render_preview(",
            "merge_preview_variables",
            "render_preview_segments",
            "prompt_render_preview_public_handler_prep_matches_segment_shape",
            "prompt_render_preview_public_handler_prep_supports_parameterized_variables",
            "prompt_render_preview_public_handler_prep_keeps_non_python_regex_placeholders_as_text",
            "prompt_render_preview_valid_request_reaches_db_pool_boundary",
        )
        and _has_all(
            rust_public_api_mod,
            '"/api/v1/prompts/variables"',
            "get(prompts::list_variables)",
            '"/api/v1/prompts/render-preview"',
            "post(prompts::render_preview)",
            '"/api/v1/prompts/templates"',
            "get(prompts::list_templates).post(prompts::create_template)",
            '"/api/v1/prompts/templates/{template_id}"',
            "patch(prompts::update_template)",
            "delete(prompts::delete_template)",
            '"/api/v1/prompts/templates/{template_id}/duplicate"',
            "post(prompts::duplicate_template)",
            '"/api/v1/prompts/templates/{template_id}/blocks"',
            "get(prompts::list_template_blocks).post(prompts::create_block)",
            '"/api/v1/prompts/blocks/{block_id}"',
            "patch(prompts::update_block).delete(prompts::delete_block)",
            '"/api/v1/prompts/templates/{template_id}/blocks/reorder"',
            "post(prompts::reorder_blocks)",
            '"/api/v1/prompts/templates/{template_id}/bound-characters"',
            "get(prompts::get_template_bound_characters)",
            '"/api/v1/prompt-schemes"',
            "get(prompts::list_schemes).post(prompts::create_scheme)",
            '"/api/v1/prompt-schemes/{scheme_id}"',
            "get(prompts::get_scheme)",
            "patch(prompts::update_scheme)",
            "delete(prompts::delete_scheme)",
            '"/api/v1/prompt-schemes/{scheme_id}/bound-characters"',
            "get(prompts::get_scheme_bound_characters)",
            '"/api/v1/model-presets"',
            "get(prompts::list_model_presets)",
            '"/api/v1/model-presets/{preset_id}"',
            "get(prompts::get_model_preset)",
            '"/api/v1/model-presets/{preset_id}/validate"',
            "post(prompts::validate_model_preset)",
            '"/api/v1/settings/models"',
            "get(prompts::list_settings_models)",
            '"/api/v1/settings/models/{task_type}"',
            "get(prompts::get_settings_model).patch(prompts::update_settings_model)",
        )
        and "/api/v1/prompts/variables" in nginx_conf
        and "proxy_pass http://${RUST_API_UPSTREAM};" in _location_block(
            nginx_conf, "location = /api/v1/prompts/variables {"
        )
        and "error_page 418 = @default_api_upstream;" in _location_block(
            nginx_conf, "location = /api/v1/prompts/variables {"
        )
        and "return 418;" in _location_block(
            nginx_conf, "location = /api/v1/prompts/variables {"
        )
        and "/api/v1/prompts/templates" not in prompts_public_api_rs
        and "/api/v1/prompt-schemes" not in prompts_public_api_rs
        and "/api/v1/model-presets" not in prompts_public_api_rs
        and "/api/v1/settings/models" not in prompts_public_api_rs
        and "location ^~ /api/v1/prompts" not in nginx_conf
        and "location ^~ /api/v1/prompt-schemes" not in nginx_conf
        and "location = /api/v1/prompts/render-preview" not in nginx_conf
        and "location ~ ^/api/v1/prompts/blocks/" not in nginx_conf
        and all(
            _has_all(
                _location_block(nginx_conf, location),
                "error_page 418 = @default_api_upstream;",
                "if ($request_method !~ ^(GET|OPTIONS)$) {",
                "return 418;",
                "proxy_pass http://${RUST_API_UPSTREAM};",
            )
            for location in [
                "location = /api/v1/prompts/templates {",
                "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {",
                "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
                "location = /api/v1/prompt-schemes {",
                "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
            ]
        )
        and _has_all(
            _location_block(nginx_conf, "location = /api/v1/model-presets {"),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(
                nginx_conf,
                "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            ),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(
                nginx_conf,
                "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            ),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, "location = /api/v1/settings/models {"),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(
                nginx_conf,
                "location ~ \"^/api/v1/settings/models/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
            ),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and "patch(providers::" not in rust_public_api_mod
        and "prompts::create_model_preset" not in rust_public_api_mod
        and "prompts::update_model_preset" not in rust_public_api_mod
        and "prompts::delete_model_preset" not in rust_public_api_mod,
    }


def audit_candidate_helper_and_security_truth(
    *,
    rust_candidate_write: str,
    provider_validation_service: str,
    rust_provider_validation: str,
) -> dict[str, bool]:
    normalized_candidate = _normalize(rust_candidate_write)
    normalized_service = _normalize(provider_validation_service)
    normalized_rust = _normalize(rust_provider_validation)
    return {
        "python_candidate_client_calls_only_internal_f_b_helpers": _has_all(
            normalized_candidate,
            '"/_internal/provider-validation/plan"',
            '"/_internal/provider-validation/result"',
            '"/_internal/provider-model-policy/lookup"',
            '"/_internal/providers/credentials/error/not-found/materialize"',
            '"/_internal/model-presets/request-filter"',
            '"/_internal/model-presets/canonical-type"',
            '"/_internal/model-presets/error/not-found/materialize"',
            '"/_internal/settings-models/validate-preset"',
            '"/_internal/prompts/variable-catalog"',
            '"/_internal/prompts/default-scaffolding"',
            '"/_internal/prompts/error/block-not-found/materialize"',
            '"/_internal/prompts/error/template-not-found/materialize"',
            '"/_internal/prompts/error/scheme-not-found/materialize"',
        ),
        "python_provider_validation_keeps_public_https_only_probe_semantics": _has_all(
            normalized_service,
            "_VALIDATION_SUCCESS_CODES = {200}",
            "Custom base_url validation requires an HTTPS URL",
            "Custom base_url validation blocks localhost and private network targets",
            "Custom base_url validation does not allow embedded credentials",
            "if resp.status_code in _VALIDATION_SUCCESS_CODES:",
            "if resp.status_code in {401, 403}:",
            "return False, f'Validation failed: HTTP {resp.status_code}'",
        ),
        "rust_provider_validation_helper_matches_security_semantics": _has_all(
            normalized_rust,
            "pub fn validate_custom_base_url(base_url: &str) -> Result<(), ValidationError>",
            "pub fn official_validation_candidates(provider: &str) -> Option<Vec<ValidationProbe>>",
            "https://api.openai.com/v1/models",
            "Custom base_url validation requires an HTTPS URL",
            "Custom base_url validation blocks localhost and private network targets",
            "Custom base_url validation does not allow embedded credentials",
            "pub fn validation_result_from_status(status: u16) -> (bool, String)",
            "if status == 200",
            "if matches!(status, 401 | 403)",
            "Validation failed: HTTP {status}",
        ),
    }


def audit_route_matrix_and_manifest(
    *, public_route_family_fixture: dict[str, Any], route_owner_manifest: str
) -> dict[str, bool]:
    provider_row = _provider_matrix_row(public_route_family_fixture)
    rows = _table_rows(route_owner_manifest, "## Domain manifest v0")
    provider_manifest = next(
        row
        for row in rows
        if "/api/v1/providers/credentials" in row["Route prefix / domain"]
    )
    prompt_read_manifest = next(
        row
        for row in rows
        if "/api/v1/prompts/variables" in row["Route prefix / domain"]
        and "/api/v1/prompts/templates" in row["Route prefix / domain"]
        and "/api/v1/prompt-schemes" in row["Route prefix / domain"]
    )
    residual_prompt_manifest = next(
        row
        for row in rows
        if "/api/v1/prompts" in row["Route prefix / domain"]
        and "/api/v1/prompt-schemes" in row["Route prefix / domain"]
        and row["Traffic owner"] == "Python"
    )
    model_settings_manifest = next(
        row
        for row in rows
        if "/api/v1/model-presets" in row["Route prefix / domain"]
        and "/api/v1/settings/models" in row["Route prefix / domain"]
        and "settings/models" in row["Route prefix / domain"]
    )
    return {
        "public_route_family_matrix_keeps_f_b_bounded": provider_row.get("route_family")
        == "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
        and provider_row.get("phase_f_batch")
        == "F-B model/prompt/provider CRUD with provider-validation security parity"
        and provider_row.get("python_router")
        == "backend/app/routers/providers.py; backend/app/routers/prompts.py; backend/app/routers/prompt_schemes.py; backend/app/routers/model_presets.py; backend/app/routers/model_config.py"
        and _has_all(
            provider_row.get("rust_public_surface", ""),
            "gateway-routed Rust provider credential list/detail/create/delete/official-validation",
            "default prompt template/scheme scaffolding auto-create/self-heal",
            "gateway-routed Rust POST/OPTIONS model-preset validation",
            "prompt template/block/scheme write sidecars",
            "no model-preset CRUD write gateway owner",
            "no production preview/token truth owner",
        )
        and provider_row.get("gateway_surface")
        == "GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate, GET/OPTIONS /api/v1/prompts/variables, GET/OPTIONS /api/v1/prompts/templates, GET/OPTIONS /api/v1/prompts/templates/{template_id}, GET/OPTIONS /api/v1/prompts/templates/{template_id}/blocks, GET/OPTIONS /api/v1/prompts/templates/{template_id}/bound-characters, GET/OPTIONS /api/v1/prompt-schemes, GET/OPTIONS /api/v1/prompt-schemes/{scheme_id}, GET/OPTIONS /api/v1/prompt-schemes/{scheme_id}/bound-characters, GET/OPTIONS /api/v1/model-presets, GET/OPTIONS /api/v1/model-presets/{preset_id}, POST/OPTIONS /api/v1/model-presets/{preset_id}/validate, GET/OPTIONS /api/v1/settings/models, and GET/PATCH/OPTIONS /api/v1/settings/models/{task_type} -> RUST_API_UPSTREAM exact/regex exceptions with non-matching methods falling back to DEFAULT_API_UPSTREAM; render-preview, prompt template/block/scheme writes, model-preset CRUD writes, and broad location /api/ remain DEFAULT_API_UPSTREAM; settings assignment PATCH has its own Rust gateway exception"
        and provider_row.get("traffic_owner")
        == "hybrid (provider credential list/detail/create/delete/official-validation, prompt variable/template/scheme GET/OPTIONS reads plus default scaffolding side effects, model-preset validation POST, and model-preset/settings-model GET/OPTIONS reads plus settings assignment PATCH -> Rust; prompt/model residual write traffic stays Python except the settings assignment PATCH exception)"
        and provider_row.get("db_write_owner")
        == "hybrid (Rust for provider credential create/delete/is_valid status writes, default prompt template/scheme scaffolding auto-create/self-heal on GET read paths, and settings assignment PATCH profile writes; Python for prompt/model residual writes and model-preset CRUD writes)"
        and provider_row.get("job_emitter_owner") == "n/a"
        and provider_row.get("scheduler_owner") == "n/a"
        and provider_row.get("storage_artifact_owner") == "Python"
        and provider_row.get("rollback_target")
        == "Python via removing the provider credential, prompt variables/templates/schemes, model-preset validation, and model-preset/settings-model nginx exceptions or routing them to DEFAULT_API_UPSTREAM"
        and _has_all(
            provider_row.get("parity_status", ""),
            "default scaffolding auto-create/self-heal",
            "prompt template/block/scheme write sidecars",
            "settings assignment PATCH gateway exception",
            "model-preset CRUD write ownership",
            "production preview/token owner",
            "prompt-template write ownership",
            "prompt-scheme write ownership remain Python",
        )
        and provider_row.get("cutover_ready") is False
        and _has_all(
            provider_row.get("stop_line", ""),
            "not full provider/prompt/model/settings write ownership transfer",
            "not model-preset CRUD write gateway ownership",
            "not production preview/token truth transfer",
            "not broad /api cutover",
            "public HTTPS-only custom base_url validation",
        ),
        "manifest_keeps_provider_and_prompt_model_rows_bounded": provider_manifest[
            "Traffic owner"
        ]
        == "hybrid (gateway exact/regex → Rust for provider credential CRUD/official-validation)"
        and provider_manifest["DB write owner"] == "hybrid (Rust for provider credential create/delete/is_valid status writes; Python rollback router remains mounted)"
        and provider_manifest["Rollback target"] == "Python"
        and _has_all(
            provider_manifest["Evidence"],
            "GET/POST/OPTIONS /api/v1/providers/credentials",
            "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}",
            "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate",
            "base_url=None",
            "model-preset CRUD writes",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
        )
        and prompt_read_manifest["Traffic owner"]
        == "hybrid (gateway exact/regex GET/OPTIONS → Rust)"
        and prompt_read_manifest["DB write owner"].startswith("hybrid (Rust auto-creates missing default templates/schemes")
        and prompt_read_manifest["Rollback target"] == "Python"
        and residual_prompt_manifest["Traffic owner"] == "Python"
        and residual_prompt_manifest["DB write owner"] == "Python"
        and residual_prompt_manifest["Rollback target"] == "Python"
        and model_settings_manifest["Traffic owner"]
        == "hybrid (gateway exact/regex GET/OPTIONS plus validation POST → Rust)"
        and model_settings_manifest["DB write owner"].startswith("hybrid (Rust public model-preset validation")
        and model_settings_manifest["Rollback target"] == "Python",
    }


def audit_docs_index(*, backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_addendum = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    readme_all = _normalize(backend_rust_readme)
    verification_section = _normalize(
        _section(verification_evidence, "## Provider/model/prompt F-B contract truth audit")
    )
    command = "audit_backend_rust_provider_model_prompt_contract_truth.py"
    return {
        "readme_indexes_f_b_contract_truth_nonclaim": _has_all(
            readme_addendum,
            "`provider_model_prompt_contracts.rs`",
            "`provider_model_prompt_contracts.json`",
            "`rust/crates/api-shell/src/public_api/prompts.rs`",
            "`rust/crates/api-shell/src/public_api/providers.rs`",
            f"`{command}`",
            "F-B provider/model/prompt/settings contract truth executable",
            "prompt variables catalog GET/OPTIONS gateway exception",
            "gateway-routed provider credential list/detail/create/delete/official-validation, prompt variables/templates/schemes GET/OPTIONS gateway exceptions, model-preset/settings-model GET/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions, render-preview POST sidecar, prompt template/block/scheme write sidecar registration, and model-preset validation POST and settings assignment PATCH gateway exception registration",
            "public providers/prompts/prompt-schemes/model-presets/settings-models",
            "broad public `/api`, storage/artifact handoff, and Python retirement remain outside this slice",
        )
        and _has_all(
            readme_all,
            "The provider/model/prompt F-B contract truth audit is **not** public",
            "provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover",
            "`/api/v1/prompts` route-family cutover beyond variables/template GET/OPTIONS reads plus default scaffolding side effects",
            "`/api/v1/prompt-schemes` write cutover beyond GET/OPTIONS reads plus default scheme scaffolding side effects",
            "`/api/v1/model-presets` or `/api/v1/settings/models` full cutover beyond model/settings GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH exception",
            "**not** broad public `/api` cutover",
            "**not** storage/artifact ownership handoff",
            "**not** Python retirement",
        ),
        "verification_evidence_indexes_f_b_contract_truth_nonclaim": _has_all(
            verification_section,
            f"python3 scripts/{command} --artifacts-dir .omx/artifacts/provider-model-prompt-contract-truth-audit",
            "provider_model_prompt_contracts.json",
            "provider_model_prompt_contracts.rs",
            "rust/crates/api-shell/src/public_api/prompts.rs",
            "rust/crates/api-shell/src/public_api/providers.rs",
            "prompt variables catalog GET/OPTIONS gateway exception",
            "gateway-routed provider credential list/detail/create/delete/official-validation, prompt variables/templates/schemes GET/OPTIONS gateway exceptions, model-preset/settings-model GET/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions, render-preview POST sidecar, prompt template/block/scheme write sidecar registration, and model-preset validation POST and settings assignment PATCH gateway exception registration",
            "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards",
            "custom base_url validation blocks localhost/private-network targets",
            "custom base_url validation rejects embedded credentials",
            "does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover",
            "does **not** prove public `/api/v1/prompts` route-family cutover beyond variables/template GET/OPTIONS reads plus default scaffolding side effects",
            "does **not** prove public `/api/v1/prompt-schemes` write cutover beyond GET/OPTIONS reads plus default scheme scaffolding side effects",
            "does **not** prove public `/api/v1/model-presets` or `/api/v1/settings/models` full cutover beyond model/settings GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH exception",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def provider_model_prompt_current_summary_gates(
    provider_model_prompt_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not provider_model_prompt_summary:
        return {
            "provider_model_prompt_current_ready": False,
            "provider_credential_gateway_current_ready": False,
            "prompt_model_gateway_current_ready": False,
            "security_boundary_current_ready": False,
            "provider_model_prompt_dependency_chain_ready": False,
            "provider_model_prompt_nonclaims_preserved": False,
        }

    provider_gateway_ready = _evidence_ref_ready(
        provider_model_prompt_summary.get("provider_credential_gateway_slice")
    )
    prompt_model_gateway_ready = _evidence_ref_ready(
        provider_model_prompt_summary.get("prompt_model_gateway_sidecars")
    )
    security_boundary_ready = _evidence_ref_ready(
        provider_model_prompt_summary.get("security_boundary")
    )

    stop_line = provider_model_prompt_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("provider_model_prompt_contract_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
        and stop_line.get("storage_artifact_handoff_blocked") is True
        and stop_line.get("residual_prompt_model_writes_python_owned") is True
    )

    non_claims = " ".join(provider_model_prompt_summary.get("non_claims", []))
    nonclaims_preserved = all(claim in non_claims for claim in EXPECTED_NON_CLAIMS)
    current_ready = (
        provider_gateway_ready
        and prompt_model_gateway_ready
        and security_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "provider_model_prompt_current_ready": current_ready,
        "provider_credential_gateway_current_ready": provider_gateway_ready,
        "prompt_model_gateway_current_ready": prompt_model_gateway_ready,
        "security_boundary_current_ready": security_boundary_ready,
        "provider_model_prompt_dependency_chain_ready": dependency_ready,
        "provider_model_prompt_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    fixture: dict[str, Any],
    contracts_rs: str,
    app_rs: str,
    lib_rs: str,
    rust_public_api_mod: str,
    prompts_public_api_rs: str,
    providers_public_api_rs: str,
    python_main: str,
    nginx_conf: str,
    entrypoint: str,
    rust_candidate_write: str,
    provider_validation_service: str,
    rust_provider_validation: str,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
    provider_model_prompt_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    contract_checks = audit_contract_fixture(fixture)
    rust_checks = audit_rust_contract_surface(
        contracts_rs=contracts_rs,
        app_rs=app_rs,
        lib_rs=lib_rs,
    )
    python_gateway_checks = audit_python_gateway_boundary(
        python_main=python_main,
        nginx_conf=nginx_conf,
        entrypoint=entrypoint,
        rust_public_api_mod=rust_public_api_mod,
    )
    provider_credentials_handler_checks = audit_provider_credentials_public_handler_prep(
        providers_public_api_rs=providers_public_api_rs,
        rust_public_api_mod=rust_public_api_mod,
        nginx_conf=nginx_conf,
    )
    prompt_variables_handler_checks = audit_prompt_variables_public_handler_prep(
        prompts_public_api_rs=prompts_public_api_rs,
        rust_public_api_mod=rust_public_api_mod,
        nginx_conf=nginx_conf,
    )
    helper_security_checks = audit_candidate_helper_and_security_truth(
        rust_candidate_write=rust_candidate_write,
        provider_validation_service=provider_validation_service,
        rust_provider_validation=rust_provider_validation,
    )
    route_matrix_checks = audit_route_matrix_and_manifest(
        public_route_family_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
    )
    docs_checks = audit_docs_index(
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    provider_model_prompt_current = provider_model_prompt_current_summary_gates(
        provider_model_prompt_summary
    )

    stop_line = {
        "contract_fixture_ready": all(contract_checks.values()),
        "rust_contract_surface_ready": all(rust_checks.values()),
        "python_gateway_boundary_ready": all(python_gateway_checks.values()),
        "provider_credentials_public_gateway_slice_ready": all(provider_credentials_handler_checks.values()),
        "prompt_model_public_sidecars_ready": all(prompt_variables_handler_checks.values()),
        "helper_security_truth_ready": all(helper_security_checks.values()),
        "route_matrix_manifest_ready": all(route_matrix_checks.values()),
        "docs_index_ready": all(docs_checks.values()),
    }
    stop_line["provider_model_prompt_contract_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "provider_model_prompt_contract_truth_ready" and not ok
    ]
    if stop_line["provider_model_prompt_contract_truth_ready"]:
        conclusion = (
            "Provider/model/prompt F-B contract truth is explicit and executable: "
            "Rust exposes internal helper/read/error contracts plus gateway-routed "
            "provider credential list/detail/create/delete/official-validation, prompt variables/templates/schemes GET/OPTIONS and model-preset/settings-model GET/OPTIONS plus model-preset validation POST and settings assignment PATCH exceptions, render-preview POST sidecar, prompt template/block/scheme write sidecar registration, and model-preset validation POST and settings assignment PATCH gateway exception registration for providers, prompts, prompt schemes, "
            "model presets, and settings-model validation while Python "
            "continues to own residual F-B public gateway traffic for model-preset CRUD writes, prompt/model residual writes and settings writes outside the model-preset validation and PATCH exceptions, prompt template CRUD write ownership, prompt-scheme write ownership, production preview/token truth, and DB writes outside the provider credential, prompt default scaffolding GET side effects, and settings assignment PATCH exceptions through the broad "
            "DEFAULT_API_UPSTREAM lane. Provider credential validation uses stored credentials with base_url=None; custom base_url validation is scoped to public model-preset validation and remains "
            "public HTTPS-only, blocks localhost/private-network targets, rejects "
            "embedded credentials, and does not widen trusted success semantics. This "
            "is F-B provider credential CRUD/official-validation exception plus residual model/prompt/settings prep only, not provider/model/prompt/settings full cutover, broad /api cutover, "
            "storage/artifact handoff, or Python retirement."
        )
    else:
        conclusion = (
            "Provider/model/prompt F-B contract truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "fixture": display_path(CONTRACT_FIXTURE),
            "contracts_rs": display_path(CONTRACTS_RS),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "prompts_public_api_rs": display_path(PROMPTS_PUBLIC_API_RS),
            "providers_public_api_rs": display_path(PROVIDERS_PUBLIC_API_RS),
            "python_main": display_path(PYTHON_MAIN),
            "nginx_conf": display_path(NGINX_CONF),
            "entrypoint": display_path(DOCKER_ENTRYPOINT),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "provider_validation_service": display_path(PROVIDER_VALIDATION_SERVICE),
            "rust_provider_validation": display_path(RUST_PROVIDER_VALIDATION),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "provider_model_prompt_current_summary": display_path(
                PROVIDER_MODEL_PROMPT_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "contract_fixture": contract_checks,
            "rust_contract_surface": rust_checks,
            "python_gateway_boundary": python_gateway_checks,
            "provider_credentials_public_handler_prep": provider_credentials_handler_checks,
            "prompt_variables_public_handler_prep": prompt_variables_handler_checks,
            "helper_security_truth": helper_security_checks,
            "route_matrix_manifest": route_matrix_checks,
            "docs_index": docs_checks,
            "provider_model_prompt_current": provider_model_prompt_current,
        },
        "provider_model_prompt_current": provider_model_prompt_current,
        "stop_line": stop_line,
        "non_claims": EXPECTED_NON_CLAIMS,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether provider/model/prompt F-B contract truth stays "
            "executable, security-preserving, and non-overclaiming."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        fixture=_read_json(CONTRACT_FIXTURE),
        contracts_rs=_read(CONTRACTS_RS),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        prompts_public_api_rs=_read(PROMPTS_PUBLIC_API_RS),
        providers_public_api_rs=_read(PROVIDERS_PUBLIC_API_RS),
        python_main=_read(PYTHON_MAIN),
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        provider_validation_service=_read(PROVIDER_VALIDATION_SERVICE),
        rust_provider_validation=_read(RUST_PROVIDER_VALIDATION),
        public_route_family_fixture=_read_json(PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        provider_model_prompt_summary=_read_json_if_exists(
            PROVIDER_MODEL_PROMPT_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[provider-model-prompt-contract-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["provider_model_prompt_contract_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
