from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_full_replacement_current_plan_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_full_replacement_current_plan_truth",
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
        "current_plan": (
            REPO_ROOT
            / ".omx/plans/backend-rust-full-replacement-remaining-rust-first-plan-20260604.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "phase_e_board": (
            REPO_ROOT
            / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
        ).read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "docker_entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "docker_compose": (REPO_ROOT / "docker-compose.yml").read_text(),
        "python_main": (REPO_ROOT / "backend/app/main.py").read_text(),
        "taskiq_broker": (REPO_ROOT / "backend/app/taskiq_broker.py").read_text(),
        "taskiq_scheduler": (REPO_ROOT / "backend/app/taskiq_scheduler.py").read_text(),
        "rust_cargo": (REPO_ROOT / "rust/Cargo.toml").read_text(),
        "rust_api_main": (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text(),
        "rust_api_app": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "broad_public_api_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
        ).read_text(),
        "broad_api_readiness_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_broad_api_readiness_gate_truth.py"
        ).read_text(),
        "phase5_completion_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "broad_api_readiness_summary": None,
        "phase5_completion_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _replace_in_section(markdown: str, heading: str, old: str, new: str) -> str:
    prefix, remainder = markdown.split(heading, 1)
    if old not in remainder:
        raise AssertionError(f"needle not found in section {heading!r}: {old!r}")
    return prefix + heading + remainder.replace(old, new, 1)


def test_repo_full_replacement_current_plan_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "current_plan_ready": True,
        "repo_truth_ready": True,
        "existing_audits_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "full_replacement_current_plan_truth_ready": True,
    }
    assert "bounded storage/artifact owner proof" in summary["conclusion"].lower()
    assert summary["full_replacement_current_plan"] == {
        "full_replacement_plan_current_evidence_ready": False,
        "phase0_truth_freeze_evidence_ready": False,
        "runtime_storage_route_prep_evidence_ready": False,
        "broad_api_stop_line_evidence_ready": False,
        "python_retirement_stop_line_evidence_ready": False,
        "full_replacement_plan_dependency_chain_ready": False,
        "full_replacement_plan_nonclaims_preserved": False,
    }
    assert summary["storage_artifact_partial_progress"] == {
        "storage_artifact_partial_progress_ready": False,
        "restore_artifact_partial_prerequisites_ready": False,
        "storage_artifact_handoff_still_blocked": False,
        "broad_public_api_cutover_still_blocked": False,
        "default_public_ingress_ready": False,
        "python_retirement_still_blocked": False,
    }
    assert summary["full_replacement_current_plan_partial_progress"] == {
        "full_replacement_current_plan_partial_progress_ready": False,
        "full_replacement_current_plan_truth_ready": True,
        "broad_api_readiness_current_partial_progress_ready": False,
        "broad_api_readiness_gate_truth_ready": False,
        "phase5_completion_truth_ready": False,
        "phase_e_g_current_partial_progress_ready": False,
        "phase_e_g_gap_truth_ready": False,
        "remaining_flow_plan_current_partial_progress_ready": False,
        "remaining_flow_plan_truth_ready": False,
        "storage_artifact_partial_progress_ready": False,
        "storage_artifact_handoff_still_blocked": False,
        "broad_public_api_cutover_still_blocked": False,
        "default_public_ingress_ready": False,
        "broad_api_cutover_still_blocked": False,
        "route_family_owner_transfer_still_blocked": False,
        "python_retirement_still_blocked": False,
        "safe_current_lane_still_bounded_prep": False,
        "remaining_flow_plan_still_approval_first_only": False,
        "phase_e_g_gap_closure_still_blocked": False,
        "phase_f_broad_cutover_ready": False,
        "leader_only_f3_cutover_allowed_now": False,
    }


def test_upstream_partial_progress_artifacts_track_blocker_fields():
    module = _load_module()

    assert module.PHASE5_COMPLETION_CURRENT_PARTIAL_PROGRESS_SUMMARY == (
        REPO_ROOT
        / ".omx/artifacts"
        / "phase5-completion-after-phase-e-g-blocker-fields-v3"
        / "summary.json"
    )
    assert module.BROAD_API_READINESS_CURRENT_PARTIAL_PROGRESS_SUMMARY == (
        REPO_ROOT
        / ".omx/artifacts"
        / "broad-api-readiness-after-broad-public-blocker-fields-v4"
        / "broad-api-readiness-gate-truth-summary.json"
    )


