from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_phase_d_backup_export_restore_runtime_prep_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_d_backup_export_restore_runtime_prep_truth",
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
        "backup_router": (REPO_ROOT / "backend/app/routers/backup.py").read_text(),
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "backup_restore": (
            REPO_ROOT / "backend/app/services/backup_restore.py"
        ).read_text(),
        "backup_catalog": (
            REPO_ROOT / "backend/app/services/backup_catalog.py"
        ).read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "runtime_domain_ownership": (
            REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
        ).read_text(),
        "phase_d_prep_doc": (
            REPO_ROOT
            / "docs/backend-rust/phase-d-backup-export-restore-runtime-prep-20260411.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase_d_backup_export_restore_runtime_prep_truth_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["candidate_ordering"] == [
        "export_execution_runtime",
        "restore_execution_runtime",
        "import_closeout_hardening_only",
        "backup_creation_runtime_manual_and_cron_producer_transfer",
    ]
    assert summary["landed_rust_slice"] == "backup_restore_vector_rebuild_followup"
    assert summary["stop_line"] == {
        "sources_ready": True,
        "doc_ready": True,
        "phase_d_backup_export_restore_runtime_prep_truth_ready": True,
    }
    assert "export remains the first truthful d2 runtime candidate" in summary[
        "conclusion"
    ].lower()
    assert summary["phase_d_backup_export_restore_current"] == {
        "phase_d_backup_export_restore_current_ready": False,
        "export_runtime_evidence_ready": False,
        "restore_runtime_evidence_ready": False,
        "backup_creation_transfer_evidence_ready": False,
        "import_closeout_boundary_evidence_ready": False,
        "backup_export_restore_dependency_chain_ready": False,
        "backup_export_restore_nonclaims_preserved": False,
    }


