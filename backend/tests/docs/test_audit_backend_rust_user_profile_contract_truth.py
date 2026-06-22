from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_user_profile_contract_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_user_profile_contract_truth",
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
        "router": (REPO_ROOT / "backend/app/routers/user_profiles.py").read_text(),
        "schema": (REPO_ROOT / "backend/app/schemas/user_profile.py").read_text(),
        "service": (REPO_ROOT / "backend/app/services/user_profile.py").read_text(),
        "python_main": (REPO_ROOT / "backend/app/main.py").read_text(),
        "fixture": module._read_json(module.USER_PROFILE_FIXTURE),
        "contracts_rs": (REPO_ROOT / "rust/crates/api-shell/src/user_profile_contracts.rs").read_text(),
        "public_user_profiles_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/user_profiles.rs"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "public_route_family_fixture": module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE),
        "route_owner_manifest": (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_user_profile_contract_truth_audit_is_ready_and_nonclaim():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "python_user_profile_reference_ready": True,
        "rust_user_profile_contract_ready": True,
        "route_family_boundary_ready": True,
        "docs_index_ready": True,
        "user_profile_contract_truth_ready": True,
    }
    assert "It does not prove broad public /api cutover." in summary["non_claims"]
    assert "Rust-owned /api/v1/user-profiles" in summary["conclusion"]
    assert summary["user_profile_current"] == {
        "user_profile_retirement_current_ready": False,
        "user_profile_route_family_ready": False,
        "user_profile_python_rollback_removed_ready": False,
        "user_profile_review_packet_ready": False,
        "user_profile_dependency_chain_ready": False,
        "user_profile_nonclaims_preserved": False,
    }


def _user_profile_summary(
    *,
    route_family: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "user_profile_route_family": route_family
        or {
            "ready": True,
            "evidence_ref": "user-profile/route-family.json",
        },
        "python_rollback_removed": {
            "ready": True,
            "evidence_ref": "user-profile/python-rollback-target.json",
        },
        "user_profile_review_signoff": {
            "ready": True,
            "evidence_ref": "user-profile/review-packet.json",
        },
        "stop_line": stop_line
        or {
            "user_profile_retirement_ready": True,
            "user_profile_route_family_owner_transfer_ready": True,
            "user_profile_python_rollback_removed_ready": True,
            "user_profile_review_signoff_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove non-user-profile Python router retirement.",
            "It does not prove conversations/profile-binding semantics outside this route family.",
            "It does not prove storage/artifact handoff.",
            "It does not prove runtime/scheduler handoff.",
            "It does not prove approval/review closure.",
            "It does not prove Python retirement.",
        ],
    }


def test_user_profile_summary_can_satisfy_retirement_boundary_only():
    module = _load_module()
    summary = _summary(module, user_profile_summary=_user_profile_summary())

    assert summary["user_profile_current"] == {
        "user_profile_retirement_current_ready": True,
        "user_profile_route_family_ready": True,
        "user_profile_python_rollback_removed_ready": True,
        "user_profile_review_packet_ready": True,
        "user_profile_dependency_chain_ready": True,
        "user_profile_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["user_profile_contract_truth_ready"] is True
    assert "storage/artifact handoff" in summary["conclusion"]


def test_user_profile_summary_rejects_missing_route_family_evidence():
    module = _load_module()
    summary = _summary(
        module,
        user_profile_summary=_user_profile_summary(
            route_family={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["user_profile_current"]["user_profile_route_family_ready"] is False
    assert summary["user_profile_current"]["user_profile_retirement_current_ready"] is False
    assert summary["stop_line"]["user_profile_contract_truth_ready"] is True


def test_user_profile_summary_rejects_missing_rollback_dependency():
    module = _load_module()
    summary = _summary(
        module,
        user_profile_summary=_user_profile_summary(
            stop_line={
                "user_profile_retirement_ready": True,
                "user_profile_route_family_owner_transfer_ready": True,
                "user_profile_python_rollback_removed_ready": False,
                "user_profile_review_signoff_ready": True,
            },
        ),
    )

    assert summary["user_profile_current"]["user_profile_dependency_chain_ready"] is False
    assert summary["user_profile_current"]["user_profile_retirement_current_ready"] is False
    assert summary["stop_line"]["user_profile_contract_truth_ready"] is True


def test_user_profile_summary_rejects_python_retirement_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        user_profile_summary=_user_profile_summary(
            non_claims=["User-profile retirement proves Python retirement."],
        ),
    )

    assert summary["user_profile_current"]["user_profile_nonclaims_preserved"] is False
    assert summary["user_profile_current"]["user_profile_retirement_current_ready"] is False
    assert summary["stop_line"]["user_profile_contract_truth_ready"] is True


def test_user_profile_contract_truth_rejects_missing_delete_guard():
    module = _load_module()
    fixture = module._read_json(module.USER_PROFILE_FIXTURE)
    fixture["delete_guards"]["last_profile"] = "Can delete the last profile"
    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["rust_user_profile_contracts"][
        "fixture_locks_response_constraints_and_guard_shape"
    ] is False
    assert summary["stop_line"]["rust_user_profile_contract_ready"] is False


def test_user_profile_contract_truth_rejects_route_family_broad_claim():
    module = _load_module()
    matrix = module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE)
    for row in matrix["contracts"]:
        if row["route_family"] == "/api/v1/user-profiles":
            row["parity_status"] = "all public route families migrated"
            row["cutover_ready"] = True
            break
    summary = _summary(module, public_route_family_fixture=matrix)

    assert summary["checks"]["route_family_boundary"][
        "matrix_records_user_profiles_as_rust_owned_without_python_rollback"
    ] is False
    assert summary["stop_line"]["route_family_boundary_ready"] is False


def test_user_profile_contract_truth_rejects_mounted_router():
    module = _load_module()
    python_main = (REPO_ROOT / "backend/app/main.py").read_text() + "\napp.include_router(user_profiles.router)\n"
    summary = _summary(module, python_main=python_main)

    assert summary["checks"]["python_user_profile_reference"][
        "python_main_unmounts_user_profile_router"
    ] is False
    assert summary["stop_line"]["python_user_profile_reference_ready"] is False


def test_user_profile_contract_truth_requires_docs_nonclaim_index():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    before_user_profile_section, heading, user_profile_section_and_after = verification.partition(
        "## User profile route-family retirement current evidence"
    )
    assert heading
    verification_without_user_profile_broad_nonclaim = (
        before_user_profile_section
        + heading
        + user_profile_section_and_after.replace(
            "does **not** prove broad public `/api` cutover",
            "proves broad public `/api` cutover",
            1,
        )
    )
    summary = _summary(
        module,
        verification_evidence=verification_without_user_profile_broad_nonclaim,
    )

    assert summary["checks"]["docs_index"][
        "verification_evidence_indexes_user_profile_retirement_nonclaim"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
