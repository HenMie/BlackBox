from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_phase_e_export_stop_writing_acceptance.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_export_stop_writing_acceptance",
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
        "stop_line": {
            "published_acceptance_gap_truth_ready": True,
        },
        "evidence_layers": {
            "published_rollback_discoverability": {
                "export_job_id": "9c21314f-9ada-4b8b-b0f9-fb867118ea04",
            },
            "rust_only_writer_attribution": {
                "export_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
            },
            "acceptance_gaps": {
                "final_phase_e_wide_python_stop_writing_acceptance": "missing",
                "cleanup_coupled_backup_handoff_acceptance": "missing",
                "external_storage_sign_off": "missing",
                "restore_upload_media_ownership_handoff": "missing",
                "cleanup_handoff_proof": "missing",
                "phase_e_completion": "missing",
            },
        },
    }


def _runtime_summary() -> dict:
    return {
        "snapshot": {
            "blackbox-gateway": {
                "image": "chouann/blackbox-gateway:0.2.13",
                "state": "running",
                "health": "healthy",
            },
            "blackbox-rust-api": {
                "image": "chouann/blackbox-rust-api:0.2.13",
                "state": "running",
                "health": "healthy",
            },
            "blackbox-rust-export-worker": {
                "image": "chouann/blackbox-rust-export-worker:0.2.13",
                "state": "running",
                "health": "healthy",
            },
        },
    }


def _export_trigger_summary() -> dict:
    return {
        "status": 200,
        "body": {
            "job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
            "status": "pending",
        },
    }


def _export_polls_summary() -> list[dict]:
    return [
        {
            "job_status": {
                "body": {
                    "id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
                    "job_type": "export",
                    "status": "completed",
                    "result": {
                        "download_ready": True,
                        "filename": (
                            "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz"
                        ),
                        "size_bytes": 747,
                    },
                },
            },
            "exports": {
                "body": {
                    "exports": [
                        {
                            "job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
                            "status": "completed",
                            "download_ready": True,
                            "filename": (
                                "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz"
                            ),
                            "size_bytes": 747,
                        },
                    ],
                },
            },
        }
    ]


def _export_download_summary() -> dict:
    return {
        "status": 200,
        "headers": {
            "content-disposition": (
                'attachment; filename="dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz"'
            ),
        },
        "body_bytes": 747,
    }


def _completion_plan_text() -> str:
    return """
audit_backend_rust_phase_e_export_stop_writing_acceptance.py records that export
stop-writing acceptance is now closed only for the published rust-only
exact-match export artifact. This is not full Phase E storage/artifact handoff.
"""


def _export_proof_checklist_text() -> str:
    return """
audit_backend_rust_phase_e_export_stop_writing_acceptance.py records that export
stop-writing acceptance is now closed only for the published rust-only
exact-match export artifact. external storage sign-off remains pending.
"""


def _export_proof_harness_text() -> str:
    return """
audit_backend_rust_phase_e_export_stop_writing_acceptance.py records that export
stop-writing acceptance is now closed only for the published rust-only
exact-match export artifact. backup cleanup-coupled handoff acceptance remains
open.
"""


