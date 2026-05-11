#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
STICKERS_ROUTER = REPO_ROOT / "backend/app/routers/stickers.py"
STICKER_SCHEMA = REPO_ROOT / "backend/app/schemas/sticker.py"
STICKER_SERVICE = REPO_ROOT / "backend/app/services/sticker.py"
STICKER_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/sticker_contracts.json"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
STICKER_CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/sticker_contracts.rs"
STICKER_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/stickers.rs"
PUBLIC_API_MOD_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
NGINX_CONF = REPO_ROOT / "nginx.conf"
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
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
        / f"backend-rust-sticker-contract-prep-truth-{now_utc_compact()}"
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


def _route_row(public_route_family_fixture: dict[str, Any]) -> dict[str, Any]:
    return next(
        row
        for row in public_route_family_fixture["contracts"]
        if row["route_family"] == "/api/v1/calendar + /api/v1/stickers"
    )


def audit_python_stickers_router(*, stickers_router: str, sticker_schema: str, sticker_service: str) -> dict[str, bool]:
    router = _normalize(stickers_router)
    schema = _normalize(sticker_schema)
    service = _normalize(sticker_service)
    return {
        "python_stickers_remain_public_owner": _has_all(
            router,
            'router = APIRouter(prefix="/api/v1/stickers", tags=["stickers"])',
            "async def create_pack(",
            "async def list_packs(",
            "async def add_sticker(",
            "async def update_sticker(",
            "async def auto_tag(",
            "async def search_stickers(",
            "async def match_sticker(",
        ),
        "python_sticker_constraints_remain_source_truth": _has_all(
            router,
            "STICKER_MAX_SIZE_MB = 5",
            "STICKER_MAX_SIZE_BYTES = STICKER_MAX_SIZE_MB * 1024 * 1024",
            ".limit(50)",
        )
        and _has_all(
            schema,
            "name: str = Field(..., min_length=1, max_length=100)",
            "tags: str = Field(..., min_length=1, max_length=1000)",
            'locale: str = Field("zh-CN", pattern=r"^(zh-CN|en)$")',
        ),
        "python_sticker_runtime_logic_remains_python": _has_all(
            service,
            "async def match_sticker_by_keyword(",
            "def _compute_match_score(",
            "async def resolve_sticker_markers(",
            "async def auto_tag_sticker(",
            "await ModelPolicy.resolve(db, user_id, TaskType.VISION)",
        ),
    }


def audit_rust_sticker_contracts(
    *,
    sticker_contracts_rs: str,
    sticker_public_api_rs: str,
    public_api_mod_rs: str,
    nginx_conf: str,
    sticker_fixture: dict[str, Any],
    app_rs: str,
    lib_rs: str,
) -> dict[str, bool]:
    stop_line = sticker_fixture.get("stop_line", "")
    return {
        "fixture_locks_pack_sticker_match_and_constraints": sticker_fixture.get("constraints")
        == {
            "max_size_mb": 5,
            "max_size_bytes": 5242880,
            "pack_name_max_length": 100,
            "tags_max_length": 1000,
            "auto_tag_locale_pattern": "^(zh-CN|en)$",
        }
        and sticker_fixture.get("search_query")
        == {"q": "猫", "min_length": 1, "max_length": 100, "limit": 50}
        and sticker_fixture.get("pack_with_stickers_response", {}).get("stickers", [{}])[0]
        == {
            "id": "00000000-0000-0000-0000-000000000403",
            "created_at": "2026-01-01T00:00:00Z",
            "pack_id": "00000000-0000-0000-0000-000000000401",
            "media_asset_id": "00000000-0000-0000-0000-000000000402",
            "tags": "开心,猫,挥手",
        },
        "rust_sticker_contracts_match_fixture_and_stop_line": _has_all(
            sticker_contracts_rs,
            "pub struct StickerContracts",
            "pub fn sticker_contracts() -> StickerContracts",
            "sticker_contracts_match_shared_truth_source",
            "sticker_contracts_lock_python_size_and_locale_semantics",
            "Sticker contracts are F-A parity prep only",
        )
        and _has_all(
            stop_line,
            "F-A parity prep only",
            "does not migrate production /api/v1/stickers gateway traffic",
            "MediaAsset production ownership",
            "Vision auto-tag generation",
            "search/match production runtime ownership",
            "broad /api cutover",
            "Python retirement",
        ),
        "rust_internal_endpoint_exposes_contract_only": _has_all(
            app_rs,
            "pub sticker_contracts: StickerContracts",
            "sticker_contracts: sticker_contracts()",
            '"/_internal/stickers/contracts"',
            "Json(sticker_contracts())",
        )
        and _has_all(
            lib_rs,
            "pub mod sticker_contracts;",
            "StickerContracts",
            "sticker_contracts",
        ),
        "rust_sticker_public_sidecar_routes_are_registered_and_guarded": _has_all(
            sticker_public_api_rs,
            "pub async fn create_pack(",
            "pub async fn add_sticker(",
            "pub async fn search_stickers(",
            "pub async fn match_sticker(",
            "compute_match_score",
            "validate_sticker_file_size",
            "Vision auto-tag generation remains Python-owned for stickers",
            "StatusCode::NOT_IMPLEMENTED",
            "sticker_public_handler_prep_distinguishes_missing_and_null_cover_url",
            "sticker_public_handler_prep_treats_omitted_sticker_tags_as_noop",
            "sticker_public_handler_prep_matches_python_score_semantics",
            "list_packs_valid_request_reaches_db_pool_boundary",
            "get_pack_valid_request_reaches_db_pool_boundary",
            "search_stickers_valid_request_reaches_db_pool_boundary",
            "match_sticker_valid_request_reaches_db_pool_boundary",
        )
        and "pub mod stickers;" in public_api_mod_rs
        and _has_all(
            public_api_mod_rs,
            '"/api/v1/stickers/packs"',
            "get(stickers::list_packs).post(stickers::create_pack)",
            '"/api/v1/stickers/packs/{pack_id}"',
            "get(stickers::get_pack)",
            ".patch(stickers::update_pack)",
            ".delete(stickers::delete_pack)",
            '"/api/v1/stickers/packs/{pack_id}/stickers"',
            "post(stickers::add_sticker)",
            '"/api/v1/stickers/stickers/{sticker_id}"',
            "patch(stickers::update_sticker).delete(stickers::delete_sticker)",
            '"/api/v1/stickers/auto-tag"',
            "post(stickers::auto_tag)",
            '"/api/v1/stickers/search"',
            "get(stickers::search_stickers)",
            '"/api/v1/stickers/match"',
            "get(stickers::match_sticker)",
        )
        and "/api/v1/stickers" not in nginx_conf,
    }


