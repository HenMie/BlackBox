from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_python_retirement_blocker_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_python_retirement_blocker_truth",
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
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "broad_public_api_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
        ).read_text(),
        "auth_retirement_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_auth_retirement_blocker_truth.py"
        ).read_text(),
        "runtime_scheduler_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
        ).read_text(),
        "storage_artifact_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
        ).read_text(),
        "approval_review_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_approval_review_blocker_truth.py"
        ).read_text(),
        "phase5_completion_readiness_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "phase5_completion_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_python_retirement_blocker_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase5_blockers_ready": True,
        "broad_public_api_blocker_audit_ready": True,
        "auth_retirement_blocker_audit_ready": True,
        "runtime_scheduler_blocker_audit_ready": True,
        "storage_artifact_blocker_audit_ready": True,
        "approval_review_blocker_audit_ready": True,
        "phase5_completion_readiness_audit_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "python_retirement_blocker_truth_ready": True,
    }
    assert summary["python_retirement_current"] == {
        "python_retirement_current_ready": False,
        "all_retirement_domains_ready": False,
        "retirement_dependency_chain_ready": False,
        "production_path_grep_ready": False,
        "python_retirement_nonclaims_preserved": False,
    }
    assert summary["storage_artifact_partial_progress"] == {
        "storage_artifact_partial_progress_ready": False,
        "restore_artifact_partial_prerequisites_ready": False,
        "storage_artifact_handoff_still_blocked": False,
        "phase5_storage_readiness_still_blocked": False,
        "python_retirement_still_blocked": False,
    }
    assert summary["phase5_current_partial_progress"] == {
        "phase5_current_partial_progress_ready": False,
        "phase5_completion_truth_ready": False,
        "phase5_completion_still_blocked": False,
        "phase_e_g_current_partial_progress_ready": False,
        "phase_e_g_gap_truth_ready": False,
        "remaining_flow_plan_current_partial_progress_ready": False,
        "remaining_flow_plan_truth_ready": False,
        "full_replacement_current_plan_partial_progress_ready": False,
        "full_replacement_current_plan_truth_ready": False,
        "broad_api_readiness_current_partial_progress_ready": False,
        "broad_api_readiness_gate_truth_ready": False,
        "phase_f_broad_cutover_still_blocked": False,
        "leader_only_f3_cutover_still_blocked": False,
        "storage_artifact_partial_progress_ready": False,
        "storage_artifact_handoff_still_blocked": False,
        "broad_public_api_cutover_still_blocked": False,
        "python_retirement_still_blocked": False,
        "safe_current_lane_still_bounded_prep": False,
        "remaining_flow_plan_still_approval_first_only": False,
        "phase_e_g_gap_closure_still_blocked": False,
    }
    assert "python-retirement blocker truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_phase5_completion_artifact_tracks_current_readiness_fields():
    module = _load_module()

    assert module.PHASE5_COMPLETION_READINESS_CURRENT_SUMMARY == (
        REPO_ROOT / ".omx/artifacts/phase5-completion-readiness-truth-audit/summary.json"
    )


def _python_retirement_summary(module, *, domain_overrides=None, non_claims=None):
    domains = {
        domain: {
            "ready": True,
            "evidence_ref": f"python-retirement/{idx}.json",
        }
        for idx, domain in enumerate(module.EXPECTED_RETIREMENT_DOMAINS)
    }
    if domain_overrides:
        for domain, override in domain_overrides.items():
            domains[domain].update(override)
    return {
        "retirement_domains": domains,
        "production_path_grep": {
            "ready": True,
            "evidence_ref": "python-retirement/production-path-grep.json",
        },
        "stop_line": {
            "phase5_completion_ready": True,
            "broad_public_api_cutover_ready": True,
            "runtime_scheduler_handoff_ready": True,
            "storage_artifact_handoff_ready": True,
            "approval_review_closure_ready": True,
            "python_retirement_ready": True,
            "post_retirement_rollback_ready": True,
            "rust_only_production_verification_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not authorize deleting historical Python docs or tests.",
            "It does not authorize removing offline migration history.",
        ],
    }


