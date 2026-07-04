from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_memory_rebuild_phase_c_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_memory_rebuild_phase_c_truth",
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
        "phase_c_blockers": (
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "job_semantics_adr": (
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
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


def test_repo_memory_rebuild_phase_c_truth_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"] == {
        "phase_c_blocker_doc_ready": True,
        "route_owner_packet_ready": True,
        "job_semantics_adr_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "memory_rebuild_phase_c_truth_ready": True,
    }
    assert "memory rebuild phase c truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["memory_rebuild_phase_c_current"] == {
        "memory_rebuild_phase_c_current_ready": False,
        "vectors_runtime_evidence_ready": False,
        "read_control_plane_evidence_ready": False,
        "table_fill_all_boundary_evidence_ready": False,
        "phase_c_dependency_chain_ready": False,
        "phase_c_nonclaims_preserved": False,
    }


def _phase_c_summary(
    *,
    vectors_runtime_evidence: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "vectors_runtime_evidence": vectors_runtime_evidence
        or {
            "ready": True,
            "evidence_ref": "memory-phase-c/vectors-runtime.json",
        },
        "read_control_plane_evidence": {
            "ready": True,
            "evidence_ref": "memory-phase-c/read-control-plane.json",
        },
        "table_fill_all_boundary_evidence": {
            "ready": True,
            "evidence_ref": "memory-phase-c/table-fill-all-boundary.json",
        },
        "stop_line": stop_line
        or {
            "memory_rebuild_phase_c_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "full_memory_rebuild_runtime_handoff_ready": False,
            "broad_public_memory_cutover_ready": False,
            "storage_artifact_handoff_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims
        or [
            "not full `memory_rebuild_runtime` domain handoff",
            "not full public `/api/v1/memory` route-family cutover",
            "not storage/artifact ownership handoff",
            "not Python retirement",
        ],
    }


def test_phase_c_summary_can_satisfy_current_evidence_only():
    module = _load_module()
    summary = _summary(module, phase_c_summary=_phase_c_summary())

    assert summary["memory_rebuild_phase_c_current"] == {
        "memory_rebuild_phase_c_current_ready": True,
        "vectors_runtime_evidence_ready": True,
        "read_control_plane_evidence_ready": True,
        "table_fill_all_boundary_evidence_ready": True,
        "phase_c_dependency_chain_ready": True,
        "phase_c_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is True


def test_phase_c_summary_rejects_missing_vectors_runtime_evidence():
    module = _load_module()
    summary = _summary(
        module,
        phase_c_summary=_phase_c_summary(
            vectors_runtime_evidence={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["memory_rebuild_phase_c_current"][
        "vectors_runtime_evidence_ready"
    ] is False
    assert summary["memory_rebuild_phase_c_current"][
        "memory_rebuild_phase_c_current_ready"
    ] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is True


def test_phase_c_summary_rejects_full_memory_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        phase_c_summary=_phase_c_summary(
            stop_line={
                "memory_rebuild_phase_c_truth_ready": True,
                "storage_artifact_blocker_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "phase5_completion_truth_ready": True,
                "full_memory_rebuild_runtime_handoff_ready": True,
                "broad_public_memory_cutover_ready": False,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": False,
            },
        ),
    )

    assert summary["memory_rebuild_phase_c_current"][
        "phase_c_dependency_chain_ready"
    ] is False
    assert summary["memory_rebuild_phase_c_current"][
        "memory_rebuild_phase_c_current_ready"
    ] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is True


def test_phase_c_summary_rejects_current_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        phase_c_summary=_phase_c_summary(
            non_claims=[
                "full `memory_rebuild_runtime` domain handoff complete",
                "not full public `/api/v1/memory` route-family cutover",
                "not storage/artifact ownership handoff",
                "not Python retirement",
            ],
        ),
    )

    assert summary["memory_rebuild_phase_c_current"][
        "phase_c_nonclaims_preserved"
    ] is False
    assert summary["memory_rebuild_phase_c_current"][
        "memory_rebuild_phase_c_current_ready"
    ] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is True


def test_phase_c_blocker_missing_vectors_only_nonclaim_fails_audit():
    module = _load_module()
    phase_c = (
        REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
    ).read_text()

    summary = module.build_summary(
        phase_c_blockers=phase_c.replace(
            "It does **not** claim full memory-domain migration,",
            "It now claims full memory-domain migration,",
        ),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase_c_blocker_doc_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False


def test_route_owner_packet_missing_vectors_only_scope_narrowing_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=packet.replace(
            "public route ownership remains excluded pending separate proof",
            "public route ownership is already approved for the landed Phase C slices.",
        ),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False


def test_job_adr_missing_excluded_scope_fails_audit():
    module = _load_module()
    job_adr = (REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md").read_text()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=job_adr.replace(
            "keep broader `memory_rebuild_runtime` scope excluded from the current sign-off",
            "approve broader `memory_rebuild_runtime` scope in the current sign-off",
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["job_semantics_adr_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False


def test_phase5_blocker_missing_runtime_memory_binding_fails_audit():
    module = _load_module()
    phase5 = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=phase5.replace(
            "bind memory rebuild, backup creation, backup/export/restore artifact execution, maintenance cleanup, table-fill/auto-fill, moments publish/AI-reply, diary generation, scheduler_owner, and worker_owner to Rust default evidence",
            "bind backup creation, backup/export/restore artifact execution, maintenance cleanup, table-fill/auto-fill, moments publish/AI-reply, diary generation, scheduler_owner, and worker_owner to Rust default evidence",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False


def test_phase5_blocker_missing_storage_blocker_decomposition_fails_audit():
    module = _load_module()
    phase5 = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=phase5.replace(
            "The storage/artifact blocker now points back to executable compatibility,\n  cleanup-authority, media/image, export/restore, and approval-readiness audits\n  instead of a single prose-only handoff summary.",
            "The storage/artifact blocker stays summarized at a high level.",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False


def test_readme_missing_phase_c_truth_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_memory_rebuild_phase_c_truth.py`",
            "`removed_memory_rebuild_phase_c_truth.py`",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False


def test_readme_missing_storage_blocker_decomposition_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "the executable storage/artifact blocker decomposition instead of drifting\n   back into either “full blocker” prose or full-domain handoff overclaim.",
            "the broad phase5 status note.",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False


def test_verification_missing_no_overclaim_stop_line_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove full public `/api/v1/memory` route-family cutover",
            "does **not** prove memory progress",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False


def test_verification_missing_storage_blocker_decomposition_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "still keeps\nthe vectors-only runtime cutover narrow across\n`route-owner-approval-packet-20260328.md`,\n`job-semantics-adr-template.md`, and\n`phase5-decommission-blockers-20260329.md` beneath the executable\nstorage/artifact blocker decomposition.",
            "still keeps the phase-c summary narrow within the verification map.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False


def test_verification_missing_explicit_phase_c_binding_sentence_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        phase_c_blockers=(
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        job_semantics_adr=(
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "the vectors-only runtime cutover narrow across\n`route-owner-approval-packet-20260328.md`,\n`job-semantics-adr-template.md`, and\n`phase5-decommission-blockers-20260329.md` beneath the executable\nstorage/artifact blocker decomposition.",
            "the phase-c summary narrow within the current verification note.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] is False
