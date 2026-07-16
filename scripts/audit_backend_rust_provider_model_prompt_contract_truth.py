#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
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
    "POST /api/v1/model-presets",
    "PATCH /api/v1/model-presets/{preset_id}",
    "DELETE /api/v1/model-presets/{preset_id}",
    "GET /api/v1/settings/models",
    "PATCH /api/v1/settings/models/{task_type}",
]

EXPECTED_NON_CLAIMS = [
    "not broad public /api cutover",
    "not full Python retirement",
    "not Phase 5 decommission",
    "not admin model-preset/admin task-default widening",
    "not conversations/chat ownership",
    "not memory runtime ownership",
    "not media/storage ownership",
    "not scheduler/runtime handoff",
    "not approval/review closure",
]

RETIRED_PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER = (
    "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; "
    "no mounted Python provider/model/prompt/settings rollback target)"
)
RETIRED_PROVIDER_MODEL_PROMPT_ROLLBACK_TARGET = (
    "No Python provider/model/prompt/settings rollback target; restore reviewed "
    "Python route targets or approved service before rollback"
)

REMAINING_PUBLIC_PREFIXES = [
    "location ^~ /api/v1/providers/credentials",
    "location ^~ /api/v1/prompts {",
    "location ^~ /api/v1/prompts/templates",
    "location ^~ /api/v1/prompt-schemes",
    "location ^~ /api/v1/model-presets",
    "location ^~ /api/v1/settings/models",
]

PROMPT_READ_GATEWAY_SURFACE = (
    "GET/OPTIONS /api/v1/prompts/variables, POST/OPTIONS /api/v1/prompts/render-preview, "
    "GET/POST/OPTIONS /api/v1/prompts/templates, "
    "GET/PATCH/DELETE/OPTIONS /api/v1/prompts/templates/{template_id}, "
    "POST/OPTIONS /api/v1/prompts/templates/{template_id}/duplicate, "
    "GET/POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks, "
    "PATCH/DELETE/OPTIONS /api/v1/prompts/blocks/{block_id}, "
    "POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks/reorder, "
    "GET/OPTIONS /api/v1/prompts/templates/{template_id}/bound-characters, "
    "GET/POST/OPTIONS /api/v1/prompt-schemes, "
    "GET/PATCH/DELETE/OPTIONS /api/v1/prompt-schemes/{scheme_id}, and "
    "GET/OPTIONS /api/v1/prompt-schemes/{scheme_id}/bound-characters -> RUST_API_UPSTREAM "
    "exact/regex exceptions; non-matching methods fall back to DEFAULT_API_UPSTREAM "
    "where Python app has no mounted provider/model/prompt/settings rollback target; "
    "broad location /api/ remains DEFAULT_API_UPSTREAM; public model-preset CRUD/validation "
    "and settings assignment PATCH have their own Rust gateway exceptions"
)


PROVIDER_CREDENTIAL_GATEWAY_SURFACE = (
    "GET/POST/OPTIONS /api/v1/providers/credentials, "
    "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and "
    "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate -> "
    "RUST_API_UPSTREAM exact/regex exceptions; non-matching methods fall back "
    "to DEFAULT_API_UPSTREAM where Python app has no mounted provider/model/prompt/settings "
    "rollback target; provider credential validation uses stored credentials with base_url=None; "
    "public model-preset CRUD/validation has its own Rust gateway exception with "
    "public HTTPS-only custom base_url guards; broad location /api/ remains "
    "DEFAULT_API_UPSTREAM; admin model-preset CRUD/validate/decrypt is tracked on the admin surface"
)


