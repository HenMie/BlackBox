from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_phase_e_batch_a_plan_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_batch_a_plan_truth",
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
        "phase_e_execution_board": (
            REPO_ROOT
            / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
        ).read_text(),
        "implementation_plan": (
            REPO_ROOT / "docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md"
        ).read_text(),
        "inventory_board": (
            REPO_ROOT / "docs/backend-rust/p5-storage-artifact-inventory-board-20260409.md"
        ).read_text(),
        "batch_a_appendix": (
            REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md"
        ).read_text(),
        "batch_a_command_board": (
            REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-evidence-command-board-20260409.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _phase_e_batch_a_current_summary(
    *,
    stop_line_overrides: dict | None = None,
    readme_nonclaims: bool = True,
    verification_nonclaims: bool = True,
    conclusion: str | None = None,
) -> dict:
    stop_line = {
        "phase_e_execution_board_ready": True,
        "implementation_plan_ready": True,
        "inventory_board_ready": True,
        "batch_a_appendix_ready": True,
        "batch_a_command_board_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "phase_e_batch_a_plan_truth_ready": True,
    }
    if stop_line_overrides:
        stop_line.update(stop_line_overrides)
    return {
        "checks": {
            "backend_rust_readme": {
                "keeps_phase_e_batch_a_nonclaims_explicit": readme_nonclaims,
            },
            "verification_evidence": {
                "keeps_phase_e_batch_a_verification_nonclaims_explicit": (
                    verification_nonclaims
                ),
            },
        },
        "stop_line": stop_line,
        "conclusion": conclusion
        or (
            "Phase E / Batch A plan truth is now explicit and executable across "
            "the implementation plan, inventory board, Batch A appendix, command "
            "board, README index, and verification map. The repo keeps this lane "
            "grounded as planning / evidence-prep truth only: per-artifact owner "
            "freeze, exports + backups first batch, real Rust write proof, Python "
            "stop-writing proof, rollback discoverability after real handoff, and "
            "external storage sign-off all remain future closure work rather than "
            "completed handoff."
        ),
    }


def test_repo_phase_e_batch_a_plan_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase_e_execution_board_ready": True,
        "implementation_plan_ready": True,
        "inventory_board_ready": True,
        "batch_a_appendix_ready": True,
        "batch_a_command_board_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "phase_e_batch_a_plan_truth_ready": True,
    }
    assert "phase e / batch a plan truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["phase_e_batch_a_current"] == {
        "phase_e_batch_a_current_summary_ready": False,
        "current_stop_line_ready": False,
        "current_source_gates_preserved": False,
        "current_nonclaims_preserved": False,
    }


