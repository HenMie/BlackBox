#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CHAT_SERVICE = REPO_ROOT / "backend/app/services/chat.py"
IMAGE_GEN_SERVICE = REPO_ROOT / "backend/app/services/image_gen.py"
MEDIA_ROUTER = REPO_ROOT / "backend/app/routers/media.py"
MEDIA_SERVICE = REPO_ROOT / "backend/app/services/media.py"
MEDIA_MODEL = REPO_ROOT / "backend/app/models/media.py"
MEDIA_ROUTER_TESTS = REPO_ROOT / "backend/tests/api/test_media_router.py"
MEDIA_SERVICE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
RUST_API_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
RUST_PUBLIC_MEDIA = REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
RUST_MEDIA_STORAGE_PATH = REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
RUST_MEDIA_ASSET = REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
RUST_MEDIA_UPLOAD = REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
RUST_MESSAGE_MEDIA = REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
MEDIA_CURRENT_SUMMARY = REPO_ROOT / ".omx/artifacts/media-current/summary.json"


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-media-owner-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _has_in_order(text: str, *needles: str) -> bool:
    cursor = -1
    for needle in needles:
        index = text.find(needle, cursor + 1)
        if index == -1:
            return False
        cursor = index
    return True


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def _fixture_rows(fixture_json: str) -> list[dict[str, Any]]:
    return json.loads(fixture_json)["contracts"]


def audit_chat_and_image_runtime(chat_service: str, image_gen_service: str) -> dict[str, bool]:
    normalized_chat = _normalize(chat_service)
    normalized_image = _normalize(image_gen_service)
    return {
        "chat_image_lane_keeps_candidate_write_stop_line": _has_all(
            normalized_chat,
            "modified_text, image_jobs = await process_image_tags(",
            "content_write_delegated = candidate_write_active and not matched_stickers and not image_jobs",
            "yield {\"event\": \"image_job\"",
            "completed_job = await execute_image_job(db, job)",
        ),
        "image_runtime_keeps_python_asyncjob_and_storage_chain": _has_all(
            normalized_image,
            "async def create_detached_image_job(",
            "async def execute_image_job(",
            "Store the generated image as a MediaAsset",
            "Link to message via MessageMedia",
            "storage_path = await build_storage_path_for_runtime(user_id, filename, content_type)",
            "if rust_candidate_write_enabled():",
            "asset = await create_media_upload_for_candidate_runtime(",
            "Rust generated image upload created asset owner mismatch",
            "asset.filename != filename",
            "asset.storage_path != storage_path",
            "asset.mime_type != content_type",
            "asset.file_size != len(image_data)",
            "asset.checksum != checksum",
            "asset.width != width",
            "asset.height != height",
            "Rust generated image upload created asset metadata mismatch",
            "not _is_non_nil_uuid(asset.id)",
            "await link_message_media_for_candidate_runtime(",
            "user_id=job.user_id",
            "await _rollback_generated_image_candidate_upload(job.user_id, asset)",
            "async def _rollback_generated_image_candidate_upload(",
            "deleted = await delete_media_upload_for_candidate_runtime(",
            "Rust generated image upload rollback did not delete visible asset",
            "await save_file(storage_path, image_data)",
            "asset = MediaAsset(",
            "db.add(MessageMedia(",
        ),
    }


