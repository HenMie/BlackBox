from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_media_owner_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_media_owner_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _build_summary(module, **overrides):
    inputs = {
        "chat_service": (REPO_ROOT / "backend/app/services/chat.py").read_text(),
        "image_gen_service": (
            REPO_ROOT / "backend/app/services/image_gen.py"
        ).read_text(),
        "media_router": (REPO_ROOT / "backend/app/routers/media.py").read_text(),
        "media_router_tests": (
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        "media_service": (REPO_ROOT / "backend/app/services/media.py").read_text(),
        "media_model": (REPO_ROOT / "backend/app/models/media.py").read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "rust_api_app": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "rust_public_media": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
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
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (
            REPO_ROOT / "docs/backend-rust/README.md"
        ).read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    inputs.update(overrides)
    return module.build_summary(**inputs)


def test_repo_media_owner_truth_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        chat_service=(REPO_ROOT / "backend/app/services/chat.py").read_text(),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=(
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        rust_public_media=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
        ).read_text(),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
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
        "runtime_sources_ready": True,
        "media_route_sources_ready": True,
        "route_owner_manifest_ready": True,
        "public_route_family_contract_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "media_owner_truth_ready": True,
    }
    assert "media/image owner-boundary truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert "PNG complete IHDR chunk boundary/JPEG SOF/GIF complete logical screen/WebP sized primary chunks/AVIF/PDF version line header plus known sized MP4 video ftyp boxes/M4A sized ftyp box/WebM EBML-sized DocType/Ogg page header plus laced payload/MP3 ID3v2 declared payload/MPEG frame-length/AAC ADTS frame header/WAV RIFF-sized fmt chunk/FLAC STREAMINFO block payload signatures" in summary["conclusion"]
    assert "direct Rust public upload sidecar resolves common image/pdf/video/audio byte signatures before the DB boundary" in summary["conclusion"]
    assert summary["media_current"] == {
        "media_current_ready": False,
        "metadata_list_exception_ready": False,
        "candidate_write_helper_boundary_ready": False,
        "route_family_storage_boundary_ready": False,
        "media_dependency_chain_ready": False,
        "media_nonclaims_preserved": False,
    }


def _media_summary(
    *,
    metadata_list_exception: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "metadata_list_exception": metadata_list_exception
        or {
            "ready": True,
            "evidence_ref": "media/metadata-list-exception.json",
        },
        "candidate_write_helper_boundary": {
            "ready": True,
            "evidence_ref": "media/candidate-write-helper-boundary.json",
        },
        "route_family_storage_boundary": {
            "ready": True,
            "evidence_ref": "media/route-family-storage-boundary.json",
        },
        "stop_line": stop_line
        or {
            "media_owner_truth_ready": True,
            "broad_api_default_unchanged": True,
            "route_family_cutover_blocked": True,
            "storage_artifact_handoff_blocked": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove image job runtime ownership handoff.",
            (
                "It does not prove generated-image MediaAsset / MessageMedia "
                "ownership handoff."
            ),
            "It does not prove media upload/delete/file-serving ownership handoff.",
            "It does not prove route-family-complete public media cutover.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_media_owner_truth_rejects_missing_direct_public_upload_mime_resolver():
    module = _load_module()
    rust_public_media = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
    ).read_text()
    summary = _build_summary(
        module,
        rust_public_media=rust_public_media.replace(
            "resolve_media_upload_public_route_mime_type(&declared_mime_type, &content_bytes)",
            "declared_mime_type.to_string()",
        ),
    )

    assert summary["checks"]["media_route_sources"][
        "direct_rust_public_upload_resolves_common_mime_before_db_boundary"
    ] is False
    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_summary_can_satisfy_current_metadata_exception_only():
    module = _load_module()
    summary = _build_summary(module, media_summary=_media_summary())

    assert summary["media_current"] == {
        "media_current_ready": True,
        "metadata_list_exception_ready": True,
        "candidate_write_helper_boundary_ready": True,
        "route_family_storage_boundary_ready": True,
        "media_dependency_chain_ready": True,
        "media_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["media_owner_truth_ready"] is True
    assert "upload/delete/file-serving" in summary["conclusion"]


def test_media_summary_rejects_missing_metadata_exception_evidence():
    module = _load_module()
    summary = _build_summary(
        module,
        media_summary=_media_summary(
            metadata_list_exception={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["media_current"]["metadata_list_exception_ready"] is False
    assert summary["media_current"]["media_current_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is True


def test_media_summary_rejects_missing_storage_blocker_dependency():
    module = _load_module()
    summary = _build_summary(
        module,
        media_summary=_media_summary(
            stop_line={
                "media_owner_truth_ready": True,
                "broad_api_default_unchanged": True,
                "route_family_cutover_blocked": True,
                "storage_artifact_handoff_blocked": False,
            },
        ),
    )

    assert summary["media_current"]["media_dependency_chain_ready"] is False
    assert summary["media_current"]["media_current_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is True


def test_media_summary_rejects_file_serving_overclaim():
    module = _load_module()
    summary = _build_summary(
        module,
        media_summary=_media_summary(
            non_claims=[
                "Media metadata-list evidence proves media file-serving ownership handoff."
            ],
        ),
    )

    assert summary["media_current"]["media_nonclaims_preserved"] is False
    assert summary["media_current"]["media_current_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is True


def test_chat_service_missing_candidate_write_stop_line_fails_audit():
    module = _load_module()
    chat_service = (REPO_ROOT / "backend/app/services/chat.py").read_text()

    summary = module.build_summary(
        chat_service=chat_service.replace(
            "content_write_delegated = candidate_write_active and not matched_stickers and not image_jobs",
            "content_write_delegated = candidate_write_active and not matched_stickers",
        ),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=(
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["runtime_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_image_runtime_missing_generated_upload_rollback_fails_audit():
    module = _load_module()
    image_gen_service = (REPO_ROOT / "backend/app/services/image_gen.py").read_text()

    summary = _build_summary(
        module,
        image_gen_service=image_gen_service.replace(
            "await _rollback_generated_image_candidate_upload(job.user_id, asset)",
            "await _removed_generated_image_candidate_upload(job.user_id, asset)",
            1,
        ),
    )

    assert summary["stop_line"]["runtime_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_image_runtime_missing_generated_upload_metadata_gate_fails_audit():
    module = _load_module()
    image_gen_service = (REPO_ROOT / "backend/app/services/image_gen.py").read_text()

    summary = _build_summary(
        module,
        image_gen_service=image_gen_service.replace(
            "asset.storage_path != storage_path",
            "asset.storage_path == storage_path",
            1,
        ),
    )

    assert summary["stop_line"]["runtime_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_route_manifest_promoting_media_to_rust_owner_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = _build_summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match GET/OPTIONS → Rust) | production metadata-list exception with candidate_write internal helpers |",
            "| `/api/v1/media` media/image pipeline | Rust | production |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_route_manifest_missing_media_candidate_write_truth_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = _build_summary(
        module,
        route_owner_manifest=manifest.replace(
            "hybrid (Rust metadata-list read plus direct upload/delete sidecars and candidate_write MediaAsset upload/delete helpers and list/lookup truth; Python production public writes/file-serving/generated-image runtime)",
            "Python",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_route_manifest_missing_media_rust_helper_evidence_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = _build_summary(
        module,
        route_owner_manifest=manifest.replace(
            "`rust/crates/api-shell/src/media_upload.rs`, ",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_public_route_family_fixture_promoting_media_cutover_fails_audit():
    module = _load_module()
    fixture = json.loads(
        (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text()
    )
    for row in fixture["contracts"]:
        if row["route_family"] == "/api/v1/media":
            row["cutover_ready"] = True
            row["storage_migration_approval"] = "approved"
            break

    summary = _build_summary(
        module,
        public_route_family_fixture=json.dumps(fixture),
    )

    assert summary["stop_line"]["public_route_family_contract_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_missing_rust_storage_path_materializer_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = module.build_summary(
        chat_service=(REPO_ROOT / "backend/app/services/chat.py").read_text(),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=(
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=rust_api_app.replace(
            '"/_internal/media/storage-path/materialize"',
            '"/_internal/media/storage-path/removed"',
            1,
        ),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_python_storage_path_shape_guard_missing_fails_audit():
    module = _load_module()
    media_service = (REPO_ROOT / "backend/app/services/media.py").read_text()

    summary = _build_summary(
        module,
        media_service=media_service.replace(
            "len(parts) != 5",
            "len(parts) > 2",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_python_storage_path_filename_contract_missing_fails_audit():
    module = _load_module()
    media_service = (REPO_ROOT / "backend/app/services/media.py").read_text()

    summary = _build_summary(
        module,
        media_service=media_service.replace(
            'expected_filename_pattern = rf"[0-9a-f]{{8}}_{re.escape(expected_safe_name)}"',
            'expected_filename_pattern = rf"{re.escape(expected_safe_name)}"',
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_upload_delete_file_delete_ack_missing_fails_audit():
    module = _load_module()
    media_service = (REPO_ROOT / "backend/app/services/media.py").read_text()

    summary = _build_summary(
        module,
        media_service=media_service.replace(
            "return asset_deleted and file_deleted",
            "return asset_deleted",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_upload_false_ack_regressions_missing_fail_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _build_summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_delete_media_upload_for_candidate_runtime_returns_false_when_asset_delete_misses",
            "test_removed_delete_upload_asset_delete_miss_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_upload_file_delete_false_ack_regression_missing_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _build_summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_delete_media_upload_for_candidate_runtime_returns_false_when_file_delete_misses",
            "test_removed_delete_upload_file_delete_miss_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_missing_rust_upload_byte_signature_guard_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "fn detect_media_mime_type_from_bytes(",
            "fn removed_detect_media_mime_type_from_bytes(",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_missing_rust_upload_unknown_common_signature_guard_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "fn declared_mime_type_requires_known_signature(",
            "fn removed_declared_mime_type_requires_known_signature(",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_png_ihdr_complete_boundary_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "content_bytes.len() < 33",
            "content_bytes.len() < 24",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_png_ihdr_tail_and_crc_regression_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "rejects_png_ihdr_without_data_tail_and_crc_when_claimed_as_png",
            "removed_png_ihdr_tail_and_crc_boundary_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_wav_declared_riff_boundary_regression_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "rejects_wav_fmt_chunk_outside_declared_riff_size_when_claimed_as_wav",
            "removed_wav_declared_riff_boundary_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_pdf_version_line_boundary_regression_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "rejects_pdf_version_header_without_line_boundary_when_claimed_as_pdf",
            "removed_pdf_version_line_boundary_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_upload_delete_order_regression_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "let asset_response = delete_media_asset(pool, &asset_request).await?;",
            "let removed_asset_response = delete_media_asset(pool, &asset_request).await?;",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_upload_delete_file_preservation_regression_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "async fn delete_media_upload_preserves_file_when_asset_delete_errors()",
            "async fn removed_delete_media_upload_preserves_file_when_asset_delete_errors()",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_upload_delete_absence_check_helper_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "fn delete_media_upload_file_with_absence_check(",
            "fn removed_upload_delete_absence_check(",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_media_asset_create_route_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_media_asset_create_request(&request).map_err(map_media_asset_error)?;",
            "// media asset create validation moved after database pool lookup",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_media_asset_create_validation_order_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_media_asset_create_invalid_payload_before_db_pool",
            "router_removed_internal_media_asset_create_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_media_asset_delete_route_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_media_asset_delete_request(&request).map_err(map_media_asset_error)?;",
            "// media asset delete validation moved after database pool lookup",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_media_asset_delete_validation_order_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_media_asset_delete_invalid_payload_before_db_pool",
            "router_removed_internal_media_asset_delete_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_media_file_visibility_route_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/media/file/visibility"',
            '"/_internal/media/file/visibility-removed"',
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_media_file_visibility_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_probes_internal_media_file_visibility_without_db_pool",
            "router_removed_internal_media_file_visibility_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_media_file_visibility_materializer_missing_fails_audit():
    module = _load_module()
    rust_media_storage_path = (
        REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_storage_path=rust_media_storage_path.replace(
            "pub fn probe_media_file_visibility(",
            "pub fn removed_media_file_visibility(",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_message_media_owner_gate_route_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/message-media/owner-gate",',
            '"/_internal/message-media/owner-gate-removed",',
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_message_media_owner_gate_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_message_media_owner_gate_without_db_pool",
            "router_removed_internal_message_media_owner_gate_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_message_media_link_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_message_media_link_request(&request).map_err(map_message_media_error)?;",
            "// message-media validation moved after database pool lookup",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_message_media_link_validation_order_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_message_media_link_invalid_display_order_before_db_pool",
            "router_removed_internal_message_media_link_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False



def test_rust_media_upload_public_route_candidate_route_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            '"/_internal/media/upload/public-route-candidate/validate"',
            '"/_internal/media/upload/public-route-candidate/removed"',
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_media_upload_public_route_candidate_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_validates_internal_media_upload_public_route_candidate_without_db_pool",
            "router_removed_internal_media_upload_public_route_candidate_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_media_upload_public_route_candidate_materializer_missing_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "pub fn materialize_media_upload_public_route_candidate_validation(",
            "pub fn removed_media_upload_public_route_candidate_validation(",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_upload_delete_route_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_media_upload_delete_request(&request).map_err(map_media_upload_error)?;",
            "// delete validation moved after database pool lookup",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_rust_upload_delete_invalid_payload_order_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()

    summary = _build_summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_internal_media_upload_delete_invalid_payload_before_db_pool",
            "router_removed_internal_media_upload_delete_validation_order_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False

def test_missing_rust_upload_delete_same_user_gate_fails_audit():
    module = _load_module()
    rust_media_upload = (
        REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
    ).read_text()

    summary = _build_summary(
        module,
        rust_media_upload=rust_media_upload.replace(
            "validates_public_route_candidate_delete_gate",
            "removed_public_route_candidate_delete_gate",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_readme_missing_media_truth_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        chat_service=(REPO_ROOT / "backend/app/services/chat.py").read_text(),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=(
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_media_owner_truth.py`",
            "`removed_media_owner_truth.py`",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_verification_missing_media_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        chat_service=(REPO_ROOT / "backend/app/services/chat.py").read_text(),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=(
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove route-family-complete public media cutover",
            "does **not** prove media state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_phase5_blocker_missing_live_cleanup_field_evidence_stop_line_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        chat_service=(REPO_ROOT / "backend/app/services/chat.py").read_text(),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=(
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=blockers.replace(
            "helper materializers, live cleanup field evidence, reviewer-facing narrow backup public-read evidence, narrow public-read routing, and the live rollback drill do not equal owner transfer",
            "helper materializers, reviewer-facing narrow backup public-read evidence, narrow public-read routing, and the live rollback drill do not equal owner transfer",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_phase5_blocker_missing_live_rollback_audit_evidence_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        chat_service=(REPO_ROOT / "backend/app/services/chat.py").read_text(),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=(
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_public_read_live_rollback.py",
            "scripts/removed_backup_public_read_live_rollback.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_phase5_blocker_missing_mixed_old_new_qualifier_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        chat_service=(REPO_ROOT / "backend/app/services/chat.py").read_text(),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=(
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=blockers.replace(
            "Uploads and generated images (except candidate_write-only path materialization plus internal media file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep, generated-image rollback visibility prepare evidence as prep-only delete-request materialization, direct Rust public upload sidecar common image/pdf/video/audio byte-signature resolution before the DB boundary, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, the generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool, and the Rust upload-composite dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool), backups, exports, restore side effects, and cleanup authority are still Python-owned even though mixed old/new compatibility evidence now exists",
            "Uploads, backups, exports, restore side effects, and cleanup authority are still Python-owned",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_phase5_blocker_missing_generated_image_rollback_visibility_prepare_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = _build_summary(
        module,
        phase5_blockers=blockers.replace(
            "generated-image rollback visibility prepare evidence as prep-only delete-request materialization",
            "generated-image rollback visibility handoff proof",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_phase5_blocker_missing_public_read_hybrid_audit_evidence_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        chat_service=(REPO_ROOT / "backend/app/services/chat.py").read_text(),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=(
            REPO_ROOT / "backend/tests/api/test_media_router.py"
        ).read_text(),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_public_read_hybrid_truth.py",
            "scripts/removed_backup_public_read_hybrid_truth.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_router_missing_python_truth_regressions_fails_audit():
    module = _load_module()
    router_tests = (REPO_ROOT / "backend/tests/api/test_media_router.py").read_text()

    summary = module.build_summary(
        chat_service=(REPO_ROOT / "backend/app/services/chat.py").read_text(),
        image_gen_service=(REPO_ROOT / "backend/app/services/image_gen.py").read_text(),
        media_router=(REPO_ROOT / "backend/app/routers/media.py").read_text(),
        media_router_tests=router_tests.replace(
            "test_serve_media_candidate_write_uses_rust_lookup_metadata_without_python_db_read",
            "test_removed_candidate_write_lookup_gate_regression",
            1,
        ),
        media_service=(REPO_ROOT / "backend/app/services/media.py").read_text(),
        media_model=(REPO_ROOT / "backend/app/models/media.py").read_text(),
        rust_candidate_write=(
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        rust_api_app=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        rust_media_storage_path=(
            REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
        ).read_text(),
        rust_media_asset=(
            REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
        ).read_text(),
        rust_message_media=(
            REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
        ).read_text(),
        rust_media_upload=(
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_router_missing_candidate_write_byte_size_gate_fails_audit():
    module = _load_module()
    media_router = (REPO_ROOT / "backend/app/routers/media.py").read_text()

    summary = _build_summary(
        module,
        media_router=media_router.replace(
            "file_path.stat().st_size != visible_byte_size",
            "file_path.stat().st_size == visible_byte_size",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_router_missing_candidate_write_upload_metadata_gate_fails_audit():
    module = _load_module()
    media_router = (REPO_ROOT / "backend/app/routers/media.py").read_text()

    summary = _build_summary(
        module,
        media_router=media_router.replace(
            "asset.storage_path != relative_path",
            "asset.storage_path == relative_path",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_router_missing_candidate_write_upload_nil_asset_guard_fails_audit():
    module = _load_module()
    media_router = (REPO_ROOT / "backend/app/routers/media.py").read_text()

    summary = _build_summary(
        module,
        media_router=media_router.replace(
            "Rust media upload created nil asset id",
            "Rust media upload accepted nil asset id",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_router_missing_candidate_write_upload_metadata_regression_fails_audit():
    module = _load_module()
    router_tests = (REPO_ROOT / "backend/tests/api/test_media_router.py").read_text()

    summary = _build_summary(
        module,
        media_router_tests=router_tests.replace(
            "test_upload_file_candidate_write_upload_composite_storage_path_mismatch_returns_502",
            "test_removed_candidate_write_upload_composite_storage_path_mismatch_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_router_missing_candidate_write_upload_nil_asset_regression_fails_audit():
    module = _load_module()
    router_tests = (REPO_ROOT / "backend/tests/api/test_media_router.py").read_text()

    summary = _build_summary(
        module,
        media_router_tests=router_tests.replace(
            "test_upload_file_candidate_write_upload_composite_nil_asset_id_returns_502",
            "test_removed_candidate_write_upload_composite_nil_asset_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_service_missing_file_delete_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _build_summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_delete_file_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_media_file_delete_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_service_missing_file_visibility_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _build_summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_probe_file_visibility_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_media_file_visibility_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_service_missing_create_upload_bool_rollback_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _build_summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_create_media_upload_for_candidate_runtime_rejects_bool_rollback",
            "test_removed_media_upload_create_bool_rollback_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_service_missing_delete_upload_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _build_summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_delete_media_upload_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_media_upload_delete_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_service_missing_asset_delete_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _build_summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_delete_media_asset_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_media_asset_delete_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_service_missing_message_media_owner_gate_bool_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _build_summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_validate_message_media_owner_gate_for_candidate_runtime_rejects_bool_mismatch",
            "test_removed_message_media_owner_gate_bool_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_service_missing_message_media_link_created_at_regression_fails_audit():
    module = _load_module()
    media_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
    ).read_text()

    summary = _build_summary(
        module,
        media_service_tests=media_service_tests.replace(
            "test_link_message_media_for_candidate_runtime_rejects_invalid_created_at",
            "test_removed_message_media_link_created_at_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False


def test_media_router_missing_candidate_write_byte_size_regression_fails_audit():
    module = _load_module()
    router_tests = (REPO_ROOT / "backend/tests/api/test_media_router.py").read_text()

    summary = _build_summary(
        module,
        media_router_tests=router_tests.replace(
            "test_serve_media_candidate_write_visibility_byte_size_mismatch_returns_502",
            "test_removed_candidate_write_visibility_byte_size_mismatch_regression",
            1,
        ),
    )

    assert summary["stop_line"]["media_route_sources_ready"] is False
    assert summary["stop_line"]["media_owner_truth_ready"] is False
