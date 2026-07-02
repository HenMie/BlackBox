from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_route_family_flip_gate_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_route_family_flip_gate_truth",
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
        "public_route_family_fixture": (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "db_migration_adr": (
            REPO_ROOT / "docs/backend-rust/db-migration-ownership-adr-20260517.md"
        ).read_text(),
        "runtime_job_queue_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_runtime_job_queue_contract_truth.py"
        ).read_text(),
        "runtime_scheduler_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
        ).read_text(),
        "route_owner_schema_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _fixture() -> dict:
    return json.loads(
        (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text()
    )


def _replace_in_section(content: str, heading: str, old: str, new: str) -> str:
    marker = f"{heading}\n"
    before, sep, after = content.partition(marker)
    assert sep, f"missing section heading: {heading}"
    next_heading = after.find("\n## ")
    if next_heading == -1:
        section = after
        tail = ""
    else:
        section = after[:next_heading]
        tail = after[next_heading:]
    updated = section.replace(old, new, 1)
    assert updated != section, f"missing section content to replace: {old}"
    return f"{before}{sep}{updated}{tail}"


def test_repo_route_family_flip_gate_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "fixture_flip_gates_ready": True,
        "gateway_default_truth_ready": True,
        "prerequisite_truth_sources_ready": True,
        "docs_index_ready": True,
        "route_family_flip_gate_truth_ready": True,
    }
    assert "every route-family row stays cutover_ready=false" in summary["conclusion"]
    assert summary["route_family_owner_transfer_current"] == {
        "route_family_owner_transfer_current_ready": False,
        "all_route_families_transfer_ready": False,
        "route_family_dependency_chain_ready": False,
        "route_family_rollback_ready": False,
        "route_family_nonclaims_preserved": False,
    }


