#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/character_write_contracts.rs"
CONTRACT_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/character_write_contracts.json"
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
CHARACTER_CREATE_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/character_create_preflight.rs"
)
CHARACTER_UPDATE_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/character_update_preflight.rs"
)
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
CHARACTERS_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/characters.rs"
PYTHON_SCHEMA = REPO_ROOT / "backend/app/schemas/character.py"
PYTHON_ROUTER = REPO_ROOT / "backend/app/routers/characters.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
PUBLIC_ROUTE_FAMILY_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
CHARACTER_WRITE_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/character-write-current/summary.json"
)

EXPECTED_OPERATIONS = [
    "POST /api/v1/characters create",
    "PATCH /api/v1/characters/{character_id} update",
]
EXPECTED_NON_CLAIMS = [
    "not Python characters rollback target remains; no mounted Python characters rollback target",
    "not memory-write side-effect ownership beyond character row/default auto-fill config setup",
    "not conversations/chat/SSE ownership",
    "not model-preset CRUD ownership",
    "not generated-image/media Vision side-effect ownership",
    "not schedulers/workers ownership",
    "not storage/artifact handoff",
    "not broad public /api cutover",
    "not Python retirement",
]
CHARACTER_DETAIL_LOCATION = (
    'location ~ "^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-'
    '[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {'
)
CHARACTER_CREATE_PREFLIGHT_ROUTE = "/_internal/characters/create-boundary/preflight"
CHARACTER_CREATE_PREFLIGHT_CALL = (
    "await preflight_candidate_character_create( user_id=user.id, "
    "create_fields=list(create_data.keys()), )"
)
CHARACTER_UPDATE_PREFLIGHT_ROUTE = "/_internal/characters/update-boundary/preflight"
CHARACTER_UPDATE_PREFLIGHT_CALL = (
    "await preflight_candidate_character_update( user_id=user.id, "
    "character_id=character_id, update_fields=list(update_data.keys()), )"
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
        / f"backend-rust-character-write-contract-truth-{now_utc_compact()}"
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


def _route_family_row(public_route_family_fixture: dict[str, Any], route_family: str) -> dict[str, Any]:
    return next(
        row
        for row in public_route_family_fixture["contracts"]
        if row["route_family"] == route_family
    )


def audit_contract_fixture(fixture: dict[str, Any]) -> dict[str, bool]:
    operations = fixture.get("operations", [])
    create = operations[0] if operations else {}
    update = operations[1] if len(operations) > 1 else {}
    schema_fields = {row.get("field"): row for row in fixture.get("schema_fields", [])}
    return {
        "fixture_lists_create_update_contract_operations": [
            operation.get("operation") for operation in operations
        ]
        == EXPECTED_OPERATIONS,
        "fixture_freezes_schema_default_and_sparse_semantics": _has_all(
            "\n".join(
                f"{row.get('field')}: {row.get(kind)}"
                for row in schema_fields.values()
                for kind in ("create_request", "update_request")
            ),
            "name: required string, min_length=1, max_length=100",
            "embedding_dim: integer default 4096",
            "memory_recall_config: optional object; missing/null expands to full MEMORY_RECALL_CONFIG_DEFAULTS or Rust create-payload helper output",
            "memory_recall_config: optional sparse object; omitted leaves existing value, explicit null resets defaults, object writes sparse normalized patch",
            "diary_auto_rule: optional object; router replaces None with DEFAULT_DIARY_AUTO_RULE",
            "moment_auto_rule: optional sparse object; explicit null resets to DEFAULT_MOMENT_AUTO_RULE",
        ),
        "fixture_records_operations_gateway_routed_to_rust_and_not_full_cutover": all(
            operation.get("traffic_owner", "").startswith("Rust-owned route-family")
            and "Python characters router not mounted" in operation.get("db_write_owner", "")
            and operation.get("rust_public_router") is not None
            and operation.get("cutover_ready") is False
            and "RUST_API_UPSTREAM" in operation.get("gateway_surface", "")
            and operation.get("rollback_target", "").startswith("No Python characters rollback target")
            for operation in operations
        ),
        "fixture_records_create_side_effects_and_nonclaims": _has_all(
            "\n".join(
                create.get("rust_internal_helpers", [])
                + create.get("python_side_effects", [])
                + create.get("candidate_helpers", [])
            ),
            CHARACTER_CREATE_PREFLIGHT_ROUTE,
            "ensure_default_prompt_templates(db, user.id)",
            "ensure_default_prompt_schemes(pool, user.id)",
            "Rust public create handler calls ensure_default_prompt_schemes",
            "Rust public create handler runs preflight_character_create before fill_default_scheme_ids/validation/insert",
            "Rust public create handler fills default scheme ids, validates template bindings, validates scheme bindings, and inserts AICharacter",
            "Rust public create handler performs best-effort ensure_default_fill_scheme, ensure_default_table_scheme, and upsert_auto_fill_config after create",
            "build_character_create_write_defaults_payload(...) patches diary_auto_rule and moment_auto_rule defaults",
            "build_character_create_memory_recall_payload(...) normalizes memory_recall_config before insert",
            "preflight_character_create(user_id=..., create_fields=...) validates create-field allowlist and required name boundary before Rust insert",
            "build_character_response_memory_recall_payload(...) materializes AICharacter response shape",
        )
        and _has_all(
            create.get("stop_line", ""),
            "Create now lands on Rust",
            "Rust public handler owns defaults, binding validation, AICharacter insert, response materialization, and best-effort auto-fill config default setup",
            "no mounted Python characters rollback target",
            "not memory-write side-effect ownership beyond character row/default auto-fill config setup",
            "not conversations/chat/SSE",
            "not model-preset CRUD",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_records_update_sparse_null_semantics_and_nonclaims": _has_all(
            "\n".join(
                update.get("request_shape", [])
                + update.get("defaults_and_nulls", [])
                + update.get("rust_internal_helpers", [])
                + update.get("python_side_effects", [])
                + update.get("candidate_helpers", [])
            ),
            "CharacterUpdate.model_dump(exclude_unset=True) preserves sparse update semantics",
            "omitted fields leave existing character columns unchanged",
            "diary_auto_rule explicit null -> DEFAULT_DIARY_AUTO_RULE",
            "memory_recall_config omitted -> no update_data field",
            "memory_recall_config explicit null -> full MEMORY_RECALL_CONFIG_DEFAULTS or Rust update-payload helper equivalent",
            CHARACTER_UPDATE_PREFLIGHT_ROUTE,
            "Rust public update handler runs preflight_character_update before validation/update",
            "Rust public update handler validates template bindings and scheme bindings for supplied non-null UUIDs",
            "Rust public update handler preserves sparse semantics, explicit null resets for diary_auto_rule/moment_auto_rule/memory_recall_config, and RETURNING response materialization",
            "build_character_update_memory_recall_payload(...) normalizes sparse memory_recall_config update semantics",
            "preflight_character_update(user_id=..., character_id=..., update_fields=...) validates owned-character and sparse-field boundary before Rust update",
            "build_character_response_memory_recall_payload(...) materializes AICharacter response shape",
        )
        and _has_all(
            update.get("stop_line", ""),
            "Update now lands on Rust",
            "Rust public handler owns owned-character preflight, template/scheme validation, sparse AICharacter row update, null/default normalization, and response materialization",
            "no mounted Python characters rollback target",
            "not memory-write side-effect ownership beyond character row fields",
            "not conversations/chat/SSE",
            "not model-preset CRUD",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_non_claims_explicit": fixture.get("non_claims") == EXPECTED_NON_CLAIMS,
    }


def audit_rust_contract_surface(
    *,
    contracts_rs: str,
    character_create_preflight_rs: str,
    character_update_preflight_rs: str,
    app_rs: str,
    lib_rs: str,
) -> dict[str, bool]:
    return {
        "rust_contract_module_matches_fixture_and_nonclaims": _has_all(
            contracts_rs,
            "pub struct CharacterWriteFieldContract",
            "pub struct CharacterWriteOperationContract",
            "pub struct CharacterWriteContracts",
            "pub fn character_write_contracts() -> CharacterWriteContracts",
            "character_write_contracts_match_shared_truth_source",
            "character_write_contracts_record_gateway_routed_rust_create_update",
            "character_write_contracts_anchor_memory_recall_helper_truth",
            "build_character_create_write_defaults_payload",
            "build_character_update_write_defaults_payload",
            CHARACTER_CREATE_PREFLIGHT_ROUTE,
            "preflight_character_create(user_id=..., create_fields=...) validates create-field allowlist and required name boundary before Rust insert",
            CHARACTER_UPDATE_PREFLIGHT_ROUTE,
            "preflight_character_update(user_id=..., character_id=..., update_fields=...) validates owned-character and sparse-field boundary before Rust update",
            "character_write_create_defaults_payload_patches_missing_and_null_rules",
            "character_write_update_defaults_payload_preserves_sparse_semantics",
            "POST /api/v1/characters create",
            "PATCH /api/v1/characters/{character_id} update",
            "not memory-write side-effect ownership beyond character row/default auto-fill config setup",
            "not conversations/chat/SSE ownership",
        ),
        "rust_parity_payload_and_endpoint_expose_write_contracts": _has_all(
            app_rs,
            "pub character_write_contracts: CharacterWriteContracts",
            "character_write_contracts: character_write_contracts()",
            '"/_internal/characters/write-contracts"',
            '"/_internal/characters/write-defaults/create-payload"',
            "CHARACTER_CREATE_PREFLIGHT_ROUTE",
            "character_create_boundary_preflight",
            '"/_internal/characters/write-defaults/update-payload"',
            "Json(character_write_contracts())",
            "character_write_defaults_create_payload",
            "character_write_defaults_update_payload",
            "router_serves_internal_character_write_contracts",
            "router_builds_internal_character_write_create_defaults_payload",
            "router_serves_internal_character_create_preflight_without_db_pool",
            "router_builds_internal_character_write_update_defaults_payload",
            "router_rejects_internal_character_update_preflight_without_db_pool",
        )
        and _has_all(
            lib_rs,
            "pub mod character_create_preflight;",
            "CHARACTER_CREATE_PREFLIGHT_ROUTE",
            "CharacterCreatePreflightRequest",
            "CharacterCreatePreflightResponse",
            "CHARACTER_CREATE_PYTHON_SIDE_EFFECTS_REMAINING",
            "CHARACTER_CREATE_RUST_PREFLIGHT_SCOPE",
            "preflight_character_create",
            "pub mod character_update_preflight;",
            "CHARACTER_UPDATE_PREFLIGHT_ROUTE",
            "CharacterUpdatePreflightRequest",
            "CharacterUpdatePreflightResponse",
            "preflight_character_update",
            "pub mod character_write_contracts;",
            "CharacterWriteContracts",
            "CharacterWriteFieldContract",
            "CharacterWriteOperationContract",
            "character_write_contracts",
            "build_character_create_write_defaults_payload",
            "build_character_update_write_defaults_payload",
        ),
        "rust_create_preflight_helper_is_internal_non_mutating_create_field_gate": _has_all(
            character_create_preflight_rs,
            "pub fn preflight_character_create(",
            "CHARACTER_CREATE_ALLOWED_FIELDS",
            "CHARACTER_CREATE_REQUIRED_FIELDS",
            '"name"',
            '"embedding_model"',
            '"embedding_dim"',
            '"memory_recall_config"',
            "create_allowed: true",
            "non_mutating: true",
            "rust_preflight_scope: CHARACTER_CREATE_RUST_PREFLIGHT_SCOPE.to_vec()",
            "python_side_effects_remaining: CHARACTER_CREATE_PYTHON_SIDE_EFFECTS_REMAINING.to_vec()",
            "ensure_default_prompt_templates(db, user.id)",
            "ensure_default_prompt_schemes(pool, user.id)",
            "fill_default_scheme_ids(db, user.id, create_data)",
            "validate_template_bindings(db, user.id, create_data)",
            "validate_scheme_bindings(db, user.id, create_data)",
            "AICharacter insert plus db.commit() and db.refresh(character)",
            "ensure_default_fill_scheme, ensure_default_scheme, and upsert_auto_fill_config after create",
            "Rust public create keeps default prompt templates/schemes, fill_default_scheme_ids, validate_template_bindings, validate_scheme_bindings, AICharacter insert, response materialization, and best-effort auto-fill config setup after this preflight.",
            "character_write_create_preflight_uses_non_mutating_create_field_allowlist",
            "character_write_create_preflight_response_keeps_stop_line_below_cutover",
            "character_write_create_preflight_rejects_fields_outside_character_create",
            "character_write_create_preflight_requires_name_boundary",
        )
        and "INSERT INTO ai_characters" not in character_create_preflight_rs
        and '"is_default"' not in character_create_preflight_rs.split(
            "CHARACTER_CREATE_ALLOWED_FIELDS", 1
        )[1].split("];", 1)[0],
        "rust_update_preflight_helper_is_internal_non_mutating_owned_sparse_gate": _has_all(
            character_update_preflight_rs,
            "pub async fn preflight_character_update(",
            "sqlx::query(CHARACTER_UPDATE_PREFLIGHT_SELECT_SQL)",
            "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2) AS owned_character_exists",
            "CHARACTER_UPDATE_ALLOWED_FIELDS",
            '"memory_recall_config"',
            '"prompt_template_id"',
            "update_allowed: true",
            "non_mutating: true",
            "Python keeps validate_template_bindings, validate_scheme_bindings, setattr, db.commit, db.refresh, and response materialization after this preflight.",
            "character_write_update_preflight_uses_non_mutating_owned_select_and_field_allowlist",
            "character_write_update_preflight_response_keeps_stop_line_below_cutover",
            "character_write_update_preflight_rejects_fields_outside_character_update",
        )
        and "UPDATE ai_characters" not in character_update_preflight_rs
        and '"embedding_model"' not in character_update_preflight_rs.split(
            "CHARACTER_UPDATE_ALLOWED_FIELDS", 1
        )[1].split("];", 1)[0],
    }


def audit_python_router_schema_truth(*, schema: str, router: str, candidate_write: str) -> dict[str, bool]:
    normalized_router = _normalize(router)
    return {
        "python_schema_keeps_character_create_update_shape": _has_all(
            schema,
            "class CharacterCreate(BaseModel):",
            "name: str = Field(..., min_length=1, max_length=100)",
            "embedding_dim: int = 4096",
            "diary_enabled: bool = True",
            "moment_enabled: bool = True",
            "festivals_enabled: bool = True",
            "memory_recall_config: MemoryRecallConfig | None = None",
            "class CharacterUpdate(BaseModel):",
            "name: str | None = Field(None, min_length=1, max_length=100)",
            "diary_enabled: bool | None = None",
            "memory_recall_config: MemoryRecallConfig | None = None",
        ),
        "python_create_router_keeps_default_scaffolding_and_autofill_side_effects": _has_all(
            normalized_router,
            '@router.post("", response_model=CharacterResponse, status_code=status.HTTP_201_CREATED)',
            "async def create_character(",
            "await ensure_default_prompt_templates(db, user.id)",
            "await ensure_default_prompt_schemes(db, user.id)",
            "build_candidate_character_write_create_defaults_payload( request_payload=create_data, )",
            "create_data.update(",
            'build_candidate_character_memory_recall_create_payload( memory_recall_config=create_data.get("memory_recall_config"), )',
            CHARACTER_CREATE_PREFLIGHT_CALL,
            'if create_data.get("diary_auto_rule") is None:',
            'create_data["diary_auto_rule"] = DEFAULT_DIARY_AUTO_RULE',
            'if create_data.get("moment_auto_rule") is None:',
            'create_data["moment_auto_rule"] = DEFAULT_MOMENT_AUTO_RULE',
            'if create_data.get("memory_recall_config") is None:',
            'create_data["memory_recall_config"] = {**MEMORY_RECALL_CONFIG_DEFAULTS}',
            "await fill_default_scheme_ids(db, user.id, create_data)",
            "await validate_template_bindings(db, user.id, create_data)",
            "await validate_scheme_bindings(db, user.id, create_data)",
            "fill_scheme = await ensure_default_fill_scheme(db, user.id)",
            "table_scheme = await ensure_default_scheme(db, user.id)",
            "await upsert_auto_fill_config(",
        )
        and normalized_router.index(CHARACTER_CREATE_PREFLIGHT_CALL)
        < normalized_router.index("await fill_default_scheme_ids(db, user.id, create_data)")
        and normalized_router.index(CHARACTER_CREATE_PREFLIGHT_CALL)
        < normalized_router.index("character = AICharacter("),
        "python_update_router_keeps_sparse_null_and_validation_shape": _has_all(
            normalized_router,
            '@router.patch("/{character_id}", response_model=CharacterResponse)',
            "async def update_character(",
            "update_data = body.model_dump(exclude_unset=True)",
            "build_candidate_character_write_update_defaults_payload( request_payload=body.model_dump(exclude_unset=True), )",
            "update_data.update(",
            CHARACTER_UPDATE_PREFLIGHT_CALL,
            'if "diary_auto_rule" in update_data and update_data["diary_auto_rule"] is None:',
            'update_data["diary_auto_rule"] = DEFAULT_DIARY_AUTO_RULE',
            'if "moment_auto_rule" in update_data and update_data["moment_auto_rule"] is None:',
            'update_data["moment_auto_rule"] = DEFAULT_MOMENT_AUTO_RULE',
            "request_payload=body.model_dump(exclude_unset=True)",
            'if "memory_recall_config" in update_data:',
            'update_data.pop("memory_recall_config", None)',
            'if "memory_recall_config" in update_data and update_data["memory_recall_config"] is None:',
            "await validate_template_bindings(db, user.id, update_data)",
            "await validate_scheme_bindings(db, user.id, update_data)",
            "for key, value in update_data.items(): setattr(character, key, value)",
        )
        and normalized_router.index(CHARACTER_UPDATE_PREFLIGHT_CALL)
        < normalized_router.index("await validate_template_bindings(db, user.id, update_data)")
        and normalized_router.index(CHARACTER_UPDATE_PREFLIGHT_CALL)
        < normalized_router.index("for key, value in update_data.items(): setattr(character, key, value)"),
        "python_candidate_client_scopes_rust_helpers_to_default_and_memory_recall_only": _has_all(
            candidate_write,
            "async def build_candidate_character_write_create_defaults_payload(",
            '"/_internal/characters/write-defaults/create-payload"',
            "async def preflight_candidate_character_create(",
            f'"{CHARACTER_CREATE_PREFLIGHT_ROUTE}"',
            "async def build_candidate_character_write_update_defaults_payload(",
            '"/_internal/characters/write-defaults/update-payload"',
            "async def build_candidate_character_memory_recall_create_payload(",
            '"/_internal/character-memory/recall/create-payload"',
            "async def build_candidate_character_memory_recall_update_payload(",
            '"/_internal/character-memory/recall/update-payload"',
            "async def build_candidate_character_memory_recall_response_payload(",
            '"/_internal/character-memory/recall/response-payload"',
            "async def preflight_candidate_character_update(",
            f'"{CHARACTER_UPDATE_PREFLIGHT_ROUTE}"',
        )
        and "create_character" not in candidate_write,
    }


def audit_gateway_and_public_route_boundary(*, rust_public_api_mod: str, characters_public_api_rs: str, nginx_conf: str, entrypoint: str) -> dict[str, bool]:
    normalized_nginx = _normalize(nginx_conf)
    list_block = _location_block(nginx_conf, "location = /api/v1/characters {")
    detail_block = _location_block(nginx_conf, CHARACTER_DETAIL_LOCATION)
    return {
        "rust_public_api_has_character_create_update_route_owner": _has_all(
            _normalize(rust_public_api_mod),
            '.route( "/api/v1/characters", get(characters::list_characters).post(characters::create_character), )',
            '"/api/v1/characters/{character_id}"',
            "get(characters::get_character)",
            "patch(characters::update_character)",
            "delete(characters::delete_character)",
            '"/api/v1/characters/{character_id}/memory-toggles"',
            "patch(characters::update_memory_toggles)",
        ),
        "rust_character_public_handler_has_create_update_handlers": _has_all(
            characters_public_api_rs,
            "pub async fn list_characters(",
            "pub async fn create_character(",
            "pub async fn get_character(",
            "pub async fn update_character(",
            "pub async fn delete_character(",
            "pub async fn update_memory_toggles(",
            "INSERT INTO ai_characters",
            "UPDATE ai_characters SET",
            "build_character_create_memory_recall_payload",
            "build_character_update_memory_recall_payload",
            "build_character_response_memory_recall_payload",
            "ensure_default_prompt_schemes(pool, user.id)",
            "upsert_auto_fill_config",
        ),
        "nginx_routes_character_post_patch_to_rust_with_default_fallback": _has_all(
            normalized_nginx,
            "location /api/ {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "location = /api/v1/characters {",
            CHARACTER_DETAIL_LOCATION,
        )
        and _has_all(
            list_block,
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            detail_block,
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and "location ^~ /api/v1/characters" not in nginx_conf,
        "entrypoint_keeps_default_and_rust_upstreams_without_extra_split": _has_all(
            entrypoint,
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-$rust_api_upstream}"',
        )
        and "CHARACTERS_API_UPSTREAM" not in entrypoint,
    }


def audit_route_matrix_and_docs(*, public_route_family_fixture: dict[str, Any], route_owner_manifest: str, backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    character_row = _route_family_row(
        public_route_family_fixture,
        "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
    )
    rows = _table_rows(route_owner_manifest, "## Domain manifest v0")
    character_manifest = next(
        row
        for row in rows
        if "/api/v1/characters` list/detail + exact DELETE + create/update writes except memory toggles" in row["Route prefix / domain"]
    )
    readme_addendum = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(_section(verification_evidence, "## Character write contract truth audit"))
    command = "audit_backend_rust_character_write_contract_truth.py"
    return {
        "route_matrix_records_character_write_owner_rust_no_python_rollback": character_row.get("traffic_owner", "").startswith("Rust-owned route-family")
        and "no mounted Python characters rollback target" in character_row.get("traffic_owner", "")
        and "Python characters router not mounted" in character_row.get("db_write_owner", "")
        and character_row.get("rollback_target", "").startswith("No Python characters rollback target")
        and character_row.get("readiness_mode") == "route_family_retired_python_rollback"
        and character_row.get("cutover_ready") is False
        and "GET/POST/OPTIONS /api/v1/characters" in character_row.get("gateway_surface", "")
        and "GET/PATCH/DELETE/OPTIONS /api/v1/characters/{character_id}" in character_row.get("gateway_surface", "")
        and "character create/update/exact DELETE are Rust-owned among character writes" in character_row.get("gateway_surface", "")
        and "memory-write side-effect ownership beyond character row/default auto-fill config setup" in character_row.get("stop_line", ""),
        "manifest_records_character_write_owner_rust_no_python_rollback": character_manifest["Traffic owner"].startswith("Rust-owned route-family")
        and "no mounted Python characters rollback target" in character_manifest["Traffic owner"]
        and "Python characters router not mounted" in character_manifest["DB write owner"]
        and character_manifest["Rollback target"] == "n/a"
        and "`backend/app/main.py` no longer imports or mounts `characters.router`" in character_manifest["Evidence"]
        and "GET/POST/OPTIONS /api/v1/characters" in character_manifest["Evidence"]
        and "GET/PATCH/DELETE/OPTIONS /api/v1/characters/{character_id}" in character_manifest["Evidence"]
        and "character create/update/exact DELETE" in character_manifest["Evidence"],
        "readme_indexes_character_write_contract_claim_and_nonclaims": _has_all(
            readme_addendum,
            "`character_write_contracts.rs`",
            "`character_write_contracts.json`",
            f"`{command}`",
            "Character create/update request/default contract transfer",
            "POST/PATCH public Rust route owner",
            "memory-write side-effect ownership beyond character row/default auto-fill config setup",
            "broad public `/api`, storage/artifact handoff, and Python retirement remain outside this slice",
        ),
        "verification_evidence_indexes_character_write_contract_claim_and_nonclaims": _has_all(
            evidence_section,
            f"python3 scripts/{command} --artifacts-dir .omx/artifacts/character-write-contract-truth-audit",
            "character_write_contracts.json",
            "character_write_contracts.rs",
            "POST `/api/v1/characters` create",
            "PATCH `/api/v1/characters/{character_id}` update",
            "proves character create/update Rust public route ownership",
            "proves gateway-routed character POST/PATCH ownership",
            "does **not** prove memory-write side-effect ownership beyond character row/default auto-fill config setup",
            "does **not** prove broad public `/api` cutover",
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


def character_write_current_summary_gates(
    character_write_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not character_write_summary:
        return {
            "character_write_current_ready": False,
            "create_preflight_boundary_ready": False,
            "update_preflight_boundary_ready": False,
            "python_side_effect_boundary_ready": False,
            "character_write_dependency_chain_ready": False,
            "character_write_nonclaims_preserved": False,
        }

    create_preflight_ready = _evidence_ref_ready(
        character_write_summary.get("create_preflight_boundary")
    )
    update_preflight_ready = _evidence_ref_ready(
        character_write_summary.get("update_preflight_boundary")
    )
    side_effect_boundary_ready = _evidence_ref_ready(
        character_write_summary.get("python_side_effect_boundary")
    )

    stop_line = character_write_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("character_write_contract_truth_ready") is True
        and stop_line.get("character_conversation_contract_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
    )

    non_claims = " ".join(character_write_summary.get("non_claims", []))
    nonclaims_preserved = all(claim in non_claims for claim in EXPECTED_NON_CLAIMS)
    current_ready = (
        create_preflight_ready
        and update_preflight_ready
        and side_effect_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "character_write_current_ready": current_ready,
        "create_preflight_boundary_ready": create_preflight_ready,
        "update_preflight_boundary_ready": update_preflight_ready,
        "python_side_effect_boundary_ready": side_effect_boundary_ready,
        "character_write_dependency_chain_ready": dependency_ready,
        "character_write_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    fixture: dict[str, Any],
    contracts_rs: str,
    character_create_preflight_rs: str,
    character_update_preflight_rs: str,
    app_rs: str,
    lib_rs: str,
    rust_public_api_mod: str,
    characters_public_api_rs: str,
    python_schema: str,
    python_router: str,
    rust_candidate_write: str,
    nginx_conf: str,
    entrypoint: str,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
    character_write_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    contract_checks = audit_contract_fixture(fixture)
    rust_checks = audit_rust_contract_surface(
        contracts_rs=contracts_rs,
        character_create_preflight_rs=character_create_preflight_rs,
        character_update_preflight_rs=character_update_preflight_rs,
        app_rs=app_rs,
        lib_rs=lib_rs,
    )
    python_checks = audit_python_router_schema_truth(
        schema=python_schema,
        router=python_router,
        candidate_write=rust_candidate_write,
    )
    gateway_checks = audit_gateway_and_public_route_boundary(
        rust_public_api_mod=rust_public_api_mod,
        characters_public_api_rs=characters_public_api_rs,
        nginx_conf=nginx_conf,
        entrypoint=entrypoint,
    )
    route_docs_checks = audit_route_matrix_and_docs(
        public_route_family_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    character_write_current = character_write_current_summary_gates(
        character_write_summary
    )

    stop_line = {
        "contract_fixture_ready": all(contract_checks.values()),
        "rust_contract_surface_ready": all(rust_checks.values()),
        "python_router_schema_ready": all(python_checks.values()),
        "gateway_public_route_boundary_ready": all(gateway_checks.values()),
        "route_matrix_docs_ready": all(route_docs_checks.values()),
    }
    stop_line["character_write_contract_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "character_write_contract_truth_ready" and not ok
    ]
    if stop_line["character_write_contract_truth_ready"]:
        conclusion = (
            "Character write contract truth is executable as Rust-owned create/update routing: "
            "Rust exposes /_internal/characters/write-contracts plus write-default patch helpers, "
            "memory-recall normalization helpers, and create/update-boundary preflights, and production "
            "POST /api/v1/characters plus PATCH /api/v1/characters/{character_id} now route to Rust public handlers. "
            "The Rust handlers preserve Python-compatible defaults, prompt template/scheme binding validation, "
            "memory_recall_config normalization, AICharacter response materialization, and default auto-fill config setup. "
            "This is not memory-write side-effect ownership beyond character row/default auto-fill config setup, "
            "not conversations/chat/SSE ownership, not model-preset CRUD ownership, not broad /api cutover, and not Python retirement."
        )
    else:
        conclusion = "Character write contract truth still drifts: " + ", ".join(failing_checks) + "."

    return {
        "files": {
            "fixture": display_path(CONTRACT_FIXTURE),
            "contracts_rs": display_path(CONTRACTS_RS),
            "character_create_preflight_rs": display_path(CHARACTER_CREATE_PREFLIGHT_RS),
            "character_update_preflight_rs": display_path(CHARACTER_UPDATE_PREFLIGHT_RS),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "characters_public_api_rs": display_path(CHARACTERS_PUBLIC_API_RS),
            "python_schema": display_path(PYTHON_SCHEMA),
            "python_router": display_path(PYTHON_ROUTER),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "nginx_conf": display_path(NGINX_CONF),
            "entrypoint": display_path(DOCKER_ENTRYPOINT),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "character_write_current_summary": display_path(
                CHARACTER_WRITE_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "contract_fixture": contract_checks,
            "rust_contract_surface": rust_checks,
            "python_router_schema": python_checks,
            "gateway_public_route_boundary": gateway_checks,
            "route_matrix_docs": route_docs_checks,
            "character_write_current": character_write_current,
        },
        "character_write_current": character_write_current,
        "stop_line": stop_line,
        "non_claims": EXPECTED_NON_CLAIMS,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether character create/update write contract truth stays executable, "
            "Rust-owned at the gateway, and non-overclaiming."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        fixture=_read_json(CONTRACT_FIXTURE),
        contracts_rs=_read(CONTRACTS_RS),
        character_create_preflight_rs=_read(CHARACTER_CREATE_PREFLIGHT_RS),
        character_update_preflight_rs=_read(CHARACTER_UPDATE_PREFLIGHT_RS),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        characters_public_api_rs=_read(CHARACTERS_PUBLIC_API_RS),
        python_schema=_read(PYTHON_SCHEMA),
        python_router=_read(PYTHON_ROUTER),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        public_route_family_fixture=_read_json(PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        character_write_summary=_read_json_if_exists(CHARACTER_WRITE_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[character-write-contract-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["character_write_contract_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