def _runtime_summary(
    *,
    export_runtime_evidence: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "export_runtime_evidence": export_runtime_evidence
        or {
            "ready": True,
            "evidence_ref": "phase-d-data-runtime/export.json",
        },
        "restore_runtime_evidence": {
            "ready": True,
            "evidence_ref": "phase-d-data-runtime/restore.json",
        },
        "backup_creation_transfer_evidence": {
            "ready": True,
            "evidence_ref": "phase-d-data-runtime/backup-creation.json",
        },
        "import_closeout_boundary_evidence": {
            "ready": True,
            "evidence_ref": "phase-d-data-runtime/import-boundary.json",
        },
        "stop_line": stop_line
        or {
            "phase_d_backup_export_restore_runtime_prep_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "backup_export_restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "public_data_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims
        or [
            "not backup/export/restore runtime ownership handoff",
            "not archive/storage ownership handoff",
            "not public `/api/v1/data` cutover",
            "not global backup storage/artifact owner flip",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
    }


def test_runtime_summary_can_satisfy_current_evidence_only():
    module = _load_module()
    summary = _summary(module, runtime_summary=_runtime_summary())

    assert summary["phase_d_backup_export_restore_current"] == {
        "phase_d_backup_export_restore_current_ready": True,
        "export_runtime_evidence_ready": True,
        "restore_runtime_evidence_ready": True,
        "backup_creation_transfer_evidence_ready": True,
        "import_closeout_boundary_evidence_ready": True,
        "backup_export_restore_dependency_chain_ready": True,
        "backup_export_restore_nonclaims_preserved": True,
    }
    assert summary["stop_line"][
        "phase_d_backup_export_restore_runtime_prep_truth_ready"
    ] is True


def test_runtime_summary_accepts_partial_export_current_without_handoff_claim():
    module = _load_module()
    summary = _summary(
        module,
        runtime_summary={
            "export_runtime_evidence": {
                "ready": True,
                "evidence_ref": "phase-e-local-artifact-worker-live-export/summary.json;phase-e-local-rollback-discoverability-export/summary-live.json",
            },
            "restore_runtime_evidence": {
                "ready": False,
                "evidence_ref": "",
            },
            "backup_creation_transfer_evidence": {
                "ready": False,
                "evidence_ref": "",
            },
            "import_closeout_boundary_evidence": {
                "ready": False,
                "evidence_ref": "",
            },
            "stop_line": {
                "phase_d_backup_export_restore_runtime_prep_truth_ready": True,
                "storage_artifact_blocker_truth_ready": True,
                "phase5_completion_truth_ready": True,
                "backup_export_restore_runtime_handoff_ready": False,
                "storage_artifact_handoff_ready": False,
                "public_data_cutover_ready": False,
                "python_retirement_ready": False,
            },
            "non_claims": [
                "not backup/export/restore runtime ownership handoff",
                "not archive/storage ownership handoff",
                "not public `/api/v1/data` cutover",
                "not global backup storage/artifact owner flip",
                "not Phase 5 decommission",
                "not Python retirement",
            ],
        },
    )

    assert summary["phase_d_backup_export_restore_current"] == {
        "phase_d_backup_export_restore_current_ready": False,
        "export_runtime_evidence_ready": True,
        "restore_runtime_evidence_ready": False,
        "backup_creation_transfer_evidence_ready": False,
        "import_closeout_boundary_evidence_ready": False,
        "backup_export_restore_dependency_chain_ready": True,
        "backup_export_restore_nonclaims_preserved": True,
    }
    assert summary["stop_line"][
        "phase_d_backup_export_restore_runtime_prep_truth_ready"
    ] is True

def test_runtime_summary_rejects_missing_export_runtime_evidence():
    module = _load_module()
    summary = _summary(
        module,
        runtime_summary=_runtime_summary(
            export_runtime_evidence={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["phase_d_backup_export_restore_current"][
        "export_runtime_evidence_ready"
    ] is False
    assert summary["phase_d_backup_export_restore_current"][
        "phase_d_backup_export_restore_current_ready"
    ] is False
    assert summary["stop_line"][
        "phase_d_backup_export_restore_runtime_prep_truth_ready"
    ] is True


def test_runtime_summary_rejects_runtime_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        runtime_summary=_runtime_summary(
            stop_line={
                "phase_d_backup_export_restore_runtime_prep_truth_ready": True,
                "storage_artifact_blocker_truth_ready": True,
                "phase5_completion_truth_ready": True,
                "backup_export_restore_runtime_handoff_ready": True,
                "storage_artifact_handoff_ready": False,
                "public_data_cutover_ready": False,
                "python_retirement_ready": False,
            },
        ),
    )

    assert summary["phase_d_backup_export_restore_current"][
        "backup_export_restore_dependency_chain_ready"
    ] is False
    assert summary["phase_d_backup_export_restore_current"][
        "phase_d_backup_export_restore_current_ready"
    ] is False
    assert summary["stop_line"][
        "phase_d_backup_export_restore_runtime_prep_truth_ready"
    ] is True


def test_runtime_summary_rejects_current_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        runtime_summary=_runtime_summary(
            non_claims=[
                "backup/export/restore runtime ownership handoff complete",
                "not archive/storage ownership handoff",
                "not public `/api/v1/data` cutover",
                "not global backup storage/artifact owner flip",
                "not Phase 5 decommission",
                "not Python retirement",
            ],
        ),
    )

    assert summary["phase_d_backup_export_restore_current"][
        "backup_export_restore_nonclaims_preserved"
    ] is False
    assert summary["phase_d_backup_export_restore_current"][
        "phase_d_backup_export_restore_current_ready"
    ] is False
    assert summary["stop_line"][
        "phase_d_backup_export_restore_runtime_prep_truth_ready"
    ] is True


def test_repo_phase_d_backup_export_restore_runtime_prep_truth_file_map_is_explicit():
    module = _load_module()
    summary = _summary(module)

    assert summary["files"] == {
        "backup_router": "backend/app/routers/backup.py",
        "backup_service": "backend/app/services/backup.py",
        "backup_restore": "backend/app/services/backup_restore.py",
        "backup_catalog": "backend/app/services/backup_catalog.py",
        "rust_candidate_write": "backend/app/services/rust_candidate_write.py",
        "runtime_domain_ownership": "rust/crates/api-shell/src/runtime_domain_ownership.rs",
        "phase_d_prep_doc": "docs/backend-rust/phase-d-backup-export-restore-runtime-prep-20260411.md",
        "phase_d_backup_export_restore_current_summary": ".omx/artifacts/phase-d-backup-export-restore-current/summary.json",
    }


def test_router_missing_export_enqueue_fails_audit():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=router.replace(
            "await export_user_task.kiq(str(user.id), str(job.id))",
            "await some_other_task()",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_backup_export_restore_runtime_prep_truth_ready"] is False


def test_restore_source_missing_user_status_gate_fails_audit():
    module = _load_module()
    restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=restore.replace(
            'user.status = "restoring"',
            'user.status = "loading"',
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_backup_export_restore_runtime_prep_truth_ready"] is False


def test_doc_missing_import_request_scoped_stop_line_fails_audit():
    module = _load_module()
    doc = (
        REPO_ROOT
        / "docs/backend-rust/phase-d-backup-export-restore-runtime-prep-20260411.md"
    ).read_text()
    summary = _summary(
        module,
        phase_d_prep_doc=doc.replace(
            "import remains request-scoped closeout",
            "import is another async worker lane",
            1,
        ),
    )

    assert summary["stop_line"]["doc_ready"] is False
    assert summary["stop_line"]["phase_d_backup_export_restore_runtime_prep_truth_ready"] is False


def test_doc_missing_public_cutover_nonclaim_fails_audit():
    module = _load_module()
    doc = (
        REPO_ROOT
        / "docs/backend-rust/phase-d-backup-export-restore-runtime-prep-20260411.md"
    ).read_text()
    summary = _summary(
        module,
        phase_d_prep_doc=doc.replace(
            "public `/api/v1/data` cutover",
            "public route progress",
        ),
    )

    assert summary["stop_line"]["doc_ready"] is False
    assert summary["stop_line"]["phase_d_backup_export_restore_runtime_prep_truth_ready"] is False


def test_doc_missing_backup_producer_transfer_stop_line_fails_audit():
    module = _load_module()
    doc = (
        REPO_ROOT
        / "docs/backend-rust/phase-d-backup-export-restore-runtime-prep-20260411.md"
    ).read_text()
    summary = _summary(
        module,
        phase_d_prep_doc=doc.replace(
            "backup creation runtime now has manual + cron producer transfer",
            "backup creation runtime is summarized elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["doc_ready"] is False
    assert summary["stop_line"]["phase_d_backup_export_restore_runtime_prep_truth_ready"] is False


def test_backup_cron_missing_candidate_write_transfer_fails_audit():
    module = _load_module()
    service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=service.replace(
            "rust_job = await create_candidate_backup_start(",
            "rust_job = await create_backup(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_backup_export_restore_runtime_prep_truth_ready"] is False


def test_backup_service_missing_export_worker_gate_fails_audit():
    module = _load_module()
    service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=service.replace(
            "if not settings.PYTHON_EXPORT_WORKER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_backup_export_restore_runtime_prep_truth_ready"] is False


def test_runtime_ownership_missing_restore_trigger_ingress_scope_fails_audit():
    module = _load_module()
    runtime_domain_ownership = (
        REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
    ).read_text()
    summary = _summary(
        module,
        runtime_domain_ownership=runtime_domain_ownership.replace(
            "exact POST /api/v1/data/restore trigger ingress can land on Rust only for restore-start job emission",
            "exact POST /api/v1/data/restore trigger ingress can land on Rust for restore runtime ownership",
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_backup_export_restore_runtime_prep_truth_ready"] is False