def audit_media_route_sources(
    *,
    media_router: str,
    media_router_tests: str,
    media_service_tests: str,
    media_service: str,
    media_model: str,
    rust_candidate_write: str,
    rust_api_app: str,
    rust_public_media: str,
    rust_media_storage_path: str,
    rust_media_asset: str,
    rust_media_upload: str,
    rust_message_media: str,
) -> dict[str, bool]:
    normalized_router = _normalize(media_router)
    normalized_router_tests = _normalize(media_router_tests)
    normalized_service_tests = _normalize(media_service_tests)
    normalized_service = _normalize(media_service)
    normalized_model = _normalize(media_model)
    normalized_rust_candidate_write = _normalize(rust_candidate_write)
    normalized_rust_api_app = _normalize(rust_api_app)
    normalized_rust_public_media = _normalize(rust_public_media)
    normalized_rust_media_storage_path = _normalize(rust_media_storage_path)
    normalized_rust_media_asset = _normalize(rust_media_asset)
    normalized_rust_media_upload = _normalize(rust_media_upload)
    normalized_rust_media_upload_impl = _normalize(
        rust_media_upload.split("#[cfg(test)]", 1)[0]
    )
    normalized_rust_message_media = _normalize(rust_message_media)
    return {
        "media_public_router_keeps_python_fallback_paths": _has_all(
            normalized_router,
            'router = APIRouter(prefix="/api/v1/media", tags=["media"])',
            "@router.post(\"/upload\"",
            "@router.get(\"\"",
            "return FileResponse(",
            "@router.delete(\"/{media_id}\"",
            "relative_path = await build_storage_path_for_runtime(user.id, file.filename, mime_type)",
            "await save_file(relative_path, data)",
            "asset = MediaAsset(",
            "db.add(asset)",
            "await delete_file(relative_path)",
            "await delete_file(asset.storage_path)",
        )
        and "create_media_asset_for_candidate_runtime" not in normalized_router
        and "link_message_media_for_candidate_runtime" not in normalized_router,
        "candidate_write_media_route_uses_rust_list_upload_delete_below_handoff": _has_all(
            normalized_router,
            "if rust_candidate_write_enabled():",
            "mime_type = validate_mime_type(data, file.filename)",
            "asset = await create_media_upload_for_candidate_runtime(",
            "asset.user_id != user.id",
            "Rust media upload created asset owner mismatch",
            "not _is_non_nil_uuid(asset.id)",
            "Rust media upload created nil asset id",
            "asset.filename != file.filename",
            "asset.storage_path != relative_path",
            "asset.file_size != len(data)",
            "Rust media upload created asset metadata mismatch",
            "assets = await list_media_assets_for_candidate_runtime(user_id=user.id)",
            "Rust media list returned asset owner mismatch",
            "asset = await lookup_media_asset_for_candidate_runtime(asset_id=media_id)",
            'storage_path = str(asset["storage_path"])',
            'mime_type = str(asset["mime_type"])',
            'filename = str(asset["filename"])',
            "visibility = await probe_file_visibility_for_candidate_runtime(storage_path)",
            "err.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY",
            'visibility["storage_path"] != storage_path',
            "Rust media visibility returned storage path mismatch",
            'not visibility["exists"] or not visibility["is_file"]',
            'visible_byte_size = visibility["byte_size"]',
            "file_path.stat().st_size != visible_byte_size",
            "Rust media visibility returned byte size mismatch",
            'uuid.UUID(str(asset["user_id"])) != user.id',
            'storage_path=str(asset["storage_path"])',
            "return assets",
            "return FileResponse(",
            "await save_file(relative_path, data)",
            "db.add(asset)",
            "await delete_file(asset.storage_path)",
            "asset_deleted = await delete_media_upload_for_candidate_runtime(",
            "Rust media upload delete did not delete visible asset",
        )
        and _has_all(
            normalized_router_tests,
            "test_serve_media_candidate_write_uses_rust_lookup_metadata_without_python_db_read",
            "Candidate write serves from Rust MediaAsset lookup metadata before route-family cutover.",
            "mock_resolve.assert_called_once_with(\"uploads/rust-truth/test.png\")",
            "test_upload_file_candidate_write_upload_composite_storage_path_mismatch_returns_502",
            "test_upload_file_candidate_write_upload_composite_nil_asset_id_returns_502",
            "test_serve_media_candidate_write_visibility_byte_size_mismatch_returns_502",
            "Rust media visibility returned byte size mismatch",
            "test_delete_media_candidate_write_missing_rust_lookup_stops_before_rust_delete",
            "Candidate write delete uses Rust lookup as the ownership gate.",
            "test_delete_media_candidate_write_user_mismatch_stops_before_rust_delete",
            "test_list_media_candidate_write_returns_rust_truth_without_python_db_read",
            "test_list_media_candidate_write_owner_mismatch_returns_502_without_python_db_read",
            "mock_rust_delete.assert_not_awaited()",
            "mock_db.execute.assert_not_awaited()",
        )
        and _has_all(
            normalized_service,
            "async def create_media_upload_for_candidate_runtime(",
            "payload = await create_candidate_media_upload(",
            "def _is_non_nil_uuid(",
            "not _is_non_nil_uuid(asset_id)",
            "not _is_non_nil_uuid(user_id)",
            "not _is_non_nil_uuid(expected_asset_id)",
            "bytes_written != expected_file_size",
            "allowed_mime_prefixes=list(settings.ALLOWED_MIME_PREFIXES)",
            "async def delete_file_for_candidate_runtime(",
            "payload = await delete_candidate_media_file(",
            "async def delete_media_upload_for_candidate_runtime(",
            "payload = await delete_candidate_media_upload(",
            "return asset_deleted and file_deleted",
        )
        and _has_all(
            normalized_service_tests,
            "test_validate_media_upload_public_route_candidate_for_candidate_runtime_returns_false_when_rust_rejects_public_route_candidate",
            "test_validate_media_upload_public_route_candidate_rejects_bool_mismatch",
            "test_delete_file_for_candidate_runtime_rejects_bool_mismatch",
            "test_probe_file_visibility_for_candidate_runtime_rejects_bool_mismatch",
            "test_delete_media_asset_for_candidate_runtime_rejects_bool_mismatch",
            "test_create_media_upload_for_candidate_runtime_rejects_bool_rollback",
            "test_delete_media_upload_for_candidate_runtime_rejects_bool_mismatch",
            "test_delete_media_upload_for_candidate_runtime_returns_false_when_file_delete_misses",
            "test_delete_media_upload_for_candidate_runtime_returns_false_when_asset_delete_misses",
            "test_validate_message_media_owner_gate_for_candidate_runtime_rejects_bool_mismatch",
            "test_link_message_media_for_candidate_runtime_rejects_invalid_created_at",
        )
        and _has_all(
            normalized_rust_candidate_write,
            "async def create_candidate_media_upload(",
            "allowed_mime_prefixes: list[str] | None = None",
            '"allowed_mime_prefixes": allowed_mime_prefixes or []',
            '"/_internal/media/upload/create"',
            "async def delete_candidate_media_upload(",
            '"/_internal/media/upload/delete"',
        )
        and "link_message_media_for_candidate_runtime" not in normalized_router,
        "python_byte_level_mime_gate_stays_before_rust_upload_composite": _has_in_order(
            normalized_router,
            "data = await read_upload(file)",
            "mime_type = validate_mime_type(data, file.filename)",
            "relative_path = await build_storage_path_for_runtime(user.id, file.filename, mime_type)",
            "asset = await create_media_upload_for_candidate_runtime(",
        )
        and _has_all(
            normalized_service,
            "def _detect_mime_type(file_bytes: bytes) -> str:",
            "def validate_mime_type(file_bytes: bytes, filename: str) -> str:",
            "validate_media_metadata(filename=filename, detected_mime_type=detected)",
            "def validate_media_metadata(",
            "def _reject_dangerous_extension(filename: str) -> None:",
            "DANGEROUS_EXTENSIONS",
        ),
        "direct_rust_public_upload_resolves_common_mime_before_db_boundary": _has_all(
            normalized_rust_public_media,
            "let (filename, declared_mime_type, content_bytes) =",
            "resolve_media_upload_public_route_mime_type(&declared_mime_type, &content_bytes)",
            "materialize_media_upload_public_route_prepare",
            "upload_file_resolves_detected_mime_before_db_pool",
            "upload_file_rejects_multipart_mime_signature_drift_before_db_pool",
        ),
        "media_storage_helpers_and_model_remain_python_truth": _has_all(
            normalized_service,
            "def validate_mime_type(",
            "def validate_media_metadata(",
            "def resolve_storage_path(",
            "async def save_file(",
            "async def delete_file(",
        )
        and "storage_path = await build_storage_path_for_runtime" not in normalized_service
        and _has_all(
            normalized_model,
            "class MediaAsset(",
        ),
        "rust_media_metadata_guard_path_materializer_file_asset_and_upload_helpers_are_prep_only": _has_all(
            normalized_service,
            "async def build_storage_path_for_runtime(",
            "payload = await materialize_candidate_media_storage_path(",
            "detected_mime_type=detected_mime_type",
            "allowed_mime_prefixes=list(settings.ALLOWED_MIME_PREFIXES)",
            "return _validate_candidate_storage_path(",
            "expected_user_id=user_id",
            "expected_filename=filename",
            "len(parts) != 5",
            're.fullmatch(r"\\d{4}", year)',
            're.fullmatch(r"\\d{2}", month)',
            "not 1 <= int(month) <= 12",
            "expected_safe_name = _sanitize_filename(expected_filename)",
            'expected_filename_pattern = rf"[0-9a-f]{{8}}_{re.escape(expected_safe_name)}"',
            "re.fullmatch(expected_filename_pattern, filename)",
            "def _validate_candidate_media_file_write(",
            "expected_storage_path: str",
            'payload["storage_path"] != expected_storage_path',
            "def _candidate_media_asset_matches_expected(",
            "expected_user_id: uuid.UUID",
            "async def write_file_for_candidate_runtime(",
            "payload = await write_candidate_media_file(",
            "expected_storage_path=relative_path",
            "expected_bytes_written=len(data)",
            "bytes_written != expected_bytes_written",
            "async def delete_file_for_candidate_runtime(",
            "payload = await delete_candidate_media_file(",
            "async def probe_file_visibility_for_candidate_runtime(",
            "payload = await probe_candidate_media_file_visibility(",
            "async def create_media_asset_for_candidate_runtime(",
            "payload = await create_candidate_media_asset(",
            "expected_filename=filename",
            "expected_checksum=checksum",
            "async def delete_media_asset_for_candidate_runtime(",
            "payload = await delete_candidate_media_asset(",
            "expected_asset_id=asset_id",
            "async def list_media_assets_for_candidate_runtime(",
            "payload = await list_candidate_media_assets(",
            "async def lookup_media_asset_for_candidate_runtime(",
            "payload = await lookup_candidate_media_asset(",
            "async def validate_media_upload_public_route_candidate_for_candidate_runtime(",
            "payload = await validate_candidate_media_upload_public_route_candidate(",
            "expected_mime_type=mime_type",
            'if not isinstance(payload["public_route_candidate_valid"], bool):',
            'return payload["public_route_candidate_valid"]',
            "async def validate_message_media_owner_gate_for_candidate_runtime(",
            "payload = await validate_candidate_message_media_owner_gate(",
            "expected_message_id=message_id",
            "async def link_message_media_for_candidate_runtime(",
            "user_id: uuid.UUID",
            "payload = await link_candidate_message_media(",
            "user_id=user_id",
            "expected_display_order=display_order",
            "not _is_non_nil_uuid(expected_message_id)",
            "not _is_non_nil_uuid(expected_media_asset_id)",
            "async def create_media_upload_for_candidate_runtime(",
            "payload = await create_candidate_media_upload(",
        )
        and _has_all(
            normalized_rust_candidate_write,
            "async def materialize_candidate_media_storage_path(",
            '"/_internal/media/storage-path/materialize"',
            "async def write_candidate_media_file(",
            '"/_internal/media/file/write"',
            "async def delete_candidate_media_file(",
            '"/_internal/media/file/delete"',
            "async def probe_candidate_media_file_visibility(",
            '"/_internal/media/file/visibility"',
            "async def create_candidate_media_asset(",
            '"/_internal/media/asset/create"',
            "async def delete_candidate_media_asset(",
            '"/_internal/media/asset/delete"',
            "async def list_candidate_media_assets(",
            '"/_internal/media/asset/list"',
            "async def lookup_candidate_media_asset(",
            '"/_internal/media/asset/lookup"',
            "async def validate_candidate_media_upload_public_route_candidate(",
            '"/_internal/media/upload/public-route-candidate/validate"',
            "async def validate_candidate_message_media_owner_gate(",
            '"/_internal/message-media/owner-gate"',
            "async def link_candidate_message_media(",
            "user_id: uuid.UUID",
            '"/_internal/message-media/link"',
            '"user_id": str(user_id)',
            "async def create_candidate_media_upload(",
            "allowed_mime_prefixes: list[str] | None = None",
            '"allowed_mime_prefixes": allowed_mime_prefixes or []',
            '"/_internal/media/upload/create"',
            "async def delete_candidate_media_upload(",
            '"/_internal/media/upload/delete"',
        )
        and _has_all(
            normalized_rust_api_app,
            '"/_internal/media/storage-path/materialize"',
            '.route( "/_internal/media/storage-path/materialize", post(media_storage_path_materialize), )',
            '"/_internal/media/file/write"',
            '"/_internal/media/file/delete"',
            '"/_internal/media/file/visibility"',
            '"/_internal/media/asset/create"',
            '"/_internal/media/asset/delete"',
            '"/_internal/media/asset/list"',
            '"/_internal/media/asset/lookup"',
            '"/_internal/message-media/link"',
            '"/_internal/media/upload/public-route-candidate/validate"',
            '.route( "/_internal/media/upload/public-route-candidate/validate", post(media_upload_public_route_candidate_validate), )',
            '"/_internal/media/upload/create"',
            '"/_internal/media/upload/delete"',
            '"/_internal/media/generated-image/rollback-visibility/prepare"',
            "async fn generated_image_rollback_visibility_prepare(",
            "router_prepares_internal_generated_image_rollback_visibility_without_db_pool",
            "router_rejects_internal_generated_image_rollback_visibility_nil_asset_id",
            '"/_internal/message-media/owner-gate"',
            '.route( "/_internal/message-media/owner-gate", post(message_media_owner_gate), )',
            "async fn media_storage_path_materialize(",
            "async fn media_file_write(",
            "async fn media_file_delete(",
            "async fn media_file_visibility(",
            "router_probes_internal_media_file_visibility_without_db_pool",
            "router_rejects_internal_media_file_visibility_path_escape",
            "async fn media_asset_create(",
            "validate_media_asset_create_request(&request).map_err(map_media_asset_error)?",
            "router_rejects_internal_media_asset_create_invalid_payload_before_db_pool",
            "async fn media_asset_delete(",
            "validate_media_asset_delete_request(&request).map_err(map_media_asset_error)?",
            "router_rejects_internal_media_asset_delete_invalid_payload_before_db_pool",
            "async fn media_asset_list(",
            "async fn media_asset_lookup(",
            "async fn message_media_owner_gate(",
            "router_rejects_internal_message_media_owner_gate_without_db_pool",
            "async fn message_media_link(",
            "validate_message_media_link_request(&request).map_err(map_message_media_error)?",
            "router_rejects_internal_message_media_link_invalid_display_order_before_db_pool",
            "async fn media_upload_public_route_candidate_validate(",
            "router_validates_internal_media_upload_public_route_candidate_without_db_pool",
            "async fn media_upload_create(",
            "validate_media_upload_create_request(&request).map_err(map_media_upload_error)?",
            "router_rejects_internal_media_upload_create_invalid_payload_before_db_pool",
            "router_rejects_internal_media_upload_create_unpaired_dimensions_before_db_pool",
            "router_rejects_internal_media_upload_create_checksum_mismatch_before_db_pool",
            "async fn media_upload_delete(",
            "validate_media_upload_delete_request(&request).map_err(map_media_upload_error)?",
            "router_rejects_internal_media_upload_delete_invalid_payload_before_db_pool",
        )
        and _has_all(
            normalized_rust_media_storage_path,
            "pub fn materialize_media_storage_path(",
            "pub fn validate_media_storage_metadata(",
            "DANGEROUS_EXTENSIONS",
            "allowed_mime_prefixes",
            'storage_path: format!("uploads/{user_id}/{year}/{month:02}/{uuid_prefix}_{safe_name}"',
            "pub struct MediaFileWriteRequest",
            "pub struct MediaFileDeleteRequest",
            "pub struct MediaFileVisibilityRequest",
            "pub struct MediaFileVisibilityResponseContract",
            "pub fn resolve_media_storage_path_for_write(",
            "pub fn resolve_new_media_storage_path_for_write(",
            "RefusingToOverwriteExistingFile",
            "pub fn write_media_file(",
            "pub fn delete_media_file(",
            "pub fn probe_media_file_visibility(",
            "probe_media_file_visibility_reports_existing_file_size_without_writing",
            "probe_media_file_visibility_rejects_path_traversal",
            "write_media_file_refuses_to_overwrite_existing_regular_file",
        )
        and _has_all(
            normalized_rust_media_asset,
            "pub struct MediaAssetCreateRequest",
            "pub struct MediaAssetCreateResponseContract",
            "pub fn validate_media_asset_create_request(",
            "width and height must be provided together",
            "rejects_unpaired_dimensions",
            "pub async fn create_media_asset(",
            "INSERT INTO media_assets",
            "pub struct MediaAssetDeleteRequest",
            "pub struct MediaAssetDeleteResponseContract",
            "pub fn validate_media_asset_delete_request(",
            "pub async fn delete_media_asset(",
            "DELETE FROM media_assets",
            "pub struct MediaAssetListRequest",
            "pub struct MediaAssetLookupRequest",
            "pub async fn list_media_assets(",
            "pub async fn lookup_media_asset(",
        )
        and _has_all(
            normalized_rust_media_upload,
            "pub struct MediaUploadCreateRequest",
            "pub struct MediaUploadCreateResponseContract",
            "pub struct GeneratedImageRollbackVisibilityPrepareRequest",
            "pub struct GeneratedImageRollbackVisibilityPrepareResponseContract",
            "GENERATED_IMAGE_ROLLBACK_VISIBILITY_PREPARE_STOP_LINE",
            "pub fn materialize_generated_image_rollback_visibility_prepare(",
            "materializes_generated_image_rollback_visibility_prepare_delete_shape",
            "rejects_generated_image_rollback_visibility_prepare_nil_asset_id",
            "fn detect_media_mime_type_from_bytes(",
            "fn is_png_image_header(",
            "content_bytes.len() < 33",
            "let ihdr_chunk_size = u32::from_be_bytes",
            "ihdr_chunk_size == 13",
            "fn is_jpeg_image_header(",
            "fn is_gif_image_header(",
            "content_bytes.len() >= 13",
            "fn is_pdf_file_header(",
            "content_bytes.len() >= 9",
            "matches!(content_bytes[8], b'\\r' | b'\\n')",
            "fn detect_mp4_family_mime_type(",
            "fn is_mp4_video_brand(",
            "fn is_webm_container_header(",
            "fn read_ebml_vint_size(",
            "let Some((size_len, ebml_payload_size))",
            "let Some(ebml_payload_end) = ebml_payload_start.checked_add(ebml_payload_size)",
            "fn is_webp_container_header(",
            "let riff_size = u32::from_le_bytes",
            "let chunk_size = u32::from_le_bytes",
            "fn is_adts_aac_header(",
            "fn is_ogg_page_header(",
            "let page_segments = usize::from(content_bytes[26])",
            "let payload_len: usize",
            "fn is_flac_stream_marker(",
            "flac_metadata_block_type == 0",
            "flac_metadata_block_len == 34",
            "fn is_id3v2_header(",
            "tag_size > 0",
            "fn is_mpeg_audio_frame_header(",
            "fn mpeg_audio_bitrate_kbps(",
            "fn mpeg_audio_sample_rate_hz(",
            "fn is_wav_fmt_chunk_header(",
            "let Some(riff_declared_end) = 8_usize.checked_add(riff_size)",
            "riff_size >= fmt_chunk_end",
            "image/avif",
            "video/mp4",
            "video/webm",
            "audio/mpeg",
            "audio/aac",
            "audio/mp4",
            "audio/x-m4a",
            "audio/wav",
            "audio/x-wav",
            "audio/flac",
            "audio/x-flac",
            "audio/ogg",
            "video/ogg",
            "application/ogg",
            "fn declared_mime_type_matches_detected(",
            "fn declared_mime_type_requires_known_signature(",
            "pub fn resolve_media_upload_public_route_mime_type(",
            "fn preserve_declared_ogg_alias(",
            "content_bytes do not match mime_type",
            "content_bytes do not match mime_type: unknown signature",
            "media_filename_dangerous_extension(&request.filename)",
            "fn validate_media_upload_checksum(",
            "checksum must match content_bytes sha256",
            "fn detect_image_dimensions_from_bytes(",
            "fn detect_webp_dimensions_from_bytes(",
            "fn detect_jpeg_dimensions_from_bytes(",
            "fn validate_detected_image_dimensions(",
            "image dimensions must match content_bytes",
            "let effective_allowed_mime_prefixes =",
            "media_mime_type_allowed(&request.mime_type, &effective_allowed_mime_prefixes)",
            "File type not allowed: {}",
            "File type not allowed: {extension}",
            "rejects_checksum_mismatch_before_composite_write",
            "rejects_png_signature_without_ihdr_when_claimed_as_png",
            "rejects_png_ihdr_with_wrong_chunk_size_when_claimed_as_png",
            "rejects_png_ihdr_without_data_tail_and_crc_when_claimed_as_png",
            "rejects_detected_png_dimension_mismatch_before_composite_write",
            "rejects_jpeg_soi_without_sof_when_claimed_as_jpeg",
            "rejects_detected_jpeg_dimension_mismatch_before_composite_write",
            "rejects_gif_signature_without_logical_screen_descriptor_when_claimed_as_gif",
            "rejects_gif_logical_screen_without_descriptor_tail_when_claimed_as_gif",
            "rejects_detected_gif_dimension_mismatch_before_composite_write",
            "rejects_pdf_signature_without_version_header_when_claimed_as_pdf",
            "rejects_pdf_version_header_without_line_boundary_when_claimed_as_pdf",
            "accepts_matching_webp_container_chunk_signatures",
            "rejects_unknown_webp_chunk_when_claimed_as_webp",
            "rejects_webp_primary_chunk_without_declared_payload_when_claimed_as_webp",
            "rejects_short_webp_primary_chunk_payload_when_claimed_as_webp",
            "rejects_detected_webp_vp8_dimension_mismatch_before_composite_write",
            "rejects_detected_webp_vp8l_dimension_mismatch_before_composite_write",
            "accepts_matching_avif_container_signature",
            "rejects_avif_container_signature_when_claimed_as_video_mp4",
            "rejects_declared_avif_mime_type_with_unknown_signature",
            "rejects_unpaired_image_metadata_before_composite_write",
            "rejects_dangerous_filename_extension_before_composite_write",
            "rejects_disallowed_mime_prefix_before_composite_write",
            "accepts_matching_common_video_and_audio_signatures",
            "accepts_audio_wav_alias_for_wav_signature",
            "accepts_audio_flac_alias_for_flac_signature",
            "accepts_audio_m4a_alias_for_mp4_audio_container_signature",
            "rejects_aac_adts_signature_when_claimed_as_mpeg",
            "rejects_aac_syncword_without_adts_frame_length_when_claimed_as_aac",
            "rejects_m4a_container_signature_when_claimed_as_video_mp4",
            "accepts_common_mp4_video_container_brands",
            "rejects_unknown_ftyp_brand_when_claimed_as_video_mp4",
            "rejects_ftyp_box_size_drift_when_claimed_as_video_mp4",
            "accepts_matching_webm_container_doctype_signature",
            "rejects_ebml_header_without_webm_doctype_when_claimed_as_webm",
            "rejects_webm_doctype_outside_declared_ebml_size_when_claimed_as_webm",
            "rejects_matroska_ebml_header_when_claimed_as_webm",
            "accepts_ogg_container_signature_for_audio_and_video_claims",
            "rejects_ogg_capture_pattern_without_page_header_when_claimed_as_ogg",
            "rejects_ogg_page_with_missing_laced_payload_when_claimed_as_ogg",
            "rejects_flac_marker_without_metadata_block_header_when_claimed_as_flac",
            "rejects_flac_streaminfo_header_without_payload_when_claimed_as_flac",
            "rejects_id3_capture_pattern_without_v2_header_when_claimed_as_mpeg",
            "rejects_id3v2_header_without_declared_payload_when_claimed_as_mpeg",
            "rejects_mpeg_frame_header_without_complete_frame_when_claimed_as_mpeg",
            "rejects_wav_riff_wave_header_without_fmt_chunk_when_claimed_as_wav",
            "rejects_wav_fmt_chunk_outside_declared_riff_size_when_claimed_as_wav",
            "public_route_mime_resolution_uses_detected_common_signature",
            "public_route_mime_resolution_preserves_declared_ogg_alias",
            "public_route_mime_resolution_rejects_known_declared_type_with_unknown_signature",
            "rejects_declared_common_mime_type_with_unknown_signature",
            "rejects_declared_common_video_audio_mime_types_with_unknown_signatures",
            "allows_unrecognized_signature_for_uncovered_mime_type",
            "pub struct MediaUploadPublicRouteCandidateValidationContract",
            "pub fn materialize_media_upload_public_route_candidate_validation(",
            "materializes_public_route_candidate_validation_without_asset_request",
            "materialize_public_route_candidate_validation_rejects_wrong_owner_path",
            "pub fn validate_media_upload_create_request(",
            "pub fn validate_media_upload_public_route_candidate(",
            "fn validate_media_upload_same_user_storage_path(",
            "validates_public_route_candidate_upload_gate",
            "public_route_candidate_rejects_cross_user_storage_path",
            "pub async fn create_media_upload(",
            "rollback_on_db_failure",
            "pub struct MediaUploadDeleteRequest",
            "validate_media_upload_same_user_storage_path(request.user_id, &request.storage_path)",
            "validates_public_route_candidate_delete_gate",
            "public_route_candidate_delete_rejects_cross_user_storage_path",
            "fn delete_media_upload_file_with_absence_check(",
            "let response = delete_media_file(",
            "if response.deleted",
            "let visibility = probe_media_file_visibility(",
            "if !visibility.exists",
            "pub async fn delete_media_upload(",
            "let asset_response = delete_media_asset(pool, &asset_request).await?;",
            "materialize_media_upload_delete_after_asset_response(storage_root, request, asset_response)",
            "fn materialize_media_upload_delete_after_asset_response(",
            "asset_response.asset_id != request.asset_id",
            "if !asset_response.asset_deleted",
            "file_deleted: false",
            "let file_deleted = delete_media_upload_file_with_absence_check(",
            "async fn delete_media_upload_preserves_file_when_asset_delete_errors()",
            "fn delete_media_upload_preserves_file_when_asset_delete_misses()",
            "fn delete_media_upload_rejects_mismatched_asset_delete_response_before_file_delete()",
            "fn delete_media_upload_reports_visible_target_after_asset_delete()",
        )
        and _has_in_order(
            normalized_rust_media_upload_impl,
            "pub async fn delete_media_upload(",
            "let asset_response = delete_media_asset(pool, &asset_request).await?;",
            "materialize_media_upload_delete_after_asset_response(storage_root, request, asset_response)",
            "fn materialize_media_upload_delete_after_asset_response(",
            "let file_deleted = delete_media_upload_file_with_absence_check(",
        )
        and _has_all(
            normalized_rust_message_media,
            "pub struct MessageMediaLinkRequest",
            "pub user_id: Uuid",
            "pub struct MessageMediaLinkResponseContract",
            "pub struct MessageMediaLinkOwnerGateRequest",
            "pub struct MessageMediaLinkOwnerGateContract",
            "same_user_owner",
            "pub fn validate_message_media_link_request(",
            "rejects_negative_display_order",
            "pub async fn validate_message_media_link_owner_gate(",
            "user_id: request.user_id",
            "JOIN conversations ON messages.conversation_id = conversations.id",
            "JOIN media_assets ON media_assets.id = $3",
            "same_user_owner",
            "message and media asset must belong to the same user",
            "builds_message_media_link_owner_gate_request_for_same_user_preflight",
            "pub async fn link_message_media(",
            "validate_message_media_link_owner_gate(",
            "INSERT INTO message_media",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    domain_rows = _table_rows(content, "## Domain manifest v0")
    excluded_rows = _table_rows(content, "## Explicitly excluded from Phase 3")
    media_row = next(
        row for row in domain_rows if "/api/v1/media" in row["Route prefix / domain"]
    )
    excluded_reasons = {row["Domain"]: row["Reason"] for row in excluded_rows}
    media_evidence = media_row["Evidence"]
    return {
        "manifest_records_media_route_family_retired_python_rollback": (
            media_row["Traffic owner"]
            == "Rust-owned route-family (gateway exact/UUID media list/upload/file-serving/delete exceptions → Rust; no mounted Python media rollback target)"
            and media_row["Traffic mode"]
            == "production media list/upload/file-serving/delete route-family retirement with generated-image/runtime residuals"
            and "Rust public upload MediaAsset create and public delete MediaAsset delete"
            in media_row["DB write owner"]
            and "Python generated-image runtime, media auto-tag/Vision side effects, and residual broad storage-backed flows remain outside this slice"
            in media_row["DB write owner"]
            and media_row["Job emitter owner"]
            == "Python/generated-image pipeline and media auto-tag/Vision side effects"
            and (
                media_row["Storage / artifact owner"]
                == "Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending"
            )
            and media_row["Rollback target"] == "n/a"
            and _has_all(
                media_evidence,
                "backend/app/main.py` no longer imports or includes `media.router`",
                "not mounted: `backend/app/routers/media.py`",
                "backend/app/routers/media.py",
                "backend/app/services/media.py",
                "backend/app/services/image_gen.py",
                "backend/app/services/rust_candidate_write.py",
                "rust/crates/api-shell/src/media_asset.rs",
                "rust/crates/api-shell/src/media_upload.rs",
                "rust/crates/api-shell/src/media_storage_path.rs",
                "`GET/OPTIONS /api/v1/media`, `POST/OPTIONS /api/v1/media/upload`, and UUID `GET/DELETE/OPTIONS /api/v1/media/{media_id}` → `RUST_API_UPSTREAM`",
                "generated-image runtime routes and broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
                "POST `/api/v1/media/upload` multipart upload handler",
                "GET and DELETE `/api/v1/media/{media_id}` file-serving/delete handlers",
                "rust/crates/api-shell/src/public_api/media.rs",
                "rust/crates/api-shell/src/public_api/mod.rs",
                "no mounted Python media rollback target remains",
                "generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, schedulers/workers, broad `/api`, and Python retirement remain pending",
            )
        ),
        "manifest_keeps_media_excluded_from_phase3": (
            excluded_reasons["media/image pipeline"]
            == "async jobs + storage semantics are wider than first cutover scope"
        ),
    }


def audit_public_route_family_contract(fixture_json: str) -> dict[str, bool]:
    rows = _fixture_rows(fixture_json)
    media_row = next(row for row in rows if row["route_family"] == "/api/v1/media")
    media_context = json.dumps(media_row, sort_keys=True)
    return {
        "media_route_family_row_records_retired_python_rollback_contract": (
            media_row["phase_f_batch"]
            == "G038 media public upload/list/file-serving/delete route-family Rust-owned; generated-image runtime and broad storage/artifact handoff remain Python-owned"
            and _has_all(
                media_row["phase_gate"],
                "generated-image runtime",
                "broad storage/artifact ownership",
                "Python retirement",
            )
            and media_row["readiness_mode"]
            == "route_family_retired_python_rollback"
            and media_row["cutover_ready"] is False
            and media_row["route_owner_approval"]
            == "pending_external_approval_no_broad_owner_movement"
            and media_row["job_semantics_approval"]
            == "pending_external_approval_no_owner_movement"
            and media_row["storage_migration_approval"]
            == "pending_external_approval_no_owner_movement"
            and media_row["shadow_review_approval"]
            == "pending_external_approval_no_owner_movement"
        ),
        "media_route_family_row_keeps_generated_image_residual_nonclaims": _has_all(
            media_context,
            "GET/OPTIONS /api/v1/media, POST/OPTIONS /api/v1/media/upload, and GET/DELETE/OPTIONS /api/v1/media/{media_id} UUID routes -> RUST_API_UPSTREAM",
            "generated-image runtime routes and broad location /api/ remain DEFAULT_API_UPSTREAM",
            "Python app has no mounted media rollback target",
            "Rust public upload MediaAsset create and public delete MediaAsset delete",
            "Python/generated-image pipeline",
            "media auto-tag/Vision side effects",
            '"storage_artifact_owner": "Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending"',
            "No Python media rollback target; restore reviewed Python media route target or approved media service before rollback",
            "gateway-routed Rust media metadata-list/upload/file-serving/delete route-family is Rust-owned with no mounted Python media rollback target",
        ),
        "media_route_family_row_keeps_route_complete_stop_line": _has_all(
            media_row["stop_line"],
            "not generated-image runtime ownership",
            "not media auto-tag/Vision side-effect ownership",
            "not broad storage/artifact handoff",
            "not route-family-complete /api/v1/media cutover for generated-image/runtime paths",
            "broad /api cutover",
            "Python retirement",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    return {
        "phase5_keeps_storage_and_cleanup_python_owned": _has_all(
            storage_row["Current ownership truth"],
            "Generated images, backups, exports, restore side effects, cleanup authority, and broad storage/artifact ownership are still Python-owned/pending even though route-scoped user media upload/delete file effects now land on Rust for the public media gateway exceptions",
        )
        and _has_all(
            storage_row["Exact repo evidence"],
            "backend/app/services/media.py",
            "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md",
            "docs/backend-rust/public-backup-read-gateway-verification.md",
            "docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md",
            "scripts/audit_backend_rust_media_owner_truth.py",
            "scripts/audit_backend_rust_cleanup_authority_live_evidence.py",
            "scripts/audit_backend_rust_backup_public_read_hybrid_truth.py",
            "scripts/audit_backend_rust_backup_public_read_review_evidence.py",
            "scripts/audit_backend_rust_backup_public_read_live_rollback.py",
        )
        and _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup, generated-image runtime/storage side effects, and broad storage/artifact authority for storage-backed artifacts",
            "exact import trigger routing plus Rust public media list/upload/file-serving/delete routing are route-scoped Rust exceptions only, not broad storage/runtime handoff",
            "helper materializers",
            "live cleanup field evidence",
            "reviewer-facing narrow backup public-read evidence",
            "narrow public-read/import/media route evidence",
            "live rollback drill",
            "do not equal owner transfer",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_media_owner_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_media_owner_truth.py`",
            "`backend/app/services/chat.py`",
            "`backend/app/services/image_gen.py`",
            "`backend/app/routers/media.py`",
            "`backend/app/services/media.py`",
            "`backend/app/models/media.py`",
            "`backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`",
            "Rust",
            "`/api/v1/media` public route-family row is `route_family_retired_python_rollback` with `cutover_ready=false`",
            "gateway-routed Rust media metadata-list/upload/file-serving/delete is now a no-mounted-Python-rollback route family",
            "pending broad route-owner, job-semantics, storage-migration, and shadow-review approvals",
            "Python byte-level MIME / dangerous-extension validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary",
            "metadata guard + storage-path materialization plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup prep, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, and the generated-image candidate_write MessageMedia-link prep branch",
            "generated-image link-failure rollback of the just-created Rust upload composite asset/file",
            "Rust rollback prep now also includes generated-image rollback visibility prepare evidence that materializes the just-created asset/file delete request while still not proving post-handoff rollback visibility or media owner transfer.",
            "declared common image/pdf/video/audio MIME unknown-signature guard",
            "checksum/content SHA-256 guard",
            "`route-owner-manifest-v0.md`",
            "`phase5-decommission-blockers-20260329.md`",
        ),
        "keeps_media_truth_nonclaims_explicit": _has_all(
            normalized,
            "The media/image owner-boundary truth audit is **not** image job runtime ownership handoff",
            "**not** generated-image `MediaAsset` / `MessageMedia` ownership handoff",
            "**not** media auto-tag/Vision side-effect ownership",
            "**not** broad storage/artifact ownership handoff",
            "**not** `MessageMedia` ownership",
            "**not** generated-image storage ownership transfer",
            "**not** route-family-complete public media cutover for generated-image/runtime paths",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Media/image owner-boundary truth audit")
    normalized = _normalize(section)
    return {
        "indexes_media_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_media_owner_truth.py --artifacts-dir .omx/artifacts/media-owner-truth-audit",
            "backend/app/services/chat.py",
            "backend/app/services/image_gen.py",
            "backend/app/routers/media.py",
            "backend/app/services/media.py",
            "backend/app/models/media.py",
            "route-owner-manifest-v0.md",
            "phase5-decommission-blockers-20260329.md",
            "public-route-family matrix row",
            "Python byte-level MIME / dangerous-extension validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary",
            "candidate_write metadata guard + storage-path materialization plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup prep, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep plus generated-image rollback visibility prepare evidence as prep-only delete-request materialization plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, and the generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool plus generated-image link-failure rollback of the just-created Rust upload composite asset/file as prep only",
            "generated-image rollback visibility prepare evidence as prep-only delete-request materialization",
            "`/api/v1/media` row is `readiness_mode=route_family_retired_python_rollback` and `cutover_ready=false`",
            "gateway-routed Rust media metadata-list/upload/file-serving/delete as a no-mounted-Python-rollback route family",
            "pending broad route-owner, job-semantics, storage-migration, and shadow-review approvals",
            "generated-image link-failure rollback of the just-created Rust upload composite asset/file",
            "declared common image/pdf/video/audio MIME unknown-signature guard",
            "checksum/content SHA-256 guard",
        ),
        "keeps_media_truth_stop_line": _has_all(
            section,
            "does **not** prove image job runtime ownership handoff",
            "does **not** prove generated-image `MediaAsset` / `MessageMedia` ownership handoff",
            "does **not** prove media auto-tag/Vision side-effect ownership",
            "does **not** prove broad storage/artifact ownership handoff",
            "does **not** prove `MessageMedia` ownership",
            "does **not** prove generated-image storage ownership transfer",
            "does **not** prove route-family-complete public media cutover for generated-image/runtime paths",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def media_current_summary_gates(media_summary: dict[str, Any] | None) -> dict[str, bool]:
    if not media_summary:
        return {
            "media_current_ready": False,
            "metadata_list_exception_ready": False,
            "candidate_write_helper_boundary_ready": False,
            "route_family_storage_boundary_ready": False,
            "media_dependency_chain_ready": False,
            "media_nonclaims_preserved": False,
        }

    metadata_list_ready = _evidence_ref_ready(
        media_summary.get("metadata_list_exception")
    )
    helper_boundary_ready = _evidence_ref_ready(
        media_summary.get("candidate_write_helper_boundary")
    )
    storage_boundary_ready = _evidence_ref_ready(
        media_summary.get("route_family_storage_boundary")
    )

    stop_line = media_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("media_owner_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
        and stop_line.get("route_family_cutover_blocked") is True
        and stop_line.get("storage_artifact_handoff_blocked") is True
    )

    non_claims = " ".join(media_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove image job runtime ownership handoff." in non_claims
        and "It does not prove generated-image MediaAsset / MessageMedia ownership handoff."
        in non_claims
        and "It does not prove media auto-tag/Vision side-effect ownership."
        in non_claims
        and "It does not prove broad storage/artifact ownership handoff."
        in non_claims
        and "It does not prove route-family-complete public media cutover for generated-image/runtime paths."
        in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        metadata_list_ready
        and helper_boundary_ready
        and storage_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "media_current_ready": current_ready,
        "metadata_list_exception_ready": metadata_list_ready,
        "candidate_write_helper_boundary_ready": helper_boundary_ready,
        "route_family_storage_boundary_ready": storage_boundary_ready,
        "media_dependency_chain_ready": dependency_ready,
        "media_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    chat_service: str,
    image_gen_service: str,
    media_router: str,
    media_router_tests: str,
    media_service: str,
    media_model: str,
    rust_candidate_write: str,
    rust_api_app: str,
    rust_media_storage_path: str,
    rust_media_asset: str,
    rust_media_upload: str,
    rust_message_media: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    public_route_family_fixture: str | None = None,
    media_service_tests: str | None = None,
    rust_public_media: str | None = None,
    media_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    runtime = audit_chat_and_image_runtime(chat_service, image_gen_service)
    route_sources = audit_media_route_sources(
        media_router=media_router,
        media_router_tests=media_router_tests,
        media_service_tests=media_service_tests or _read(MEDIA_SERVICE_TESTS),
        media_service=media_service,
        media_model=media_model,
        rust_candidate_write=rust_candidate_write,
        rust_api_app=rust_api_app,
        rust_public_media=rust_public_media or _read(RUST_PUBLIC_MEDIA),
        rust_media_storage_path=rust_media_storage_path,
        rust_media_asset=rust_media_asset,
        rust_message_media=rust_message_media,
        rust_media_upload=rust_media_upload,
    )
    manifest = audit_route_owner_manifest(route_owner_manifest)
    fixture = audit_public_route_family_contract(
        public_route_family_fixture or _read(PUBLIC_ROUTE_FAMILY_FIXTURE)
    )
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    media_current = media_current_summary_gates(media_summary)
    stop_line = {
        "runtime_sources_ready": all(runtime.values()),
        "media_route_sources_ready": all(route_sources.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "public_route_family_contract_ready": all(fixture.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["media_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "media_owner_truth_ready" and not ok
    ]
    if stop_line["media_owner_truth_ready"]:
        conclusion = (
            "Media/image owner-boundary truth is now explicit and executable across "
            "the Python chat/image runtime path, media route/storage helpers, route-owner "
            "manifest, public route-family matrix row, Phase 5 blocker matrix, README index, and verification map. "
            "The repo keeps image job runtime, generated-image `MediaAsset` / `MessageMedia`, media auto-tag/Vision side effects, and broad storage/artifact ownership on Python/pending residual lanes while gateway-routed Rust media metadata-list/upload/file-serving/delete route-family handles route-scoped user media with no mounted Python media rollback target; "
            "the exact GET/OPTIONS `/api/v1/media`, POST/OPTIONS `/api/v1/media/upload`, and UUID GET/DELETE/OPTIONS `/api/v1/media/{media_id}` routes land on Rust without a mounted Python media rollback target while generated-image/runtime routes, auto-tag/Vision side effects, broad storage/artifact handoff, broad `/api`, and Python retirement stay pending; "
            "Rust public upload/delete own route-scoped user media file effects and MediaAsset create/delete, and Rust public file-serving/list owns MediaAsset lookup/read truth, while generated-image/runtime residuals remain Python-owned; "
            "Python byte-level MIME detection and dangerous-extension validation still gate generated-image/candidate_write residual upload composites before Rust, while the Rust public upload path resolves common image/pdf/video/audio byte signatures before the DB boundary, and the Rust upload/delete composite helpers add independent dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 matching, paired PNG/JPEG/GIF/WebP dimension metadata consistency, bounded upload byte-signature mismatch plus declared common image/pdf/video/audio MIME unknown-signature guard for common PNG complete IHDR chunk boundary/JPEG SOF/GIF complete logical screen/WebP sized primary chunks/AVIF/PDF version line header plus known sized MP4 video ftyp boxes/M4A sized ftyp box/WebM EBML-sized DocType/Ogg page header plus laced payload/MP3 ID3v2 declared payload/MPEG frame-length/AAC ADTS frame header/WAV RIFF-sized fmt chunk/FLAC STREAMINFO block payload signatures, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, "
            "candidate_write public list/lookup can use Rust MediaAsset truth with owner guard while serve now uses Rust MediaAsset lookup plus Rust file visibility as the metadata/visibility gate while delete uses Rust MediaAsset lookup as the metadata/ownership gate, including regression coverage that successful serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read and missing/user-mismatched delete stops at the Rust lookup ownership gate before composite delete, "
            "while the generated-image candidate_write branches can exercise the Rust "
            "file+MediaAsset upload composite helper and use its returned asset payload without a Python DB visibility read, the user-upload candidate_write delete-composite prep branch can exercise the Rust file+MediaAsset delete composite helper, the generated-image candidate_write branch can exercise the Rust MessageMedia link prep helper with Rust same-user owner gate enforcement and display-order validation before the message-media route requires a database pool below handoff, and generated-image link-failure rollback plus generated-image rollback visibility prepare evidence materialize deletion of the just-created Rust upload composite asset/file below handoff, while the Rust metadata guard + storage-path "
            "materializer plus response identity/path/byte-count validation across internal file write and response identity/path-match validation across delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link, "
            "and upload create/delete composite helpers still stay below broader media/image handoff."
        )
    else:
        conclusion = (
            "Media/image owner-boundary truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "chat_service": display_path(CHAT_SERVICE),
            "image_gen_service": display_path(IMAGE_GEN_SERVICE),
            "media_router": display_path(MEDIA_ROUTER),
            "media_router_tests": display_path(MEDIA_ROUTER_TESTS),
            "media_service_tests": display_path(MEDIA_SERVICE_TESTS),
            "media_service": display_path(MEDIA_SERVICE),
            "media_model": display_path(MEDIA_MODEL),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "rust_api_app": display_path(RUST_API_APP),
            "rust_public_media": display_path(RUST_PUBLIC_MEDIA),
            "rust_media_storage_path": display_path(RUST_MEDIA_STORAGE_PATH),
            "rust_media_asset": display_path(RUST_MEDIA_ASSET),
            "rust_message_media": display_path(RUST_MESSAGE_MEDIA),
            "rust_media_upload": display_path(RUST_MEDIA_UPLOAD),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "media_current_summary": display_path(MEDIA_CURRENT_SUMMARY),
        },
        "checks": {
            "runtime_sources": runtime,
            "media_route_sources": route_sources,
            "route_owner_manifest": manifest,
            "public_route_family_contract": fixture,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "media_current": media_current,
        },
        "media_current": media_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether media/image owner-boundary truth stays explicit and "
            "non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        chat_service=_read(CHAT_SERVICE),
        image_gen_service=_read(IMAGE_GEN_SERVICE),
        media_router=_read(MEDIA_ROUTER),
        media_router_tests=_read(MEDIA_ROUTER_TESTS),
        media_service_tests=_read(MEDIA_SERVICE_TESTS),
        media_service=_read(MEDIA_SERVICE),
        media_model=_read(MEDIA_MODEL),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        rust_api_app=_read(RUST_API_APP),
        rust_public_media=_read(RUST_PUBLIC_MEDIA),
        rust_media_storage_path=_read(RUST_MEDIA_STORAGE_PATH),
        rust_media_asset=_read(RUST_MEDIA_ASSET),
        rust_message_media=_read(RUST_MESSAGE_MEDIA),
        rust_media_upload=_read(RUST_MEDIA_UPLOAD),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        public_route_family_fixture=_read(PUBLIC_ROUTE_FAMILY_FIXTURE),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        media_summary=_read_json_if_exists(MEDIA_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[media-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["media_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
