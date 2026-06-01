from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_restore_execution_effects_packet_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_execution_effects_packet_truth",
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
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "restore_closeout_plan_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
        ).read_text(),
        "acceptance_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_restore_execution_effects_packet_shape_ready_but_live_packet_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "restore_execution_identity_packet_shape_ready": True,
        "restore_execution_effect_result_shape_ready": True,
        "restore_execution_closeout_packet_shape_ready": True,
        "restore_worker_execution_envelope_shape_ready": True,
        "after_effects_acceptance_links_execution_packet_ready": True,
        "docs_index_ready": True,
        "restore_execution_effects_packet_truth_ready": True,
    }
    assert summary["restore_execution_effects_packet_gates"] == {
        "restore_execution_effects_packet_truth_ready": True,
        "rust_restore_execution_effects_packet_shape_ready": True,
        "rust_restore_execution_effects_packet_ready": False,
        "official_restore_worker_image_proof_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["required_live_packet_fields"] == [
        "user_id",
        "job_id",
        "filename",
        "status",
        "staged_upload_files",
        "replaced_existing_uploads",
        "queued_rebuild_jobs",
        "warnings",
        "error",
        "closeout_result",
        "closeout_error_message",
    ]
    assert any(
        "does not prove live Rust restore execution" in claim
        for claim in summary["non_claims"]
    )
    assert "remain false" in summary["conclusion"]


def test_missing_restore_execute_filename_identity_fails_identity_packet_gate():
    module = _load_module()
    candidate = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate.replace(
            '"filename": request.filename',
            '"archive_name": request.filename',
        ),
    )

    assert summary["checks"]["identity_packet"][
        "restore_execute_request_carries_user_job_and_archive_filename"
    ] is False
    assert summary["stop_line"]["restore_execution_identity_packet_shape_ready"] is False
    assert summary["stop_line"]["restore_execution_effects_packet_truth_ready"] is False


def test_missing_staged_upload_files_fails_effect_result_gate():
    module = _load_module()
    candidate = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate.replace(
            "pub staged_upload_files: Vec<String>",
            "pub staged_upload_paths_removed: Vec<String>",
        ),
    )

    assert summary["checks"]["effect_result_packet"][
        "restore_execute_response_carries_runtime_effect_fields"
    ] is False
    assert summary["stop_line"]["restore_execution_effect_result_shape_ready"] is False


def test_missing_response_user_identity_fails_effect_result_gate():
    module = _load_module()
    candidate = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate.replace(
            "pub user_id: String",
            "pub response_user_id_removed: String",
        ),
    )

    assert summary["checks"]["effect_result_packet"][
        "restore_execute_response_carries_runtime_effect_fields"
    ] is False
    assert summary["stop_line"]["restore_execution_effect_result_shape_ready"] is False


def test_missing_closeout_result_serialization_fails_closeout_packet_gate():
    module = _load_module()
    candidate = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate.replace(
            "let result_json = serde_json::to_value(result)?;",
            "let result_json = serde_json::json!({});",
        ),
    )

    assert summary["checks"]["closeout_packet"][
        "restore_completion_serializes_full_execution_result_for_closeout"
    ] is False
    assert summary["stop_line"]["restore_execution_closeout_packet_shape_ready"] is False


def test_missing_restore_worker_same_envelope_execution_fails_worker_gate():
    module = _load_module()
    candidate = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate.replace(
            ".execute_restore_runtime_live(&envelope.kwargs, &config.storage_path)",
            ".execute_restore_runtime_live(&fallback_kwargs, &config.storage_path)",
        ),
    )

    assert summary["checks"]["restore_worker"][
        "restore_worker_dequeues_restore_envelope_and_executes_same_kwargs"
    ] is False
    assert summary["stop_line"]["restore_worker_execution_envelope_shape_ready"] is False


def test_docs_missing_false_live_gate_fails_docs_index():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "rust_restore_execution_effects_packet_ready=false",
            "rust_restore_execution_effects_packet_ready=true",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_indexes_restore_execution_effects_command_and_false_live_gates"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_acceptance_shape_must_keep_restore_execution_packet_required():
    module = _load_module()
    acceptance = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
    ).read_text()
    summary = _summary(
        module,
        acceptance_audit=acceptance.replace(
            '"id": "rust_restore_execution_effects_packet"',
            '"id": "restore_execution_packet_removed"',
        ),
    )

    assert summary["checks"]["acceptance_shape"][
        "after_effects_acceptance_requires_restore_execution_effects_packet"
    ] is False
    assert summary["stop_line"][
        "after_effects_acceptance_links_execution_packet_ready"
    ] is False
