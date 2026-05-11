from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_sticker_contract_prep_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_sticker_contract_prep_truth",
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
        "stickers_router": (REPO_ROOT / "backend/app/routers/stickers.py").read_text(),
        "sticker_schema": (REPO_ROOT / "backend/app/schemas/sticker.py").read_text(),
        "sticker_service": (REPO_ROOT / "backend/app/services/sticker.py").read_text(),
        "sticker_fixture": module._read_json(module.STICKER_FIXTURE),
        "public_route_family_fixture": module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE),
        "sticker_contracts_rs": (REPO_ROOT / "rust/crates/api-shell/src/sticker_contracts.rs").read_text(),
        "sticker_public_api_rs": (REPO_ROOT / "rust/crates/api-shell/src/public_api/stickers.rs").read_text(),
        "public_api_mod_rs": (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "route_owner_manifest": (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_sticker_contract_prep_truth_audit_is_ready_and_nonclaim():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "python_stickers_owner_truth_ready": True,
        "rust_sticker_contract_prep_ready": True,
        "route_family_matrix_boundary_ready": True,
        "docs_index_ready": True,
        "sticker_contract_prep_truth_ready": True,
    }
    assert "not production /api/v1/stickers gateway route ownership" in summary["non_claims"]
    assert "not nginx-mounted Rust stickers routing" in summary["non_claims"]
    assert "Rust has direct sidecar route registration" in summary["conclusion"]
    assert "Python still owns production stickers gateway traffic" in summary["conclusion"]


def test_sticker_contract_prep_rejects_missing_size_limit_truth():
    module = _load_module()
    fixture = module._read_json(module.STICKER_FIXTURE)
    fixture["constraints"]["max_size_bytes"] = 10 * 1024 * 1024
    summary = _summary(module, sticker_fixture=fixture)

    assert summary["checks"]["rust_sticker_contracts"][
        "fixture_locks_pack_sticker_match_and_constraints"
    ] is False
    assert summary["stop_line"]["rust_sticker_contract_prep_ready"] is False


def test_sticker_contract_prep_rejects_missing_db_boundary_guard():
    module = _load_module()
    sticker_public_api_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/stickers.rs"
    ).read_text()
    for sentinel in (
        "list_packs_valid_request_reaches_db_pool_boundary",
        "get_pack_valid_request_reaches_db_pool_boundary",
        "search_stickers_valid_request_reaches_db_pool_boundary",
        "match_sticker_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            sticker_public_api_rs=sticker_public_api_rs.replace(
                sentinel,
                "sticker_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["rust_sticker_contracts"][
            "rust_sticker_public_sidecar_routes_are_registered_and_guarded"
        ] is False
        assert summary["stop_line"]["rust_sticker_contract_prep_ready"] is False


def test_sticker_contract_prep_rejects_route_owner_claim_in_matrix():
    module = _load_module()
    matrix = module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE)
    for row in matrix["contracts"]:
        if row["route_family"] == "/api/v1/calendar month reads + /api/v1/stickers":
            row["traffic_owner"] = "Rust"
            row["cutover_ready"] = True
            break
    summary = _summary(module, public_route_family_fixture=matrix)

    assert summary["checks"]["route_family_matrix"][
        "matrix_keeps_stickers_python_owned_with_contract_prep_only"
    ] is False
    assert summary["stop_line"]["route_family_matrix_boundary_ready"] is False


def test_sticker_contract_prep_requires_docs_nonclaim_index():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove production `/api/v1/stickers` gateway route ownership",
            "proves production `/api/v1/stickers` gateway route ownership",
            1,
        ),
    )

    assert summary["checks"]["docs_index"][
        "verification_evidence_indexes_sticker_contract_prep_nonclaim"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_sticker_contract_prep_rejects_missing_sidecar_route_registration():
    module = _load_module()
    public_api_mod = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
    ).read_text()
    summary = _summary(
        module,
        public_api_mod_rs=public_api_mod.replace(
            '        .route(\n            "/api/v1/stickers/packs",\n            get(stickers::list_packs).post(stickers::create_pack),\n        )\n',
            "",
            1,
        ),
    )

    assert summary["checks"]["rust_sticker_contracts"][
        "rust_sticker_public_sidecar_routes_are_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["rust_sticker_contract_prep_ready"] is False