def _route_family_owner_transfer_summary(
    *,
    family_overrides: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    route_families = {
        row["route_family"]: {
            "ready": True,
            "evidence_ref": "route-family/transfer.json",
        }
        for row in _fixture()["contracts"]
    }
    if family_overrides:
        for route_family, overrides in family_overrides.items():
            route_families[route_family].update(overrides)
    return {
        "route_families": route_families,
        "stop_line": stop_line
        or {
            "route_family_owner_transfer_ready": True,
            "public_route_family_matrix_ready": True,
            "route_family_flip_gate_ready": True,
            "route_owner_manifest_approval_ready": True,
            "runtime_scheduler_handoff_ready": True,
            "storage_artifact_handoff_ready": True,
            "shadow_review_approval_ready": True,
            "route_family_rollback_drill_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_route_family_owner_transfer_summary_can_satisfy_future_transfer_only():
    module = _load_module()
    summary = _summary(
        module,
        route_family_owner_transfer_summary=_route_family_owner_transfer_summary(),
    )

    assert summary["route_family_owner_transfer_current"] == {
        "route_family_owner_transfer_current_ready": True,
        "all_route_families_transfer_ready": True,
        "route_family_dependency_chain_ready": True,
        "route_family_rollback_ready": True,
        "route_family_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["route_family_flip_gate_truth_ready"] is True
    conclusion = summary["conclusion"].lower()
    assert "not route-family owner transfer" in conclusion
    assert "not" in conclusion and "python retirement" in conclusion


def test_route_family_owner_transfer_summary_rejects_missing_family_evidence():
    module = _load_module()
    summary = _summary(
        module,
        route_family_owner_transfer_summary=_route_family_owner_transfer_summary(
            family_overrides={
                "/api/v1/memory": {"ready": True, "evidence_ref": ""}
            },
        ),
    )

    assert summary["route_family_owner_transfer_current"][
        "all_route_families_transfer_ready"
    ] is False
    assert summary["route_family_owner_transfer_current"][
        "route_family_owner_transfer_current_ready"
    ] is False
    assert summary["stop_line"]["route_family_flip_gate_truth_ready"] is True


def test_route_family_owner_transfer_summary_rejects_missing_flip_gate_dependency():
    module = _load_module()
    summary = _summary(
        module,
        route_family_owner_transfer_summary=_route_family_owner_transfer_summary(
            stop_line={
                "route_family_owner_transfer_ready": True,
                "public_route_family_matrix_ready": True,
                "route_family_flip_gate_ready": False,
                "route_owner_manifest_approval_ready": True,
                "runtime_scheduler_handoff_ready": True,
                "storage_artifact_handoff_ready": True,
                "shadow_review_approval_ready": True,
                "route_family_rollback_drill_ready": True,
            },
        ),
    )

    assert summary["route_family_owner_transfer_current"][
        "route_family_dependency_chain_ready"
    ] is False
    assert summary["route_family_owner_transfer_current"][
        "route_family_owner_transfer_current_ready"
    ] is False
    assert summary["stop_line"]["route_family_flip_gate_truth_ready"] is True


def test_route_family_owner_transfer_summary_rejects_broad_api_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        route_family_owner_transfer_summary=_route_family_owner_transfer_summary(
            non_claims=["Route-family owner transfer proves broad public /api cutover."]
        ),
    )

    assert summary["route_family_owner_transfer_current"][
        "route_family_nonclaims_preserved"
    ] is False
    assert summary["route_family_owner_transfer_current"][
        "route_family_owner_transfer_current_ready"
    ] is False
    assert summary["stop_line"]["route_family_flip_gate_truth_ready"] is True


def test_cutover_ready_true_fails_g005_gate_audit():
    module = _load_module()
    fixture = _fixture()
    fixture["contracts"][0]["cutover_ready"] = True

    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

    assert summary["details"]["fixture_flip_gates"][
        "rows_exist_and_remain_not_cutover_ready"
    ] is False
    assert summary["stop_line"]["fixture_flip_gates_ready"] is False
    assert summary["stop_line"]["route_family_flip_gate_truth_ready"] is False


def test_missing_route_family_gate_fails_gate_audit():
    module = _load_module()
    fixture = _fixture()
    fixture["contracts"][0]["phase_gate"] = fixture["contracts"][0][
        "phase_gate"
    ].replace("G024 auth route-family retirement gate", "auth follow-up")

    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

    assert summary["details"]["fixture_flip_gates"][
        "all_rows_have_explicit_route_family_gate"
    ] is False
    assert summary["stop_line"]["route_family_flip_gate_truth_ready"] is False


def test_job_dependent_row_missing_runtime_boundary_fails_gate_audit():
    module = _load_module()
    fixture = _fixture()
    backup_trigger = next(
        row
        for row in fixture["contracts"]
        if row["route_family"] == "/api/v1/data backup trigger"
    )
    backup_trigger["phase_gate"] = backup_trigger["phase_gate"].replace(
        "Phase 2 runtime/scheduler plus ",
        "",
    )
    backup_trigger["phase_gate"] = backup_trigger["phase_gate"].replace(
        "backup-family runtime/storage completion",
        "backup-family completion",
    )
    backup_trigger["job_owner"] = backup_trigger["job_owner"].replace(
        "manual and cron backup producer entrypoints",
        "manual backup producer entrypoints",
    )
    backup_trigger["job_emitter_owner"] = backup_trigger["job_emitter_owner"].replace(
        "manual and cron backup producer entrypoints",
        "manual backup producer entrypoints",
    )
    backup_trigger["scheduler_owner"] = "n/a"
    backup_trigger["stop_line"] = backup_trigger["stop_line"].replace(
        ", scheduler transfer",
        "",
    )

    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

    assert summary["details"]["fixture_flip_gates"][
        "job_or_scheduler_rows_keep_runtime_boundary_language"
    ] is False
    assert summary["stop_line"]["route_family_flip_gate_truth_ready"] is False


def test_broad_api_default_flip_fails_g005_gate_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text().replace(
        "location /api/ {\n            proxy_pass http://${DEFAULT_API_UPSTREAM};",
        "location /api/ {\n            proxy_pass http://${RUST_API_UPSTREAM};",
        1,
    )

    summary = _summary(module, nginx_conf=nginx_conf)

    assert summary["details"]["gateway_default_truth"][
        "nginx_broad_api_uses_default_api_upstream_variable"
    ] is False
    assert summary["stop_line"]["gateway_default_truth_ready"] is False
    assert summary["stop_line"]["route_family_flip_gate_truth_ready"] is False


def test_verification_missing_route_family_owner_transfer_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    verification = _replace_in_section(
        verification,
        "## Route-family production flip gate truth audit",
        "does **not** prove route-family owner transfer",
        "does **not** prove follow-up work",
    )

    summary = _summary(module, verification_evidence=verification)

    assert summary["details"]["docs_index"][
        "verification_evidence_keeps_nonclaims_explicit"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["route_family_flip_gate_truth_ready"] is False
