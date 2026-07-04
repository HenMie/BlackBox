from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_export_rollback_handoff_acceptance",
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
                "export_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
            },
            "published_rollback_discoverability": {
                "export_job_id": "9c21314f-9ada-4b8b-b0f9-fb867118ea04",
            },
            "acceptance_gaps": {
                "external_storage_sign_off": "missing",
                "phase_e_completion": "missing",
            },
        },
    }


def _export_stop_writing_summary() -> dict:
    return {
        "stop_line": {
            "phase_e_export_stop_writing_acceptance_ready": True,
        },
        "accepted_scope": {
            "accepted_boundary": (
                "published rust-only exact-match export stop-writing acceptance"
            ),
            "job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
            "filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
            "size_bytes": 747,
            "release_tag": "v0.2.13",
        },
    }


def _published_full_rollback_summary() -> dict:
    return {
        "export_job_id": "9c21314f-9ada-4b8b-b0f9-fb867118ea04",
        "rollback_export_job_status": 200,
        "rollback_exports_status": 200,
        "rollback_export_download_status": 200,
        "restored_export_job_status": 200,
        "restored_exports_status": 200,
        "restored_export_download_status": 200,
    }


def _export_same_artifact_python_rollback_summary() -> dict:
    return {
        "stop_line": {
            "same_accepted_export_artifact_python_rollback_discoverable": True,
            "external_storage_signoff_for_export_transfer": False,
            "route_owner_manifest_export_storage_flip": False,
            "phase_e_complete": False,
        },
        "accepted_export_artifact": {
            "job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
            "filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
            "expected_size_bytes": 747,
        },
    }


def _completion_plan_text() -> str:
    return """
audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py records that
export rollback/discoverability handoff acceptance remains blocked by external
sign-off and route-owner manifest flip. The same accepted export artifact is
now Python-rollback discoverable via
`.omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json`.
external storage sign-off for export transfer remains pending.
"""


def _export_proof_checklist_text() -> str:
    return """
audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py records that
export rollback/discoverability handoff acceptance remains blocked by external
sign-off and route-owner manifest flip. It records that the same accepted export artifact is now Python-rollback
discoverable via
`.omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json`.
external storage sign-off for export transfer remains pending.
"""


def _export_proof_harness_text() -> str:
    return """
audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py records that
export rollback/discoverability handoff acceptance remains blocked by external
sign-off and route-owner manifest flip. The published rollback job stays
prerequisite-only and distinct from the stop-writing artifact.
"""


