from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_phase_a_signoff_scaffolds.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_a_signoff_scaffolds",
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
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "shadow_packet": (
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        "job_semantics_adr": (
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        "storage_migration_adr": (
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase_a_signoff_scaffolds_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"] == {
        "route_owner_packet_ready": True,
        "shadow_packet_ready": True,
        "job_semantics_adr_ready": True,
        "storage_migration_adr_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "phase_a_signoff_scaffolds_ready": True,
    }
    assert "phase a sign-off scaffolds are now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["phase_a_signoff_current"] == {
        "phase_a_signoff_current_ready": False,
        "route_owner_signoff_ready": False,
        "job_semantics_signoff_ready": False,
        "storage_migration_signoff_ready": False,
        "shadow_review_signoff_ready": False,
        "phase_a_signoff_dependency_chain_ready": False,
        "phase_a_signoff_nonclaims_preserved": False,
    }


def _phase_a_signoff_summary(
    *,
    route_owner_signoff: dict | None = None,
    job_semantics_signoff: dict | None = None,
    storage_migration_signoff: dict | None = None,
    shadow_review_signoff: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    signoff = {
        "ready": True,
        "approver": "external-reviewer",
        "verdict": "approved",
        "evidence_ref": "phase-a/signoff.json",
    }
    return {
        "route_owner_signoff": route_owner_signoff or dict(signoff),
        "job_semantics_signoff": job_semantics_signoff or dict(signoff),
        "storage_migration_signoff": storage_migration_signoff or dict(signoff),
        "shadow_review_signoff": shadow_review_signoff or dict(signoff),
        "stop_line": stop_line
        or {
            "phase_a_scaffolds_ready": True,
            "route_owner_packet_ready": True,
            "shadow_packet_ready": True,
            "job_semantics_adr_ready": True,
            "storage_migration_adr_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove live shadow enablement.",
            "It does not prove broad public /api cutover.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_phase_a_signoff_summary_can_satisfy_signoff_only():
    module = _load_module()
    summary = _summary(
        module,
        phase_a_signoff_summary=_phase_a_signoff_summary(),
    )

    assert summary["phase_a_signoff_current"] == {
        "phase_a_signoff_current_ready": True,
        "route_owner_signoff_ready": True,
        "job_semantics_signoff_ready": True,
        "storage_migration_signoff_ready": True,
        "shadow_review_signoff_ready": True,
        "phase_a_signoff_dependency_chain_ready": True,
        "phase_a_signoff_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is True


def test_phase_a_signoff_summary_rejects_missing_job_approver():
    module = _load_module()
    summary = _summary(
        module,
        phase_a_signoff_summary=_phase_a_signoff_summary(
            job_semantics_signoff={
                "ready": True,
                "approver": "",
                "verdict": "approved",
                "evidence_ref": "phase-a/job-signoff.json",
            },
        ),
    )

    assert summary["phase_a_signoff_current"]["job_semantics_signoff_ready"] is False
    assert summary["phase_a_signoff_current"]["phase_a_signoff_current_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is True


def test_phase_a_signoff_summary_rejects_missing_storage_dependency():
    module = _load_module()
    summary = _summary(
        module,
        phase_a_signoff_summary=_phase_a_signoff_summary(
            stop_line={
                "phase_a_scaffolds_ready": True,
                "route_owner_packet_ready": True,
                "shadow_packet_ready": True,
                "job_semantics_adr_ready": True,
                "storage_migration_adr_ready": False,
            },
        ),
    )

    assert summary["phase_a_signoff_current"][
        "phase_a_signoff_dependency_chain_ready"
    ] is False
    assert summary["phase_a_signoff_current"]["phase_a_signoff_current_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is True


def test_phase_a_signoff_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        phase_a_signoff_summary=_phase_a_signoff_summary(
            non_claims=["Phase A signoff proves Python retirement."],
        ),
    )

    assert summary["phase_a_signoff_current"][
        "phase_a_signoff_nonclaims_preserved"
    ] is False
    assert summary["phase_a_signoff_current"]["phase_a_signoff_current_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is True


def test_shadow_packet_missing_review_metadata_row_fails_audit():
    module = _load_module()
    shadow_packet = (
        REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=shadow_packet.replace(
            "| First live shadow sample-set review |",
            "| Removed live shadow sample-set review |",
        ),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["shadow_packet_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_job_adr_missing_scope_exclusion_fails_audit():
    module = _load_module()
    job_adr = (REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=job_adr.replace(
            "keep broader `memory_rebuild_runtime` scope excluded",
            "allow broader `memory_rebuild_runtime` scope now",
        ),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["job_semantics_adr_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_storage_adr_missing_pending_cleaner_handoff_stop_line_fails_audit():
    module = _load_module()
    storage_adr = (
        REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=storage_adr.replace(
            "cleaner-handoff / approver sign-off evidence still remain\n  pending",
            "artifact handoff is ready now",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_storage_adr_missing_cleanup_authority_stop_line_capture_fails_audit():
    module = _load_module()
    storage_adr = (
        REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=storage_adr.replace(
            "cleanup-authority stop-line confirmation",
            "remaining storage notes",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_storage_adr_missing_live_cleanup_evidence_reference_fails_audit():
    module = _load_module()
    storage_adr = (
        REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=storage_adr.replace(
            "current present-state Python-owned cleanup stop line",
            "current cleanup status",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_route_owner_packet_missing_live_cleanup_evidence_bundle_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "`cleanup-authority-live-field-evidence-20260407.md`, ",
            "",
            1,
        ),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_route_owner_packet_missing_storage_cleanup_pending_action_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "keeps the ADR pending until cleaner-handoff proof exists",
            "marks the ADR ready for sign-off now",
            1,
        ),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_route_owner_packet_missing_tmp_compose_scope_on_storage_row_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "from the current `blackbox-rust-drill` tmp compose stack, ",
            "",
            1,
        ),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_route_owner_packet_missing_degraded_sibling_truth_on_storage_row_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "the same stack had degraded postgres/api siblings during that cleanup probe, ",
            "",
            1,
        ),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_route_owner_packet_missing_repair_followup_truth_on_storage_row_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "and a later same-stack repair attempt now records healthy postgres/api recovery for that tmp stack as operational context only, ",
            "",
            1,
        ),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_route_owner_packet_missing_fresh_refresh_truth_on_storage_row_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "A fresh refresh now records postgres/api both healthy at probe time while postgres logs still retain the historical initdb line and the current API tail no longer shows socket.gaierror; ",
            "",
            1,
        ),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_route_owner_packet_missing_storage_visibility_truth_on_storage_row_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "the refreshed live remount evidence also records the current Python storage-visible services and the Rust services all bind-mounting `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in `docker inspect`.",
            "storage visibility details removed.",
            1,
        ),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_verification_evidence_missing_no_overclaim_stop_line_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove external approver sign-off",
            "does prove external approval",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_readme_missing_storage_cleanup_followup_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "cleanup-authority live field evidence, both cleanup-authority audits",
            "cleanup summary",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_readme_missing_tmp_compose_scope_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`blackbox-rust-drill` tmp compose-stack scope",
            "removed tmp scope",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_readme_missing_fresh_refresh_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "the fresh healthy-at-probe refresh, the current\n   shared-storage visibility evidence, and the still-pending\n   cleaner-handoff gating",
            "the still-pending cleaner-handoff gating",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_readme_missing_storage_visibility_split_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "shared-storage visibility evidence",
            "storage visibility detail removed",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_verification_missing_storage_cleanup_followup_reference_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "cleanup-authority live field evidence",
            "cleanup evidence",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_verification_missing_tmp_compose_scope_reference_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "`blackbox-rust-drill` tmp compose-stack scope",
            "removed tmp scope",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_verification_missing_repair_followup_reference_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "later repaired live boot/repair context",
            "later runtime context",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_verification_missing_fresh_refresh_reference_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "the fresh healthy-at-\nprobe refresh, the current shared-storage visibility evidence, both\ncleanup-authority audits, and the still-pending cleaner-handoff gating,",
            "both cleanup-authority audits, and the still-pending cleaner-handoff gating,",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False


def test_verification_missing_storage_visibility_split_reference_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        shadow_packet=(
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "the current shared-storage visibility evidence, both\ncleanup-authority audits, and the still-pending cleaner-handoff gating,",
            "both cleanup-authority audits, and the still-pending cleaner-handoff gating,",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_a_signoff_scaffolds_ready"] is False