MODEL_SETTINGS_GATEWAY_SURFACE = (
    "GET/POST/OPTIONS /api/v1/model-presets, "
    "GET/PATCH/DELETE/OPTIONS /api/v1/model-presets/{preset_id}, "
    "POST/OPTIONS /api/v1/model-presets/{preset_id}/validate, "
    "GET/OPTIONS /api/v1/settings/models, and "
    "GET/PATCH/OPTIONS /api/v1/settings/models/{task_type} -> RUST_API_UPSTREAM "
    "exact/regex exceptions; non-matching methods fall back to DEFAULT_API_UPSTREAM "
    "where Python app has no mounted provider/model/prompt/settings rollback target; "
    "public model-preset CRUD writes now land on Rust; broad location /api/ remains "
    "DEFAULT_API_UPSTREAM; prompt template/block writes and prompt-scheme writes have their own Rust "
    "gateway exceptions; admin model-preset CRUD/validate/decrypt and admin task-default ownership "
    "are tracked on the admin surface"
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


def _rust_mask(source: str, *, erase_literals: bool) -> str:
    masked = list(source)

    def erase(start: int, end: int) -> None:
        for position in range(start, end):
            if masked[position] != "\n":
                masked[position] = " "

    index = 0
    while index < len(source):
        following = source[index + 1] if index + 1 < len(source) else ""
        if source[index] == "/" and following == "/":
            end = source.find("\n", index + 2)
            end = len(source) if end < 0 else end
            erase(index, end)
            index = end
            continue
        if source[index] == "/" and following == "*":
            depth = 1
            end = index + 2
            while end < len(source) and depth:
                pair = source[end : end + 2]
                if pair == "/*":
                    depth += 1
                    end += 2
                elif pair == "*/":
                    depth -= 1
                    end += 2
                else:
                    end += 1
            erase(index, end)
            index = end
            continue

        raw_prefix_length = 0
        if source[index] == "r":
            raw_prefix_length = 1
        elif source[index] in {"b", "c"} and following == "r":
            raw_prefix_length = 2
        if raw_prefix_length:
            delimiter = index + raw_prefix_length
            while delimiter < len(source) and source[delimiter] == "#":
                delimiter += 1
            if delimiter < len(source) and source[delimiter] == '"':
                hashes = source[index + raw_prefix_length : delimiter]
                terminator = '"' + hashes
                end = source.find(terminator, delimiter + 1)
                end = len(source) if end < 0 else end + len(terminator)
                if erase_literals:
                    erase(index, end)
                index = end
                continue

        string_prefix_length = 0
        if source[index] == '"':
            string_prefix_length = 0
        elif source[index] in {"b", "c"} and following == '"':
            string_prefix_length = 1
        if source[index] == '"' or string_prefix_length:
            quote = index + string_prefix_length
            end = quote + 1
            escaped = False
            while end < len(source):
                current = source[end]
                if escaped:
                    escaped = False
                elif current == "\\":
                    escaped = True
                elif current == '"':
                    end += 1
                    break
                end += 1
            if erase_literals:
                erase(index, end)
            index = end
            continue

        char_prefix_length = 0
        if source[index] == "'":
            char_prefix_length = 0
        elif source[index] == "b" and following == "'":
            char_prefix_length = 1
        if source[index] == "'" or char_prefix_length:
            quote = index + char_prefix_length
            closing = -1
            content = quote + 1
            if content < len(source) and source[content] == "\\":
                end = content + 1
                while end < len(source) and source[end] != "\n":
                    if source[end] == "'" and source[end - 1] != "\\":
                        closing = end + 1
                        break
                    end += 1
            elif content + 1 < len(source) and source[content + 1] == "'":
                closing = content + 2
            if closing >= 0:
                if erase_literals:
                    erase(index, closing)
                index = closing
                continue
        index += 1
    return "".join(masked)


def _rust_code_mask(source: str) -> str:
    return _rust_mask(source, erase_literals=True)


def _rust_function_block_from_mask(source: str, code: str, name: str) -> str:
    match = re.search(
        rf"(?m)^(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+{re.escape(name)}"
        r"(?:\s*<[^>{}\n]*>)?\s*\(",
        code,
    )
    if match is None:
        return ""
    opening = code.find("{", match.end())
    if opening < 0:
        return ""

    depth = 0
    index = opening
    while index < len(code):
        current = code[index]
        if current == "{":
            depth += 1
        elif current == "}":
            depth -= 1
            if depth == 0:
                return source[match.start() : index + 1]
        index += 1
    return ""


def _rust_function_block(source: str, name: str) -> str:
    return _rust_function_block_from_mask(source, _rust_code_mask(source), name)


def _rust_const_declaration_from_mask(source: str, code: str, name: str) -> str:
    match = re.search(rf"(?m)^const\s+{re.escape(name)}\b", code)
    if match is None:
        return ""
    index = match.end()
    while index < len(code):
        if code[index] == ";":
            return source[match.start() : index + 1]
        index += 1
    return ""


def _rust_const_declaration(source: str, name: str) -> str:
    return _rust_const_declaration_from_mask(source, _rust_code_mask(source), name)


def _rust_without_comments(source: str) -> str:
    return _rust_mask(source, erase_literals=False)


def _contains_in_order(text: str, *needles: str) -> bool:
    cursor = 0
    for needle in needles:
        position = text.find(needle, cursor)
        if position < 0:
            return False
        cursor = position + len(needle)
    return True


def _guard_precedes_database_side_effects(text: str, guard: str) -> bool:
    code = _rust_code_mask(text)
    guard_position = code.find(guard)
    if guard_position < 0:
        return False
    prefix = text[:guard_position]
    write_sql_markers = (
        '"INSERT INTO',
        '"UPDATE ',
        '"DELETE FROM',
        '"TRUNCATE ',
        '"MERGE INTO',
    )
    return not any(marker in prefix for marker in write_sql_markers) and all(
        marker not in prefix for marker in (".begin()", ".execute(")
    )


def _audit_prompt_model_preset_reference_access(prompts_rs: str) -> bool:
    code = _rust_code_mask(prompts_rs)
    accessible_sql = _rust_without_comments(
        _rust_const_declaration_from_mask(
            prompts_rs, code, "ACCESSIBLE_MODEL_PRESET_SQL"
        )
    )

    def function(name: str) -> str:
        return _rust_without_comments(
            _rust_function_block_from_mask(prompts_rs, code, name)
        )

    load_accessible = _rust_without_comments(
        _rust_function_block_from_mask(prompts_rs, code, "load_accessible_model_preset")
    )
    ensure_reference = function("ensure_accessible_model_preset_reference")
    create_template = function("create_template")
    update_template = function("update_template")
    duplicate_template = function("duplicate_template")
    create_scheme = function("create_scheme")
    update_scheme = function("update_scheme")
    load_preview = function("load_preview_token_context")
    render_preview = function("render_preview")

    load_accessible_code = _rust_code_mask(load_accessible)
    ensure_reference_code = _rust_code_mask(ensure_reference)
    create_template_code = _rust_code_mask(create_template)
    update_template_code = _rust_code_mask(update_template)
    duplicate_template_code = _rust_code_mask(duplicate_template)
    create_scheme_code = _rust_code_mask(create_scheme)
    update_scheme_code = _rust_code_mask(update_scheme)
    load_preview_code = _rust_code_mask(load_preview)
    render_preview_code = _rust_code_mask(render_preview)

    return (
        _has_all(
            accessible_sql,
            "const ACCESSIBLE_MODEL_PRESET_SQL",
            "WHERE id = $1 AND (user_id IS NULL OR user_id = $2) LIMIT 1",
        )
        and _contains_in_order(
            load_accessible_code,
            "sqlx::query(ACCESSIBLE_MODEL_PRESET_SQL)",
            ".bind(preset_id)",
            ".bind(user_id)",
            ".fetch_optional(pool)",
        )
        and 'ApiError::not_found("Model Preset not found")' in load_accessible
        and _has_all(
            ensure_reference_code,
            "let Some(preset_id) = preset_id else",
            "load_accessible_model_preset(pool, user_id, preset_id).await?;",
        )
        and _contains_in_order(
            create_template,
            "let pool = db_pool(&state)?;",
            "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;",
            '"INSERT INTO prompt_templates',
        )
        and "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;"
        in create_template_code
        and _guard_precedes_database_side_effects(
            create_template,
            "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;",
        )
        and _contains_in_order(
            update_template,
            "let next_model_preset_id =",
            "ensure_accessible_model_preset_reference(pool, user.id, next_model_preset_id).await?;",
            '"UPDATE prompt_templates SET',
        )
        and "ensure_accessible_model_preset_reference(pool, user.id, next_model_preset_id).await?;"
        in update_template_code
        and _guard_precedes_database_side_effects(
            update_template,
            "ensure_accessible_model_preset_reference(pool, user.id, next_model_preset_id).await?;",
        )
        and _contains_in_order(
            duplicate_template,
            "let src = load_owned_template_row",
            "ensure_accessible_model_preset_reference(pool, user.id, src.model_preset_id).await?;",
            '"SELECT id, created_at, updated_at, template_id, role, title, content, enabled, order_no',
            "let mut tx = pool",
        )
        and "ensure_accessible_model_preset_reference(pool, user.id, src.model_preset_id).await?;"
        in duplicate_template_code
        and _guard_precedes_database_side_effects(
            duplicate_template,
            "ensure_accessible_model_preset_reference(pool, user.id, src.model_preset_id).await?;",
        )
        and _contains_in_order(
            create_scheme,
            "validate_scheme_template_scope",
            "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;",
            '"INSERT INTO prompt_schemes',
        )
        and "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;"
        in create_scheme_code
        and _guard_precedes_database_side_effects(
            create_scheme,
            "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;",
        )
        and _contains_in_order(
            update_scheme,
            "let next_model_preset_id =",
            "ensure_accessible_model_preset_reference(pool, user.id, next_model_preset_id).await?;",
            '"UPDATE prompt_schemes SET',
        )
        and "ensure_accessible_model_preset_reference(pool, user.id, next_model_preset_id).await?;"
        in update_scheme_code
        and _guard_precedes_database_side_effects(
            update_scheme,
            "ensure_accessible_model_preset_reference(pool, user.id, next_model_preset_id).await?;",
        )
        and _has_all(
            load_preview_code,
            "user_id: Uuid",
            "load_accessible_model_preset(pool, user_id, model_preset_id).await?;",
        )
        and "unwrap_or((None, None, None))" not in load_preview_code
        and _contains_in_order(
            render_preview,
            "let template = template_row_from_pg(template_row);",
            "load_preview_token_context(pool, user.id, template.model_preset_id).await?;",
            '"SELECT id, role, title, content, enabled, order_no',
        )
        and "load_preview_token_context(pool, user.id, template.model_preset_id).await?;"
        in render_preview_code
    )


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
        "fixture_records_retired_python_rollback_surfaces_not_cutover": all(
            surface.get("rust_public_router")
            and surface.get("rollback_target")
            == RETIRED_PROVIDER_MODEL_PROMPT_ROLLBACK_TARGET
            and surface.get("traffic_owner") == RETIRED_PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER
            and surface.get("cutover_ready") is False
            and surface.get("rust_internal_helpers")
            and all(
                "compatibility/reference only; not mounted" in router
                for router in surface.get("python_routers", [])
            )
            for surface in surfaces
        )
        and provider.get("phase_f_batch")
        == "F-B provider credential route-family Rust-owned; Python rollback target retired"
        and provider.get("gateway_surface") == PROVIDER_CREDENTIAL_GATEWAY_SURFACE
        and provider.get("db_write_owner")
        == "Rust public provider credential create/delete/is_valid status writes; Python providers router not mounted"
        and prompt.get("phase_f_batch")
        == "F-B prompt and prompt-scheme route-family Rust-owned; Python rollback targets retired"
        and prompt.get("gateway_surface") == PROMPT_READ_GATEWAY_SURFACE
        and prompt.get("db_write_owner")
        == "Rust public prompt template/block/scheme handlers plus default scaffolding and read-only render-preview/token-estimate responses; Python prompts and prompt_schemes routers not mounted"
        and model_settings.get("phase_f_batch")
        == "F-B model-preset/settings-model route-family Rust-owned; Python rollback targets retired"
        and model_settings.get("gateway_surface") == MODEL_SETTINGS_GATEWAY_SURFACE
        and model_settings.get("db_write_owner")
        == "Rust public model-preset create/update/delete, model-preset validation, and settings assignment handlers; Python model_presets and model_config routers not mounted; admin model-preset/task-default ownership remains separate",
        "fixture_preserves_provider_validation_security_guards": provider.get(
            "safety_guards"
        )
        == [
            "provider credential validation gateway exception uses stored credentials with base_url=None",
            "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards",
            "custom base_url validation blocks localhost/private-network targets",
            "custom base_url validation rejects embedded credentials",
            "validation success remains limited to explicit trusted HTTP success codes",
            "Python provider rollback target is not mounted; restore reviewed Python route target or approved service before rollback",
        ]
        and _has_all(
            provider.get("stop_line", ""),
            "Provider credential route-family Python rollback dependency is retired",
            "not admin model-preset/admin task-default widening",
            "broad /api cutover",
            "not Python retirement",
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
            "provider_model_prompt_contracts_record_retired_python_rollback_targets",
            RETIRED_PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER,
            RETIRED_PROVIDER_MODEL_PROMPT_ROLLBACK_TARGET,
            "compatibility/reference only; not mounted",
            "no mounted Python provider/model/prompt/settings rollback target",
            "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards",
            "custom base_url validation blocks localhost/private-network targets",
            "custom base_url validation rejects embedded credentials",
            "validation success remains limited to explicit trusted HTTP success codes",
            "prompt variables catalog and prompt template/scheme GET/OPTIONS reads are Rust gateway exceptions with default scaffolding auto-create/self-heal side effects",
            "prompt render-preview POST/OPTIONS token-estimate responses now land on Rust",
            "prompt template/block CRUD/reorder, prompt-scheme CRUD, and prompt template/scheme bound-character route registration are gateway-routed to Rust; Python prompt rollback targets are not mounted",
            "/_internal/prompts/template-blocks/read-prep",
            "/_internal/prompts/bound-characters/read-prep",
            "model preset/settings model GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions are Rust-owned for the covered route family",
            "admin model-preset/admin task-default widening is explicitly out of scope for this route-family retirement",
            "not broad public /api cutover",
            "not full Python retirement",
            "not Phase 5 decommission",
            "not admin model-preset/admin task-default widening",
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
        "python_main_retires_provider_model_prompt_public_routers": not _has_all(
            normalized_main,
            "app.include_router(providers.router)",
            "app.include_router(prompts.router)",
            "app.include_router(prompt_schemes.router)",
            "app.include_router(model_presets.router)",
            "app.include_router(model_config.router)",
        )
        and not re.search(
            r"^\s*(providers|prompts|prompt_schemes|model_presets|model_config),\s*$",
            python_main,
            flags=re.MULTILINE,
        ),
        "gateway_keeps_f_b_traffic_on_default_python_lane": _has_all(
            normalized_nginx,
            "location /api/ {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "location = /api/v1/providers/credentials {",
            "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/prompts/variables {",
            "location = /api/v1/prompts/render-preview {",
            "location = /api/v1/prompts/templates {",
            "location ~ \"^/api/v1/prompts/blocks/[0-9A-Fa-f]",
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
                method_gate,
                "return 418;",
                "proxy_pass http://${RUST_API_UPSTREAM};",
            )
            for location, method_gate in [
                (
                    "location = /api/v1/prompts/templates {",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                ),
                (
                    "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
                ),
                (
                    "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                ),
                (
                    "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                ),
                (
                    "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks/reorder$\" {",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                ),
                (
                    "location ~ \"^/api/v1/prompts/blocks/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
                ),
                (
                    "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                ),
                (
                    "location = /api/v1/prompt-schemes {",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                ),
                (
                    "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
                ),
                (
                    "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                ),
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
            "get(prompts::list_model_presets).post(prompts::create_model_preset)",
            '"/api/v1/model-presets/{preset_id}"',
            "get(prompts::get_model_preset)",
            "patch(prompts::update_model_preset)",
            "delete(prompts::delete_model_preset)",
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
        and "post(prompts::create_model_preset)" in rust_public_api_mod
        and "patch(prompts::update_model_preset)" in rust_public_api_mod
        and "delete(prompts::delete_model_preset)" in rust_public_api_mod,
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
            "pub async fn create_model_preset(",
            "pub async fn update_model_preset(",
            "pub async fn delete_model_preset(",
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
            "get(prompts::list_model_presets).post(prompts::create_model_preset)",
            '"/api/v1/model-presets/{preset_id}"',
            "get(prompts::get_model_preset)",
            "patch(prompts::update_model_preset)",
            "delete(prompts::delete_model_preset)",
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
        and "location ^~ /api/v1/prompts" not in nginx_conf
        and "location ^~ /api/v1/prompt-schemes" not in nginx_conf
        and _has_all(
            _location_block(nginx_conf, "location = /api/v1/prompts/render-preview {"),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and all(
            _has_all(
                _location_block(nginx_conf, location),
                "error_page 418 = @default_api_upstream;",
                "if ($request_method !~ ^(GET|OPTIONS)$) {",
                "return 418;",
                "proxy_pass http://${RUST_API_UPSTREAM};",
            )
            for location in [
                "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
                "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
            ]
        )
        and all(
            _has_all(
                _location_block(nginx_conf, location),
                "error_page 418 = @default_api_upstream;",
                method_gate,
                "return 418;",
                "proxy_pass http://${RUST_API_UPSTREAM};",
            )
            for location, method_gate in [
                ("location = /api/v1/prompts/templates {", "if ($request_method !~ ^(GET|POST|OPTIONS)$) {"),
                ("location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {", "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {"),
                ("location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {", "if ($request_method !~ ^(POST|OPTIONS)$) {"),
                ("location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {", "if ($request_method !~ ^(GET|POST|OPTIONS)$) {"),
                ("location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks/reorder$\" {", "if ($request_method !~ ^(POST|OPTIONS)$) {"),
                ("location ~ \"^/api/v1/prompts/blocks/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {", "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {"),
                ("location = /api/v1/prompt-schemes {", "if ($request_method !~ ^(GET|POST|OPTIONS)$) {"),
                ("location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {", "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {"),
            ]
        )
        and _has_all(
            _location_block(nginx_conf, "location = /api/v1/model-presets {"),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(
                nginx_conf,
                "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            ),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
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
        and "post(prompts::create_model_preset)" in rust_public_api_mod
        and "patch(prompts::update_model_preset)" in rust_public_api_mod
        and "delete(prompts::delete_model_preset)" in rust_public_api_mod,
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects": (
            _audit_prompt_model_preset_reference_access(prompts_public_api_rs)
        ),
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
    model_settings_manifest = next(
        row
        for row in rows
        if "/api/v1/model-presets" in row["Route prefix / domain"]
        and "/api/v1/settings/models" in row["Route prefix / domain"]
        and "settings/models" in row["Route prefix / domain"]
    )
    return {
        "public_route_family_matrix_records_retired_python_rollback": provider_row.get("route_family")
        == "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
        and provider_row.get("phase_f_batch")
        == "provider/model/prompt/settings route-family Rust-owned; Python rollback targets retired"
        and provider_row.get("python_router")
        == "backend/app/routers/providers.py; backend/app/routers/prompts.py; backend/app/routers/prompt_schemes.py; backend/app/routers/model_presets.py; backend/app/routers/model_config.py (compatibility/reference only; not mounted)"
        and _has_all(
            provider_row.get("rust_public_surface", ""),
            "provider/model/prompt/settings public handlers",
            "own the covered route family",
            "provider credential list/detail/create/delete/official-validation",
            "prompt variables/render-preview/templates/blocks/bound-character routes",
            "prompt-scheme CRUD/bound-character routes",
            "public model-preset CRUD/validation routes",
            "settings-model list/detail/assignment routes",
            "admin model-preset CRUD and admin task-defaults are tracked on the admin surface",
        )
        and provider_row.get("traffic_owner") == RETIRED_PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER
        and provider_row.get("db_write_owner")
        == "Rust public provider credential create/delete/is_valid writes, prompt default scaffolding/render-preview/template/block/scheme handlers, public model-preset create/update/delete/validation handlers, and settings assignment handlers; Python provider/model/prompt/settings routers not mounted; admin model-preset/admin task-default ownership remains separate"
        and provider_row.get("job_emitter_owner") == "n/a"
        and provider_row.get("scheduler_owner") == "n/a"
        and provider_row.get("storage_artifact_owner") == "n/a"
        and provider_row.get("rollback_target") == RETIRED_PROVIDER_MODEL_PROMPT_ROLLBACK_TARGET
        and provider_row.get("readiness_mode") == "route_family_retired_python_rollback"
        and provider_row.get("cutover_ready") is False
        and _has_all(
            provider_row.get("gateway_surface", ""),
            "GET/POST/OPTIONS /api/v1/providers/credentials",
            "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}",
            "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate",
            "GET/OPTIONS /api/v1/prompts/variables",
            "POST/OPTIONS /api/v1/prompts/render-preview",
            "GET/POST/OPTIONS /api/v1/prompts/templates",
            "GET/PATCH/DELETE/OPTIONS /api/v1/prompts/templates/{template_id}",
            "GET/POST/OPTIONS /api/v1/prompt-schemes",
            "GET/PATCH/DELETE/OPTIONS /api/v1/prompt-schemes/{scheme_id}",
            "GET/POST/OPTIONS /api/v1/model-presets",
            "GET/PATCH/DELETE/OPTIONS /api/v1/model-presets/{preset_id}",
            "POST/OPTIONS /api/v1/model-presets/{preset_id}/validate",
            "GET/OPTIONS /api/v1/settings/models",
            "GET/PATCH/OPTIONS /api/v1/settings/models/{task_type}",
            "Python app has no mounted provider/model/prompt/settings rollback target",
            "admin model-preset CRUD/validate/decrypt and admin task-default assignment are tracked on the admin surface",
        )
        and _has_all(
            provider_row.get("parity_status", ""),
            "Rust-owned with Python rollback targets unmounted",
            "provider credential CRUD/official-validation",
            "prompt variables/templates/blocks/schemes/render-preview",
            "public model-preset CRUD/validation",
            "settings-model GET/PATCH assignment routes",
            "broad /api",
            "admin model-preset/admin task-default widening",
            "Python retirement remain nonclaims",
        )
        and _has_all(
            provider_row.get("stop_line", ""),
            "Provider/model/prompt/settings route-family Python rollback dependency is retired",
            "not broad /api cutover",
            "not admin model-preset/admin task-default widening",
            "not conversations/chat ownership",
            "not memory runtime ownership",
            "not media/storage ownership",
            "not scheduler/runtime handoff",
            "not approval/review closure",
            "not Phase 5 decommission",
            "not Python retirement",
        ),
        "manifest_records_provider_prompt_model_rows_as_retired_rollback": all(
            row["Traffic owner"] == RETIRED_PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER
            and row["Rollback target"] == "n/a"
            and "no mounted Python provider/model/prompt/settings rollback target" in row["Evidence"]
            and "restore reviewed Python route targets or approved service before rollback" in row["Evidence"]
            and "broader `/api/` remains on `DEFAULT_API_UPSTREAM`" in row["Evidence"]
            and "Python retirement" in row["Evidence"]
            for row in [provider_manifest, prompt_read_manifest, model_settings_manifest]
        )
        and provider_manifest["DB write owner"]
        == "Rust public provider credential create/delete/is_valid status writes; Python providers router not mounted"
        and prompt_read_manifest["DB write owner"].startswith(
            "Rust public prompt template/block/scheme handlers"
        )
        and model_settings_manifest["DB write owner"].startswith(
            "Rust public model-preset create/update/delete, model-preset validation, and settings assignment handlers"
        )
        and "admin model-preset/task-default ownership remains separate" in model_settings_manifest["DB write owner"],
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
            "gateway-routed provider credential list/detail/create/delete/official-validation, prompt variables/templates/blocks/schemes GET/POST/PATCH/DELETE/OPTIONS method-gated exceptions, render-preview POST/OPTIONS gateway exception, model-preset/settings-model GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions, and model-preset CRUD/validation plus settings assignment PATCH gateway exception registration",
            "public providers/prompts/prompt-schemes/model-presets/settings-models",
            "broad public `/api`, storage/artifact handoff, and Python retirement remain outside this slice",
        )
        and _has_all(
            readme_all,
            "The provider/model/prompt F-B contract truth audit is **not** public",
            "provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover",
            "`/api/v1/prompts` route-family cutover beyond variables/template/block/scheme method-gated exceptions, render-preview POST/OPTIONS, plus default scaffolding side effects",
            "`/api/v1/prompt-schemes` route-family cutover beyond method-gated list/create/detail/update/delete and bound-character exceptions plus default scheme scaffolding side effects",
            "`/api/v1/model-presets` or `/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception",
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
            "gateway-routed provider credential list/detail/create/delete/official-validation, prompt variables/templates/blocks/schemes GET/POST/PATCH/DELETE/OPTIONS method-gated exceptions, render-preview POST/OPTIONS gateway exception, model-preset/settings-model GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions, and model-preset CRUD/validation plus settings assignment PATCH gateway exception registration",
            "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards",
            "custom base_url validation blocks localhost/private-network targets",
            "custom base_url validation rejects embedded credentials",
            "does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover",
            "does **not** prove public `/api/v1/prompts` route-family cutover beyond variables/template/block/scheme method-gated exceptions, render-preview POST/OPTIONS, plus default scaffolding side effects",
            "does **not** prove public `/api/v1/prompt-schemes` route-family cutover beyond method-gated list/create/detail/update/delete and bound-character exceptions plus default scheme scaffolding side effects",
            "does **not** prove public `/api/v1/model-presets` or `/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception",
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
            "provider credential list/detail/create/delete/official-validation, prompt variables plus prompt template/block/scheme method-gated exceptions and model-preset/settings-model GET/POST/PATCH/DELETE/OPTIONS plus model-preset CRUD/validation and settings assignment PATCH exceptions, render-preview POST/OPTIONS gateway exception, prompt template/block/scheme write gateway exceptions, and model-preset validation POST and settings assignment PATCH gateway exception registration for providers, prompts, prompt schemes, "
            "model presets, and settings-model validation while render-preview preview/token-estimate responses now land on Rust and Python "
            "continues to own residual F-B public gateway traffic for settings writes outside the model-preset CRUD/validation and PATCH exceptions, while prompt rollback/non-matching methods remain on Python and DB writes outside the provider credential, prompt default scaffolding GET side effects, render-preview read-only responses, prompt template/block/scheme write exceptions, public model-preset create/update/delete writes, and settings assignment PATCH exceptions stay outside Rust ownership through the broad "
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
