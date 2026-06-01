from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_broad_api_readiness_gate_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_broad_api_readiness_gate_truth",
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
        "db_ownership_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_db_migration_ownership_truth.py"
        ).read_text(),
        "runtime_scheduler_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
        ).read_text(),
        "route_owner_schema_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py"
        ).read_text(),
        "route_family_flip_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_route_family_flip_gate_truth.py"
        ).read_text(),
        "storage_split_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_split_gate_truth.py"
        ).read_text(),
        "observability_security_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_observability_security_gate_truth.py"
        ).read_text(),
        "broad_api_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
        ).read_text(),
        "public_route_family_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_public_route_family_matrix_truth.py"
        ).read_text(),
        "public_route_family_fixture": module._read_json(
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_broad_api_readiness_gate_truth_is_ready_but_not_cutover():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase1_6_prerequisite_truth_ready": True,
        "route_family_rows_machine_pass_with_rollback_evidence": True,
        "gateway_default_still_python_ready": True,
        "docs_index_ready": True,
        "broad_api_readiness_gate_truth_ready": True,
        "broad_api_cutover_ready": False,
        "route_family_owner_transfer_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["row_summary"]["cutover_ready_true_rows"] == []
    assert summary["row_summary"]["rows_missing_rollback"] == []
    assert summary["broad_api_cutover_current"] == {
        "broad_api_cutover_current_ready": False,
        "all_route_families_owner_transfer_ready": False,
        "gateway_default_cutover_ready": False,
        "cutover_dependency_chain_ready": False,
        "broad_api_cutover_nonclaims_preserved": False,
    }
    assert "readiness gate proof only" in summary["conclusion"]


def _broad_api_cutover_summary(module, *, route_overrides=None, non_claims=None):
    fixture = module._read_json(
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
    )
    route_families = {
        row["route_family"]: {
            "owner_transfer_ready": True,
            "cutover_ready": True,
            "evidence_ref": f"broad-api-cutover/{idx}.json",
        }
        for idx, row in enumerate(fixture["contracts"])
    }
    if route_overrides:
        for route_family, override in route_overrides.items():
            route_families[route_family].update(override)
    return {
        "route_families": route_families,
        "gateway_default_cutover": {
            "default_api_upstream_flipped_to_rust": True,
            "evidence_ref": "gateway/default-api-upstream-cutover.json",
        },
        "stop_line": {
            "broad_api_cutover_ready": True,
            "route_family_owner_transfer_ready": True,
            "storage_artifact_handoff_ready": True,
            "runtime_scheduler_handoff_ready": True,
            "production_security_signoff_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove Python retirement.",
        ],
    }


def test_broad_api_cutover_summary_can_satisfy_current_cutover_only():
    module = _load_module()
    summary = _summary(
        module,
        broad_api_cutover_summary=_broad_api_cutover_summary(module),
    )

    assert summary["broad_api_cutover_current"] == {
        "broad_api_cutover_current_ready": True,
        "all_route_families_owner_transfer_ready": True,
        "gateway_default_cutover_ready": True,
        "cutover_dependency_chain_ready": True,
        "broad_api_cutover_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["broad_api_cutover_ready"] is False
    assert summary["stop_line"]["route_family_owner_transfer_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False
    assert summary["stop_line"]["broad_api_readiness_gate_truth_ready"] is True


def test_broad_api_cutover_summary_rejects_missing_route_family_evidence():
    module = _load_module()
    summary = _summary(
        module,
        broad_api_cutover_summary=_broad_api_cutover_summary(
            module,
            route_overrides={
                "/api/v1/media": {"evidence_ref": ""},
            },
        ),
    )

    assert summary["broad_api_cutover_current"][
        "all_route_families_owner_transfer_ready"
    ] is False
    assert summary["broad_api_cutover_current"][
        "broad_api_cutover_current_ready"
    ] is False
    assert summary["stop_line"]["broad_api_cutover_ready"] is False


def test_broad_api_cutover_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        broad_api_cutover_summary=_broad_api_cutover_summary(
            module,
            non_claims=["Broad API cutover proves Python retirement."],
        ),
    )

    assert summary["broad_api_cutover_current"][
        "broad_api_cutover_nonclaims_preserved"
    ] is False
    assert summary["broad_api_cutover_current"][
        "broad_api_cutover_current_ready"
    ] is False
    assert summary["stop_line"]["python_retirement_ready"] is False


def test_route_family_cutover_ready_claim_fails_broad_api_readiness_gate():
    module = _load_module()
    fixture = copy.deepcopy(
        module._read_json(
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        )
    )
    fixture["contracts"][0]["cutover_ready"] = True

    summary = _summary(module, public_route_family_fixture=fixture)

    assert summary["row_summary"]["cutover_ready_true_rows"] == ["/api/v1/auth"]
    assert (
        summary["stop_line"]["route_family_rows_machine_pass_with_rollback_evidence"]
        is False
    )
    assert summary["stop_line"]["broad_api_readiness_gate_truth_ready"] is False


def test_gateway_broad_api_default_flip_fails_broad_api_readiness_gate():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()

    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location /api/ {\n"
            "            proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "        location /api/ {\n"
            "            proxy_pass http://${RUST_API_UPSTREAM};",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_default_still_python_ready"] is False
    assert summary["stop_line"]["broad_api_readiness_gate_truth_ready"] is False


def test_missing_docs_index_fails_broad_api_readiness_gate():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    before, heading, section_and_after = verification.partition(
        "## Broad API readiness gate truth audit"
    )
    assert heading

    summary = _summary(
        module,
        verification_evidence=(
            before
            + heading
            + section_and_after.replace(
                "does **not** prove broad public `/api` cutover",
                "proves broad public `/api` cutover",
                1,
            )
        ),
    )

    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["broad_api_readiness_gate_truth_ready"] is False