def audit_route_family_matrix(
    *,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
) -> dict[str, bool]:
    row = _route_row(public_route_family_fixture)
    manifest = _normalize(route_owner_manifest)
    return {
        "matrix_keeps_calendar_stickers_python_owned_with_contract_prep_only": row
        == {
            "route_family": "/api/v1/calendar + /api/v1/stickers",
            "phase_f_batch": "F-A simple/low-risk CRUD after per-route parity inventory",
            "python_router": "backend/app/routers/calendar.py; backend/app/routers/stickers.py",
            "rust_public_surface": "calendar month/anniversary contract prep plus direct Rust sidecar calendar month/anniversary route registration in rust/crates/api-shell/src/public_api/calendar.rs and rust/crates/api-shell/src/public_api/mod.rs; sticker pack/search/match contract prep plus direct Rust sidecar sticker pack/sticker/search/match route registration in rust/crates/api-shell/src/public_api/stickers.rs and rust/crates/api-shell/src/public_api/mod.rs; no nginx exception",
            "gateway_surface": "broad location /api/ -> DEFAULT_API_UPSTREAM",
            "traffic_owner": "Python",
            "db_write_owner": "Python",
            "job_emitter_owner": "Python where product side effects exist",
            "scheduler_owner": "n/a",
            "storage_artifact_owner": "Python",
            "rollback_target": "Python",
            "parity_status": "calendar month/anniversary contract prep plus direct Rust sidecar calendar route registration exists; sticker contract prep plus direct Rust sidecar stickers route registration exists; production calendar and stickers route ownership remain Python",
            "cutover_ready": False,
            "stop_line": "Calendar/sticker direct Rust sidecar route registration is not production /api/v1/calendar gateway traffic ownership or production /api/v1/stickers gateway traffic ownership, anniversary MemoryEvent production write transfer, festival calculation owner transfer, MediaAsset ownership, Vision auto-tag runtime ownership, broad /api cutover, or Python retirement.",
        },
        "route_owner_manifest_keeps_calendar_stickers_in_python_row": _has_all(
            manifest,
            "`/api/v1/characters`, `/api/v1/calendar`, `/api/v1/stickers`, `/api/v1/prompts`, `/api/v1/prompt-schemes`, `/api/v1/model-presets`, `/api/v1/settings/models`",
            "| `/api/v1/characters`, `/api/v1/calendar`, `/api/v1/stickers`, `/api/v1/prompts`, `/api/v1/prompt-schemes`, `/api/v1/model-presets`, `/api/v1/settings/models` | Python | production | Python | Python | Python where background tasks are referenced indirectly; otherwise n/a | Python | Python |",
        ),
    }


