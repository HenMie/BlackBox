from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _acceptance_gap_summary() -> dict:
    return {
        "phase_e_complete": False,
        "evidence_layers": {
            "rust_only_writer_attribution": {
                "backup_job_id": "c6c83981-d287-4f81-a9f9-2467fbe7297a",
                "backup_filename": "2026-04-27.tar.gz",
                "backup_size_bytes": 747,
                "export_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
                "export_filename": (
                    "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz"
                ),
                "export_download_bytes": 747,
            },
            "published_rollback_discoverability": {
                "backup_job_id": "ffa2a505-060b-494a-8b37-a236a1b44f49",
                "backup_filename": "2026-04-27.tar.gz",
            },
            "acceptance_gaps": {
                "cleanup_coupled_backup_handoff_acceptance": "missing",
                "cleanup_handoff_proof": "missing",
                "external_storage_sign_off": "missing",
                "phase_e_completion": "missing",
            },
        },
    }


def _backup_stop_writing_summary() -> dict:
    return {
        "stop_line": {
            "phase_e_backup_stop_writing_acceptance_ready": True,
        },
        "accepted_scope": {
            "artifact_class": "backups",
            "accepted_boundary": (
                "published rust-only exact-match backup stop-writing acceptance"
            ),
            "job_id": "c6c83981-d287-4f81-a9f9-2467fbe7297a",
            "target_date": "2026-04-27",
            "filename": "2026-04-27.tar.gz",
            "size_bytes": 747,
            "absent_python_services": ["blackbox-api", "blackbox-worker"],
            "runtime_services": [
                "blackbox-gateway",
                "blackbox-rust-api",
                "blackbox-rust-backup-worker",
            ],
            "release_tag": "v0.2.13",
        },
    }


def _backup_same_artifact_python_rollback_summary() -> dict:
    return {
        "stop_line": {
            "same_accepted_backup_artifact_python_rollback_discoverable": True,
            "old_cleanup_disabled_after_backup_owner_transfer": False,
            "no_duplicate_deletion_or_orphaned_metadata_after_cleanup_window": False,
            "external_storage_signoff_for_backup_transfer": False,
            "phase_e_complete": False,
        },
        "accepted_backup_artifact": {
            "job_id": "c6c83981-d287-4f81-a9f9-2467fbe7297a",
            "filename": "2026-04-27.tar.gz",
            "expected_size_bytes": 747,
        },
    }


def _backup_cleanup_disabled_window_summary() -> dict:
    return {
        "stop_line": {
            "old_cleanup_disabled_after_backup_owner_transfer": True,
            "no_duplicate_deletion_or_orphaned_metadata_after_cleanup_window": True,
            "external_storage_signoff_for_backup_transfer": False,
            "phase_e_complete": False,
        },
        "accepted_backup_artifact": {
            "job_id": "c6c83981-d287-4f81-a9f9-2467fbe7297a",
            "filename": "2026-04-27.tar.gz",
            "expected_size_bytes": 747,
        },
    }


def _backup_plan_text() -> str:
    return """
    audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py
    backup cleanup-coupled handoff acceptance remains blocked by external sign-off
    old cleanup disabled after backup owner transfer is now proved via `.omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json`
    same accepted backup artifact is now Python-rollback discoverable via `.omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json`
    no duplicate deletion or orphaned metadata across the cleanup window is now proved
    external storage sign-off still pending unless actually received
    """


def _completion_plan_text() -> str:
    return """
    audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py
    backup cleanup-coupled handoff acceptance remains blocked by external sign-off
    old cleanup disabled after backup owner transfer is now proved via `.omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json`
    same accepted backup artifact is now Python-rollback discoverable via `.omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json`
    no duplicate deletion or orphaned metadata across the cleanup window is now proved
    external storage sign-off still pending unless actually received
    """