def test_phase_e_batch_a_current_summary_is_evidence_only_not_base_stop_line():
    module = _load_module()
    plan = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        implementation_plan=plan.replace(
            "rollback_discoverability_after_real_handoff",
            "later_rollback_review",
            2,
        ),
        phase_e_batch_a_summary=_phase_e_batch_a_current_summary(),
    )

    assert summary["phase_e_batch_a_current"] == {
        "phase_e_batch_a_current_summary_ready": True,
        "current_stop_line_ready": True,
        "current_source_gates_preserved": True,
        "current_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["implementation_plan_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_phase_e_batch_a_current_summary_rejects_missing_source_gate():
    module = _load_module()
    summary = _summary(
        module,
        phase_e_batch_a_summary=_phase_e_batch_a_current_summary(
            stop_line_overrides={"batch_a_command_board_ready": False}
        ),
    )

    assert summary["phase_e_batch_a_current"]["current_source_gates_preserved"] is False
    assert summary["phase_e_batch_a_current"][
        "phase_e_batch_a_current_summary_ready"
    ] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is True


def test_phase_e_batch_a_current_summary_rejects_missing_nonclaim_gate():
    module = _load_module()
    summary = _summary(
        module,
        phase_e_batch_a_summary=_phase_e_batch_a_current_summary(
            verification_nonclaims=False,
        ),
    )

    assert summary["phase_e_batch_a_current"]["current_nonclaims_preserved"] is False
    assert summary["phase_e_batch_a_current"][
        "phase_e_batch_a_current_summary_ready"
    ] is False


def test_phase_e_batch_a_current_summary_rejects_overclaiming_conclusion():
    module = _load_module()
    summary = _summary(
        module,
        phase_e_batch_a_summary=_phase_e_batch_a_current_summary(
            conclusion="Phase E / Batch A storage handoff is complete.",
        ),
    )

    assert summary["phase_e_batch_a_current"]["current_nonclaims_preserved"] is False
    assert summary["phase_e_batch_a_current"][
        "phase_e_batch_a_current_summary_ready"
    ] is False


def test_implementation_plan_missing_five_primitives_fails_audit():
    module = _load_module()
    plan = (
        REPO_ROOT / "docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        implementation_plan=plan.replace(
            "rollback_discoverability_after_real_handoff",
            "later_rollback_review",
            2,
        ),
    )

    assert summary["stop_line"]["implementation_plan_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_phase_e_execution_board_missing_shipped_owner_nonclaim_fails_audit():
    module = _load_module()
    board = (
        REPO_ROOT
        / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
    ).read_text()
    summary = _summary(
        module,
        phase_e_execution_board=board.replace(
            "已有 internal/runtime + public trigger/download contract，POST shipped owner 已切，download/file-serving 已切到 Rust；storage/artifact owner 仍未切",
            "已有 export contract",
            1,
        ),
    )

    assert summary["stop_line"]["phase_e_execution_board_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_inventory_board_missing_cleanup_last_rule_fails_audit():
    module = _load_module()
    board = (
        REPO_ROOT / "docs/backend-rust/p5-storage-artifact-inventory-board-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        inventory_board=board.replace(
            "keep cleanup authority out of the first live owner flip attempt",
            "cleanup authority can move with the first live owner flip",
            1,
        ),
    )

    assert summary["stop_line"]["inventory_board_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_batch_a_appendix_missing_existing_evidence_boundary_fails_audit():
    module = _load_module()
    appendix = (
        REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        batch_a_appendix=appendix.replace(
            "does **not** prove export/backup write handoff",
            "records export/backup write handoff",
            1,
        ),
    )

    assert summary["stop_line"]["batch_a_appendix_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_command_board_missing_real_handoff_discoverability_requirement_fails_audit():
    module = _load_module()
    board = (
        REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-evidence-command-board-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        batch_a_command_board=board.replace(
            "rollback discoverability proof exists after real handoff",
            "rollback review can be added later",
            1,
        ),
    )

    assert summary["stop_line"]["batch_a_command_board_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_batch_a_appendix_missing_public_trigger_download_nonclaim_fails_audit():
    module = _load_module()
    appendix = (
        REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        batch_a_appendix=appendix.replace(
            "repo-side public Rust trigger + download contract exists for `POST /api/v1/data/export` and `GET /api/v1/data/export/{job_id}/download`, and shipped exact-match trigger + download ownership is now Rust while storage/artifact ownership still remains Python",
            "repo-side export contract exists",
            1,
        ),
    )

    assert summary["stop_line"]["batch_a_appendix_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_phase_e_execution_board_missing_separate_rollback_supplement_export_wording_fails_audit():
    module = _load_module()
    board = (
        REPO_ROOT
        / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
    ).read_text()
    summary = _summary(
        module,
        phase_e_execution_board=board.replace(
            "separate rollback-supplement Rust-produced export job/list/download 均返回 200",
            "Rust-produced export 的 job/list/download 均返回 200",
            1,
        ),
    )

    assert summary["stop_line"]["phase_e_execution_board_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_verification_missing_separate_rollback_supplement_export_wording_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    section_start = verification.index("## Phase E / Batch A plan truth audit")
    section_end = verification.index("## Prompt/model/provider internal-helper truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "separate rollback-supplement artifacts rather than the same artifacts as the local live proof bundles",
                "rollback supplements could be mistaken for the same local live proof bundles",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_batch_a_appendix_missing_artifact_worker_published_pair_stopline_fails_audit():
    module = _load_module()
    appendix = (
        REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        batch_a_appendix=appendix.replace(
            "truthful published baseline/rollback pair for `blackbox-rust-export-worker`",
            "published pair claim removed",
            1,
        ),
    )

    assert summary["stop_line"]["batch_a_appendix_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False



def test_command_board_missing_artifact_worker_published_pair_requirement_fails_audit():
    module = _load_module()
    board = (
        REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-evidence-command-board-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        batch_a_command_board=board.replace(
            "artifact_worker_published_baseline_rollback_target",
            "later_release_followup",
            1,
        ),
    )

    assert summary["stop_line"]["batch_a_command_board_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False



def test_readme_missing_phase_e_batch_a_published_pair_stopline_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now covers",
            "published pair language removed from",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False



def test_verification_missing_phase_e_batch_a_published_pair_stopline_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    section_start = verification.index("## Phase E / Batch A plan truth audit")
    section_end = verification.index("## Prompt/model/provider internal-helper truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now covers `blackbox-rust-export-worker`",
                "published pair language removed",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_readme_missing_phase_e_batch_a_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_phase_e_batch_a_plan_truth.py`",
            "`removed_phase_e_batch_a_plan_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_readme_missing_tracked_phase_e_execution_board_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    target = (
        "37ea. `audit_backend_rust_phase_e_batch_a_plan_truth.py` now audits\n"
        "   `phase-e-storage-artifact-handoff-execution-board-20260411.md`,\n"
    )
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            target,
            "37ea. `audit_backend_rust_phase_e_batch_a_plan_truth.py` now audits\n",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_verification_missing_phase_e_batch_a_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    section_start = verification.index("## Phase E / Batch A plan truth audit")
    section_end = verification.index("## Prompt/model/provider internal-helper truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "does **not** prove storage/artifact ownership handoff",
                "does **not** prove artifact progress",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False


def test_verification_missing_tracked_phase_e_execution_board_reference_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    section_start = verification.index("## Phase E / Batch A plan truth audit")
    section_end = verification.index("## Prompt/model/provider internal-helper truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "phase-e-storage-artifact-handoff-execution-board-20260411.md",
                "removed-phase-e-execution-board.md",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] is False