def _summary(module, **overrides):
    payload = {
        "acceptance_gap_summary": _acceptance_gap_summary(),
        "export_stop_writing_summary": _export_stop_writing_summary(),
        "published_full_rollback_summary": _published_full_rollback_summary(),
        "export_same_artifact_python_rollback_summary": (
            _export_same_artifact_python_rollback_summary()
        ),
        "completion_plan": _completion_plan_text(),
        "export_proof_checklist": _export_proof_checklist_text(),
        "export_proof_harness": _export_proof_harness_text(),
        "backend_rust_readme": module.BACKEND_RUST_README.read_text(),
        "verification_evidence": module.VERIFICATION_EVIDENCE.read_text(),
        "route_owner_approval_packet": module.ROUTE_OWNER_APPROVAL_PACKET.read_text(),
        "route_owner_manifest": module.ROUTE_OWNER_MANIFEST.read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_export_rollback_handoff_acceptance_audit_defines_missing_proof_shape():
    module = _load_module()
    summary = _summary(module)

    assert summary["export_baseline"] == {
        "accepted_boundary": "published rust-only exact-match export stop-writing acceptance",
        "stop_writing_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
        "stop_writing_filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
        "stop_writing_size_bytes": 747,
        "published_rollback_job_id": "9c21314f-9ada-4b8b-b0f9-fb867118ea04",
        "published_full_rollback_job_id": "9c21314f-9ada-4b8b-b0f9-fb867118ea04",
        "same_artifact_python_rollback_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
        "same_artifact_python_rollback_summary": ".omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json",
        "release_tag": "v0.2.13",
    }
    assert summary["stop_line"] == {
        "existing_export_stop_writing_and_rollback_baseline_ready": True,
        "same_accepted_export_artifact_rollback_ready": True,
        "docs_index_ready": True,
        "external_signoff_boundary_ready": True,
        "route_owner_manifest_boundary_ready": True,
        "remaining_proof_shape_truth_ready": True,
        "phase_e_export_rollback_handoff_acceptance_ready": False,
        "export_rollback_handoff_acceptance_shape_ready": True,
    }
    assert [(item["id"], item["status"]) for item in summary["required_proof_shape"]] == [
        ("same_accepted_export_artifact_rollback_after_real_handoff", "ready"),
        ("external_storage_signoff_for_export_transfer", "missing"),
        ("route_owner_manifest_export_storage_flip", "missing"),
    ]
    assert "not export rollback/discoverability handoff acceptance" in summary[
        "non_claims"
    ]
    assert summary["phase_e_complete"] is False


def test_export_rollback_handoff_requires_export_stop_writing_baseline_ready():
    module = _load_module()
    stop_writing = _export_stop_writing_summary()
    stop_writing["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] = False
    summary = _summary(module, export_stop_writing_summary=stop_writing)

    assert summary["checks"]["existing_export_stop_writing_and_rollback_baseline"][
        "export_stop_writing_acceptance_is_ready"
    ] is False
    assert summary["stop_line"][
        "existing_export_stop_writing_and_rollback_baseline_ready"
    ] is False


def test_export_rollback_handoff_rejects_non_object_stop_writing_scope():
    module = _load_module()
    stop_writing = _export_stop_writing_summary()
    stop_writing["accepted_scope"] = ["not-an-object"]
    summary = _summary(module, export_stop_writing_summary=stop_writing)

    assert summary["checks"]["existing_export_stop_writing_and_rollback_baseline"][
        "export_stop_writing_accepted_scope_is_object"
    ] is False
    assert summary["stop_line"][
        "existing_export_stop_writing_and_rollback_baseline_ready"
    ] is False


def test_export_rollback_handoff_rejects_non_object_acceptance_gap_layers():
    module = _load_module()
    acceptance_gap = _acceptance_gap_summary()
    acceptance_gap["evidence_layers"] = ["not-an-object"]
    summary = _summary(module, acceptance_gap_summary=acceptance_gap)

    assert summary["checks"]["existing_export_stop_writing_and_rollback_baseline"][
        "acceptance_gap_evidence_layers_are_objects"
    ] is False
    assert summary["stop_line"][
        "existing_export_stop_writing_and_rollback_baseline_ready"
    ] is False


def test_export_rollback_handoff_rejects_collapsed_rollback_and_stop_writing_jobs():
    module = _load_module()
    rollback = _published_full_rollback_summary()
    rollback["export_job_id"] = "dec6b422-735a-4eb3-9287-f7130923f9e9"
    summary = _summary(module, published_full_rollback_summary=rollback)

    assert summary["checks"]["existing_export_stop_writing_and_rollback_baseline"][
        "published_rollback_job_stays_distinct_from_stop_writing_artifact"
    ] is False
    assert summary["stop_line"][
        "existing_export_stop_writing_and_rollback_baseline_ready"
    ] is False


def test_export_rollback_handoff_rejects_non_string_distinct_job_ids():
    module = _load_module()
    stop_writing = _export_stop_writing_summary()
    rollback = _published_full_rollback_summary()
    stop_writing["accepted_scope"]["job_id"] = 1
    rollback["export_job_id"] = 2
    summary = _summary(
        module,
        export_stop_writing_summary=stop_writing,
        published_full_rollback_summary=rollback,
    )

    assert summary["checks"]["existing_export_stop_writing_and_rollback_baseline"][
        "published_rollback_job_stays_distinct_from_stop_writing_artifact"
    ] is False
    assert summary["stop_line"][
        "existing_export_stop_writing_and_rollback_baseline_ready"
    ] is False


def test_export_rollback_handoff_requires_green_rollback_download_surfaces():
    module = _load_module()
    rollback = _published_full_rollback_summary()
    rollback["restored_export_download_status"] = 404
    summary = _summary(module, published_full_rollback_summary=rollback)

    assert summary["checks"]["existing_export_stop_writing_and_rollback_baseline"][
        "published_rollback_bundle_is_green_for_export_read_surfaces"
    ] is False
    assert summary["stop_line"][
        "existing_export_stop_writing_and_rollback_baseline_ready"
    ] is False


def test_export_rollback_handoff_requires_same_artifact_python_rollback_probe():
    module = _load_module()
    same_artifact = _export_same_artifact_python_rollback_summary()
    same_artifact["stop_line"][
        "same_accepted_export_artifact_python_rollback_discoverable"
    ] = False
    summary = _summary(
        module, export_same_artifact_python_rollback_summary=same_artifact
    )

    assert summary["checks"]["existing_export_stop_writing_and_rollback_baseline"][
        "same_accepted_export_artifact_python_rollback_is_green"
    ] is False
    assert summary["stop_line"][
        "existing_export_stop_writing_and_rollback_baseline_ready"
    ] is False


def test_export_rollback_handoff_rejects_bool_stop_writing_size():
    module = _load_module()
    stop_writing = _export_stop_writing_summary()
    same_artifact = _export_same_artifact_python_rollback_summary()
    stop_writing["accepted_scope"]["size_bytes"] = True
    same_artifact["accepted_export_artifact"]["expected_size_bytes"] = True
    summary = _summary(
        module,
        export_stop_writing_summary=stop_writing,
        export_same_artifact_python_rollback_summary=same_artifact,
    )

    assert summary["checks"]["existing_export_stop_writing_and_rollback_baseline"][
        "same_accepted_export_artifact_python_rollback_is_green"
    ] is False
    assert summary["stop_line"][
        "existing_export_stop_writing_and_rollback_baseline_ready"
    ] is False


def test_export_rollback_handoff_requires_docs_to_name_same_artifact_proof_shape():
    module = _load_module()
    checklist = _export_proof_checklist_text().replace(
        "records that the same accepted export artifact is now Python-rollback\n"
        "discoverable via",
        "records that export rollback checks happen later",
        1,
    )
    summary = _summary(module, export_proof_checklist=checklist)

    assert summary["checks"]["docs_index"][
        "export_checklist_defines_rollback_handoff_proof_shape"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_export_rollback_handoff_requires_external_signoff_pending_boundary():
    module = _load_module()
    packet = module.ROUTE_OWNER_APPROVAL_PACKET.read_text().replace(
        "keeps the ADR pending until cleaner-handoff proof exists",
        "marks the ADR ready immediately",
        1,
    )
    summary = _summary(module, route_owner_approval_packet=packet)

    assert summary["checks"]["external_signoff_boundary"][
        "route_owner_packet_keeps_storage_signoff_pending"
    ] is False
    assert summary["stop_line"]["external_signoff_boundary_ready"] is False


def test_export_rollback_handoff_requires_route_owner_manifest_to_keep_storage_owner_python():
    module = _load_module()
    manifest = module.ROUTE_OWNER_MANIFEST.read_text().replace(
        "Python storage/archive residuals remain below ingress",
        "Rust storage/archive residuals are complete",
        1,
    )
    summary = _summary(module, route_owner_manifest=manifest)

    assert summary["checks"]["route_owner_manifest_boundary"][
        "route_owner_manifest_keeps_export_storage_owner_python_until_signoff"
    ] is False
    assert summary["stop_line"]["route_owner_manifest_boundary_ready"] is False
    assert summary["stop_line"]["export_rollback_handoff_acceptance_shape_ready"] is False


def test_export_rollback_handoff_stays_not_ready_until_real_evidence_exists():
    module = _load_module()
    summary = _summary(module)
    assert all(
        value
        for key, value in summary["stop_line"].items()
        if key != "phase_e_export_rollback_handoff_acceptance_ready"
    )
    assert summary["stop_line"][
        "phase_e_export_rollback_handoff_acceptance_ready"
    ] is False
    assert summary["stop_line"]["export_rollback_handoff_acceptance_shape_ready"] is True