def _summary(module, **overrides):
    payload = {
        "acceptance_gap_summary": _acceptance_gap_summary(),
        "runtime": _runtime_summary(),
        "export_trigger": _export_trigger_summary(),
        "export_polls": _export_polls_summary(),
        "export_download": _export_download_summary(),
        "backup_router": module.BACKUP_ROUTER.read_text(),
        "backup_router_test": module.BACKUP_ROUTER_TEST.read_text(),
        "completion_plan": _completion_plan_text(),
        "export_proof_checklist": _export_proof_checklist_text(),
        "export_proof_harness": _export_proof_harness_text(),
        "backend_rust_readme": module.BACKEND_RUST_README.read_text(),
        "verification_evidence": module.VERIFICATION_EVIDENCE.read_text(),
        "route_owner_manifest": module.ROUTE_OWNER_MANIFEST.read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_export_stop_writing_acceptance_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["accepted_scope"] == {
        "artifact_class": "exports",
        "accepted_boundary": "published rust-only exact-match export stop-writing acceptance",
        "job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
        "filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
        "size_bytes": 747,
        "absent_python_services": ["blackbox-api", "blackbox-worker"],
        "runtime_services": [
            "blackbox-gateway",
            "blackbox-rust-api",
            "blackbox-rust-export-worker",
        ],
        "release_tag": "v0.2.13",
    }
    assert summary["stop_line"] == {
        "published_rust_only_export_stop_writing_acceptance_ready": True,
        "router_non_python_writer_boundary_ready": True,
        "acceptance_layering_ready": True,
        "docs_acceptance_ready": True,
        "route_owner_manifest_boundary_ready": True,
        "phase_e_export_stop_writing_acceptance_ready": True,
    }
    assert summary["phase_e_complete"] is False
    assert "not full Phase E storage/artifact handoff" in summary["non_claims"]
    assert "external storage sign-off" in summary["still_missing"]
    assert "export stop-writing acceptance is now explicit and executable" in summary[
        "conclusion"
    ]


def test_export_stop_writing_acceptance_requires_python_services_absent():
    module = _load_module()
    runtime = _runtime_summary()
    runtime["snapshot"]["blackbox-api"] = {
        "service": "blackbox-api",
        "image": "chouann/blackbox-api:0.2.13",
        "state": "running",
        "health": "healthy",
    }
    summary = _summary(module, runtime=runtime)

    assert summary["checks"]["published_rust_only_export_stop_writing_acceptance"][
        "published_rust_only_runtime_excludes_python_api_and_worker"
    ] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_requires_same_job_history_and_download():
    module = _load_module()
    export_polls = _export_polls_summary()
    export_polls[-1]["exports"]["body"]["exports"][0]["job_id"] = (
        "00000000-0000-0000-0000-000000000000"
    )
    summary = _summary(module, export_polls=export_polls)

    assert summary["checks"]["published_rust_only_export_stop_writing_acceptance"][
        "same_export_job_visible_in_history"
    ] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_rejects_bool_size_bytes():
    module = _load_module()
    export_polls = _export_polls_summary()
    export_polls[-1]["job_status"]["body"]["result"]["size_bytes"] = True
    export_polls[-1]["exports"]["body"]["exports"][0]["size_bytes"] = True
    export_download = _export_download_summary()
    export_download["body_bytes"] = True
    summary = _summary(
        module,
        export_polls=export_polls,
        export_download=export_download,
    )

    assert summary["checks"]["published_rust_only_export_stop_writing_acceptance"][
        "same_export_job_completed_with_job_id_filename_and_size"
    ] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_rejects_non_object_job_result_shape():
    module = _load_module()
    export_polls = _export_polls_summary()
    export_polls[-1]["job_status"]["body"]["result"] = ["not-an-object"]
    summary = _summary(module, export_polls=export_polls)

    assert summary["checks"]["published_rust_only_export_stop_writing_acceptance"][
        "same_export_job_result_is_object"
    ] is False
    assert summary["checks"]["published_rust_only_export_stop_writing_acceptance"][
        "same_export_job_completed_with_job_id_filename_and_size"
    ] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_rejects_non_string_job_id_and_filename():
    module = _load_module()
    export_trigger = _export_trigger_summary()
    export_polls = _export_polls_summary()
    export_download = _export_download_summary()
    export_trigger["body"]["job_id"] = 1
    export_polls[-1]["job_status"]["body"]["id"] = 1
    export_polls[-1]["job_status"]["body"]["result"]["filename"] = 2
    export_polls[-1]["exports"]["body"]["exports"][0]["job_id"] = 1
    export_polls[-1]["exports"]["body"]["exports"][0]["filename"] = 2
    export_download["headers"]["content-disposition"] = 'attachment; filename="2"'
    summary = _summary(
        module,
        export_trigger=export_trigger,
        export_polls=export_polls,
        export_download=export_download,
    )

    assert summary["accepted_scope"]["job_id"] == 1
    assert summary["accepted_scope"]["filename"] == 2
    assert summary["checks"]["published_rust_only_export_stop_writing_acceptance"][
        "published_rust_only_trigger_accepted_export_request"
    ] is False
    assert summary["checks"]["published_rust_only_export_stop_writing_acceptance"][
        "same_export_job_completed_with_job_id_filename_and_size"
    ] is False
    assert summary["checks"]["published_rust_only_export_stop_writing_acceptance"][
        "same_export_artifact_download_matches_status_and_history"
    ] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_requires_router_non_python_boundary_test():
    module = _load_module()
    backup_router_test = module.BACKUP_ROUTER_TEST.read_text().replace(
        "mock_export_task.kiq.assert_not_awaited()",
        "",
    )
    summary = _summary(module, backup_router_test=backup_router_test)

    assert summary["checks"]["router_non_python_writer_boundary"][
        "router_test_asserts_no_python_export_task_enqueue"
    ] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_requires_layer_separation():
    module = _load_module()
    acceptance_gap_summary = _acceptance_gap_summary()
    acceptance_gap_summary["evidence_layers"]["published_rollback_discoverability"][
        "export_job_id"
    ] = "dec6b422-735a-4eb3-9287-f7130923f9e9"
    summary = _summary(module, acceptance_gap_summary=acceptance_gap_summary)

    assert summary["checks"]["acceptance_layering"][
        "rollback_discoverability_remains_distinct_job_layer"
    ] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_rejects_non_object_acceptance_gap_layers():
    module = _load_module()
    acceptance_gap_summary = _acceptance_gap_summary()
    acceptance_gap_summary["evidence_layers"] = ["not-an-object"]
    summary = _summary(module, acceptance_gap_summary=acceptance_gap_summary)

    assert summary["checks"]["acceptance_layering"][
        "acceptance_gap_summary_shape_is_valid"
    ] is False
    assert summary["stop_line"]["acceptance_layering_ready"] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_rejects_non_object_acceptance_gap_stop_line():
    module = _load_module()
    acceptance_gap_summary = _acceptance_gap_summary()
    acceptance_gap_summary["stop_line"] = ["not-an-object"]
    summary = _summary(module, acceptance_gap_summary=acceptance_gap_summary)

    assert summary["checks"]["acceptance_layering"][
        "acceptance_gap_summary_shape_is_valid"
    ] is False
    assert summary["checks"]["acceptance_layering"][
        "published_acceptance_gap_truth_is_ready"
    ] is False
    assert summary["stop_line"]["acceptance_layering_ready"] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_rejects_non_string_rollback_layer_job_id():
    module = _load_module()
    acceptance_gap_summary = _acceptance_gap_summary()
    acceptance_gap_summary["evidence_layers"]["published_rollback_discoverability"][
        "export_job_id"
    ] = 1
    summary = _summary(module, acceptance_gap_summary=acceptance_gap_summary)

    assert summary["checks"]["acceptance_layering"][
        "rollback_discoverability_remains_distinct_job_layer"
    ] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_requires_docs_index():
    module = _load_module()
    completion_plan = _completion_plan_text().replace(
        "audit_backend_rust_phase_e_export_stop_writing_acceptance.py",
        "removed_export_stop_writing_acceptance.py",
    )
    summary = _summary(module, completion_plan=completion_plan)

    assert summary["checks"]["docs_acceptance"][
        "completion_plan_records_export_stop_writing_acceptance_closed_narrowly"
    ] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False


def test_export_stop_writing_acceptance_requires_route_owner_manifest_storage_boundary():
    module = _load_module()
    manifest = module.ROUTE_OWNER_MANIFEST.read_text().replace(
        "Python storage/archive residuals remain below ingress",
        "Rust storage/archive residuals are complete",
        1,
    )
    summary = _summary(module, route_owner_manifest=manifest)

    assert summary["checks"]["route_owner_manifest_boundary"][
        "route_owner_manifest_keeps_export_storage_owner_python_below_handoff"
    ] is False
    assert summary["stop_line"]["route_owner_manifest_boundary_ready"] is False
    assert summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] is False