def _current_plan_summary(
    *,
    broad_api_stop_line_evidence: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "phase0_truth_freeze_evidence": {
            "ready": True,
            "evidence_ref": "full-replacement/phase0-truth-freeze.json",
        },
        "runtime_storage_route_prep_evidence": {
            "ready": True,
            "evidence_ref": "full-replacement/runtime-storage-route-prep.json",
        },
        "broad_api_stop_line_evidence": broad_api_stop_line_evidence
        or {
            "ready": True,
            "evidence_ref": "full-replacement/broad-api-stop-line.json",
        },
        "python_retirement_stop_line_evidence": {
            "ready": True,
            "evidence_ref": "full-replacement/python-retirement-stop-line.json",
        },
        "stop_line": stop_line
        or {
            "full_replacement_current_plan_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "broad_public_api_cutover_ready": True,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims
        or [
            "not broad public `/api` ingress is enough for Phase 5 completion",
            "not storage/artifact ownership handoff",
            "not runtime/scheduler handoff",
            "not route-family migration completion",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
    }


def _phase5_completion_summary():
    return {
        "stop_line": {
            "phase5_completion_truth_ready": True,
        },
        "phase_e_g_current_partial_progress": {
            "phase_e_g_current_partial_progress_ready": True,
            "phase_e_g_gap_truth_ready": True,
            "remaining_flow_plan_current_partial_progress_ready": True,
            "remaining_flow_plan_truth_ready": True,
            "full_replacement_current_plan_partial_progress_ready": True,
            "storage_artifact_partial_progress_ready": True,
            "storage_artifact_handoff_still_blocked": True,
            "broad_public_api_cutover_still_blocked": False,
            "python_retirement_still_blocked": True,
            "safe_current_lane_still_bounded_prep": True,
            "remaining_flow_plan_still_approval_first_only": True,
            "phase_e_g_gap_closure_still_blocked": True,
        },
        "storage_artifact_partial_progress": {
            "storage_artifact_partial_progress_ready": True,
            "restore_artifact_partial_prerequisites_ready": True,
            "storage_artifact_handoff_still_blocked": True,
        },
        "readiness": {
            "broad_public_api_cutover_ready": True,
            "storage_artifact_handoff_ready": False,
            "python_retirement_ready": False,
        },
    }


def _broad_api_readiness_summary():
    return {
        "stop_line": {
            "gateway_default_rust_ingress_nonclaim_ready": True,
            "broad_api_readiness_gate_truth_ready": True,
            "broad_api_cutover_ready": False,
            "route_family_owner_transfer_ready": False,
            "python_retirement_ready": False,
        },
        "broad_api_cutover_current": {
            "broad_api_cutover_current_ready": False,
            "gateway_default_cutover_ready": True,
            "all_route_families_owner_transfer_ready": False,
        },
        "broad_public_api_blocker_current_partial_progress": {
            "broad_public_api_blocker_current_partial_progress_ready": True,
            "broad_public_api_blocker_truth_ready": True,
            "p0_p3_status_current_partial_progress_ready": True,
            "p0_p3_status_truth_ready": True,
            "phase5_blocker_current_partial_progress_ready": True,
            "phase5_blocker_truth_ready": True,
            "phase5_completion_still_blocked": True,
            "storage_artifact_partial_progress_ready": True,
            "storage_artifact_handoff_still_blocked": True,
            "broad_public_api_cutover_still_blocked": True,
            "python_retirement_still_blocked": True,
            "safe_current_lane_still_bounded_prep": True,
            "remaining_flow_plan_still_approval_first_only": True,
            "phase_e_g_gap_closure_still_blocked": True,
            "broad_api_readiness_current_partial_progress_ready": True,
            "broad_api_readiness_gate_truth_ready": True,
            "phase_f_broad_cutover_still_blocked": False,
            "leader_only_f3_cutover_still_blocked": False,
        },
    }


def test_full_replacement_current_plan_partial_progress_is_bounded_context_only():
    module = _load_module()
    summary = _summary(
        module,
        broad_api_readiness_summary=_broad_api_readiness_summary(),
        phase5_completion_summary=_phase5_completion_summary(),
    )

    assert summary["full_replacement_current_plan_partial_progress"] == {
        "full_replacement_current_plan_partial_progress_ready": True,
        "full_replacement_current_plan_truth_ready": True,
        "broad_api_readiness_current_partial_progress_ready": True,
        "broad_api_readiness_gate_truth_ready": True,
        "phase5_completion_truth_ready": True,
        "phase_e_g_current_partial_progress_ready": True,
        "phase_e_g_gap_truth_ready": True,
        "remaining_flow_plan_current_partial_progress_ready": True,
        "remaining_flow_plan_truth_ready": True,
        "storage_artifact_partial_progress_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "broad_public_api_cutover_still_blocked": False,
        "default_public_ingress_ready": True,
        "broad_api_cutover_still_blocked": True,
        "route_family_owner_transfer_still_blocked": True,
        "python_retirement_still_blocked": True,
        "safe_current_lane_still_bounded_prep": True,
        "remaining_flow_plan_still_approval_first_only": True,
        "phase_e_g_gap_closure_still_blocked": True,
        "phase_f_broad_cutover_ready": True,
        "leader_only_f3_cutover_allowed_now": True,
    }
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is True


def test_current_plan_summary_can_satisfy_current_evidence_gate_only():
    module = _load_module()
    summary = _summary(module, current_plan_summary=_current_plan_summary())

    assert summary["full_replacement_current_plan"] == {
        "full_replacement_plan_current_evidence_ready": True,
        "phase0_truth_freeze_evidence_ready": True,
        "runtime_storage_route_prep_evidence_ready": True,
        "broad_api_stop_line_evidence_ready": True,
        "python_retirement_stop_line_evidence_ready": True,
        "full_replacement_plan_dependency_chain_ready": True,
        "full_replacement_plan_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is True


def test_storage_partial_progress_surfaces_without_broad_cutover_authorization():
    module = _load_module()
    summary = _summary(
        module,
        broad_api_readiness_summary=_broad_api_readiness_summary(),
        phase5_completion_summary=_phase5_completion_summary(),
    )

    assert summary["storage_artifact_partial_progress"] == {
        "storage_artifact_partial_progress_ready": True,
        "restore_artifact_partial_prerequisites_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "broad_public_api_cutover_still_blocked": False,
        "default_public_ingress_ready": True,
        "python_retirement_still_blocked": True,
    }
    assert "not phase 5 decommission" in summary["conclusion"].lower()
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is True


def test_storage_partial_progress_rejects_storage_handoff_overclaim():
    module = _load_module()
    phase5_summary = _phase5_completion_summary()
    phase5_summary["readiness"]["storage_artifact_handoff_ready"] = True
    summary = _summary(
        module,
        broad_api_readiness_summary=_broad_api_readiness_summary(),
        phase5_completion_summary=phase5_summary,
    )

    assert summary["storage_artifact_partial_progress"][
        "storage_artifact_partial_progress_ready"
    ] is True
    assert summary["full_replacement_current_plan_partial_progress"][
        "storage_artifact_handoff_still_blocked"
    ] is False
    assert summary["full_replacement_current_plan_partial_progress"][
        "full_replacement_current_plan_partial_progress_ready"
    ] is False


def test_broad_api_readiness_partial_progress_rejects_missing_ingress_ready():
    module = _load_module()
    readiness_summary = _broad_api_readiness_summary()
    readiness_summary["stop_line"]["gateway_default_rust_ingress_nonclaim_ready"] = False

    summary = _summary(
        module,
        broad_api_readiness_summary=readiness_summary,
        phase5_completion_summary=_phase5_completion_summary(),
    )

    assert summary["broad_api_readiness_current_partial_progress"][
        "default_public_ingress_ready"
    ] is False
    assert summary["broad_api_readiness_current_partial_progress"][
        "broad_api_readiness_current_partial_progress_ready"
    ] is False
    assert summary["full_replacement_current_plan_partial_progress"][
        "full_replacement_current_plan_partial_progress_ready"
    ] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is True


def test_broad_api_readiness_partial_progress_rejects_missing_route_family_blocker():
    module = _load_module()
    readiness_summary = _broad_api_readiness_summary()
    readiness_summary["stop_line"]["route_family_owner_transfer_ready"] = True
    readiness_summary["broad_api_cutover_current"][
        "all_route_families_owner_transfer_ready"
    ] = True

    summary = _summary(
        module,
        broad_api_readiness_summary=readiness_summary,
        phase5_completion_summary=_phase5_completion_summary(),
    )

    assert summary["broad_api_readiness_current_partial_progress"][
        "route_family_owner_transfer_still_blocked"
    ] is False
    assert summary["full_replacement_current_plan_partial_progress"][
        "full_replacement_current_plan_partial_progress_ready"
    ] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is True


def test_current_plan_summary_rejects_missing_broad_api_stop_evidence():
    module = _load_module()
    summary = _summary(
        module,
        current_plan_summary=_current_plan_summary(
            broad_api_stop_line_evidence={"ready": True, "evidence_ref": ""}
        ),
    )

    assert (
        summary["full_replacement_current_plan"][
            "broad_api_stop_line_evidence_ready"
        ]
        is False
    )
    assert (
        summary["full_replacement_current_plan"][
            "full_replacement_plan_current_evidence_ready"
        ]
        is False
    )
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is True


def test_current_plan_summary_rejects_premature_python_retirement_dependency():
    module = _load_module()
    summary = _summary(
        module,
        current_plan_summary=_current_plan_summary(
            stop_line={
                "full_replacement_current_plan_truth_ready": True,
                "public_route_family_matrix_truth_ready": True,
                "storage_artifact_blocker_truth_ready": True,
                "phase5_completion_truth_ready": True,
                "broad_public_api_cutover_ready": True,
                "python_retirement_ready": True,
            },
        ),
    )

    assert (
        summary["full_replacement_current_plan"][
            "full_replacement_plan_dependency_chain_ready"
        ]
        is False
    )
    assert (
        summary["full_replacement_current_plan"][
            "full_replacement_plan_current_evidence_ready"
        ]
        is False
    )
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is True


def test_current_plan_summary_rejects_python_retirement_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        current_plan_summary=_current_plan_summary(
            non_claims=[
                "Current plan evidence proves Python retirement.",
                "not broad public `/api` ingress is enough for Phase 5 completion",
                "not storage/artifact ownership handoff",
                "not runtime/scheduler handoff",
                "not route-family migration completion",
                "not Phase 5 decommission",
            ],
        ),
    )

    assert (
        summary["full_replacement_current_plan"][
            "full_replacement_plan_nonclaims_preserved"
        ]
        is False
    )
    assert (
        summary["full_replacement_current_plan"][
            "full_replacement_plan_current_evidence_ready"
        ]
        is False
    )
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is True


def test_current_plan_missing_rust_default_noncompletion_stop_line_fails_audit():
    module = _load_module()
    plan = (
        REPO_ROOT
        / ".omx/plans/backend-rust-full-replacement-remaining-rust-first-plan-20260604.md"
    ).read_text()
    summary = _summary(
        module,
        current_plan=plan.replace(
            "storage/runtime handoff, or Python retirement",
            "storage/runtime handoff",
            1,
        ),
    )

    assert summary["stop_line"]["current_plan_ready"] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is False


def test_current_plan_missing_python_taskiq_evidence_fails_audit():
    module = _load_module()
    plan = (
        REPO_ROOT
        / ".omx/plans/backend-rust-full-replacement-remaining-rust-first-plan-20260604.md"
    ).read_text()
    summary = _summary(
        module,
        current_plan=plan.replace(
            "Python TaskIQ files remain rollback/reference and historical evidence only",
            "Python TaskIQ files are retired production evidence",
            1,
        ),
    )

    assert summary["stop_line"]["current_plan_ready"] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is False


def test_broad_public_api_audit_missing_rust_default_owner_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
    ).read_text()
    summary = _summary(
        module,
        broad_public_api_audit=audit.replace(
            '"current_default_public_api_owner": "Rust via DEFAULT_API_UPSTREAM"',
            '"current_default_public_api_owner": "Python via DEFAULT_API_UPSTREAM"',
            1,
        ),
    )

    assert summary["stop_line"]["existing_audits_ready"] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is False


def test_gateway_default_api_upstream_flip_fails_audit():
    module = _load_module()
    nginx = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx.replace(
            "env DEFAULT_API_UPSTREAM;",
            "env REMOVED_DEFAULT_API_UPSTREAM;",
            1,
        ),
    )

    assert summary["stop_line"]["repo_truth_ready"] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is False


