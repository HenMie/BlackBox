from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_narrow_rollback_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_narrow_rollback_truth",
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
        "route_owner_switch_live_exercise": (
            REPO_ROOT / "docs/backend-rust/route-owner-switch-live-exercise-20260328.md"
        ).read_text(),
        "chat_message_stream_drill": (
            REPO_ROOT / "docs/backend-rust/chat-message-stream-rollback-drill-20260328.md"
        ).read_text(),
        "token_usage_drill": (
            REPO_ROOT / "docs/backend-rust/token-usage-rollback-drill-20260328.md"
        ).read_text(),
        "memory_writeback_drill": (
            REPO_ROOT / "docs/backend-rust/memory-writeback-rollback-drill-20260328.md"
        ).read_text(),
        "rollback_drill_plan": (
            REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
        ).read_text(),
        "control_plane_runbook": (
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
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


def test_repo_narrow_rollback_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "route_owner_switch_live_exercise_ready": True,
        "chat_message_stream_drill_ready": True,
        "token_usage_drill_ready": True,
        "memory_writeback_drill_ready": True,
        "rollback_drill_plan_ready": True,
        "control_plane_runbook_ready": True,
        "route_owner_approval_packet_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "narrow_rollback_truth_ready": True,
    }
    assert "narrow rollback/switch evidence is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["narrow_rollback_current"] == {
        "narrow_rollback_current_ready": False,
        "switch_live_evidence_ready": False,
        "chat_rollback_evidence_ready": False,
        "token_rollback_evidence_ready": False,
        "memory_writeback_rollback_evidence_ready": False,
        "narrow_rollback_dependency_chain_ready": False,
        "narrow_rollback_nonclaims_preserved": False,
    }


def _rollback_summary(
    *,
    switch_live_evidence: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "switch_live_evidence": switch_live_evidence
        or {
            "ready": True,
            "evidence_ref": "narrow-rollback/switch-live.json",
        },
        "chat_rollback_evidence": {
            "ready": True,
            "evidence_ref": "narrow-rollback/chat.json",
        },
        "token_rollback_evidence": {
            "ready": True,
            "evidence_ref": "narrow-rollback/token.json",
        },
        "memory_writeback_rollback_evidence": {
            "ready": True,
            "evidence_ref": "narrow-rollback/memory-writeback.json",
        },
        "stop_line": stop_line
        or {
            "narrow_rollback_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "broad_public_api_cutover_ready": False,
            "route_owner_rollback_signoff_approved": False,
            "storage_artifact_handoff_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims
        or [
            "not broad public `/api` cutover",
            "not approved route-owner / rollback-owner sign-off",
            "not storage/artifact ownership handoff",
            "not public SSE route ownership transfer",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
    }


def test_rollback_summary_can_satisfy_current_evidence_only():
    module = _load_module()
    summary = _summary(module, rollback_summary=_rollback_summary())

    assert summary["narrow_rollback_current"] == {
        "narrow_rollback_current_ready": True,
        "switch_live_evidence_ready": True,
        "chat_rollback_evidence_ready": True,
        "token_rollback_evidence_ready": True,
        "memory_writeback_rollback_evidence_ready": True,
        "narrow_rollback_dependency_chain_ready": True,
        "narrow_rollback_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is True


def test_rollback_summary_rejects_missing_switch_live_evidence():
    module = _load_module()
    summary = _summary(
        module,
        rollback_summary=_rollback_summary(
            switch_live_evidence={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["narrow_rollback_current"][
        "switch_live_evidence_ready"
    ] is False
    assert summary["narrow_rollback_current"][
        "narrow_rollback_current_ready"
    ] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is True


def test_rollback_summary_rejects_route_owner_signoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        rollback_summary=_rollback_summary(
            stop_line={
                "narrow_rollback_truth_ready": True,
                "storage_artifact_blocker_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "phase5_completion_truth_ready": True,
                "broad_public_api_cutover_ready": False,
                "route_owner_rollback_signoff_approved": True,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": False,
            },
        ),
    )

    assert summary["narrow_rollback_current"][
        "narrow_rollback_dependency_chain_ready"
    ] is False
    assert summary["narrow_rollback_current"][
        "narrow_rollback_current_ready"
    ] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is True


def test_rollback_summary_rejects_current_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        rollback_summary=_rollback_summary(
            non_claims=[
                "broad public `/api` cutover approved",
                "not approved route-owner / rollback-owner sign-off",
                "not storage/artifact ownership handoff",
                "not public SSE route ownership transfer",
                "not Phase 5 decommission",
                "not Python retirement",
            ],
        ),
    )

    assert summary["narrow_rollback_current"][
        "narrow_rollback_nonclaims_preserved"
    ] is False
    assert summary["narrow_rollback_current"][
        "narrow_rollback_current_ready"
    ] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is True


def test_switch_live_exercise_missing_draft_scaffold_stop_line_fails_audit():
    module = _load_module()
    switch_doc = (
        REPO_ROOT / "docs/backend-rust/route-owner-switch-live-exercise-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_switch_live_exercise=switch_doc.replace(
            "The scaffold remains a **draft narrow candidate-write scaffold** even though it\nhas now been exercised live.",
            "The scaffold is now approved for route transfer.",
        ),
    )

    assert summary["stop_line"]["route_owner_switch_live_exercise_ready"] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is False


def test_chat_drill_missing_storage_nonclaim_fails_audit():
    module = _load_module()
    drill = (
        REPO_ROOT / "docs/backend-rust/chat-message-stream-rollback-drill-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        chat_message_stream_drill=drill.replace(
            "- storage/artifact ownership transfer\n",
            "",
        ),
    )

    assert summary["stop_line"]["chat_message_stream_drill_ready"] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is False


def test_rollback_plan_missing_internal_only_stop_line_fails_audit():
    module = _load_module()
    plan = (REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md").read_text()
    summary = _summary(
        module,
        rollback_drill_plan=plan.replace(
            "Those recorded executions prove rollback without image rebuild for these\n  internal candidate lanes only; they do **not** prove broad public `/api`\n  cutover, storage/artifact ownership transfer, approved route-owner artifact\n  status, or Phase 5 Python retirement.",
            "These recorded executions prove the reviewed route families are ready for wider cutover.",
        ),
    )

    assert summary["stop_line"]["rollback_drill_plan_ready"] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is False


def test_readme_missing_narrow_rollback_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_narrow_rollback_truth.py`",
            "`removed_narrow_rollback_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is False


def test_phase5_missing_storage_blocker_decomposition_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The storage/artifact blocker now points back to executable compatibility,\n  cleanup-authority, media/image, export/restore, and approval-readiness audits\n  instead of a single prose-only handoff summary.",
            "The storage/artifact blocker stays summarized at a high level.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is False


def test_readme_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    start = readme.index("31. `audit_backend_rust_narrow_rollback_truth.py` now audits")
    end = readme.index("32. `audit_backend_rust_dry_run_readiness_truth.py` now audits")
    section = readme[start:end]
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            section,
            section.replace(
                "the executable storage/artifact blocker decomposition",
                "the blocker summary",
                1,
            ),
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is False


def test_verification_missing_phase5_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove Phase 5 decommission",
            "does **not** prove deployment state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is False


def test_verification_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "the executable storage/artifact blocker decomposition only.",
            "the blocker summary only.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["narrow_rollback_truth_ready"] is False
