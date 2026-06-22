from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_same_effects_python_rollback_visibility_truth",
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
        "python_backup_restore_service": (
            REPO_ROOT / "backend/app/services/backup_restore.py"
        ).read_text(),
        "control_plane_rollback_runbook": (
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "storage_artifact_handoff_fixture": (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
        ).read_text(),
        "restore_execution_effects_packet_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_execution_effects_packet_truth.py"
        ).read_text(),
        "acceptance_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
        ).read_text(),
        "restore_same_effects_visibility_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/restore_same_effects_visibility_readiness.rs"
        ).read_text(),
        "restore_same_effects_visibility_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/restore_same_effects_visibility_readiness_probe.rs"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "same_effects_visibility_packet_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_same_effects_python_rollback_visibility_shape_ready_but_live_gate_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "python_same_upload_visibility_helper_shape_ready": True,
        "restore_route_specific_rollback_shape_ready": True,
        "owner_contract_keeps_same_effects_visibility_below_handoff": True,
        "restore_execution_effects_packet_dependency_ready": True,
        "after_effects_acceptance_links_same_effects_visibility_ready": True,
        "restore_same_effects_visibility_readiness_ready": True,
        "docs_index_ready": True,
        "restore_same_effects_python_rollback_visibility_truth_ready": True,
    }
    assert summary["same_effects_python_rollback_visibility_gates"] == {
        "restore_same_effects_python_rollback_visibility_truth_ready": True,
        "restore_same_effects_visibility_readiness_ready": True,
        "same_effects_python_rollback_visibility_shape_ready": True,
        "same_effects_python_rollback_visibility_ready": False,
        "rust_restore_execution_effects_packet_ready": False,
        "official_restore_worker_image_proof_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["files"]["restore_same_effects_visibility_readiness_rs"] == (
        "rust/crates/api-shell/src/restore_same_effects_visibility_readiness.rs"
    )
    assert summary["files"]["restore_same_effects_visibility_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/restore_same_effects_visibility_readiness_probe.rs"
    )
    assert summary["restore_same_effects_visibility_readiness"] == {
        "restore_same_effects_visibility_readiness_ready": True,
        "visibility_packet_shape_ready": True,
        "required_fields_ready": True,
        "visibility_validation_ready": True,
        "proof_dependency_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/restore_same_effects_visibility_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/restore_same_effects_visibility_readiness_probe.rs"
        ),
        "rollback_after_rust_restore_effects_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore same-effects Python rollback visibility readiness is Rust "
            "proof-shape evidence only; it does not prove rollback after Rust "
            "restore effects, uploads extraction owner transfer, restore runtime "
            "handoff, storage/artifact handoff, broad /api, or Python retirement."
        ),
    }
    assert summary["checks"]["restore_same_effects_visibility_readiness"] == (
        summary["restore_same_effects_visibility_readiness"]
    )
    assert summary["required_live_visibility_packet_fields"] == [
        "user_id",
        "job_id",
        "filename",
        "staged_upload_files",
        "replaced_existing_uploads",
        "queued_rebuild_jobs",
        "python_rollback_route_target",
        "python_visible_upload_paths",
        "fallback_reextraction_observed",
        "orphan_upload_paths_observed",
    ]
    assert any(
        "does not prove same-effects Python rollback visibility" in claim
        for claim in summary["non_claims"]
    )


def _visibility_packet_summary(
    *,
    non_claims: list[str] | None = None,
    packet: dict | None = None,
):
    packet = packet or {
        "user_id": "11111111-1111-4111-8111-111111111111",
        "job_id": "22222222-2222-4222-8222-222222222222",
        "filename": "backup.zip",
        "staged_upload_files": ["uploads/images/rust-restored.png"],
        "replaced_existing_uploads": True,
        "queued_rebuild_jobs": [{"character_id": "c", "job_id": "j"}],
        "python_rollback_route_target": "python-api",
        "python_visible_upload_paths": ["uploads/images/rust-restored.png"],
        "fallback_reextraction_observed": False,
        "orphan_upload_paths_observed": False,
    }
    return {
        "stop_line": {
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
        },
        "visibility_packet": packet,
        "non_claims": non_claims
        or [
            "It does not prove rollback after Rust restore effects.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_live_visibility_packet_can_satisfy_same_effects_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        same_effects_visibility_packet_summary=_visibility_packet_summary(),
    )

    assert summary["checks"]["same_effects_visibility_live_packet"] == {
        "official_restore_worker_image_proof_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
        "live_visibility_packet_field_shape_ready": True,
        "live_visibility_packet_nonclaims_preserved": True,
    }
    assert summary["same_effects_python_rollback_visibility_gates"][
        "same_effects_python_rollback_visibility_ready"
    ] is True
    assert summary["same_effects_python_rollback_visibility_gates"][
        "rollback_after_rust_restore_effects_ready"
    ] is False
    assert summary["same_effects_python_rollback_visibility_gates"][
        "storage_artifact_handoff_ready"
    ] is False
    assert summary["same_effects_python_rollback_visibility_gates"][
        "broad_public_api_cutover_ready"
    ] is False


def test_live_visibility_packet_with_extra_python_visible_path_does_not_satisfy_gate():
    module = _load_module()
    packet = _visibility_packet_summary()["visibility_packet"]
    packet["python_visible_upload_paths"] = [
        "uploads/images/rust-restored.png",
        "uploads/images/fallback-copy.png",
    ]
    summary = _summary(
        module,
        same_effects_visibility_packet_summary=_visibility_packet_summary(packet=packet),
    )

    assert summary["checks"]["same_effects_visibility_live_packet"][
        "live_visibility_packet_field_shape_ready"
    ] is False
    assert summary["same_effects_python_rollback_visibility_gates"][
        "same_effects_python_rollback_visibility_ready"
    ] is False


def test_live_visibility_packet_without_nonclaims_does_not_satisfy_gate():
    module = _load_module()
    summary = _summary(
        module,
        same_effects_visibility_packet_summary=_visibility_packet_summary(
            non_claims=["Storage handoff is ready."]
        ),
    )

    assert summary["checks"]["same_effects_visibility_live_packet"][
        "live_visibility_packet_nonclaims_preserved"
    ] is False
    assert summary["same_effects_python_rollback_visibility_gates"][
        "same_effects_python_rollback_visibility_ready"
    ] is False


def test_missing_python_visibility_path_confinement_fails_visibility_gate():
    module = _load_module()
    service = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        python_backup_restore_service=service.replace(
            "if not candidate_path.is_relative_to(uploads_root):",
            "if False:",
        ),
    )

    assert summary["checks"]["python_visibility"][
        "python_visibility_helper_reuses_same_user_upload_root_and_rejects_escapes"
    ] is False
    assert summary["stop_line"]["python_same_upload_visibility_helper_shape_ready"] is False