def test_compose_missing_python_scheduler_fails_audit():
    module = _load_module()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    summary = _summary(
        module,
        docker_compose=compose.replace(
            "  blackbox-scheduler:\n", "  removed-scheduler:\n", 1
        ),
    )

    assert summary["stop_line"]["repo_truth_ready"] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is False


def test_rust_app_default_write_owner_flip_fails_audit():
    module = _load_module()
    app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        rust_api_app=app.replace('write_owner: "python"', 'write_owner: "rust"', 1),
    )

    assert summary["stop_line"]["repo_truth_ready"] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is False


def test_existing_broad_api_readiness_matrix_missing_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
    ).read_text()
    summary = _summary(
        module,
        broad_public_api_audit=audit.replace(
            '"phase_f_broad_cutover_ready": True',
            '"phase_f_broad_cutover_ready": False',
            1,
        ),
    )

    assert summary["stop_line"]["existing_audits_ready"] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is False


def test_readme_missing_current_plan_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=_replace_in_section(
            readme,
            "## Current execution addendum",
            "39a. `audit_backend_rust_full_replacement_current_plan_truth.py` now audits",
            "39a. `removed_full_replacement_current_plan_truth.py` now audits",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is False


def test_verification_missing_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## Full replacement current-plan truth audit",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove runtime state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["full_replacement_current_plan_truth_ready"] is False