def _phase5_completion_summary():
    return {
        "phase5_completion_ready": False,
        "stop_line": {
            "phase5_completion_truth_ready": True,
        },
        "storage_artifact_partial_progress": {
            "storage_artifact_partial_progress_ready": True,
            "restore_artifact_partial_prerequisites_ready": True,
            "storage_artifact_handoff_still_blocked": True,
        },
        "phase_e_g_current_partial_progress": {
            "phase_e_g_current_partial_progress_ready": True,
            "phase_e_g_gap_truth_ready": True,
            "remaining_flow_plan_current_partial_progress_ready": True,
            "remaining_flow_plan_truth_ready": True,
            "full_replacement_current_plan_partial_progress_ready": True,
            "full_replacement_current_plan_truth_ready": True,
            "broad_api_readiness_current_partial_progress_ready": True,
            "broad_api_readiness_gate_truth_ready": True,
            "phase_f_broad_cutover_still_blocked": True,
            "leader_only_f3_cutover_still_blocked": True,
            "storage_artifact_partial_progress_ready": True,
            "storage_artifact_handoff_still_blocked": True,
            "broad_public_api_cutover_still_blocked": True,
            "python_retirement_still_blocked": True,
            "safe_current_lane_still_bounded_prep": True,
            "remaining_flow_plan_still_approval_first_only": True,
            "phase_e_g_gap_closure_still_blocked": True,
        },
        "readiness": {
            "broad_public_api_cutover_ready": True,
            "remaining_python_router_retirement_ready": True,
            "runtime_scheduler_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "python_retirement_ready": False,
        },
        "restore_storage_readiness_current": {
            "restore_storage_readiness_current_ready": True,
            "restore_external_storage_signoff_current_bound": True,
            "restore_manifest_storage_flip_current_bound": True,
            "storage_approval_current_bound": True,
            "external_storage_signoff_still_blocked": True,
            "route_owner_manifest_storage_flip_still_blocked": True,
            "storage_approval_verdict_still_blocked": True,
            "restore_storage_readiness_still_blocked": True,
            "storage_artifact_handoff_still_blocked": True,
            "python_retirement_still_blocked": True,
        },
    }