def _summary(module, **overrides):
    payload = {
        "acceptance_gap_summary": _acceptance_gap_summary(),
        "backup_stop_writing_summary": _backup_stop_writing_summary(),
        "backup_same_artifact_python_rollback_summary": (
            _backup_same_artifact_python_rollback_summary()
        ),
        "backup_cleanup_disabled_window_summary": (
            _backup_cleanup_disabled_window_summary()
        ),
        "backup_plan": _backup_plan_text(),
        "completion_plan": _completion_plan_text(),
        "backend_rust_readme": module.BACKEND_RUST_README.read_text(),
        "verification_evidence": module.VERIFICATION_EVIDENCE.read_text(),
        "cleanup_missing_primitives_script": module.CLEANUP_MISSING_PRIMITIVES_AUDIT.read_text(),
        "storage_migration_adr": module.STORAGE_MIGRATION_ADR.read_text(),
        "route_owner_approval_packet": module.ROUTE_OWNER_APPROVAL_PACKET.read_text(),
        "route_owner_manifest": module.ROUTE_OWNER_MANIFEST.read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_backup_cleanup_coupled_handoff_acceptance_audit_defines_missing_proof_shape():
    module = _load_module()
    summary = _summary(module)

    assert summary["accepted_backup_baseline"] == {
        "accepted_boundary": "published rust-only exact-match backup stop-writing acceptance",
        "writer_attribution_job_id": "c6c83981-d287-4f81-a9f9-2467fbe7297a",
        "rollback_discoverability_job_id": "ffa2a505-060b-494a-8b37-a236a1b44f49",
        "same_artifact_python_rollback_job_id": "c6c83981-d287-4f81-a9f9-2467fbe7297a",
        "same_artifact_python_rollback_summary": ".omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json",
        "cleanup_disabled_window_summary": ".omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json",
        "filename": "2026-04-27.tar.gz",
        "size_bytes": 747,
        "release_tag": "v0.2.13",
    }
    assert summary["stop_line"] == {
        "existing_backup_stop_writing_baseline_ready": True,
        "same_accepted_backup_artifact_rollback_ready": True,
        "old_cleanup_disabled_after_backup_owner_transfer_ready": True,
        "cleanup_window_duplicate_or_orphan_safety_ready": True,
        "cleanup_handoff_prerequisite_docs_ready": True,
        "docs_index_ready": True,
        "route_owner_manifest_boundary_ready": True,
        "remaining_proof_shape_truth_ready": True,
        "phase_e_backup_cleanup_coupled_handoff_acceptance_ready": False,
        "backup_cleanup_coupled_handoff_acceptance_shape_ready": True,
    }
    assert [(item["id"], item["status"]) for item in summary["required_proof_shape"]] == [
        ("old_cleanup_disabled_after_backup_owner_transfer", "ready"),
        ("real_backup_handoff_rollback_discoverability", "ready"),
        ("no_duplicate_deletion_or_orphaned_metadata", "ready"),
        ("external_storage_signoff_for_backup_transfer", "missing"),
    ]
    assert "not backup cleanup-coupled handoff acceptance" in summary["non_claims"]
    assert summary["phase_e_complete"] is False


def test_backup_cleanup_coupled_handoff_requires_existing_stop_writing_baseline_ready():
    module = _load_module()
    stop_writing = _backup_stop_writing_summary()
    stop_writing["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] = False
    summary = _summary(module, backup_stop_writing_summary=stop_writing)

    assert summary["checks"]["existing_backup_stop_writing_baseline"][
        "backup_stop_writing_acceptance_is_ready"
    ] is False
    assert summary["stop_line"]["existing_backup_stop_writing_baseline_ready"] is False


def test_backup_cleanup_coupled_handoff_rejects_non_object_stop_writing_scope():
    module = _load_module()
    stop_writing = _backup_stop_writing_summary()
    stop_writing["accepted_scope"] = ["not-an-object"]
    summary = _summary(module, backup_stop_writing_summary=stop_writing)

    assert summary["checks"]["existing_backup_stop_writing_baseline"][
        "backup_stop_writing_accepted_scope_is_object"
    ] is False
    assert summary["stop_line"]["existing_backup_stop_writing_baseline_ready"] is False


def test_backup_cleanup_coupled_handoff_rejects_non_object_acceptance_gap_layers():
    module = _load_module()
    acceptance_gap = _acceptance_gap_summary()
    acceptance_gap["evidence_layers"] = ["not-an-object"]
    summary = _summary(module, acceptance_gap_summary=acceptance_gap)

    assert summary["checks"]["existing_backup_stop_writing_baseline"][
        "acceptance_gap_evidence_layers_are_objects"
    ] is False
    assert summary["stop_line"]["existing_backup_stop_writing_baseline_ready"] is False


def test_backup_cleanup_coupled_handoff_requires_same_artifact_python_rollback_probe():
    module = _load_module()
    same_artifact = _backup_same_artifact_python_rollback_summary()
    same_artifact["stop_line"][
        "same_accepted_backup_artifact_python_rollback_discoverable"
    ] = False
    summary = _summary(
        module, backup_same_artifact_python_rollback_summary=same_artifact
    )

    assert summary["checks"]["existing_backup_stop_writing_baseline"][
        "same_accepted_backup_artifact_python_rollback_is_green"
    ] is False
    assert summary["stop_line"]["existing_backup_stop_writing_baseline_ready"] is False


def test_backup_cleanup_coupled_handoff_requires_disabled_cleanup_window_probe():
    module = _load_module()
    cleanup_window = _backup_cleanup_disabled_window_summary()
    cleanup_window["stop_line"][
        "no_duplicate_deletion_or_orphaned_metadata_after_cleanup_window"
    ] = False
    summary = _summary(module, backup_cleanup_disabled_window_summary=cleanup_window)

    assert summary["checks"]["existing_backup_stop_writing_baseline"][
        "disabled_cleanup_window_preserves_same_backup_artifact"
    ] is False
    assert summary["stop_line"]["existing_backup_stop_writing_baseline_ready"] is False


def test_backup_cleanup_coupled_handoff_rejects_bool_stop_writing_size():
    module = _load_module()
    stop_writing = _backup_stop_writing_summary()
    same_artifact = _backup_same_artifact_python_rollback_summary()
    cleanup_window = _backup_cleanup_disabled_window_summary()
    stop_writing["accepted_scope"]["size_bytes"] = True
    same_artifact["accepted_backup_artifact"]["expected_size_bytes"] = True
    cleanup_window["accepted_backup_artifact"]["expected_size_bytes"] = True
    summary = _summary(
        module,
        backup_stop_writing_summary=stop_writing,
        backup_same_artifact_python_rollback_summary=same_artifact,
        backup_cleanup_disabled_window_summary=cleanup_window,
    )

    assert summary["checks"]["existing_backup_stop_writing_baseline"][
        "same_accepted_backup_artifact_python_rollback_is_green"
    ] is False
    assert summary["checks"]["existing_backup_stop_writing_baseline"][
        "disabled_cleanup_window_preserves_same_backup_artifact"
    ] is False
    assert summary["stop_line"]["existing_backup_stop_writing_baseline_ready"] is False


def test_backup_cleanup_coupled_handoff_rejects_collapsed_same_filename_layers():
    module = _load_module()
    acceptance_gap = _acceptance_gap_summary()
    acceptance_gap["evidence_layers"]["published_rollback_discoverability"][
        "backup_job_id"
    ] = "c6c83981-d287-4f81-a9f9-2467fbe7297a"
    summary = _summary(module, acceptance_gap_summary=acceptance_gap)

    assert summary["checks"]["existing_backup_stop_writing_baseline"][
        "same_filename_rollback_layer_stays_distinct_from_writer_attribution"
    ] is False
    assert summary["stop_line"]["existing_backup_stop_writing_baseline_ready"] is False


def test_backup_cleanup_coupled_handoff_requires_docs_to_name_pending_proof_shape():
    module = _load_module()
    backup_plan = _backup_plan_text().replace(
        "same accepted backup artifact is now Python-rollback discoverable via",
        "backup rollback checks happen later",
        1,
    )
    summary = _summary(module, backup_plan=backup_plan)

    assert summary["checks"]["docs_index"][
        "backup_plan_defines_cleanup_coupled_proof_shape"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_backup_cleanup_coupled_handoff_requires_external_signoff_pending_boundary():
    module = _load_module()
    packet = module.ROUTE_OWNER_APPROVAL_PACKET.read_text().replace(
        "keeps the ADR pending until cleaner-handoff proof exists",
        "marks the ADR ready immediately",
        1,
    )
    summary = _summary(module, route_owner_approval_packet=packet)

    assert summary["checks"]["cleanup_handoff_prerequisite_docs"][
        "route_owner_packet_keeps_external_storage_signoff_pending"
    ] is False
    assert summary["stop_line"]["cleanup_handoff_prerequisite_docs_ready"] is False


def test_backup_cleanup_coupled_handoff_requires_route_owner_manifest_to_keep_storage_owner_python():
    module = _load_module()
    manifest = module.ROUTE_OWNER_MANIFEST.read_text().replace(
        "Status: Rust-owned exact backup trigger public ingress; retention/cleanup/storage owner chain remains pending below the ingress boundary.",
        "Status: Rust-owned exact backup trigger public ingress; retention/cleanup/storage owner chain is complete below the ingress boundary.",
        1,
    )
    summary = _summary(module, route_owner_manifest=manifest)

    assert summary["checks"]["route_owner_manifest_boundary"][
        "route_owner_manifest_keeps_backup_storage_owner_python_until_signoff"
    ] is False
    assert summary["stop_line"]["route_owner_manifest_boundary_ready"] is False
    assert summary["stop_line"][
        "backup_cleanup_coupled_handoff_acceptance_shape_ready"
    ] is False


def test_backup_cleanup_coupled_handoff_stays_not_ready_until_real_evidence_exists():
    module = _load_module()
    summary = _summary(module)
    assert all(
        value
        for key, value in summary["stop_line"].items()
        if key != "phase_e_backup_cleanup_coupled_handoff_acceptance_ready"
    )
    assert summary["stop_line"][
        "phase_e_backup_cleanup_coupled_handoff_acceptance_ready"
    ] is False
    assert summary["stop_line"][
        "backup_cleanup_coupled_handoff_acceptance_shape_ready"
    ] is True
