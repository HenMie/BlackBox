from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_phase_e_backup_stop_writing_acceptance.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_backup_stop_writing_acceptance",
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
        "acceptance_gap_summary": module._read_json(module.ACCEPTANCE_GAP_AUDIT),
        "runtime": module._read_json(module.RUST_ONLY_RUNTIME),
        "backup_trigger": module._read_json(module.RUST_ONLY_BACKUP_TRIGGER),
        "backup_polls": module._read_json(module.RUST_ONLY_BACKUP_POLLS),
        "backup_router": module.BACKUP_ROUTER.read_text(),
        "backup_router_test": module.BACKUP_ROUTER_TEST.read_text(),
        "backup_service": module.BACKUP_SERVICE.read_text(),
        "backup_service_test": module.BACKUP_SERVICE_TEST.read_text(),
        "completion_plan": module.COMPLETION_PLAN.read_text(),
        "backup_plan": module.BACKUP_PLAN.read_text(),
        "backend_rust_readme": module.BACKEND_RUST_README.read_text(),
        "verification_evidence": module.VERIFICATION_EVIDENCE.read_text(),
        "route_owner_manifest": module.ROUTE_OWNER_MANIFEST.read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_backup_stop_writing_acceptance_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["accepted_scope"] == {
        "artifact_class": "backups",
        "accepted_boundary": "published rust-only exact-match backup stop-writing acceptance",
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
    }
    assert summary["stop_line"] == {
        "published_rust_only_backup_stop_writing_acceptance_ready": True,
        "manual_and_cron_non_python_writer_boundaries_ready": True,
        "acceptance_layering_ready": True,
        "docs_acceptance_ready": True,
        "route_owner_manifest_boundary_ready": True,
        "phase_e_backup_stop_writing_acceptance_ready": True,
    }
    assert summary["phase_e_complete"] is False
    assert "backup cleanup-coupled handoff acceptance" in summary["still_missing"]
    assert "not full Phase E storage/artifact handoff" in summary["non_claims"]