def test_missing_same_effects_packet_consumption_fails_visibility_gate():
    module = _load_module()
    service = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        python_backup_restore_service=service.replace(
            '"queued_rebuild_jobs"',
            '"queued_rebuild_jobs_removed"',
        ),
    )

    assert summary["checks"]["python_visibility"][
        "python_same_effects_visibility_packet_consumes_execute_identity_and_effects"
    ] is False
    assert summary["stop_line"]["python_same_upload_visibility_helper_shape_ready"] is False


def test_missing_route_specific_rollback_nonclaim_fails_runbook_gate():
    module = _load_module()
    runbook = (
        REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
    ).read_text()
    summary = _summary(
        module,
        control_plane_rollback_runbook=runbook.replace(
            "not prove rollback-after-Rust-effects evidence",
            "rollback evidence handled elsewhere",
        ),
    )

    assert summary["checks"]["rollback_runbook"][
        "restore_rollback_checklist_preserves_jobs_observability_without_broad_cutover"
    ] is False
    assert summary["stop_line"]["restore_route_specific_rollback_shape_ready"] is False


def test_missing_storage_contract_rollback_gate_fails_owner_contract_gate():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_handoff_fixture=fixture.replace(
            '"rollback_after_rust_restore_effects"',
            '"rollback_after_restore_effects_removed"',
        ),
    )

    assert summary["checks"]["owner_contract"][
        "restore_storage_contract_keeps_same_effects_visibility_below_handoff"
    ] is False
    assert summary["stop_line"]["owner_contract_keeps_same_effects_visibility_below_handoff"] is False


def test_missing_execution_packet_dependency_fails_dependency_gate():
    module = _load_module()
    audit = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_execution_effects_packet_truth.py"
    ).read_text()
    summary = _summary(
        module,
        restore_execution_effects_packet_audit=audit.replace(
            '"staged_upload_files"',
            '"staged_upload_files_removed"',
        ),
    )

    assert summary["checks"]["execution_packet"][
        "execution_effects_packet_names_same_live_packet_fields"
    ] is False
    assert summary["stop_line"]["restore_execution_effects_packet_dependency_ready"] is False


def test_acceptance_shape_must_require_same_effects_visibility():
    module = _load_module()
    acceptance = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
    ).read_text()
    summary = _summary(
        module,
        acceptance_audit=acceptance.replace(
            '"id": "same_effects_python_rollback_visibility"',
            '"id": "same_effects_visibility_removed"',
        ),
    )

    assert summary["checks"]["acceptance_shape"][
        "after_effects_acceptance_requires_same_effects_python_rollback_visibility"
    ] is False
    assert summary["stop_line"][
        "after_effects_acceptance_links_same_effects_visibility_ready"
    ] is False


def test_docs_missing_false_live_gate_fails_docs_index():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "same_effects_python_rollback_visibility_ready=false",
            "same_effects_python_rollback_visibility_ready=true",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_indexes_same_effects_visibility_command_and_current_packet"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_readiness_source_must_keep_false_handoff_gates():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_same_effects_visibility_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_same_effects_visibility_readiness_rs=readiness.replace(
            "broad_public_api_cutover_ready: false",
            "broad_public_api_cutover_ready: true",
        ),
    )

    readiness_summary = summary["restore_same_effects_visibility_readiness"]
    assert readiness_summary["false_handoff_gates_preserved"] is False
    assert readiness_summary["restore_same_effects_visibility_readiness_ready"] is False
    assert readiness_summary["broad_public_api_cutover_ready"] is False
    assert readiness_summary["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["restore_same_effects_visibility_readiness_ready"]
        is False
    )


def test_readiness_probe_must_keep_execution_packet_proof_gate():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/restore_same_effects_visibility_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_same_effects_visibility_readiness_probe_rs=probe.replace(
            "--execution-effects-packet-proof",
            "--execution-effects-proof-removed",
        ),
    )

    readiness_summary = summary["restore_same_effects_visibility_readiness"]
    assert readiness_summary["probe_ready"] is False
    assert readiness_summary["restore_same_effects_visibility_readiness_ready"] is False
    assert readiness_summary["restore_runtime_handoff_ready"] is False
    assert readiness_summary["storage_artifact_handoff_ready"] is False
