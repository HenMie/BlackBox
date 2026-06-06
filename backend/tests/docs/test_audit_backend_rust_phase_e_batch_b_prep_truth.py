from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_phase_e_batch_b_prep_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_batch_b_prep_truth",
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
        "backup_restore": (REPO_ROOT / "backend/app/services/backup_restore.py").read_text(),
        "backup_router_tests": (REPO_ROOT / "backend/tests/api/test_backup_router.py").read_text(),
        "media_router": (REPO_ROOT / "backend/app/routers/media.py").read_text(),
        "media_router_tests": (
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        "media_service": (REPO_ROOT / "backend/app/services/media.py").read_text(),
        "image_gen_service": (REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        "rust_candidate_write": (REPO_ROOT / "backend/app/services/rust_candidate_write.py").read_text(),
        "rust_api_app": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "rust_candidate_write_service": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "rust_public_api_backup": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
        ).read_text(),
        "rust_public_api_media": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
        ).read_text(),
        "rust_public_api_mod": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "rust_restore_archive": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
        ).read_text(),
        "rust_restore_closeout_plan": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
        ).read_text(),
        "rust_media_storage_path": (
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        "rust_media_asset": (
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        "rust_message_media": (
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        "rust_media_upload": (
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        "runtime_domain_ownership": (REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs").read_text(),
        "phase_e_execution_board": (REPO_ROOT / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md").read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase_e_batch_b_prep_truth_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["landed_rust_slice"] == (
        "backup_restore_vector_rebuild_followup + "
            "restore_start_job_emitter_route_validation_prep + "
            "restore_archive_preflight_adapter_prep + "
            "restore_upload_stage_adapter_prep + "
            "restore_closeout_plan_adapter_prep + "
            "restore_public_trigger_exact_match_ingress + "
        "restore_archive_readability_import_profile_normalization_preflight_stage_prep + "
        "restore_closeout_plan_prep + "
        "media_metadata_guarded_storage_path_materializer + "
        "media_file_write_delete_visibility_prep + "
        "media_asset_create_delete_list_lookup_prep + "
        "message_media_link_display_order_validation_prep + media_upload_composite_prep + "
        "media_upload_public_route_candidate_validator_prep + "
        "common_media_upload_image_pdf_video_audio_signature_guard + "
        "media_upload_same_user_delete_gate_prep + "
        "generated_image_rollback_visibility_prepare_prep"
    )
    assert summary["batch_b_scope"] == [
        "restore_runtime_and_import_closeout_remain_python_owned",
        "candidate_write_restore_start_job_emitter_prep_is_rust_internal",
        "rust_public_restore_trigger_handler_is_exact_match_ingress_only",
        "rust_restore_archive_readability_import_profile_normalization_preflight_stage_prep_is_internal_only",
        "candidate_write_restore_archive_preflight_adapter_is_internal_only",
        "restore_closeout_plan_is_rust_prep_only_below_python_task_closeout",
        "upload_media_route_file_db_and_generated_image_storage_remain_python_owned",
        "rust_media_metadata_guard_path_materializer_file_asset_and_upload_helpers_are_prep_only",
        "landed_restore_slices_remain_internal_prep_only",
    ]
    assert summary["stop_line"] == {
        "sources_ready": True,
        "phase_e_board_ready": True,
        "route_owner_manifest_ready": True,
        "readme_ready": True,
        "verification_ready": True,
        "phase_e_batch_b_prep_truth_ready": True,
    }
    assert summary["phase_e_batch_b_current"] == {
        "phase_e_batch_b_current_ready": False,
        "restore_closeout_current_ready": False,
        "restore_closeout_parity_truth_ready": False,
        "restore_closeout_downstream_gates_preserved": False,
        "phase_e_batch_b_nonclaims_preserved": False,
    }
    assert "phase e batch b restore/upload prep truth is explicit and executable" in summary["conclusion"].lower()
    assert "restore-start job-emitter prep helper" in summary["conclusion"]
    assert "rejects non-basename archive filenames before ownership gate/service lookup/enqueue" in summary["conclusion"]
    assert "public restore trigger exact-match ingress/job-emitter helper" in summary["conclusion"]
    assert "rejects non-basename archive filenames before backup-list lookup/restore-start service lookup" in summary["conclusion"]
    assert "restore_archive readability/import/profile/normalization/preflight/stage prep" in summary["conclusion"]
    assert "archive preflight adapter with `user_id`/`filename` identity echo validation" in summary["conclusion"]
    assert "upload-stage adapter with `user_id`/`filename` identity echo validation" in summary["conclusion"]
    assert "/_internal/candidate-write/restore/archive-preflight" in summary["conclusion"]
    assert "/_internal/candidate-write/restore/closeout-plan" in summary["conclusion"]
    assert "plan import table row counts plus rebuild character ids, user-profile retention, and Python import-row normalization" in summary["conclusion"]
    assert "non-mutating preflight summary" in summary["conclusion"]
    assert "restore_closeout_plan can preflight completed/failed" in summary["conclusion"]
    assert "closeout-plan adapter with `user_id`/`job_id` identity echo validation" in summary["conclusion"]
    assert "repo-local restore ingress compatibility" in summary["conclusion"]
    assert "direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary" in summary["conclusion"]
    assert "generated-image rollback visibility prepare evidence" in summary["conclusion"]


def _restore_closeout_summary(
    *,
    restore_closeout_current: dict | None = None,
    gates: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "restore_closeout_current": restore_closeout_current
        or {
            "restore_closeout_current_ready": True,
        },
        "stop_line": {
            "restore_closeout_plan_parity_truth_ready": True,
        },
        "restore_closeout_plan_gates": gates
        or {
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims
        or [
            "live restore/import status closeout handoff remains unproven",
            "restore runtime handoff remains false",
            "storage/artifact handoff remains false",
            "Python retirement remains false",
        ],
    }


def test_restore_closeout_summary_can_satisfy_batch_b_current_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        restore_closeout_summary=_restore_closeout_summary(),
    )

    assert summary["phase_e_batch_b_current"] == {
        "phase_e_batch_b_current_ready": True,
        "restore_closeout_current_ready": True,
        "restore_closeout_parity_truth_ready": True,
        "restore_closeout_downstream_gates_preserved": True,
        "phase_e_batch_b_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is True


def test_restore_closeout_summary_rejects_missing_current_evidence():
    module = _load_module()
    summary = _summary(
        module,
        restore_closeout_summary=_restore_closeout_summary(
            restore_closeout_current={"restore_closeout_current_ready": False},
        ),
    )

    assert summary["phase_e_batch_b_current"][
        "restore_closeout_current_ready"
    ] is False
    assert summary["phase_e_batch_b_current"][
        "phase_e_batch_b_current_ready"
    ] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is True


def test_restore_closeout_summary_rejects_runtime_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        restore_closeout_summary=_restore_closeout_summary(
            gates={
                "restore_runtime_handoff_ready": True,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": False,
            },
        ),
    )

    assert summary["phase_e_batch_b_current"][
        "restore_closeout_downstream_gates_preserved"
    ] is False
    assert summary["phase_e_batch_b_current"][
        "phase_e_batch_b_current_ready"
    ] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is True


def test_restore_closeout_summary_rejects_current_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        restore_closeout_summary=_restore_closeout_summary(
            non_claims=[
                "restore closeout current evidence proves all handoffs complete",
            ],
        ),
    )

    assert summary["phase_e_batch_b_current"][
        "phase_e_batch_b_nonclaims_preserved"
    ] is False
    assert summary["phase_e_batch_b_current"][
        "phase_e_batch_b_current_ready"
    ] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is True


def test_restore_router_missing_taskiq_enqueue_fails_audit():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=router.replace(
            "await restore_user_task.kiq(str(user.id), body.filename)",
            "await some_other_task()",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_restore_router_missing_candidate_start_identity_validation_fails_audit():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=router.replace(
            "job_id = _validate_candidate_restore_start_payload(rust_payload)",
            "job_id = uuid.UUID(str(rust_payload.get(\"job_id\")))",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_restore_router_missing_start_job_identity_validation_fails_audit():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=router.replace(
            "expected_job_type=JobType.RESTORE",
            "expected_job_type=JobType.BACKUP",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_restore_router_missing_exact_start_key_validation_fails_audit():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=router.replace(
            'expected_keys={"job_id", "status", "message"}',
            'expected_keys={"job_id", "status", "message", "warnings"}',
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_import_route_missing_request_scoped_closeout_fails_audit():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=router.replace(
            "result = await import_user_data(db, user.id, str(tmp_path), mode=mode)",
            "result = await import_in_background()",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_phase_e_doc_missing_restore_stop_line_fails_audit():
    module = _load_module()
    doc = (REPO_ROOT / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md").read_text()
    summary = _summary(
        module,
        phase_e_execution_board=doc.replace(
            "import 仍是 request-scoped `import_user_data(...)` closeout，不是单独 Rust/TaskIQ restore runtime",
            "import is now a separate Rust restore runtime",
            1,
        ),
    )

    assert summary["stop_line"]["phase_e_board_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_route_owner_manifest_restore_import_flip_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
            "restore worker/closeout) | Python | production | Python | Python | "
            "Python | Python | Python |",
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
            "restore worker/closeout) | hybrid (gateway exact-match → Rust) | "
            "production | Rust | Rust | Rust | Rust | Python |",
            1,
        ),
    )

    assert summary["checks"]["route_owner_manifest"][
        "restore_trigger_ingress_is_rust_exact_match_below_python_runtime"
    ] is False
    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_route_owner_manifest_media_storage_flip_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match GET/OPTIONS → Rust) | production metadata-list exception with candidate_write internal helpers | hybrid (Rust metadata-list read plus direct upload/delete sidecars and candidate_write MediaAsset upload/delete helpers and list/lookup truth; Python production public writes/file-serving/generated-image runtime) | Python | n/a | Python (Rust direct upload/delete sidecars and candidate_write file write/delete/visibility prep only; no storage handoff) | Python |",
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match → Rust) | "
            "production | Rust | Rust | n/a | Rust | Python |",
            1,
        ),
    )

    assert summary["checks"]["route_owner_manifest"][
        "media_route_family_stays_python_owned_below_candidate_write_prep"
    ] is False
    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_verification_missing_public_cutover_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "it does **not** prove public `/api/v1/data` or `/api/v1/media` cutover",
            "it does **not** prove public cutover progress",
            1,
        ),
    )

    assert summary["stop_line"]["verification_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_storage_path_materializer_missing_route_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/media/storage-path/materialize"',
            '"/_internal/media/storage-path/removed"',
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_app_missing_internal_followup_route_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue"',
            '"/_internal/candidate-write/backup-restore/vector-rebuilds/removed"',
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_public_restore_route_filename_validation_missing_fails_audit():
    module = _load_module()
    rust_public_api_backup = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_public_api_backup=rust_public_api_backup.replace(
            "if !is_restore_archive_filename(&body.filename)",
            "if false",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_public_restore_route_missing_fails_audit():
    module = _load_module()
    rust_public_api_mod = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_public_api_mod=rust_public_api_mod.replace(
            '"/api/v1/data/restore"',
            '"/api/v1/data/restore-removed"',
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_start_route_validation_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "if !is_restore_archive_filename(&request.filename) {\n"
            "        return Err(validation_error(RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR));\n"
            "    }\n"
            "    let service = state",
            "// restore-start route validation removed\n    let service = state",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_start_route_validation_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_candidate_write_restore_start_invalid_filename_before_service_lookup",
            "router_removed_candidate_write_restore_start_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_start_basename_guard_missing_fails_audit():
    module = _load_module()
    rust_candidate_write_service = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write_service=rust_candidate_write_service.replace(
            "validate_restore_archive_filename(&request.filename)?;",
            "// restore filename guard removed",
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_restore_upload_stage_visibility_guard_missing_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "def _candidate_upload_stage_files_are_visible(",
            "def _candidate_upload_stage_files_are_unchecked(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_restore_upload_stage_visibility_fallback_missing_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "Rust restore upload-stage response matched Python restore upload plan but staged files were not visible under the Python uploads directory",
            "Rust restore upload-stage visibility unchecked",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_archive_safety_reader_missing_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "inspect_restore_archive_rejects_unsafe_upload_paths",
            "inspect_restore_archive_no_longer_checks_unsafe_upload_paths",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_missing_data_guard_missing_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let inspection = RestoreArchiveInspection { data_json_tables: vec![], upload_file_entries: vec![] };",
            1,
        )
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_pre_inspection_stage_mutation_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    fs::remove_dir_all(stage_dir)\n"
            "        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_pre_inspection_backup_mutation_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let _ = fs::remove_dir_all(backup_dir);\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_pre_inspection_upload_mutation_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let _ = fs::remove_dir_all(uploads_dir);\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_pre_inspection_restore_mutation_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    restore_uploads_from_backup(backup_dir, uploads_dir)?;\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_pre_inspection_same_domain_rename_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    fs::rename(stage_dir, backup_dir)\n"
            "        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_pre_inspection_unpack_mutation_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    open_restore_archive(archive_path)?.unpack(stage_dir)\n"
            "        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_pre_inspection_hard_link_mutation_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            "let backup_dir = backup_dir.as_ref();\n\n"
            "    fs::hard_link(uploads_dir.join(\"x\"), stage_dir.join(\"x\"))\n"
            "        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;\n"
            "    let inspection = inspect_restore_archive(archive_path)?;",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_between_inspection_and_guard_mutation_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "let inspection = inspect_restore_archive(archive_path)?;\n\n"
            "    if inspection.upload_file_entries.is_empty() {",
            "let inspection = inspect_restore_archive(archive_path)?;\n\n"
            "    let _ = fs::hard_link(uploads_dir.join(\"x\"), stage_dir.join(\"x\"));\n"
            "    if inspection.upload_file_entries.is_empty() {",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_upload_stage_pre_no_upload_swap_mutation_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "if stage_dir.exists() {",
            "fs::rename(uploads_dir, backup_dir)\n"
            "        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;\n"
            "    if stage_dir.exists() {",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_archive_import_plan_missing_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "plan_restore_import_from_archive_counts_tables_and_rebuild_ids",
            "plan_restore_import_from_archive_no_longer_counts_tables_and_rebuild_ids",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_archive_normalization_plan_missing_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "plan_restore_import_from_archive_previews_python_row_normalization",
            "plan_restore_import_from_archive_no_longer_previews_python_row_normalization",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_restore_import_normalization_source_missing_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "def _normalize_import_rows(",
            "def _normalize_import_rows_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_restore_followup_queue_order_guard_missing_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "if queued_positions != sorted(queued_positions):",
            "if queued_positions == sorted(queued_positions):",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_restore_followup_nil_id_guard_missing_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "if character_uuid.int == 0 or job_uuid.int == 0:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_restore_followup_nil_requested_id_filter_missing_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "character_id for character_id in dict.fromkeys(character_ids) if character_id.int != 0",
            "list(dict.fromkeys(character_ids))",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_restore_followup_warning_alignment_guard_missing_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "if len(warnings) != len(missing_character_ids):",
            "if len(warnings) < 0:",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_archive_profile_retention_plan_missing_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "plan_restore_import_from_archive_preserves_existing_profiles_when_missing",
            "plan_restore_import_from_archive_no_longer_preserves_existing_profiles",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_archive_preflight_missing_fails_audit():
    module = _load_module()
    rust_restore_archive = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive=rust_restore_archive.replace(
            "plan_restore_archive_preflight(",
            "plan_restore_archive_preflight_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_archive_preflight_adapter_route_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/candidate-write/restore/archive-preflight"',
            '"/_internal/candidate-write/restore/archive-preflight-removed"',
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_restore_archive_preflight_wrapper_missing_fails_audit():
    module = _load_module()
    rust_candidate_write = (
        REPO_ROOT / "backend/app/services/rust_candidate_write.py"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=rust_candidate_write.replace(
            "async def plan_candidate_restore_archive_preflight(",
            "async def plan_candidate_restore_archive_preflight_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_restore_from_backup_missing_candidate_archive_preflight_usage_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "await _candidate_restore_archive_preflight_or_none(",
            "await _python_restore_archive_preflight_or_none(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_restore_from_backup_missing_candidate_archive_preflight_validation_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "def _validate_restore_archive_preflight_payload(",
            "def _validate_restore_archive_preflight_payload_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_restore_closeout_plan_wrapper_missing_fails_audit():
    module = _load_module()
    rust_candidate_write = (
        REPO_ROOT / "backend/app/services/rust_candidate_write.py"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=rust_candidate_write.replace(
            "async def plan_candidate_restore_closeout(",
            "async def plan_candidate_restore_closeout_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_restore_user_task_missing_candidate_closeout_plan_usage_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "closeout_plan = await _candidate_restore_closeout_plan_or_none(",
            "closeout_plan = None",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_restore_user_task_missing_candidate_closeout_plan_validation_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "def _validate_candidate_restore_closeout_plan(",
            "def _validate_candidate_restore_closeout_plan_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_closeout_plan_adapter_route_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/candidate-write/restore/closeout-plan"',
            '"/_internal/candidate-write/restore/closeout-plan-removed"',
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_closeout_plan_missing_fails_audit():
    module = _load_module()
    rust_restore_closeout_plan = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_closeout_plan=rust_restore_closeout_plan.replace(
            "plan_restore_job_closeout(",
            "plan_restore_job_closeout_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_restore_runtime_closeout_plan_missing_fails_audit():
    module = _load_module()
    rust_restore_closeout_plan = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_closeout_plan=rust_restore_closeout_plan.replace(
            "plan_restore_runtime_closeout(",
            "plan_restore_runtime_closeout_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_upload_public_gate_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs").read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "validates_public_route_candidate_upload_gate",
            "removed_public_route_candidate_upload_gate",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_upload_delete_order_regression_fails_audit():
    module = _load_module()
    rust_media_upload = (REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs").read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "let asset_response = delete_media_asset(pool, &asset_request).await?;",
            "let removed_asset_response = delete_media_asset(pool, &asset_request).await?;",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_upload_delete_file_preservation_regression_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs").read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "async fn delete_media_upload_preserves_file_when_asset_delete_errors()",
            "async fn removed_delete_media_upload_preserves_file_when_asset_delete_errors()",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False



def test_python_storage_path_shape_guard_missing_fails_audit():
    module = _load_module()
    media_service = (REPO_ROOT / "backend/app/services/media.py").read_text()

    summary = _summary(
        module,
        media_service=media_service.replace(
            "len(parts) != 5",
            "len(parts) > 2",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_python_storage_path_filename_contract_missing_fails_audit():
    module = _load_module()
    media_service = (REPO_ROOT / "backend/app/services/media.py").read_text()

    summary = _summary(
        module,
        media_service=media_service.replace(
            'expected_filename_pattern = rf"[0-9a-f]{{8}}_{re.escape(expected_safe_name)}"',
            'expected_filename_pattern = rf"{re.escape(expected_safe_name)}"',
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_upload_delete_file_delete_ack_missing_fails_audit():
    module = _load_module()
    media_service = (REPO_ROOT / "backend/app/services/media.py").read_text()

    summary = _summary(
        module,
        media_service=media_service.replace(
            "return asset_deleted and file_deleted",
            "return asset_deleted",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_upload_false_ack_regressions_missing_fail_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_validate_media_upload_public_route_candidate_for_candidate_runtime_returns_false_when_rust_rejects_public_route_candidate",
            "test_removed_public_route_false_ack_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_upload_file_delete_false_ack_regression_missing_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_delete_media_upload_for_candidate_runtime_returns_false_when_file_delete_misses",
            "test_removed_delete_upload_file_delete_miss_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_generated_image_upload_metadata_gate_missing_fails_audit():
    module = _load_module()
    image_gen_service = (REPO_ROOT / "backend/app/services/image_gen.py").read_text()

    summary = _summary(
        module,
        image_gen_service=image_gen_service.replace(
            "asset.storage_path != storage_path",
            "asset.storage_path == storage_path",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_generated_image_rollback_visibility_prepare_route_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/media/generated-image/rollback-visibility/prepare"',
            '"/_internal/media/generated-image/rollback-visibility/removed"',
            rust_api_app.count('"/_internal/media/generated-image/rollback-visibility/prepare"'),
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_generated_image_rollback_visibility_prepare_materializer_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "pub fn materialize_generated_image_rollback_visibility_prepare(",
            "pub fn materialize_removed_generated_image_rollback_visibility_prepare(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_asset_create_route_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_media_asset_create_request(&request).map_err(map_media_asset_error)?;",
            "// media asset create validation moved after database pool lookup",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_asset_create_invalid_payload_order_regression_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_media_asset_create_invalid_payload_before_db_pool",
            "router_removed_internal_media_asset_create_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_asset_delete_route_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_media_asset_delete_request(&request).map_err(map_media_asset_error)?;",
            "// media asset delete validation moved after database pool lookup",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_asset_delete_invalid_payload_order_regression_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_media_asset_delete_invalid_payload_before_db_pool",
            "router_removed_internal_media_asset_delete_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_file_visibility_route_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/media/file/visibility"',
            '"/_internal/media/file/visibility-removed"',
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_file_visibility_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_probes_internal_media_file_visibility_without_db_pool",
            "router_removed_internal_media_file_visibility_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_file_visibility_materializer_missing_fails_audit():
    module = _load_module()
    rust_media_storage_path = (
        REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_media_storage_path=rust_media_storage_path.replace(
            "pub fn probe_media_file_visibility(",
            "pub fn removed_media_file_visibility(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_upload_create_route_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_media_upload_create_request(&request).map_err(map_media_upload_error)?;",
            "// validation moved after database pool lookup",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_upload_create_invalid_payload_order_regression_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_media_upload_create_invalid_payload_before_db_pool",
            "router_removed_internal_media_upload_create_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_upload_public_route_candidate_route_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/media/upload/public-route-candidate/validate"',
            '"/_internal/media/upload/public-route-candidate/removed"',
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_upload_public_route_candidate_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_validates_internal_media_upload_public_route_candidate_without_db_pool",
            "router_removed_internal_media_upload_public_route_candidate_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_upload_public_route_candidate_materializer_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs").read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "pub fn materialize_media_upload_public_route_candidate_validation(",
            "pub fn removed_media_upload_public_route_candidate_validation(",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_message_media_owner_gate_route_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/message-media/owner-gate",',
            '"/_internal/message-media/owner-gate-removed",',
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_message_media_owner_gate_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_message_media_owner_gate_without_db_pool",
            "router_removed_internal_message_media_owner_gate_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_message_media_link_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_message_media_link_request(&request).map_err(map_message_media_error)?;",
            "// message-media validation moved after database pool lookup",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_message_media_link_validation_order_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_message_media_link_invalid_display_order_before_db_pool",
            "router_removed_internal_message_media_link_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_upload_delete_route_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_media_upload_delete_request(&request).map_err(map_media_upload_error)?;",
            "// delete validation moved after database pool lookup",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_upload_delete_invalid_payload_order_regression_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_media_upload_delete_invalid_payload_before_db_pool",
            "router_removed_internal_media_upload_delete_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_media_upload_delete_same_user_gate_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs").read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "validates_public_route_candidate_delete_gate",
            "removed_public_route_candidate_delete_gate",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_python_truth_regressions_fails_audit():
    module = _load_module()
    router_tests = (REPO_ROOT / "backend/tests/api/test_media_router.py").read_text()

    summary = _summary(
        module,
        media_router_tests=router_tests.replace(
            "test_serve_media_candidate_write_uses_rust_lookup_metadata_without_python_db_read",
            "test_removed_candidate_write_lookup_gate_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_candidate_write_byte_size_gate_fails_audit():
    module = _load_module()
    media_router = (REPO_ROOT / "backend/app/routers/media.py").read_text()

    summary = _summary(
        module,
        media_router=media_router.replace(
            "file_path.stat().st_size != visible_byte_size",
            "file_path.stat().st_size == visible_byte_size",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_candidate_write_upload_metadata_gate_fails_audit():
    module = _load_module()
    media_router = (REPO_ROOT / "backend/app/routers/media.py").read_text()

    summary = _summary(
        module,
        media_router=media_router.replace(
            "asset.storage_path != relative_path",
            "asset.storage_path == relative_path",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_candidate_write_upload_nil_asset_guard_fails_audit():
    module = _load_module()
    media_router = (REPO_ROOT / "backend/app/routers/media.py").read_text()

    summary = _summary(
        module,
        media_router=media_router.replace(
            "Rust media upload created nil asset id",
            "Rust media upload accepted nil asset id",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_candidate_write_upload_metadata_regression_fails_audit():
    module = _load_module()
    router_tests = (REPO_ROOT / "backend/tests/api/test_media_router.py").read_text()

    summary = _summary(
        module,
        media_router_tests=router_tests.replace(
            "test_upload_file_candidate_write_upload_composite_storage_path_mismatch_returns_502",
            "test_removed_candidate_write_upload_composite_storage_path_mismatch_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_candidate_write_upload_nil_asset_regression_fails_audit():
    module = _load_module()
    router_tests = (REPO_ROOT / "backend/tests/api/test_media_router.py").read_text()

    summary = _summary(
        module,
        media_router_tests=router_tests.replace(
            "test_upload_file_candidate_write_upload_composite_nil_asset_id_returns_502",
            "test_removed_candidate_write_upload_composite_nil_asset_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_service_missing_file_delete_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_delete_file_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_media_file_delete_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_service_missing_file_visibility_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_probe_file_visibility_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_media_file_visibility_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_service_missing_create_upload_bool_rollback_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_create_media_upload_for_candidate_runtime_rejects_bool_rollback",
            "test_removed_media_upload_create_bool_rollback_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_service_missing_delete_upload_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_delete_media_upload_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_media_upload_delete_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_service_missing_asset_delete_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_delete_media_asset_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_media_asset_delete_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_service_missing_message_media_owner_gate_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_validate_message_media_owner_gate_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_message_media_owner_gate_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_service_missing_message_media_link_created_at_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_link_message_media_for_candidate_runtime_rejects_invalid_created_at",
            "test_removed_message_media_link_created_at_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_media_router_missing_candidate_write_byte_size_regression_fails_audit():
    module = _load_module()
    router_tests = (REPO_ROOT / "backend/tests/api/test_media_router.py").read_text()

    summary = _summary(
        module,
        media_router_tests=router_tests.replace(
            "test_serve_media_candidate_write_visibility_byte_size_mismatch_returns_502",
            "test_removed_candidate_write_visibility_byte_size_mismatch_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_public_media_route_missing_mime_resolver_regression_fails_audit():
    module = _load_module()
    rust_public_api_media = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_public_api_media=rust_public_api_media.replace(
            "resolve_media_upload_public_route_mime_type(&declared_mime_type, &content_bytes)",
            "declared_mime_type.to_string()",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_png_ihdr_complete_boundary_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "content_bytes.len() < 33",
            "content_bytes.len() < 24",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_png_ihdr_tail_and_crc_regression_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "rejects_png_ihdr_without_data_tail_and_crc_when_claimed_as_png",
            "removed_png_ihdr_tail_and_crc_boundary_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_wav_declared_riff_boundary_regression_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "rejects_wav_fmt_chunk_outside_declared_riff_size_when_claimed_as_wav",
            "removed_wav_declared_riff_boundary_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False


def test_rust_pdf_version_line_boundary_regression_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "rejects_pdf_version_header_without_line_boundary_when_claimed_as_pdf",
            "removed_pdf_version_line_boundary_regression",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] is False