def test_backup_stop_writing_acceptance_requires_python_services_absent():
    module = _load_module()
    runtime = module._read_json(module.RUST_ONLY_RUNTIME)
    runtime["snapshot"]["blackbox-worker"] = {
        "service": "blackbox-worker",
        "image": "chouann/blackbox-worker:0.2.13",
        "state": "running",
        "health": "healthy",
    }
    summary = _summary(module, runtime=runtime)

    assert summary["checks"]["published_rust_only_backup_stop_writing_acceptance"][
        "published_rust_only_runtime_excludes_python_api_and_worker"
    ] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_requires_same_archive_list_visibility():
    module = _load_module()
    backup_polls = module._read_json(module.RUST_ONLY_BACKUP_POLLS)
    backup_polls[-1]["backups"]["body"]["backups"][0]["filename"] = "wrong.tar.gz"
    summary = _summary(module, backup_polls=backup_polls)

    assert summary["checks"]["published_rust_only_backup_stop_writing_acceptance"][
        "same_backup_archive_visible_in_backup_list"
    ] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_rejects_bool_size_bytes():
    module = _load_module()
    backup_polls = module._read_json(module.RUST_ONLY_BACKUP_POLLS)
    backup_polls[-1]["job_status"]["body"]["result"]["size_bytes"] = True
    backup_polls[-1]["backups"]["body"]["backups"][0]["size_bytes"] = True
    summary = _summary(module, backup_polls=backup_polls)

    assert summary["checks"]["published_rust_only_backup_stop_writing_acceptance"][
        "same_backup_job_completed_with_target_date_filename_and_size"
    ] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_rejects_non_object_job_result_shape():
    module = _load_module()
    backup_polls = module._read_json(module.RUST_ONLY_BACKUP_POLLS)
    backup_polls[-1]["job_status"]["body"]["result"] = ["not-an-object"]
    summary = _summary(module, backup_polls=backup_polls)

    assert summary["checks"]["published_rust_only_backup_stop_writing_acceptance"][
        "same_backup_job_result_is_object"
    ] is False
    assert summary["checks"]["published_rust_only_backup_stop_writing_acceptance"][
        "same_backup_job_completed_with_target_date_filename_and_size"
    ] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_rejects_non_string_job_id_and_target_date():
    module = _load_module()
    backup_trigger = module._read_json(module.RUST_ONLY_BACKUP_TRIGGER)
    backup_polls = module._read_json(module.RUST_ONLY_BACKUP_POLLS)
    backup_trigger["body"]["job_id"] = 1
    backup_trigger["body"]["target_date"] = True
    backup_polls[-1]["job_status"]["body"]["id"] = 1
    backup_polls[-1]["job_status"]["body"]["result"]["target_date"] = True
    backup_polls[-1]["job_status"]["body"]["result"]["filename"] = "True.tar.gz"
    backup_polls[-1]["backups"]["body"]["backups"][0]["filename"] = "True.tar.gz"
    backup_polls[-1]["backups"]["body"]["backups"][0]["date"] = True
    summary = _summary(
        module,
        backup_trigger=backup_trigger,
        backup_polls=backup_polls,
    )

    assert summary["accepted_scope"]["job_id"] == 1
    assert summary["accepted_scope"]["target_date"] is True
    assert summary["checks"]["published_rust_only_backup_stop_writing_acceptance"][
        "published_rust_only_trigger_accepted_backup_request"
    ] is False
    assert summary["checks"]["published_rust_only_backup_stop_writing_acceptance"][
        "same_backup_job_completed_with_target_date_filename_and_size"
    ] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_requires_cron_non_python_boundary():
    module = _load_module()
    backup_service_test = module.BACKUP_SERVICE_TEST.read_text().replace(
        "mock_cleanup.assert_not_called()",
        "",
    )
    summary = _summary(module, backup_service_test=backup_service_test)

    assert summary["checks"]["manual_and_cron_non_python_writer_boundaries"][
        "cron_test_asserts_no_python_archive_create_or_cleanup"
    ] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_requires_layer_separation():
    module = _load_module()
    acceptance_gap_summary = module._read_json(module.ACCEPTANCE_GAP_AUDIT)
    acceptance_gap_summary["evidence_layers"]["published_rollback_discoverability"][
        "backup_job_id"
    ] = "c6c83981-d287-4f81-a9f9-2467fbe7297a"
    summary = _summary(module, acceptance_gap_summary=acceptance_gap_summary)

    assert summary["checks"]["acceptance_layering"][
        "rollback_discoverability_remains_distinct_job_layer"
    ] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_rejects_non_object_acceptance_gap_layers():
    module = _load_module()
    acceptance_gap_summary = module._read_json(module.ACCEPTANCE_GAP_AUDIT)
    acceptance_gap_summary["evidence_layers"] = ["not-an-object"]
    summary = _summary(module, acceptance_gap_summary=acceptance_gap_summary)

    assert summary["checks"]["acceptance_layering"][
        "acceptance_gap_summary_shape_is_valid"
    ] is False
    assert summary["stop_line"]["acceptance_layering_ready"] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_rejects_non_object_acceptance_gap_stop_line():
    module = _load_module()
    acceptance_gap_summary = module._read_json(module.ACCEPTANCE_GAP_AUDIT)
    acceptance_gap_summary["stop_line"] = ["not-an-object"]
    summary = _summary(module, acceptance_gap_summary=acceptance_gap_summary)

    assert summary["checks"]["acceptance_layering"][
        "acceptance_gap_summary_shape_is_valid"
    ] is False
    assert summary["checks"]["acceptance_layering"][
        "published_acceptance_gap_truth_is_ready"
    ] is False
    assert summary["stop_line"]["acceptance_layering_ready"] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_rejects_non_string_rollback_layer_job_id():
    module = _load_module()
    acceptance_gap_summary = module._read_json(module.ACCEPTANCE_GAP_AUDIT)
    acceptance_gap_summary["evidence_layers"]["published_rollback_discoverability"][
        "backup_job_id"
    ] = 1
    summary = _summary(module, acceptance_gap_summary=acceptance_gap_summary)

    assert summary["checks"]["acceptance_layering"][
        "rollback_discoverability_remains_distinct_job_layer"
    ] is False
    assert summary["checks"]["acceptance_layering"][
        "same_backup_filename_remains_below_cleanup_coupled_handoff"
    ] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_requires_docs_index():
    module = _load_module()
    backup_plan = module.BACKUP_PLAN.read_text().replace(
        "audit_backend_rust_phase_e_backup_stop_writing_acceptance.py",
        "removed_backup_stop_writing_acceptance.py",
    )
    summary = _summary(module, backup_plan=backup_plan)

    assert summary["checks"]["docs_acceptance"][
        "backup_plan_records_backup_stop_writing_acceptance_without_cleanup_handoff"
    ] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False


def test_backup_stop_writing_acceptance_requires_route_owner_manifest_storage_boundary():
    module = _load_module()
    manifest = module.ROUTE_OWNER_MANIFEST.read_text().replace(
        "| `/api/v1/data` backup trigger (`POST /backup`) | hybrid "
        "(gateway exact-match → Rust) | production | hybrid (Rust public "
        "trigger handler; Python router still mounted for rollback) | Rust | "
        "Rust | Python | Python | Gateway:",
        "| `/api/v1/data` backup trigger (`POST /backup`) | hybrid "
        "(gateway exact-match → Rust) | production | hybrid (Rust public "
        "trigger handler; Python router still mounted for rollback) | Rust | "
        "Rust | Rust | Python | Gateway:",
        1,
    )
    summary = _summary(module, route_owner_manifest=manifest)

    assert summary["checks"]["route_owner_manifest_boundary"][
        "route_owner_manifest_keeps_backup_storage_owner_python_below_handoff"
    ] is False
    assert summary["stop_line"]["route_owner_manifest_boundary_ready"] is False
    assert summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] is False
