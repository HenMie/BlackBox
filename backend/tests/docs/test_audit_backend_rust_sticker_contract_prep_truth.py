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
        "python_main": (REPO_ROOT / "backend/app/main.py").read_text(),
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
        "python_stickers_reference_truth_ready": True,
        "rust_sticker_contract_prep_ready": True,
        "route_family_matrix_boundary_ready": True,
        "docs_index_ready": True,
        "sticker_contract_prep_truth_ready": True,
    }
    assert "not generated-image media runtime ownership" in summary["non_claims"]
    assert "not broad MediaAsset storage/artifact ownership transfer" in summary["non_claims"]
    assert "POST/OPTIONS /api/v1/stickers/auto-tag" in summary["conclusion"]
    assert "Python retirement remain blocked" in summary["conclusion"]
    assert summary["sticker_current"] == {
        "sticker_current_ready": False,
        "crud_search_match_boundary_ready": False,
        "autotag_python_boundary_ready": False,
        "storage_approval_boundary_ready": False,
        "sticker_dependency_chain_ready": False,
        "sticker_nonclaims_preserved": False,
    }


def _sticker_summary(
    *,
    crud_search_match_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "crud_search_match_boundary": crud_search_match_boundary
        or {
            "ready": True,
            "evidence_ref": "sticker/crud-search-match-boundary.json",
        },
        "autotag_python_boundary": {
            "ready": True,
            "evidence_ref": "sticker/autotag-rust-boundary.json",
        },
        "storage_approval_boundary": {
            "ready": True,
            "evidence_ref": "sticker/storage-approval-boundary.json",
        },
        "stop_line": stop_line
        or {
            "sticker_contract_prep_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "broad_api_default_unchanged": True,
            "route_owner_job_storage_shadow_review_pending": True,
        },
        "non_claims": non_claims
        or [
            "not generated-image media runtime ownership",
            "not broad MediaAsset storage/artifact ownership transfer",
            "not broad public /api cutover",
            "not runtime/scheduler handoff",
            "not approval/review closure",
            "not Python retirement",
        ],
    }


def test_sticker_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(module, sticker_summary=_sticker_summary())

    assert summary["sticker_current"] == {
        "sticker_current_ready": True,
        "crud_search_match_boundary_ready": True,
        "autotag_python_boundary_ready": True,
        "storage_approval_boundary_ready": True,
        "sticker_dependency_chain_ready": True,
        "sticker_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["sticker_contract_prep_truth_ready"] is True


def test_sticker_summary_rejects_missing_crud_evidence():
    module = _load_module()
    summary = _summary(
        module,
        sticker_summary=_sticker_summary(
            crud_search_match_boundary={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["sticker_current"]["crud_search_match_boundary_ready"] is False
    assert summary["sticker_current"]["sticker_current_ready"] is False
    assert summary["stop_line"]["sticker_contract_prep_truth_ready"] is True


def test_sticker_summary_rejects_missing_storage_approval_dependency():
    module = _load_module()
    summary = _summary(
        module,
        sticker_summary=_sticker_summary(
            stop_line={
                "sticker_contract_prep_truth_ready": True,
                "public_route_family_matrix_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "broad_api_default_unchanged": True,
                "route_owner_job_storage_shadow_review_pending": False,
            },
        ),
    )

    assert summary["sticker_current"]["sticker_dependency_chain_ready"] is False
    assert summary["sticker_current"]["sticker_current_ready"] is False
    assert summary["stop_line"]["sticker_contract_prep_truth_ready"] is True


def test_sticker_summary_rejects_storage_or_runtime_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        sticker_summary=_sticker_summary(
            non_claims=["Sticker evidence proves broad MediaAsset storage ownership."],
        ),
    )

    assert summary["sticker_current"]["sticker_nonclaims_preserved"] is False
    assert summary["sticker_current"]["sticker_current_ready"] is False
    assert summary["stop_line"]["sticker_contract_prep_truth_ready"] is True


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


def test_sticker_contract_prep_rejects_missing_autotag_boundary_in_matrix():
    module = _load_module()
    matrix = module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE)
    for row in matrix["contracts"]:
        if row["route_family"] == "/api/v1/stickers":
            row["gateway_surface"] = row["gateway_surface"].replace(
                "POST/OPTIONS /api/v1/stickers/auto-tag -> RUST_API_UPSTREAM",
                "POST/OPTIONS /api/v1/stickers/auto-tag -> DEFAULT_API_UPSTREAM",
            )
            break
    summary = _summary(module, public_route_family_fixture=matrix)

    assert summary["checks"]["route_family_matrix"][
        "matrix_tracks_stickers_route_family_retired_python_rollback"
    ] is False
    assert summary["stop_line"]["route_family_matrix_boundary_ready"] is False



def test_sticker_contract_prep_rejects_sticker_cutover_or_approval_in_matrix():
    module = _load_module()
    matrix = module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE)
    for row in matrix["contracts"]:
        if row["route_family"] == "/api/v1/stickers":
            row["cutover_ready"] = True
            row["route_owner_approval"] = "approved"
            row["job_semantics_approval"] = "approved"
            row["storage_migration_approval"] = "approved"
            row["shadow_review_approval"] = "approved"
            break
    summary = _summary(module, public_route_family_fixture=matrix)

    assert summary["checks"]["route_family_matrix"][
        "matrix_tracks_stickers_route_family_retired_python_rollback"
    ] is False
    assert summary["stop_line"]["route_family_matrix_boundary_ready"] is False

def test_sticker_contract_prep_requires_docs_nonclaim_index():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove generated-image media runtime ownership",
            "proves generated-image media runtime ownership",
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
