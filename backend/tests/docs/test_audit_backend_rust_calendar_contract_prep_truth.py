from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_calendar_contract_prep_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_calendar_contract_prep_truth",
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
        "calendar_router": (REPO_ROOT / "backend/app/routers/calendar.py").read_text(),
        "calendar_fixture": module._read_json(module.CALENDAR_FIXTURE),
        "public_route_family_fixture": module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE),
        "calendar_contracts_rs": (REPO_ROOT / "rust/crates/api-shell/src/calendar_contracts.rs").read_text(),
        "calendar_public_api_rs": (REPO_ROOT / "rust/crates/api-shell/src/public_api/calendar.rs").read_text(),
        "public_api_mod_rs": (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "route_owner_manifest": (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text(),
        "backend_main": (REPO_ROOT / "backend/app/main.py").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_calendar_contract_prep_truth_audit_is_ready_and_nonclaim():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "python_calendar_owner_truth_ready": True,
        "rust_calendar_contract_prep_ready": True,
        "route_family_matrix_boundary_ready": True,
        "docs_index_ready": True,
        "calendar_contract_prep_truth_ready": True,
    }
    assert "not broad public /api cutover" in summary["non_claims"]
    assert "month/festival GET/OPTIONS reads" in summary["conclusion"]
    assert "Python retirement remain blocked" in summary["conclusion"]
    assert summary["calendar_current"] == {
        "calendar_current_ready": False,
        "calendar_month_read_boundary_ready": False,
        "anniversary_write_boundary_ready": False,
        "approval_boundary_ready": False,
        "calendar_dependency_chain_ready": False,
        "calendar_nonclaims_preserved": False,
    }


def _calendar_summary(
    *,
    calendar_month_read_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "calendar_month_read_boundary": calendar_month_read_boundary
        or {
            "ready": True,
            "evidence_ref": "calendar/month-read-boundary.json",
        },
        "anniversary_write_boundary": {
            "ready": True,
            "evidence_ref": "calendar/anniversary-write-boundary.json",
        },
        "approval_boundary": {
            "ready": True,
            "evidence_ref": "calendar/pending-approval-boundary.json",
        },
        "stop_line": stop_line
        or {
            "calendar_contract_prep_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "broad_api_default_unchanged": True,
            "route_owner_shadow_review_pending": True,
        },
        "non_claims": non_claims
        or [
            "not Vision auto-tag runtime transfer",
            "not MediaAsset storage/artifact ownership transfer",
            "not broad public /api cutover",
            "not runtime/scheduler handoff",
            "not approval/review closure",
            "not Python retirement",
        ],
    }


def test_calendar_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(module, calendar_summary=_calendar_summary())

    assert summary["calendar_current"] == {
        "calendar_current_ready": True,
        "calendar_month_read_boundary_ready": True,
        "anniversary_write_boundary_ready": True,
        "approval_boundary_ready": True,
        "calendar_dependency_chain_ready": True,
        "calendar_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["calendar_contract_prep_truth_ready"] is True


def test_calendar_summary_rejects_missing_month_evidence():
    module = _load_module()
    summary = _summary(
        module,
        calendar_summary=_calendar_summary(
            calendar_month_read_boundary={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["calendar_current"]["calendar_month_read_boundary_ready"] is False
    assert summary["calendar_current"]["calendar_current_ready"] is False
    assert summary["stop_line"]["calendar_contract_prep_truth_ready"] is True


def test_calendar_summary_rejects_missing_approval_dependency():
    module = _load_module()
    summary = _summary(
        module,
        calendar_summary=_calendar_summary(
            stop_line={
                "calendar_contract_prep_truth_ready": True,
                "public_route_family_matrix_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "broad_api_default_unchanged": True,
                "route_owner_shadow_review_pending": False,
            },
        ),
    )

    assert summary["calendar_current"]["calendar_dependency_chain_ready"] is False
    assert summary["calendar_current"]["calendar_current_ready"] is False
    assert summary["stop_line"]["calendar_contract_prep_truth_ready"] is True


def test_calendar_summary_rejects_storage_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        calendar_summary=_calendar_summary(
            non_claims=[
                "Calendar evidence proves MediaAsset storage/artifact ownership transfer."
            ],
        ),
    )

    assert summary["calendar_current"]["calendar_nonclaims_preserved"] is False
    assert summary["calendar_current"]["calendar_current_ready"] is False
    assert summary["stop_line"]["calendar_contract_prep_truth_ready"] is True


def test_calendar_contract_prep_rejects_missing_leap_day_truth():
    module = _load_module()
    fixture = module._read_json(module.CALENDAR_FIXTURE)
    fixture["leap_day_occurrence"]["occurrence_date"] = "2025-03-01"
    summary = _summary(module, calendar_fixture=fixture)

    assert summary["checks"]["rust_calendar_contracts"][
        "fixture_locks_month_anniversary_and_leap_day_shape"
    ] is False
    assert summary["stop_line"]["rust_calendar_contract_prep_ready"] is False


def test_calendar_contract_prep_rejects_sticker_cutover_claim_in_matrix():
    module = _load_module()
    matrix = module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE)
    for row in matrix["contracts"]:
        if row["route_family"] == "/api/v1/stickers":
            row["traffic_owner"] = "Rust"
            row["cutover_ready"] = True
            break
    summary = _summary(module, public_route_family_fixture=matrix)

    assert summary["checks"]["route_family_matrix"][
        "matrix_keeps_sticker_retired_python_rollback_and_storage_nonclaim"
    ] is False
    assert summary["stop_line"]["route_family_matrix_boundary_ready"] is False


def test_calendar_contract_prep_rejects_calendar_month_python_rollback_claim_in_matrix():
    module = _load_module()
    matrix = module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE)
    for row in matrix["contracts"]:
        if row["route_family"] == "/api/v1/calendar month/festival reads":
            row["traffic_owner"] = "hybrid (calendar month/festival GET/OPTIONS -> Rust; Python router remains rollback owner)"
            row["python_router"] = "backend/app/routers/calendar.py"
            row["rollback_target"] = "Python via removing the calendar month GET/OPTIONS regex exception"
            break
    summary = _summary(module, public_route_family_fixture=matrix)

    assert summary["checks"]["route_family_matrix"][
        "matrix_tracks_calendar_month_reads_as_retired_python_rollback"
    ] is False
    assert summary["stop_line"]["route_family_matrix_boundary_ready"] is False


def test_calendar_contract_prep_requires_docs_nonclaim_index():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "Calendar month/festival GET/OPTIONS reads and anniversary write routes now land on Rust without a mounted Python calendar rollback target",
            "Calendar routes now prove broad ownership",
            1,
        ),
    )

    assert summary["checks"]["docs_index"][
        "verification_evidence_indexes_calendar_contract_prep_nonclaim"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_calendar_contract_prep_rejects_missing_sidecar_route_registration():
    module = _load_module()
    public_api_mod = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
    ).read_text()
    summary = _summary(
        module,
        public_api_mod_rs=public_api_mod.replace(
            '        .route(\n            "/api/v1/calendar/{character_id}",\n            get(calendar::get_calendar_month),\n        )\n',
            "",
            1,
        ),
    )

    assert summary["checks"]["rust_calendar_contracts"][
        "rust_calendar_public_sidecar_routes_are_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["rust_calendar_contract_prep_ready"] is False


def test_calendar_contract_prep_rejects_missing_write_boundary_guard():
    module = _load_module()
    calendar_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/calendar.rs"
    ).read_text()
    for sentinel in (
        "create_anniversary_valid_request_reaches_db_pool_boundary",
        "update_anniversary_valid_request_reaches_db_pool_boundary",
        "delete_anniversary_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            calendar_public_api_rs=calendar_rs.replace(
                sentinel,
                "anniversary_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["rust_calendar_contracts"][
            "rust_calendar_public_sidecar_routes_are_registered_and_guarded"
        ] is False
        assert summary["stop_line"]["rust_calendar_contract_prep_ready"] is False
