#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
STICKERS_ROUTER = REPO_ROOT / "backend/app/routers/stickers.py"
PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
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
STICKER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/sticker-current/summary.json"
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


def audit_python_stickers_router(
    *,
    stickers_router: str,
    python_main: str,
    sticker_schema: str,
    sticker_service: str,
) -> dict[str, bool]:
    router = _normalize(stickers_router)
    main = _normalize(python_main)
    schema = _normalize(sticker_schema)
    service = _normalize(sticker_service)
    return {
        "python_stickers_router_is_reference_only_and_unmounted": _has_all(
            router,
            'router = APIRouter(prefix="/api/v1/stickers", tags=["stickers"])',
            "async def create_pack(",
            "async def list_packs(",
            "async def add_sticker(",
            "async def update_sticker(",
            "async def auto_tag(",
            "async def search_stickers(",
            "async def match_sticker(",
        )
        and "stickers.router" not in main
        and "stickers," not in main,
        "python_sticker_constraints_remain_reference_truth": _has_all(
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
        "python_sticker_runtime_logic_remains_reference": _has_all(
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
            "Sticker contracts now support the Rust-owned /api/v1/stickers route-family",
        )
        and _has_all(
            stop_line,
            "Rust-owned /api/v1/stickers route-family",
            "pack/sticker/search/match handlers and POST/OPTIONS auto-tag Vision generation to Rust",
            "generated-image media runtime",
            "broad MediaAsset storage/artifact ownership transfer",
            "broad /api cutover",
            "runtime/scheduler handoff",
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
            "execute_text_runtime_with_images",
            "TextRuntimeImage",
            "parse_auto_tag_response",
            "sticker_public_handler_prep_distinguishes_missing_and_null_cover_url",
            "sticker_public_handler_prep_treats_omitted_sticker_tags_as_noop",
            "sticker_public_handler_prep_matches_python_score_semantics",
            "list_packs_valid_request_reaches_db_pool_boundary",
            "get_pack_valid_request_reaches_db_pool_boundary",
            "search_stickers_valid_request_reaches_db_pool_boundary",
            "match_sticker_valid_request_reaches_db_pool_boundary",
            "auto_tag_valid_request_reaches_db_pool_boundary",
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
        and _has_all(
            nginx_conf,
            "location = /api/v1/stickers/packs {",
            "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/stickers$\" {",
            "location ~ \"^/api/v1/stickers/stickers/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/stickers/search {",
            "location = /api/v1/stickers/match {",
            "location = /api/v1/stickers/auto-tag {",
            "if ($request_method !~ ^(POST|OPTIONS)$)",
            "proxy_pass http://${RUST_API_UPSTREAM};",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
        ),
    }


def audit_route_family_matrix(
    *,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
) -> dict[str, bool]:
    rows = public_route_family_fixture["contracts"]
    calendar_anniversary_row = next(
        (row for row in rows if row["route_family"] == "/api/v1/calendar anniversary writes"),
        None,
    )
    stickers_row = next(
        (row for row in rows if row["route_family"] == "/api/v1/stickers"),
        None,
    )
    manifest = _normalize(route_owner_manifest)
    return {
        "matrix_tracks_stickers_route_family_retired_python_rollback": (
            stickers_row is not None
            and stickers_row["traffic_owner"].startswith("Rust-owned route-family")
            and "not mounted" in stickers_row["python_router"]
            and stickers_row["rollback_target"].startswith("No mounted Python sticker rollback target")
            and "RUST_API_UPSTREAM" in stickers_row["gateway_surface"]
            and "POST/OPTIONS /api/v1/stickers/auto-tag -> RUST_API_UPSTREAM" in stickers_row["gateway_surface"]
            and "Python app has no mounted sticker rollback target" in stickers_row["gateway_surface"]
            and stickers_row["cutover_ready"] is False
            and stickers_row["readiness_mode"] == "route_family_retired_python_rollback"
            and "G035 sticker route-family Python rollback retirement gate"
            in stickers_row["phase_gate"]
            and stickers_row["route_owner_approval"]
            == "pending_external_approval_no_owner_movement"
            and stickers_row["job_semantics_approval"]
            == "pending_external_approval_no_owner_movement"
            and stickers_row["storage_migration_approval"]
            == "pending_external_approval_no_owner_movement"
            and stickers_row["shadow_review_approval"]
            == "pending_external_approval_no_owner_movement"
            and "route-scoped sticker auto-tag image read" in stickers_row["storage_artifact_owner"]
            and "auto-tag Vision generation" in stickers_row["parity_status"]
            and "no mounted Python sticker rollback target" in stickers_row["parity_status"]
            and "Python rollback dependency is retired" in stickers_row["stop_line"]
            and "broad MediaAsset storage/artifact ownership transfer" in stickers_row["stop_line"]
        ),
        "matrix_keeps_calendar_anniversary_exception_separate_from_stickers": (
            calendar_anniversary_row is not None
            and calendar_anniversary_row["traffic_owner"].startswith("Rust-owned route-family")
            and "calendar anniversary write route-family" in calendar_anniversary_row["parity_status"]
            and "Vision auto-tag runtime ownership" in calendar_anniversary_row["stop_line"]
            and "MediaAsset storage/artifact ownership transfer" in calendar_anniversary_row["stop_line"]
        ),
        "route_owner_manifest_tracks_sticker_retired_python_rollback": _has_all(
            manifest,
            "`/api/v1/stickers` route-family | Rust-owned route-family",
            "POST/OPTIONS `/api/v1/stickers/auto-tag` → `RUST_API_UPSTREAM`",
            "no mounted Python sticker rollback target",
            "without widening into generated-image media runtime, broad MediaAsset storage/artifact ownership transfer, broad `/api` cutover, runtime/scheduler handoff, approval/review closure, or Python retirement",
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
            "sticker route-family Rust ownership",
            "POST/OPTIONS `/api/v1/stickers/auto-tag`",
            "`/api/v1/stickers` public route-family row is `route_family_retired_python_rollback` and `cutover_ready=false`",
            "pending route-owner, job-semantics, storage-migration, and shadow-review approvals",
            "generated-image media runtime, broad MediaAsset storage/artifact ownership, broad public `/api`, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked",
        ),
        "verification_evidence_indexes_sticker_contract_prep_nonclaim": _has_all(
            verification_section,
            command,
            "sticker_contracts.json",
            "rust/crates/api-shell/src/sticker_contracts.rs",
            "rust/crates/api-shell/src/public_api/stickers.rs",
            "Rust-owned `/api/v1/stickers` route-family",
            "POST/OPTIONS `/api/v1/stickers/auto-tag` routes to Rust",
            "`/api/v1/stickers` row is `readiness_mode=route_family_retired_python_rollback` and `cutover_ready=false`",
            "pending route-owner, job-semantics, storage-migration, and shadow-review approvals",
            "does **not** prove generated-image media runtime ownership",
            "does **not** prove broad MediaAsset storage/artifact ownership transfer",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove approval/review closure",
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


def sticker_current_summary_gates(
    sticker_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not sticker_summary:
        return {
            "sticker_current_ready": False,
            "crud_search_match_boundary_ready": False,
            "autotag_python_boundary_ready": False,
            "storage_approval_boundary_ready": False,
            "sticker_dependency_chain_ready": False,
            "sticker_nonclaims_preserved": False,
        }

    crud_boundary_ready = _evidence_ref_ready(
        sticker_summary.get("crud_search_match_boundary")
    )
    autotag_boundary_ready = _evidence_ref_ready(
        sticker_summary.get("autotag_python_boundary")
    )
    storage_approval_ready = _evidence_ref_ready(
        sticker_summary.get("storage_approval_boundary")
    )

    stop_line = sticker_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("sticker_contract_prep_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
        and stop_line.get("route_owner_job_storage_shadow_review_pending") is True
    )

    non_claims = " ".join(sticker_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not generated-image media runtime ownership" in non_claims
        and "not broad MediaAsset storage/artifact ownership transfer" in non_claims
        and "not broad public /api cutover" in non_claims
        and "not runtime/scheduler handoff" in non_claims
        and "not approval/review closure" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        crud_boundary_ready
        and autotag_boundary_ready
        and storage_approval_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "sticker_current_ready": current_ready,
        "crud_search_match_boundary_ready": crud_boundary_ready,
        "autotag_python_boundary_ready": autotag_boundary_ready,
        "storage_approval_boundary_ready": storage_approval_ready,
        "sticker_dependency_chain_ready": dependency_ready,
        "sticker_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    stickers_router: str,
    python_main: str,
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
    sticker_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    python_checks = audit_python_stickers_router(
        stickers_router=stickers_router,
        python_main=python_main,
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
    sticker_current = sticker_current_summary_gates(sticker_summary)
    stop_line = {
        "python_stickers_reference_truth_ready": all(python_checks.values()),
        "rust_sticker_contract_prep_ready": all(rust_checks.values()),
        "route_family_matrix_boundary_ready": all(matrix_checks.values()),
        "docs_index_ready": all(docs_checks.values()),
    }
    stop_line["sticker_contract_prep_truth_ready"] = all(stop_line.values())
    return {
        "files": {
            "stickers_router": display_path(STICKERS_ROUTER),
            "python_main": display_path(PYTHON_MAIN),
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
            "sticker_current_summary": display_path(STICKER_CURRENT_SUMMARY),
        },
        "checks": {
            "python_stickers_router": python_checks,
            "rust_sticker_contracts": rust_checks,
            "route_family_matrix": matrix_checks,
            "docs_index": docs_checks,
            "sticker_current": sticker_current,
        },
        "sticker_current": sticker_current,
        "stop_line": stop_line,
        "non_claims": [
            "not generated-image media runtime ownership",
            "not broad MediaAsset storage/artifact ownership transfer",
            "not broad public /api cutover",
            "not runtime/scheduler handoff",
            "not approval/review closure",
            "not Python retirement",
        ],
        "conclusion": (
            "Sticker route-family truth is explicit and executable for the "
            "Rust-owned /api/v1/stickers route-family. Rust now owns the "
            "gateway-routed pack/sticker/search/match exceptions plus POST/OPTIONS "
            "/api/v1/stickers/auto-tag, while generated-image media runtime, broad "
            "MediaAsset storage/artifact ownership, broad /api, runtime/scheduler "
            "handoff, approval/review closure, and Python retirement remain blocked."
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
        python_main=_read(PYTHON_MAIN),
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
        sticker_summary=_read_json_if_exists(STICKER_CURRENT_SUMMARY),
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