def audit_docs_index(*, backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_addendum = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    verification_section = _normalize(
        _section(verification_evidence, "## Sticker route-family contract prep truth audit")
    )
    command = "audit_backend_rust_sticker_contract_prep_truth.py"
    return {
        "readme_indexes_sticker_contract_prep_nonclaim": _has_all(
            readme_addendum,
            command,
            "sticker pack/response/search/match Rust contract prep",
            "direct Rust sidecar sticker route registration",
            "production `/api/v1/stickers` gateway traffic, MediaAsset production ownership, Vision auto-tag generation, search/match production runtime ownership, broad public `/api`, and Python retirement remain Python-owned or blocked",
        ),
        "verification_evidence_indexes_sticker_contract_prep_nonclaim": _has_all(
            verification_section,
            command,
            "sticker_contracts.json",
            "rust/crates/api-shell/src/sticker_contracts.rs",
            "rust/crates/api-shell/src/public_api/stickers.rs",
            "direct Rust sidecar sticker route registration",
            "Sticker sidecar route registration is not production `/api/v1/stickers` gateway traffic ownership",
            "does **not** prove production `/api/v1/stickers` gateway route ownership",
            "does **not** prove MediaAsset production ownership transfer",
            "does **not** prove Vision auto-tag runtime transfer",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    stickers_router: str,
    sticker_schema: str,
    sticker_service: str,
    sticker_fixture: dict[str, Any],
    public_route_family_fixture: dict[str, Any],
    sticker_contracts_rs: str,
    sticker_public_api_rs: str,
    public_api_mod_rs: str,
    nginx_conf: str,
    app_rs: str,
    lib_rs: str,
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    python_checks = audit_python_stickers_router(
        stickers_router=stickers_router,
        sticker_schema=sticker_schema,
        sticker_service=sticker_service,
    )
    rust_checks = audit_rust_sticker_contracts(
        sticker_contracts_rs=sticker_contracts_rs,
        sticker_public_api_rs=sticker_public_api_rs,
        public_api_mod_rs=public_api_mod_rs,
        nginx_conf=nginx_conf,
        sticker_fixture=sticker_fixture,
        app_rs=app_rs,
        lib_rs=lib_rs,
    )
    matrix_checks = audit_route_family_matrix(
        public_route_family_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
    )
    docs_checks = audit_docs_index(
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    stop_line = {
        "python_stickers_owner_truth_ready": all(python_checks.values()),
        "rust_sticker_contract_prep_ready": all(rust_checks.values()),
        "route_family_matrix_boundary_ready": all(matrix_checks.values()),
        "docs_index_ready": all(docs_checks.values()),
    }
    stop_line["sticker_contract_prep_truth_ready"] = all(stop_line.values())
    return {
        "files": {
            "stickers_router": display_path(STICKERS_ROUTER),
            "sticker_schema": display_path(STICKER_SCHEMA),
            "sticker_service": display_path(STICKER_SERVICE),
            "sticker_fixture": display_path(STICKER_FIXTURE),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "sticker_contracts_rs": display_path(STICKER_CONTRACTS_RS),
            "sticker_public_api_rs": display_path(STICKER_PUBLIC_API_RS),
            "public_api_mod_rs": display_path(PUBLIC_API_MOD_RS),
            "nginx_conf": display_path(NGINX_CONF),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "python_stickers_router": python_checks,
            "rust_sticker_contracts": rust_checks,
            "route_family_matrix": matrix_checks,
            "docs_index": docs_checks,
        },
        "stop_line": stop_line,
        "non_claims": [
            "not production /api/v1/stickers gateway route ownership",
            "not nginx-mounted Rust stickers routing",
            "not MediaAsset production ownership transfer",
            "not Vision auto-tag runtime transfer",
            "not sticker search/match production runtime transfer",
            "not broad public /api cutover",
            "not Python retirement",
        ],
        "conclusion": (
            "Sticker route-family contract prep is explicit and executable for "
            "Phase 4 F-A parity prep only. Rust has direct sidecar route "
            "registration, but Python still owns production stickers gateway "
            "traffic, MediaAsset production ownership, Vision auto-tag "
            "generation, and search/match production runtime behavior; no broad /api cutover or Python "
            "retirement is authorized."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit Rust sticker contract prep without claiming public route ownership."
    )
    parser.add_argument("--artifacts-dir", type=Path, default=None)
    args = parser.parse_args()
    summary = build_summary(
        stickers_router=_read(STICKERS_ROUTER),
        sticker_schema=_read(STICKER_SCHEMA),
        sticker_service=_read(STICKER_SERVICE),
        sticker_fixture=_read_json(STICKER_FIXTURE),
        public_route_family_fixture=_read_json(PUBLIC_ROUTE_FAMILY_FIXTURE),
        sticker_contracts_rs=_read(STICKER_CONTRACTS_RS),
        sticker_public_api_rs=_read(STICKER_PUBLIC_API_RS),
        public_api_mod_rs=_read(PUBLIC_API_MOD_RS),
        nginx_conf=_read(NGINX_CONF),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["sticker_contract_prep_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