def test_python_retirement_summary_can_satisfy_current_retirement_only():
    module = _load_module()
    summary = _summary(
        module,
        python_retirement_summary=_python_retirement_summary(module),
    )

    assert summary["python_retirement_current"] == {
        "python_retirement_current_ready": True,
        "all_retirement_domains_ready": True,
        "retirement_dependency_chain_ready": True,
        "production_path_grep_ready": True,
        "python_retirement_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is True
    assert "completed retirement claims" in summary["conclusion"]


def test_storage_partial_progress_does_not_satisfy_python_retirement():
    module = _load_module()
    summary = _summary(
        module,
        phase5_completion_summary=_phase5_completion_summary(),
    )

    assert summary["storage_artifact_partial_progress"] == {
        "storage_artifact_partial_progress_ready": True,
        "restore_artifact_partial_prerequisites_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "phase5_storage_readiness_still_blocked": True,
        "python_retirement_still_blocked": True,
    }
    assert summary["restore_storage_readiness_current"] == {
        "restore_storage_readiness_current_ready": True,
        "restore_external_storage_signoff_current_bound": True,
        "restore_manifest_storage_flip_current_bound": True,
        "storage_approval_current_bound": True,
        "external_storage_signoff_still_blocked": True,
        "route_owner_manifest_storage_flip_still_blocked": True,
        "storage_approval_verdict_still_blocked": True,
        "restore_storage_readiness_still_blocked": True,
        "storage_artifact_handoff_still_blocked": True,
        "python_retirement_still_blocked": True,
    }
    assert summary["python_retirement_current"][
        "python_retirement_current_ready"
    ] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is True


def test_storage_partial_progress_rejects_retirement_ready_overclaim():
    module = _load_module()
    phase5_summary = _phase5_completion_summary()
    phase5_summary["readiness"]["python_retirement_ready"] = True

    summary = _summary(
        module,
        phase5_completion_summary=phase5_summary,
    )

    assert summary["storage_artifact_partial_progress"][
        "storage_artifact_partial_progress_ready"
    ] is True
    assert summary["storage_artifact_partial_progress"][
        "python_retirement_still_blocked"
    ] is False


def test_phase5_current_partial_progress_is_retirement_context_only():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The Python retirement blocker now also points back to executable",
            "The Python retirement blocker status is handled elsewhere",
            1,
        ),
        phase5_completion_summary=_phase5_completion_summary(),
    )

    assert summary["phase5_current_partial_progress"] == {
        "phase5_current_partial_progress_ready": True,
        "phase5_completion_truth_ready": True,
        "phase5_completion_still_blocked": True,
        "phase_e_g_current_partial_progress_ready": True,
        "phase_e_g_gap_truth_ready": True,
        "remaining_flow_plan_current_partial_progress_ready": True,
        "remaining_flow_plan_truth_ready": True,
        "full_replacement_current_plan_partial_progress_ready": True,
        "full_replacement_current_plan_truth_ready": True,
        "broad_api_readiness_current_partial_progress_ready": True,
        "broad_api_readiness_gate_truth_ready": True,
        "phase_f_broad_cutover_still_blocked": True,
        "leader_only_f3_cutover_still_blocked": True,
        "storage_artifact_partial_progress_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "broad_public_api_cutover_still_blocked": True,
        "python_retirement_still_blocked": True,
        "safe_current_lane_still_bounded_prep": True,
        "remaining_flow_plan_still_approval_first_only": True,
        "phase_e_g_gap_closure_still_blocked": True,
    }
    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_phase5_current_partial_progress_tracks_broad_cutover_as_historical_context():
    module = _load_module()
    phase5_summary = _phase5_completion_summary()
    phase5_summary["phase_e_g_current_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] = False

    summary = _summary(
        module,
        phase5_completion_summary=phase5_summary,
    )

    assert summary["phase5_current_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] is False
    assert summary["phase5_current_partial_progress"][
        "phase5_current_partial_progress_ready"
    ] is False


def test_phase5_current_partial_progress_rejects_f3_overclaim():
    module = _load_module()
    phase5_summary = _phase5_completion_summary()
    phase5_summary["phase_e_g_current_partial_progress"][
        "phase_f_broad_cutover_still_blocked"
    ] = False

    summary = _summary(
        module,
        phase5_completion_summary=phase5_summary,
    )

    assert summary["phase5_current_partial_progress"][
        "phase_f_broad_cutover_still_blocked"
    ] is False
    assert summary["phase5_current_partial_progress"][
        "phase5_current_partial_progress_ready"
    ] is False


def test_python_retirement_summary_rejects_missing_runtime_evidence():
    module = _load_module()
    summary = _summary(
        module,
        python_retirement_summary=_python_retirement_summary(
            module,
            domain_overrides={
                "python_taskiq_not_production_runtime": {"evidence_ref": ""},
            },
        ),
    )

    assert summary["python_retirement_current"][
        "all_retirement_domains_ready"
    ] is False
    assert summary["python_retirement_current"][
        "python_retirement_current_ready"
    ] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is True


def test_python_retirement_summary_rejects_nonclaim_overreach():
    module = _load_module()
    summary = _summary(
        module,
        python_retirement_summary=_python_retirement_summary(
            module,
            non_claims=["Python retirement deletes all historical Python tests."],
        ),
    )

    assert summary["python_retirement_current"][
        "python_retirement_nonclaims_preserved"
    ] is False
    assert summary["python_retirement_current"][
        "python_retirement_current_ready"
    ] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is True


def test_phase5_blocker_missing_python_retirement_top_level_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The Python retirement blocker now also points back to executable",
            "The Python retirement blocker status is handled elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_broad_public_api_blocker_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
    ).read_text()
    summary = _summary(
        module,
        broad_public_api_blocker_audit=audit.replace(
            "default public `/api` gateway surface now lands on Rust via DEFAULT_API_UPSTREAM",
            "default public `/api` gateway surface status is handled elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["broad_public_api_blocker_audit_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_auth_retirement_blocker_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_auth_retirement_blocker_truth.py"
    ).read_text()
    summary = _summary(
        module,
        auth_retirement_blocker_audit=audit.replace(
            "does **not** prove Python retirement",
            "does **not** prove later retirement handling",
            3,
        ),
    )

    assert summary["stop_line"]["auth_retirement_blocker_audit_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_phase5_completion_readiness_missing_python_retirement_ready_binding_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        phase5_completion_readiness_audit=audit.replace(
            'blocked_by.append("python_retirement_ready")',
            'blocked_by.append("later_retirement_ready")',
            1,
        ),
    )

    assert summary["stop_line"]["phase5_completion_readiness_audit_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_readme_missing_python_retirement_blocker_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_python_retirement_blocker_truth.py`",
            "`removed_python_retirement_blocker_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_readme_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The Python-retirement blocker truth audit is **not** broad public `/api`",
            "The Python-retirement blocker truth audit is **not** route expansion",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_verification_missing_python_retirement_blocker_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "python3 scripts/audit_backend_rust_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-blocker-truth-audit",
            "python3 scripts/removed_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-blocker-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_verification_missing_completed_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove completed Python retirement",
            "does **not** prove later retirement handling",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False
