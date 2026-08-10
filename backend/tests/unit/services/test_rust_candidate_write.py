from datetime import datetime, timezone
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.config import get_settings
from app.services.rust_candidate_write import (
    BLACKBOX_INTERNAL_SERVICE_TOKEN_HEADER,
    CandidateWriteClientError,
    _get_api_shell,
    _post_api_shell,
    _candidate_write_base_url_for_path,
    apply_candidate_character_memory_toggle_patch,
    apply_candidate_memory_table_fill_embeddings,
    build_candidate_character_memory_recall_create_payload,
    build_candidate_character_memory_recall_response_payload,
    build_candidate_character_memory_recall_update_payload,
    build_candidate_character_write_create_defaults_payload,
    build_candidate_character_write_update_defaults_payload,
    cancel_candidate_message_stream,
    persist_candidate_message_content,
    create_candidate_backup_start,
    create_candidate_export_start,
    create_candidate_restore_start,
    trigger_candidate_error_log_cleanup,
    evaluate_candidate_cleanup_handoff_evidence,
    evaluate_candidate_memory_rebuild_table_fill_handoff_evidence,
    evaluate_candidate_scheduler_handoff_evidence,
    evaluate_candidate_worker_handoff_evidence,
    execute_candidate_cleanup_retention,
    get_candidate_backup_list,
    get_candidate_backup_job_status,
    get_candidate_export_history,
    get_candidate_memory_rebuild_active,
    get_candidate_memory_rebuild_estimate,
    get_candidate_memory_rebuild_status,
    get_candidate_prompt_default_scaffolding,
    get_candidate_prompt_variable_catalog,
    materialize_candidate_memory_rebuild_cancel_not_found_error,
    materialize_candidate_media_storage_path,
    materialize_candidate_memory_rebuild_start_conflict_error,
    materialize_candidate_memory_rebuild_start_enqueue_failure_error,
    materialize_candidate_memory_rebuild_status_not_found_error,
    materialize_candidate_memory_rebuild_runtime_start_gate,
    materialize_candidate_memory_table_fill_block_not_found_detail,
    materialize_candidate_memory_table_fill_scheme_not_found_detail,
    materialize_candidate_character_not_found_detail,
    materialize_candidate_conversation_not_found_detail,
    materialize_candidate_message_not_found_detail,
    materialize_candidate_import_archive_too_large_detail,
    materialize_candidate_import_invalid_archive_detail,
    materialize_candidate_prompt_block_not_found_detail,
    materialize_candidate_prompt_scheme_not_found_detail,
    materialize_candidate_prompt_template_not_found_detail,
    materialize_candidate_restore_backup_not_found_detail,
    materialize_candidate_export_download_missing_file_detail,
    materialize_candidate_export_download_not_ready_detail,
    materialize_candidate_backup_start_response,
    materialize_candidate_export_start_response,
    materialize_candidate_import_success_response,
    materialize_candidate_backup_job_status,
    materialize_candidate_backup_job_status_not_found_detail,
    materialize_candidate_backup_list_response,
    materialize_candidate_export_history_response,
    preflight_candidate_memory_table_fill_auto_config_upsert,
    preflight_candidate_memory_vector_clear,
    preflight_candidate_memory_table_scheme_create,
    preflight_candidate_memory_table_scheme_delete,
    preflight_candidate_memory_table_scheme_duplicate,
    preflight_candidate_memory_table_scheme_update,
    preflight_candidate_memory_table_fill_scheme_block_create,
    preflight_candidate_memory_table_fill_scheme_block_delete,
    preflight_candidate_memory_table_fill_scheme_block_reorder,
    preflight_candidate_memory_table_fill_scheme_block_update,
    write_candidate_media_file,
    delete_candidate_media_file,
    probe_candidate_media_file_visibility,
    create_candidate_media_asset,
    delete_candidate_media_asset,
    list_candidate_media_assets,
    lookup_candidate_media_asset,
    create_candidate_media_upload,
    delete_candidate_media_upload,
    validate_candidate_media_upload_public_route_candidate,
    validate_candidate_message_media_owner_gate,
    link_candidate_message_media,
    materialize_candidate_model_preset_canonical_type,
    materialize_candidate_model_preset_not_found_detail,
    materialize_candidate_provider_credential_not_found_detail,
    materialize_candidate_model_preset_request_filter,
    materialize_candidate_provider_model_policy_lookup,
    materialize_candidate_provider_validation_plan,
    materialize_candidate_provider_validation_result,
    materialize_candidate_restore_start_response,
    materialize_candidate_settings_model_preset_validation,
    orchestrate_candidate_memory_rebuild_cancel,
    orchestrate_candidate_memory_rebuild_start,
    plan_candidate_import_archive_preflight,
    plan_candidate_restore_archive_preflight,
    preview_candidate_cleanup_retention,
    plan_candidate_restore_closeout,
    plan_candidate_memory_table_fill_batches,
    plan_candidate_memory_table_fill_finalize,
    preflight_candidate_memory_table_fill_scheme_create,
    preflight_candidate_memory_table_fill_scheme_update,
    preflight_candidate_character_create,
    preflight_candidate_character_delete,
    preflight_candidate_character_update,
    preflight_candidate_conversation_branch_switch,
    preflight_candidate_conversation_chat_import,
    preflight_candidate_conversation_create,
    preflight_candidate_conversation_delete,
    preflight_candidate_conversation_message_batch_delete,
    preflight_candidate_conversation_message_delete,
    preflight_candidate_conversation_message_edit,
    preflight_candidate_conversation_message_regenerate,
    preflight_candidate_conversation_message_send,
    preflight_candidate_conversation_update,
    stage_candidate_import_upload_files,
    stage_candidate_restore_upload_files,
)
from tests.conftest import CHAR_ID, USER_ID

JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000010")
BACKUP_CONTROL_PLANE_PATHS = (
    "/_internal/backup/list/lookup",
    "/_internal/backup/export-history/lookup",
    "/_internal/backup/job-status/lookup",
    "/_internal/backup/list/materialize",
    "/_internal/backup/export-history/materialize",
    "/_internal/backup/job-status/materialize",
    "/_internal/backup/job-status/error/not-found/materialize",
)
ADMIN_CANDIDATE_WRITE_PATHS = (
    "/api/v1/admin/error-logs/cleanup",
)


@pytest.fixture(autouse=True)
def configured_internal_service_token(monkeypatch):
    monkeypatch.setenv(
        "BLACKBOX_INTERNAL_SERVICE_TOKEN",
        "test-only-internal-service-token-1234567890",
    )
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _settings(**overrides):
    defaults = dict(
        BLACKBOX_INTERNAL_SERVICE_TOKEN="test-only-internal-service-token-1234567890",
        RUST_CANDIDATE_WRITE_BASE_URL="http://rust-api:8080",
        CHAT_API_UPSTREAM=None,
        TOKEN_USAGE_API_UPSTREAM=None,
        MEMORY_WRITEBACK_API_UPSTREAM=None,
        BACKUP_READ_API_UPSTREAM=None,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


@pytest.mark.asyncio
async def test_candidate_write_client_requires_internal_service_token():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BLACKBOX_INTERNAL_SERVICE_TOKEN=None),
    ), patch("app.services.rust_candidate_write.httpx.AsyncClient") as async_client:
        with pytest.raises(
            CandidateWriteClientError,
            match="BLACKBOX_INTERNAL_SERVICE_TOKEN is required",
        ):
            await cancel_candidate_message_stream(
                assistant_message_id=uuid.uuid4(),
                conversation_id=uuid.uuid4(),
                parent_message_id=uuid.uuid4(),
                partial_content="",
                thinking=None,
                restore_message_id=None,
            )

    async_client.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("token", "error"),
    (
        (" test-only-internal-service-token-1234567890 ", "surrounding whitespace"),
        (
            "test-only-internal-service-token-\N{LATIN SMALL LETTER E WITH ACUTE}-1234567890",
            "only ASCII",
        ),
        ("too-short", "at least 32 characters"),
    ),
)
async def test_candidate_write_client_rejects_malformed_internal_service_token(
    token: str,
    error: str,
):
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BLACKBOX_INTERNAL_SERVICE_TOKEN=token),
    ), patch("app.services.rust_candidate_write.httpx.AsyncClient") as async_client:
        with pytest.raises(CandidateWriteClientError, match=error):
            await cancel_candidate_message_stream(
                assistant_message_id=uuid.uuid4(),
                conversation_id=uuid.uuid4(),
                parent_message_id=uuid.uuid4(),
                partial_content="",
                thinking=None,
                restore_message_id=None,
            )

    async_client.assert_not_called()


@pytest.mark.asyncio
async def test_candidate_write_client_configures_internal_service_auth_header():
    token = "test-only-internal-service-token-1234567890"
    assistant_message_id = uuid.uuid4()
    client = _successful_async_client(
        {"assistant_message_id": str(assistant_message_id), "outcome": "soft_deleted"}
    )
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BLACKBOX_INTERNAL_SERVICE_TOKEN=token),
    ), patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ) as async_client:
        await cancel_candidate_message_stream(
            assistant_message_id=assistant_message_id,
            conversation_id=uuid.uuid4(),
            parent_message_id=uuid.uuid4(),
            partial_content="",
            thinking=None,
            restore_message_id=None,
        )

    async_client.assert_called_once_with(
        timeout=15.0,
        follow_redirects=False,
        headers={BLACKBOX_INTERNAL_SERVICE_TOKEN_HEADER: token},
    )


@pytest.mark.asyncio
async def test_non_candidate_control_plane_call_does_not_receive_service_token():
    client = _successful_async_client({"backups": []})
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(),
    ), patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ) as async_client:
        await _get_api_shell("/_internal/backup/list/lookup")

    async_client.assert_called_once_with(timeout=15.0, follow_redirects=False)


@pytest.mark.asyncio
async def test_candidate_write_client_rejects_internal_token_header_override():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(),
    ), patch("app.services.rust_candidate_write.httpx.AsyncClient") as async_client:
        with pytest.raises(
            CandidateWriteClientError,
            match="X-BlackBox-Internal-Token is managed by the internal client",
        ):
            await _post_api_shell(
                "/_internal/candidate-write/message-start",
                {},
                headers={"x-blackbox-internal-token": "caller-controlled"},
            )

    async_client.assert_not_called()


def _cleanup_safety_payload(**overrides: object) -> dict[str, object]:
    payload = {
        "duplicate_deletion_observed": False,
        "visibility_orphan_observed": False,
        "removed_candidate_paths_unique": True,
        "removed_candidates_confined_to_scope": True,
        "owner_scope_enforced": True,
        "outside_scope_skip_count": 0,
        "orphan_metadata_check_status": "not_applicable_filesystem_archive_retention",
        "observation": (
            "candidate_write cleanup summary only records executable filesystem-side safety "
            "observations, removed-path confinement, and same-user scope evidence; it does "
            "not prove DB metadata orphan absence, old-cleaner disablement, cleanup handoff, "
            "storage ownership transfer, broad /api cutover, or Python retirement"
        ),
    }
    payload.update(overrides)
    return payload


def _cleanup_summary_payload(**overrides: object) -> dict[str, object]:
    payload = {
        "removed_count": 1,
        "skipped_count": 0,
        "skipped": [],
        "safety": _cleanup_safety_payload(),
    }
    payload.update(overrides)
    return payload


def _cleanup_handoff_evidence_response(**overrides: object) -> dict[str, object]:
    payload = {
        "domain": "cleanup_authority",
        "cleanup_handoff_evidence_ready": False,
        "missing_evidence": [
            "Rust write/discover proof for every artifact class is missing",
            "old owner stop-writing proof for every artifact class is missing",
            "old cleanup path disablement proof is missing",
            "rollback discoverability after real handoff proof is missing",
            "external storage sign-off verdict is missing",
        ],
        "required_artifact_classes": [
            "backup_artifact",
            "export_artifact",
            "restore_artifact",
            "upload_media_generated_image",
        ],
        "artifact_class_evidence": [
            {
                "artifact_class": "backup_artifact",
                "rust_write_ready": True,
                "rust_discover_or_serve_ready": True,
                "old_owner_stop_writing_ready": False,
                "old_cleanup_path_disabled_ready": False,
                "no_duplicate_deletion_or_orphan_ready": False,
                "artifact_class_cleanup_handoff_ready": False,
            },
            {
                "artifact_class": "export_artifact",
                "rust_write_ready": False,
                "rust_discover_or_serve_ready": False,
                "old_owner_stop_writing_ready": False,
                "old_cleanup_path_disabled_ready": False,
                "no_duplicate_deletion_or_orphan_ready": False,
                "artifact_class_cleanup_handoff_ready": False,
            },
            {
                "artifact_class": "restore_artifact",
                "rust_write_ready": False,
                "rust_discover_or_serve_ready": False,
                "old_owner_stop_writing_ready": False,
                "old_cleanup_path_disabled_ready": False,
                "no_duplicate_deletion_or_orphan_ready": False,
                "artifact_class_cleanup_handoff_ready": False,
            },
            {
                "artifact_class": "upload_media_generated_image",
                "rust_write_ready": False,
                "rust_discover_or_serve_ready": False,
                "old_owner_stop_writing_ready": False,
                "old_cleanup_path_disabled_ready": False,
                "no_duplicate_deletion_or_orphan_ready": False,
                "artifact_class_cleanup_handoff_ready": False,
            },
        ],
        "current_owner": "Python storage/artifact cleanup authority",
        "required_rollback_policy": (
            "prove Python rollback can list/read/serve the same Rust-produced "
            "artifacts without duplicate deletion or orphaned metadata before cleanup "
            "authority is transferred"
        ),
        "stop_line": (
            "Cleanup handoff evidence is Phase 3 decision evidence only: it evaluates "
            "Rust write/discover proof for every storage artifact class, old Python "
            "owner stop-writing proof, old-cleaner disablement proof, rollback "
            "discoverability after a real handoff, and external storage sign-off before "
            "any cleanup authority transfer; it does not delete files, disable Python "
            "cleanup, flip route-owner manifest storage fields, complete storage/artifact "
            "handoff, broaden /api, or retire Python."
        ),
    }
    payload.update(overrides)
    return payload


def _successful_async_client(payload: dict[str, object]) -> AsyncMock:
    response = MagicMock()
    response.is_success = True
    response.json.return_value = payload

    client = AsyncMock()
    client.get = AsyncMock(return_value=response)
    client.post = AsyncMock(return_value=response)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    return client


def _successful_async_client_sequence(payloads: list[dict[str, object]]) -> AsyncMock:
    responses = []
    for payload in payloads:
        response = MagicMock()
        response.is_success = True
        response.json.return_value = payload
        responses.append(response)

    client = AsyncMock()
    client.post = AsyncMock(side_effect=responses)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    return client


def _backup_job_status_response(**overrides):
    payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "download_ready": True,
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }
    payload.update(overrides)
    return payload


def test_chat_candidate_write_routes_use_chat_upstream_when_present():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(CHAT_API_UPSTREAM="chat-switch.internal:18080"),
    ):
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/message-start")
            == "http://chat-switch.internal:18080"
        )
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/message-cancel")
            == "http://chat-switch.internal:18080"
        )


@pytest.mark.asyncio
async def test_cancel_candidate_message_stream_posts_complete_contract():
    assistant_message_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    parent_message_id = uuid.uuid4()
    restore_message_id = uuid.uuid4()
    client = _successful_async_client(
        {
            "assistant_message_id": str(assistant_message_id),
            "outcome": "soft_deleted",
            "restored_message_id": str(restore_message_id),
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(CHAT_API_UPSTREAM="chat-switch.internal:18080"),
    ):
        payload = await cancel_candidate_message_stream(
            assistant_message_id=assistant_message_id,
            conversation_id=conversation_id,
            parent_message_id=parent_message_id,
            partial_content="",
            thinking=None,
            restore_message_id=restore_message_id,
        )

    assert payload["outcome"] == "soft_deleted"
    client.post.assert_awaited_once_with(
        "http://chat-switch.internal:18080/_internal/candidate-write/message-cancel",
        json={
            "assistant_message_id": str(assistant_message_id),
            "conversation_id": str(conversation_id),
            "parent_message_id": str(parent_message_id),
            "partial_content": "",
            "thinking": None,
            "restore_message_id": str(restore_message_id),
        },
    )


@pytest.mark.asyncio
async def test_persist_candidate_message_content_preserves_draft_lifecycle_contract():
    assistant_message_id = uuid.uuid4()
    client = _successful_async_client(
        {"assistant_message_id": str(assistant_message_id)}
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(CHAT_API_UPSTREAM="chat-switch.internal:18080"),
    ):
        await persist_candidate_message_content(
            assistant_message_id=assistant_message_id,
            final_content="",
            metadata={"prompt_inspect": {"total_token_estimate": 3}},
            finalize=False,
        )

    client.post.assert_awaited_once_with(
        "http://chat-switch.internal:18080/_internal/candidate-write/message-content",
        json={
            "assistant_message_id": str(assistant_message_id),
            "final_content": "",
            "thinking": None,
            "metadata": {"prompt_inspect": {"total_token_estimate": 3}},
            "finalize": False,
        },
    )


def test_token_usage_candidate_write_route_uses_token_upstream_when_present():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(TOKEN_USAGE_API_UPSTREAM="http://token-switch.internal:28080"),
    ):
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/token-usage")
            == "http://token-switch.internal:28080"
        )


def test_memory_writeback_candidate_write_routes_use_memory_upstream_when_present():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(MEMORY_WRITEBACK_API_UPSTREAM="memory-switch.internal:38080"),
    ):
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/memory-writeback-store")
            == "http://memory-switch.internal:38080"
        )
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/memory-writeback-execute")
            == "http://memory-switch.internal:38080"
        )
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/memory-writeback-progress")
            == "http://memory-switch.internal:38080"
        )
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/memory-writeback-compress")
            == "http://memory-switch.internal:38080"
        )
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/memory-table-fill-batch-plan")
            == "http://memory-switch.internal:38080"
        )
        assert (
            _candidate_write_base_url_for_path(
                "/_internal/candidate-write/memory-rebuild/table-fill-handoff/evaluate"
            )
            == "http://memory-switch.internal:38080"
        )
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/memory-rebuild-runtime/start")
            == "http://memory-switch.internal:38080"
        )
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/memory-rebuild-runtime/start-gate")
            == "http://memory-switch.internal:38080"
        )
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/memory-rebuild-runtime/cancel")
            == "http://memory-switch.internal:38080"
        )


def test_backup_shadow_read_routes_use_backup_upstream_when_present():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        for path in BACKUP_CONTROL_PLANE_PATHS:
            assert _candidate_write_base_url_for_path(path) == "http://backup-shadow.internal:48080"


def test_media_storage_path_materializer_uses_generic_candidate_base_url():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        for path in (
            "/_internal/media/storage-path/materialize",
            "/_internal/media/file/write",
            "/_internal/media/file/delete",
            "/_internal/media/file/visibility",
            "/_internal/media/asset/create",
            "/_internal/media/asset/delete",
            "/_internal/media/asset/list",
            "/_internal/media/asset/lookup",
            "/_internal/media/upload/public-route-candidate/validate",
            "/_internal/media/upload/create",
            "/_internal/media/upload/delete",
            "/_internal/message-media/owner-gate",
            "/_internal/message-media/link",
        ):
            assert _candidate_write_base_url_for_path(path) == "http://media-rust.internal:68080"


def test_admin_cleanup_candidate_write_route_uses_generic_candidate_base_url():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="admin-rust.internal:78080"),
    ):
        for path in ADMIN_CANDIDATE_WRITE_PATHS:
            assert _candidate_write_base_url_for_path(path) == "http://admin-rust.internal:78080"


@pytest.mark.asyncio
async def test_error_log_cleanup_trigger_posts_payload_and_authorization_header():
    client = _successful_async_client(
        {"status": "cleanup_scheduled", "retention_days": 45}
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="admin-rust.internal:78080"),
    ):
        payload = await trigger_candidate_error_log_cleanup(
            retention_days=45,
            authorization="Bearer admin-token",
        )

    assert payload == {"status": "cleanup_scheduled", "retention_days": 45}
    client.post.assert_awaited_once_with(
        "http://admin-rust.internal:78080/api/v1/admin/error-logs/cleanup",
        json={"retention_days": 45},
        headers={"Authorization": "Bearer admin-token"},
    )


@pytest.mark.asyncio
async def test_error_log_cleanup_trigger_rejects_mismatched_retention_days():
    client = _successful_async_client(
        {"status": "cleanup_scheduled", "retention_days": 44}
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="admin-rust.internal:78080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="error-log cleanup trigger response validation failed",
        ):
            await trigger_candidate_error_log_cleanup(retention_days=45)


@pytest.mark.asyncio
async def test_media_storage_path_materializer_posts_user_and_filename_payload():
    client = _successful_async_client({"storage_path": "uploads/rust/photo.png"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await materialize_candidate_media_storage_path(
            user_id=USER_ID,
            filename="photo.png",
            detected_mime_type="image/png",
            allowed_mime_prefixes=["image/"],
        )

    assert payload == {"storage_path": "uploads/rust/photo.png"}
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/storage-path/materialize",
        json={
            "user_id": str(USER_ID),
            "filename": "photo.png",
            "detected_mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
        },
    )


@pytest.mark.asyncio
async def test_media_file_write_posts_storage_path_and_content_bytes_payload():
    client = _successful_async_client({"storage_path": "uploads/rust/photo.png", "bytes_written": 3})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await write_candidate_media_file(
            storage_path="uploads/rust/photo.png",
            content_bytes=[1, 2, 3],
        )

    assert payload == {"storage_path": "uploads/rust/photo.png", "bytes_written": 3}
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/file/write",
        json={"storage_path": "uploads/rust/photo.png", "content_bytes": [1, 2, 3]},
    )


@pytest.mark.asyncio
async def test_media_file_delete_posts_storage_path_payload():
    client = _successful_async_client({"storage_path": "uploads/rust/photo.png", "deleted": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await delete_candidate_media_file(storage_path="uploads/rust/photo.png")

    assert payload == {"storage_path": "uploads/rust/photo.png", "deleted": True}
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/file/delete",
        json={"storage_path": "uploads/rust/photo.png"},
    )


@pytest.mark.asyncio
async def test_media_file_visibility_posts_storage_path_payload():
    client = _successful_async_client(
        {
            "storage_path": "uploads/rust/photo.png",
            "exists": True,
            "is_file": True,
            "byte_size": 3,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await probe_candidate_media_file_visibility(
            storage_path="uploads/rust/photo.png"
        )

    assert payload == {
        "storage_path": "uploads/rust/photo.png",
        "exists": True,
        "is_file": True,
        "byte_size": 3,
    }
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/file/visibility",
        json={"storage_path": "uploads/rust/photo.png"},
    )


@pytest.mark.asyncio
async def test_media_storage_path_materializer_rejects_malformed_storage_path_shape():
    client = _successful_async_client({"storage_path": 123})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media storage-path response validation failed",
        ):
            await materialize_candidate_media_storage_path(
                user_id=USER_ID,
                filename="photo.png",
            )


@pytest.mark.asyncio
async def test_media_file_write_rejects_malformed_bytes_written_shape():
    client = _successful_async_client({"storage_path": "uploads/rust/photo.png", "bytes_written": "3"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media file write response validation failed",
        ):
            await write_candidate_media_file(
                storage_path="uploads/rust/photo.png",
                content_bytes=[1, 2, 3],
            )


@pytest.mark.asyncio
async def test_media_file_delete_rejects_malformed_deleted_shape():
    client = _successful_async_client({"storage_path": "uploads/rust/photo.png", "deleted": "yes"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media file delete response validation failed",
        ):
            await delete_candidate_media_file(storage_path="uploads/rust/photo.png")


@pytest.mark.asyncio
async def test_media_file_visibility_rejects_malformed_byte_size_shape():
    client = _successful_async_client(
        {
            "storage_path": "uploads/rust/photo.png",
            "exists": True,
            "is_file": True,
            "byte_size": "3",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media file visibility response validation failed",
        ):
            await probe_candidate_media_file_visibility(storage_path="uploads/rust/photo.png")


@pytest.mark.asyncio
async def test_media_asset_create_posts_asset_payload():
    asset_id = "00000000-0000-0000-0000-000000000077"
    client = _successful_async_client(
        {
            "id": asset_id,
            "user_id": str(USER_ID),
            "filename": "photo.png",
            "storage_path": "uploads/rust/photo.png",
            "mime_type": "image/png",
            "file_size": 3,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "created_at": "2026-01-01T00:00:00Z",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await create_candidate_media_asset(
            user_id=USER_ID,
            filename="photo.png",
            storage_path="uploads/rust/photo.png",
            mime_type="image/png",
            file_size=3,
            checksum="abc123",
            width=1,
            height=2,
        )

    assert payload["id"] == asset_id
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/asset/create",
        json={
            "user_id": str(USER_ID),
            "filename": "photo.png",
            "storage_path": "uploads/rust/photo.png",
            "mime_type": "image/png",
            "file_size": 3,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
        },
    )


@pytest.mark.asyncio
async def test_media_asset_delete_posts_asset_payload():
    asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
    client = _successful_async_client(
        {
            "asset_id": str(asset_id),
            "storage_path": "uploads/rust/photo.png",
            "asset_deleted": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await delete_candidate_media_asset(
            user_id=USER_ID,
            asset_id=asset_id,
            storage_path="uploads/rust/photo.png",
        )

    assert payload["asset_id"] == str(asset_id)
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/asset/delete",
        json={
            "user_id": str(USER_ID),
            "asset_id": str(asset_id),
            "storage_path": "uploads/rust/photo.png",
        },
    )


@pytest.mark.asyncio
async def test_media_asset_list_posts_user_payload():
    client = _successful_async_client({"assets": []})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await list_candidate_media_assets(user_id=USER_ID)

    assert payload == {"assets": []}
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/asset/list",
        json={"user_id": str(USER_ID)},
    )


@pytest.mark.asyncio
async def test_media_asset_lookup_posts_asset_payload():
    asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
    client = _successful_async_client(
        {
            "id": str(asset_id),
            "user_id": str(USER_ID),
            "filename": "photo.png",
            "storage_path": "uploads/rust/photo.png",
            "mime_type": "image/png",
            "file_size": 3,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "created_at": "2026-01-01T00:00:00Z",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await lookup_candidate_media_asset(asset_id=asset_id)

    assert payload["id"] == str(asset_id)
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/asset/lookup",
        json={"asset_id": str(asset_id)},
    )


@pytest.mark.asyncio
async def test_media_asset_create_rejects_malformed_created_at_shape():
    client = _successful_async_client(
        {
            "id": "00000000-0000-0000-0000-000000000077",
            "user_id": str(USER_ID),
            "filename": "photo.png",
            "storage_path": "uploads/rust/photo.png",
            "mime_type": "image/png",
            "file_size": 3,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "created_at": 123,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media asset create response validation failed",
        ):
            await create_candidate_media_asset(
                user_id=USER_ID,
                filename="photo.png",
                storage_path="uploads/rust/photo.png",
                mime_type="image/png",
                file_size=3,
                checksum="abc123",
                width=1,
                height=2,
            )


@pytest.mark.asyncio
async def test_media_asset_delete_rejects_malformed_asset_deleted_shape():
    asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
    client = _successful_async_client(
        {
            "asset_id": str(asset_id),
            "storage_path": "uploads/rust/photo.png",
            "asset_deleted": "yes",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media asset delete response validation failed",
        ):
            await delete_candidate_media_asset(
                user_id=USER_ID,
                asset_id=asset_id,
                storage_path="uploads/rust/photo.png",
            )


@pytest.mark.asyncio
async def test_media_asset_list_rejects_malformed_assets_shape():
    client = _successful_async_client({"assets": [{"id": 123}]})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media asset list response validation failed",
        ):
            await list_candidate_media_assets(user_id=USER_ID)


@pytest.mark.asyncio
async def test_media_asset_lookup_rejects_malformed_asset_shape():
    asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
    client = _successful_async_client({"id": 123})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media asset lookup response validation failed",
        ):
            await lookup_candidate_media_asset(asset_id=asset_id)


@pytest.mark.asyncio
async def test_media_upload_public_route_candidate_posts_validation_payload():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "storage_path": "uploads/rust/photo.png",
            "mime_type": "image/png",
            "public_route_candidate_valid": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await validate_candidate_media_upload_public_route_candidate(
            user_id=USER_ID,
            filename="photo.png",
            storage_path="uploads/rust/photo.png",
            mime_type="image/png",
            allowed_mime_prefixes=["image/"],
            file_size=8,
            checksum="abc123",
            width=1,
            height=2,
            content_bytes=[137, 80, 78, 71, 13, 10, 26, 10],
        )

    assert payload["public_route_candidate_valid"] is True
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/upload/public-route-candidate/validate",
        json={
            "user_id": str(USER_ID),
            "filename": "photo.png",
            "storage_path": "uploads/rust/photo.png",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 8,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10],
        },
    )


@pytest.mark.asyncio
async def test_media_upload_public_route_candidate_rejects_malformed_flag():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "storage_path": "uploads/rust/photo.png",
            "mime_type": "image/png",
            "public_route_candidate_valid": "yes",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media upload public-route candidate validation response validation failed",
        ):
            await validate_candidate_media_upload_public_route_candidate(
                user_id=USER_ID,
                filename="photo.png",
                storage_path="uploads/rust/photo.png",
                mime_type="image/png",
                allowed_mime_prefixes=["image/"],
                file_size=8,
                checksum="abc123",
                width=1,
                height=2,
                content_bytes=[137, 80, 78, 71, 13, 10, 26, 10],
            )


@pytest.mark.asyncio
async def test_media_upload_create_posts_upload_payload():
    asset_id = "00000000-0000-0000-0000-000000000077"
    client = _successful_async_client(
        {
            "asset": {
                "id": asset_id,
                "user_id": str(USER_ID),
                "filename": "photo.png",
                "storage_path": "uploads/rust/photo.png",
                "mime_type": "image/png",
                "file_size": 3,
                "checksum": "abc123",
                "width": 1,
                "height": 2,
                "created_at": "2026-01-01T00:00:00Z",
            },
            "bytes_written": 3,
            "rollback_on_db_failure": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await create_candidate_media_upload(
            user_id=USER_ID,
            filename="photo.png",
            storage_path="uploads/rust/photo.png",
            mime_type="image/png",
            allowed_mime_prefixes=["image/"],
            file_size=3,
            checksum="abc123",
            width=1,
            height=2,
            content_bytes=[1, 2, 3],
        )

    assert payload["asset"]["id"] == asset_id
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/upload/create",
        json={
            "user_id": str(USER_ID),
            "filename": "photo.png",
            "storage_path": "uploads/rust/photo.png",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 3,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "content_bytes": [1, 2, 3],
        },
    )


@pytest.mark.asyncio
async def test_media_upload_create_rejects_malformed_bytes_written():
    asset_id = "00000000-0000-0000-0000-000000000077"
    client = _successful_async_client(
        {
            "asset": {
                "id": asset_id,
                "user_id": str(USER_ID),
                "filename": "photo.png",
                "storage_path": "uploads/rust/photo.png",
                "mime_type": "image/png",
                "file_size": 3,
                "checksum": "abc123",
                "width": 1,
                "height": 2,
                "created_at": "2026-01-01T00:00:00Z",
            },
            "bytes_written": "3",
            "rollback_on_db_failure": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media upload create response validation failed",
        ):
            await create_candidate_media_upload(
                user_id=USER_ID,
                filename="photo.png",
                storage_path="uploads/rust/photo.png",
                mime_type="image/png",
                allowed_mime_prefixes=["image/"],
                file_size=3,
                checksum="abc123",
                width=1,
                height=2,
                content_bytes=[1, 2, 3],
            )


@pytest.mark.asyncio
async def test_media_upload_delete_posts_upload_delete_payload():
    asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
    client = _successful_async_client(
        {
            "asset": {
                "asset_id": str(asset_id),
                "storage_path": "uploads/rust/photo.png",
                "asset_deleted": True,
            },
            "file_deleted": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await delete_candidate_media_upload(
            user_id=USER_ID,
            asset_id=asset_id,
            storage_path="uploads/rust/photo.png",
        )

    assert payload["asset"]["asset_id"] == str(asset_id)
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/media/upload/delete",
        json={
            "user_id": str(USER_ID),
            "asset_id": str(asset_id),
            "storage_path": "uploads/rust/photo.png",
        },
    )


@pytest.mark.asyncio
async def test_media_upload_delete_rejects_malformed_file_deleted():
    asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
    client = _successful_async_client(
        {
            "asset": {
                "asset_id": str(asset_id),
                "storage_path": "uploads/rust/photo.png",
                "asset_deleted": True,
            },
            "file_deleted": "yes",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="media upload delete response validation failed",
        ):
            await delete_candidate_media_upload(
                user_id=USER_ID,
                asset_id=asset_id,
                storage_path="uploads/rust/photo.png",
            )


@pytest.mark.asyncio
async def test_message_media_owner_gate_posts_owner_gate_payload():
    message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
    media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "message_id": str(message_id),
            "media_asset_id": str(media_asset_id),
            "same_user_owner": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await validate_candidate_message_media_owner_gate(
            user_id=USER_ID,
            message_id=message_id,
            media_asset_id=media_asset_id,
        )

    assert payload["same_user_owner"] is True
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/message-media/owner-gate",
        json={
            "user_id": str(USER_ID),
            "message_id": str(message_id),
            "media_asset_id": str(media_asset_id),
        },
    )


@pytest.mark.asyncio
async def test_message_media_owner_gate_rejects_malformed_flag():
    message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
    media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "message_id": str(message_id),
            "media_asset_id": str(media_asset_id),
            "same_user_owner": "yes",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="message media owner-gate response validation failed",
        ):
            await validate_candidate_message_media_owner_gate(
                user_id=USER_ID,
                message_id=message_id,
                media_asset_id=media_asset_id,
            )


@pytest.mark.asyncio
async def test_message_media_link_posts_link_payload():
    link_id = "00000000-0000-0000-0000-000000000088"
    message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
    media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
    client = _successful_async_client(
        {
            "id": link_id,
            "message_id": str(message_id),
            "media_asset_id": str(media_asset_id),
            "display_order": 0,
            "created_at": "2026-01-01T00:00:00Z",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        payload = await link_candidate_message_media(
            user_id=USER_ID,
            message_id=message_id,
            media_asset_id=media_asset_id,
            display_order=0,
        )

    assert payload["id"] == link_id
    client.post.assert_awaited_once_with(
        "http://media-rust.internal:68080/_internal/message-media/link",
        json={
            "user_id": str(USER_ID),
            "message_id": str(message_id),
            "media_asset_id": str(media_asset_id),
            "display_order": 0,
        },
    )


@pytest.mark.asyncio
async def test_message_media_link_rejects_malformed_display_order():
    link_id = "00000000-0000-0000-0000-000000000088"
    message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
    media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
    client = _successful_async_client(
        {
            "id": link_id,
            "message_id": str(message_id),
            "media_asset_id": str(media_asset_id),
            "display_order": "0",
            "created_at": "2026-01-01T00:00:00Z",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="media-rust.internal:68080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="message media link response validation failed",
        ):
            await link_candidate_message_media(
                user_id=USER_ID,
                message_id=message_id,
                media_asset_id=media_asset_id,
                display_order=0,
            )


def test_backup_shadow_read_routes_fall_back_to_generic_base_url_when_missing():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="backup-fallback.internal:58080"),
    ):
        for path in BACKUP_CONTROL_PLANE_PATHS:
            assert _candidate_write_base_url_for_path(path) == "http://backup-fallback.internal:58080"


@pytest.mark.asyncio
async def test_backup_job_status_calls_backup_specific_upstream_when_present():
    client = _successful_async_client(_backup_job_status_response())

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await get_candidate_backup_job_status(
            user_id=USER_ID,
            job_id=JOB_ID,
        )

    assert payload["id"] == str(JOB_ID)
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/job-status/lookup",
        json={"user_id": str(USER_ID), "job_id": str(JOB_ID)},
    )


@pytest.mark.asyncio
async def test_backup_job_status_rejects_malformed_result_shape():
    client = _successful_async_client(_backup_job_status_response(result=[]))

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="backup job-status response validation failed",
        ):
            await get_candidate_backup_job_status(
                user_id=USER_ID,
                job_id=JOB_ID,
            )


@pytest.mark.asyncio
async def test_export_history_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"exports": []})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await get_candidate_export_history(user_id=USER_ID)

    assert payload == {"exports": []}
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/export-history/lookup",
        json={"user_id": str(USER_ID)},
    )


@pytest.mark.asyncio
async def test_export_history_rejects_malformed_download_ready():
    client = _successful_async_client(
        {
            "exports": [
                {
                    "job_id": str(JOB_ID),
                    "status": "completed",
                    "filename": f"{JOB_ID}.tar.gz",
                    "size_bytes": 1024,
                    "created_at": "2026-02-09T00:00:00Z",
                    "updated_at": "2026-02-09T00:00:00Z",
                    "error_message": None,
                    "download_ready": "yes",
                }
            ]
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="export history response validation failed",
        ):
            await get_candidate_export_history(user_id=USER_ID)


@pytest.mark.asyncio
async def test_backup_list_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"backups": []})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await get_candidate_backup_list(user_id=USER_ID)

    assert payload == {"backups": []}
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/list/lookup",
        json={"user_id": str(USER_ID)},
    )


@pytest.mark.asyncio
async def test_backup_list_rejects_malformed_size_bytes():
    client = _successful_async_client(
        {
            "backups": [
                {
                    "filename": "2026-02-09.tar.gz",
                    "date": "2026-02-09",
                    "size_bytes": "1024",
                    "size_human": "1.0 KB",
                }
            ]
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="backup list response validation failed",
        ):
            await get_candidate_backup_list(user_id=USER_ID)


@pytest.mark.asyncio
async def test_backup_job_status_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client(_backup_job_status_response())

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_backup_job_status(
            job={
                "id": str(JOB_ID),
                "job_type": "export",
                "status": "completed",
                "result": {"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
                "error_message": None,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "export_file_exists": True,
            }
        )

    assert payload["id"] == str(JOB_ID)
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/job-status/materialize",
        json={
            "job": {
                "id": str(JOB_ID),
                "job_type": "export",
                "status": "completed",
                "result": {"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
                "error_message": None,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "export_file_exists": True,
            }
        },
    )


@pytest.mark.asyncio
async def test_backup_job_status_materialize_rejects_malformed_export_result():
    client = _successful_async_client(
        _backup_job_status_response(
            result={
                "download_ready": "true",
                "filename": f"{JOB_ID}.tar.gz",
                "size_bytes": 1024,
            }
        )
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="backup job-status response validation failed",
        ):
            await materialize_candidate_backup_job_status(
                job={
                    "id": str(JOB_ID),
                    "job_type": "export",
                    "status": "completed",
                    "result": {"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
                    "error_message": None,
                    "created_at": "2026-02-09T00:00:00Z",
                    "updated_at": "2026-02-09T00:00:00Z",
                    "export_file_exists": True,
                }
            )


@pytest.mark.asyncio
async def test_export_history_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"exports": []})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_export_history_response(
            exports=[
                {
                    "job_id": str(JOB_ID),
                    "status": "completed",
                    "filename": f"{JOB_ID}.tar.gz",
                    "size_bytes": 1024,
                    "created_at": "2026-02-09T00:00:00Z",
                    "updated_at": "2026-02-09T00:00:00Z",
                    "error_message": None,
                    "export_file_exists": True,
                }
            ]
        )

    assert payload == {"exports": []}
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/export-history/materialize",
        json={
            "exports": [
                {
                    "job_id": str(JOB_ID),
                    "status": "completed",
                    "filename": f"{JOB_ID}.tar.gz",
                    "size_bytes": 1024,
                    "created_at": "2026-02-09T00:00:00Z",
                    "updated_at": "2026-02-09T00:00:00Z",
                    "error_message": None,
                    "export_file_exists": True,
                }
            ]
        },
    )


@pytest.mark.asyncio
async def test_backup_list_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"backups": []})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_backup_list_response(
            backups=[
                {
                    "filename": "2026-02-09.tar.gz",
                    "size_bytes": 1024,
                }
            ]
        )

    assert payload == {"backups": []}
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/list/materialize",
        json={"backups": [{"filename": "2026-02-09.tar.gz", "size_bytes": 1024}]},
    )


@pytest.mark.asyncio
async def test_backup_start_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            "target_date": "2026-04-15",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_backup_start_response(
            job_id=str(JOB_ID),
            target_date="2026-04-15",
        )

    assert payload["job_id"] == str(JOB_ID)
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/backup-start/materialize",
        json={"job_id": str(JOB_ID), "target_date": "2026-04-15"},
    )


@pytest.mark.asyncio
async def test_backup_start_materialize_rejects_malformed_target_date():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            "target_date": 20260415,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="backup start materialize response validation failed",
        ):
            await materialize_candidate_backup_start_response(
                job_id=str(JOB_ID),
                target_date="2026-04-15",
            )


@pytest.mark.asyncio
async def test_export_start_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_export_start_response(job_id=str(JOB_ID))

    assert payload["job_id"] == str(JOB_ID)
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/export-start/materialize",
        json={"job_id": str(JOB_ID)},
    )


@pytest.mark.asyncio
async def test_export_start_materialize_rejects_malformed_message():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": 123,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="export start materialize response validation failed",
        ):
            await materialize_candidate_export_start_response(job_id=str(JOB_ID))


@pytest.mark.asyncio
async def test_restore_start_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": "Restore job started. Your data will be read-only during restore.",
            "warnings": None,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_restore_start_response(job_id=str(JOB_ID))

    assert payload["job_id"] == str(JOB_ID)
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/restore-start/materialize",
        json={"job_id": str(JOB_ID)},
    )


@pytest.mark.asyncio
async def test_restore_start_materialize_rejects_malformed_warnings():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": "Restore job started. Your data will be read-only during restore.",
            "warnings": "none",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="restore start materialize response validation failed",
        ):
            await materialize_candidate_restore_start_response(job_id=str(JOB_ID))


@pytest.mark.asyncio
async def test_import_success_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "completed",
            "message": "Import (replace) completed",
            "warnings": ["warning"],
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_import_success_response(
            job_id=str(JOB_ID),
            message="Import (replace) completed",
            warnings=["warning"],
        )

    assert payload["job_id"] == str(JOB_ID)
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/import-success/materialize",
        json={
            "job_id": str(JOB_ID),
            "message": "Import (replace) completed",
            "warnings": ["warning"],
        },
    )


@pytest.mark.asyncio
async def test_import_success_materialize_rejects_malformed_warnings():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "completed",
            "message": "Import (replace) completed",
            "warnings": "warning",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="import success response validation failed",
        ):
            await materialize_candidate_import_success_response(
                job_id=str(JOB_ID),
                message="Import (replace) completed",
                warnings=["warning"],
            )


@pytest.mark.asyncio
async def test_export_download_not_ready_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"status_code": 400, "detail": "Export not ready, status: pending"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_export_download_not_ready_detail(status="pending")

    assert payload["status_code"] == 400
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/export-download/not-ready/materialize",
        json={"status": "pending"},
    )


@pytest.mark.asyncio
async def test_backup_error_detail_materialize_rejects_malformed_status_code():
    client = _successful_async_client(
        {"status_code": "400", "detail": "Export not ready, status: pending"}
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="backup error detail response validation failed",
        ):
            await materialize_candidate_export_download_not_ready_detail(status="pending")


@pytest.mark.asyncio
async def test_export_download_missing_file_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"status_code": 404, "detail": "Export file not found on disk"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_export_download_missing_file_detail()

    assert payload["status_code"] == 404
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/export-download/missing-file/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_import_invalid_archive_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"status_code": 400, "detail": "File must be a .tar.gz archive"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_import_invalid_archive_detail()

    assert payload["status_code"] == 400
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/import-error/invalid-archive/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_import_archive_too_large_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"status_code": 400, "detail": "Archive too large (max 500MB)"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_import_archive_too_large_detail()

    assert payload["status_code"] == 400
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/import-error/archive-too-large/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_restore_backup_not_found_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"status_code": 404, "detail": "Backup not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_restore_backup_not_found_detail()

    assert payload["status_code"] == 404
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/restore-error/backup-not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_backup_job_status_not_found_materialize_calls_backup_specific_upstream_when_present():
    client = _successful_async_client({"status_code": 404, "detail": "Async Job not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        payload = await materialize_candidate_backup_job_status_not_found_detail()

    assert payload["status_code"] == 404
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/backup/job-status/error/not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_character_memory_recall_create_payload_calls_generic_control_plane_upstream():
    client = _successful_async_client({"chat_recall_k": 7})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await build_candidate_character_memory_recall_create_payload(
            memory_recall_config={"chat_recall_k": 7},
        )

    assert payload == {"chat_recall_k": 7}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/character-memory/recall/create-payload",
        json={"memory_recall_config": {"chat_recall_k": 7}},
    )


@pytest.mark.asyncio
async def test_character_write_create_defaults_payload_calls_generic_control_plane_upstream():
    client = _successful_async_client(
        {
            "diary_auto_rule": {"time": "23:00"},
            "moment_auto_rule": {"mode": "fixed_time"},
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await build_candidate_character_write_create_defaults_payload(
            request_payload={"name": "Alice", "diary_auto_rule": None},
        )

    assert payload == {
        "diary_auto_rule": {"time": "23:00"},
        "moment_auto_rule": {"mode": "fixed_time"},
    }
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/characters/write-defaults/create-payload",
        json={"name": "Alice", "diary_auto_rule": None},
    )


@pytest.mark.asyncio
async def test_character_create_preflight_posts_field_boundary_payload_to_control_plane():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "create_allowed": True,
            "non_mutating": True,
            "create_fields": ["name", "memory_recall_config"],
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_character_create(
            user_id=USER_ID,
            create_fields=["name", "memory_recall_config"],
        )

    assert payload["create_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/characters/create-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "create_fields": ["name", "memory_recall_config"],
        },
    )


@pytest.mark.asyncio
async def test_character_write_update_defaults_payload_calls_generic_control_plane_upstream():
    client = _successful_async_client({"diary_auto_rule": {"time": "23:00"}})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await build_candidate_character_write_update_defaults_payload(
            request_payload={"diary_auto_rule": None},
        )

    assert payload == {"diary_auto_rule": {"time": "23:00"}}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/characters/write-defaults/update-payload",
        json={"diary_auto_rule": None},
    )


@pytest.mark.asyncio
async def test_character_memory_recall_update_payload_allows_null_response():
    response = MagicMock()
    response.is_success = True
    response.json.return_value = None

    client = AsyncMock()
    client.post = AsyncMock(return_value=response)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await build_candidate_character_memory_recall_update_payload(
            request_payload={"memory_recall_config": None},
        )

    assert payload is None
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/character-memory/recall/update-payload",
        json={"memory_recall_config": None},
    )


@pytest.mark.asyncio
async def test_character_memory_recall_response_payload_calls_generic_control_plane_upstream():
    client = _successful_async_client({"chat_recall_k": 7})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await build_candidate_character_memory_recall_response_payload(
            stored_memory_recall_config={"chat_recall_k": 7},
        )

    assert payload == {"chat_recall_k": 7}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/character-memory/recall/response-payload",
        json={"stored_memory_recall_config": {"chat_recall_k": 7}},
    )


@pytest.mark.asyncio
async def test_prompt_variable_catalog_calls_generic_control_plane_upstream():
    response = MagicMock()
    response.is_success = True
    response.json.return_value = {"namespaces": []}

    client = AsyncMock()
    client.get = AsyncMock(return_value=response)
    client.post = AsyncMock()
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await get_candidate_prompt_variable_catalog()

    assert payload == {"namespaces": []}
    client.get.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/prompts/variable-catalog"
    )
    client.post.assert_not_awaited()


@pytest.mark.asyncio
async def test_prompt_default_scaffolding_calls_generic_control_plane_upstream():
    response = MagicMock()
    response.is_success = True
    response.json.return_value = {"templates": [], "schemes": []}

    client = AsyncMock()
    client.get = AsyncMock(return_value=response)
    client.post = AsyncMock()
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await get_candidate_prompt_default_scaffolding()

    assert payload == {"templates": [], "schemes": []}
    client.get.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/prompts/default-scaffolding"
    )
    client.post.assert_not_awaited()


@pytest.mark.asyncio
async def test_character_memory_toggle_patch_calls_generic_control_plane_upstream():
    client = _successful_async_client({"memory_recall_enabled": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await apply_candidate_character_memory_toggle_patch(
            current_state={
                "memory_recall_enabled": False,
                "memory_write_enabled": True,
                "memory_recall_visible_in_chat": False,
                "memory_write_visible_in_chat": True,
            },
            patch={"memory_recall_enabled": True},
        )

    assert payload == {"memory_recall_enabled": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/character-memory/toggles/apply",
        json={
            "current_state": {
                "memory_recall_enabled": False,
                "memory_write_enabled": True,
                "memory_recall_visible_in_chat": False,
                "memory_write_visible_in_chat": True,
            },
            "patch": {"memory_recall_enabled": True},
        },
    )


@pytest.mark.asyncio
async def test_character_delete_preflight_posts_owned_boundary_payload_to_control_plane():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
            "owned_character_exists": True,
            "delete_allowed": True,
            "non_mutating": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_character_delete(
            user_id=USER_ID,
            character_id=CHAR_ID,
        )

    assert payload["owned_character_exists"] is True
    assert payload["delete_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/characters/delete-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
        },
    )


@pytest.mark.asyncio
async def test_conversation_create_preflight_posts_field_boundary_payload_to_control_plane():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "create_allowed": True,
            "non_mutating": True,
            "create_fields": ["character_id", "title", "user_profile_id"],
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_create(
            user_id=USER_ID,
            create_fields=["character_id", "title", "user_profile_id"],
        )

    assert payload["create_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/create-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "create_fields": ["character_id", "title", "user_profile_id"],
        },
    )


@pytest.mark.asyncio
async def test_conversation_delete_preflight_posts_owned_boundary_payload_to_control_plane():
    conversation_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "owned_conversation_exists": True,
            "delete_allowed": True,
            "non_mutating": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_delete(
            user_id=USER_ID,
            conversation_id=conversation_id,
        )

    assert payload["owned_conversation_exists"] is True
    assert payload["delete_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/delete-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
        },
    )


@pytest.mark.asyncio
async def test_conversation_update_preflight_posts_owned_sparse_boundary_payload_to_control_plane():
    conversation_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "owned_conversation_exists": True,
            "update_allowed": True,
            "non_mutating": True,
            "update_fields": ["title", "user_profile_id"],
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_update(
            user_id=USER_ID,
            conversation_id=conversation_id,
            update_fields=["title", "user_profile_id"],
        )

    assert payload["owned_conversation_exists"] is True
    assert payload["update_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/update-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "update_fields": ["title", "user_profile_id"],
        },
    )


@pytest.mark.asyncio
async def test_conversation_branch_switch_preflight_posts_owned_message_boundary_payload_to_control_plane():
    conversation_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
    message_id = uuid.UUID("00000000-0000-0000-0000-000000000004")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
            "owned_message_exists": True,
            "switch_allowed": True,
            "non_mutating": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_branch_switch(
            user_id=USER_ID,
            conversation_id=conversation_id,
            message_id=message_id,
        )

    assert payload["owned_message_exists"] is True
    assert payload["switch_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/branch-switch-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
        },
    )


@pytest.mark.asyncio
async def test_conversation_message_edit_preflight_posts_owned_message_boundary_payload_to_control_plane():
    message_id = uuid.UUID("00000000-0000-0000-0000-000000000004")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "message_id": str(message_id),
            "owned_message_exists": True,
            "edit_allowed": True,
            "non_mutating": True,
            "update_fields": ["content"],
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_message_edit(
            user_id=USER_ID,
            message_id=message_id,
            update_fields=["content"],
        )

    assert payload["owned_message_exists"] is True
    assert payload["edit_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/message-edit-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "message_id": str(message_id),
            "update_fields": ["content"],
        },
    )


@pytest.mark.asyncio
async def test_conversation_message_delete_preflight_posts_owned_message_boundary_payload_to_control_plane():
    conversation_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
    message_id = uuid.UUID("00000000-0000-0000-0000-000000000004")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
            "owned_message_exists": True,
            "delete_allowed": True,
            "non_mutating": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_message_delete(
            user_id=USER_ID,
            conversation_id=conversation_id,
            message_id=message_id,
        )

    assert payload["owned_message_exists"] is True
    assert payload["delete_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/message-delete-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
        },
    )


@pytest.mark.asyncio
async def test_conversation_message_regenerate_preflight_posts_assistant_parent_boundary_payload_to_control_plane():
    message_id = uuid.UUID("00000000-0000-0000-0000-000000000004")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "message_id": str(message_id),
            "owned_message_exists": True,
            "assistant_message_exists": True,
            "parent_message_exists": True,
            "regenerate_allowed": True,
            "non_mutating": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_message_regenerate(
            user_id=USER_ID,
            message_id=message_id,
        )

    assert payload["owned_message_exists"] is True
    assert payload["assistant_message_exists"] is True
    assert payload["parent_message_exists"] is True
    assert payload["regenerate_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/message-regenerate-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "message_id": str(message_id),
        },
    )


@pytest.mark.asyncio
async def test_conversation_message_send_preflight_posts_content_parent_sticker_media_boundary_payload_to_control_plane():
    conversation_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
    parent_id = uuid.UUID("00000000-0000-0000-0000-000000000006")
    sticker_id = uuid.UUID("00000000-0000-0000-0000-000000000007")
    media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000008")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "parent_id": str(parent_id),
            "has_content": True,
            "sticker_id": str(sticker_id),
            "media_asset_ids": [str(media_asset_id)],
            "owned_conversation_exists": True,
            "parent_exists": True,
            "sticker_exists": True,
            "media_assets_owned": True,
            "send_allowed": True,
            "non_mutating": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_message_send(
            user_id=USER_ID,
            conversation_id=conversation_id,
            parent_id=parent_id,
            has_content=True,
            sticker_id=sticker_id,
            media_asset_ids=[media_asset_id],
        )

    assert payload["owned_conversation_exists"] is True
    assert payload["parent_exists"] is True
    assert payload["sticker_exists"] is True
    assert payload["media_assets_owned"] is True
    assert payload["send_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/message-send-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "parent_id": str(parent_id),
            "has_content": True,
            "sticker_id": str(sticker_id),
            "media_asset_ids": [str(media_asset_id)],
        },
    )


@pytest.mark.asyncio
async def test_conversation_chat_import_preflight_posts_format_filename_size_boundary_payload_to_control_plane():
    conversation_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "import_format": "sillytavern",
            "filename": "chat.jsonl",
            "file_size_bytes": 2048,
            "owned_conversation_exists": True,
            "import_allowed": True,
            "non_mutating": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_chat_import(
            user_id=USER_ID,
            conversation_id=conversation_id,
            import_format="sillytavern",
            filename="chat.jsonl",
            file_size_bytes=2048,
        )

    assert payload["owned_conversation_exists"] is True
    assert payload["import_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/chat-import-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "import_format": "sillytavern",
            "filename": "chat.jsonl",
            "file_size_bytes": 2048,
        },
    )


@pytest.mark.asyncio
async def test_conversation_message_batch_delete_preflight_posts_owned_anchor_boundary_payload_to_control_plane():
    conversation_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
    anchor_message_id = uuid.UUID("00000000-0000-0000-0000-000000000004")
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "anchor_message_id": str(anchor_message_id),
            "owned_anchor_exists": True,
            "batch_delete_allowed": True,
            "non_mutating": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_conversation_message_batch_delete(
            user_id=USER_ID,
            conversation_id=conversation_id,
            anchor_message_id=anchor_message_id,
        )

    assert payload["owned_anchor_exists"] is True
    assert payload["batch_delete_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/message-batch-delete-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "conversation_id": str(conversation_id),
            "anchor_message_id": str(anchor_message_id),
        },
    )


@pytest.mark.asyncio
async def test_character_update_preflight_posts_owned_sparse_boundary_payload_to_control_plane():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
            "owned_character_exists": True,
            "update_allowed": True,
            "non_mutating": True,
            "update_fields": ["name", "memory_recall_config"],
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_character_update(
            user_id=USER_ID,
            character_id=CHAR_ID,
            update_fields=["name", "memory_recall_config"],
        )

    assert payload["owned_character_exists"] is True
    assert payload["update_allowed"] is True
    assert payload["non_mutating"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/characters/update-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
            "update_fields": ["name", "memory_recall_config"],
        },
    )


@pytest.mark.asyncio
async def test_character_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Ai Character not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_character_not_found_detail()

    assert payload == {"status_code": 404, "detail": "Ai Character not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/characters/error/not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_conversation_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Conversation not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_conversation_not_found_detail()

    assert payload == {"status_code": 404, "detail": "Conversation not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/error/not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_message_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Message not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_message_not_found_detail()

    assert payload == {"status_code": 404, "detail": "Message not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/conversations/error/message-not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_provider_validation_plan_calls_generic_control_plane_upstream():
    client = _successful_async_client({"custom_base_url_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_provider_validation_plan(
            provider="openai",
            base_url="https://public.example/v1",
        )

    assert payload == {"custom_base_url_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/provider-validation/plan",
        json={"provider": "openai", "base_url": "https://public.example/v1"},
    )


@pytest.mark.asyncio
async def test_provider_validation_result_calls_generic_control_plane_upstream():
    client = _successful_async_client({"ok": False, "message": "API key is invalid: HTTP 401"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_provider_validation_result(status_code=401)

    assert payload == {"ok": False, "message": "API key is invalid: HTTP 401"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/provider-validation/result",
        json=401,
    )


@pytest.mark.asyncio
async def test_model_preset_request_filter_calls_generic_control_plane_upstream():
    client = _successful_async_client({"preset_type": "image_generation"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_model_preset_request_filter(
            preset_type="image",
        )

    assert payload == {"preset_type": "image_generation"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/model-presets/request-filter",
        json={"preset_type": "image"},
    )


@pytest.mark.asyncio
async def test_model_preset_canonical_type_calls_generic_control_plane_upstream():
    client = _successful_async_client({"canonical_preset_type": "embedding"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_model_preset_canonical_type(
            preset_type="embed",
            provider="openai",
            model_name="text-embedding-3-large",
        )

    assert payload == {"canonical_preset_type": "embedding"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/model-presets/canonical-type",
        json={
            "preset_type": "embed",
            "provider": "openai",
            "model_name": "text-embedding-3-large",
        },
    )


@pytest.mark.asyncio
async def test_model_preset_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Model Preset not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_model_preset_not_found_detail()

    assert payload == {"status_code": 404, "detail": "Model Preset not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/model-presets/error/not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_provider_credential_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client(
        {"status_code": 404, "detail": "User Provider Credential not found"}
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_provider_credential_not_found_detail()

    assert payload == {"status_code": 404, "detail": "User Provider Credential not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/providers/credentials/error/not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_prompt_block_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Block not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_prompt_block_not_found_detail()

    assert payload == {"status_code": 404, "detail": "Block not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/prompts/error/block-not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_prompt_template_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Prompt Template not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_prompt_template_not_found_detail()

    assert payload == {"status_code": 404, "detail": "Prompt Template not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/prompts/error/template-not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_prompt_scheme_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Prompt Scheme not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_prompt_scheme_not_found_detail()

    assert payload == {"status_code": 404, "detail": "Prompt Scheme not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/prompts/error/scheme-not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_settings_model_preset_validation_calls_generic_control_plane_upstream():
    client = _successful_async_client(
        {
            "task_type": "embedding",
            "required_preset_type": "embedding",
            "actual_preset_type": "embedding",
            "compatible": True,
            "error": None,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_settings_model_preset_validation(
            task_type="embedding",
            preset_type="embed",
            provider="openai",
            model_name="text-embedding-3-large",
        )

    assert payload["compatible"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/settings-models/validate-preset",
        json={
            "task_type": "embedding",
            "preset_type": "embed",
            "provider": "openai",
            "model_name": "text-embedding-3-large",
        },
    )


@pytest.mark.asyncio
async def test_provider_model_policy_lookup_calls_generic_control_plane_upstream():
    client = _successful_async_client(
        {
            "provider": "openai",
            "normalized_base_url": "https://api.deepseek.com/v1",
            "adapter_kind": "openai_compat_litellm",
            "adapter_error": None,
            "capability_allowed": True,
            "capability_error": None,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_provider_model_policy_lookup(
            provider="openai",
            base_url="https://api.deepseek.com",
            openai_compat_litellm_enabled=True,
            task_type="main_chat",
        )

    assert payload["adapter_kind"] == "openai_compat_litellm"
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/provider-model-policy/lookup",
        json={
            "provider": "openai",
            "base_url": "https://api.deepseek.com",
            "openai_compat_litellm_enabled": True,
            "task_type": "main_chat",
        },
    )


@pytest.mark.asyncio
async def test_memory_rebuild_estimate_calls_generic_control_plane_upstream():
    client = _successful_async_client({"conversation_count": 10})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await get_candidate_memory_rebuild_estimate(
            user_id=USER_ID,
            character_id=CHAR_ID,
        )

    assert payload == {"conversation_count": 10}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory-rebuild/control-plane/estimate",
        json={"user_id": str(USER_ID), "character_id": str(CHAR_ID)},
    )


@pytest.mark.asyncio
async def test_memory_rebuild_active_calls_generic_control_plane_upstream():
    client = _successful_async_client({"job_id": str(JOB_ID), "status": "running"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await get_candidate_memory_rebuild_active(
            user_id=USER_ID,
            character_id=CHAR_ID,
        )

    assert payload == {"job_id": str(JOB_ID), "status": "running"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory-rebuild/control-plane/active",
        json={"user_id": str(USER_ID), "character_id": str(CHAR_ID)},
    )


@pytest.mark.asyncio
async def test_memory_rebuild_status_calls_generic_control_plane_upstream():
    client = _successful_async_client({"job_id": str(JOB_ID), "status": "completed"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await get_candidate_memory_rebuild_status(
            user_id=USER_ID,
            character_id=CHAR_ID,
            job_id=JOB_ID,
        )

    assert payload == {"job_id": str(JOB_ID), "status": "completed"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory-rebuild/control-plane/status",
        json={
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
            "job_id": str(JOB_ID),
        },
    )


@pytest.mark.asyncio
async def test_memory_rebuild_start_conflict_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 409, "detail": "A rebuild job is already active for this character"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_memory_rebuild_start_conflict_error()

    assert payload["status_code"] == 409
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory-rebuild/control-plane/error/start-conflict/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_memory_rebuild_status_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Job not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_memory_rebuild_status_not_found_error()

    assert payload["status_code"] == 404
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory-rebuild/control-plane/error/status-not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_memory_rebuild_cancel_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Job not found or not cancellable"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_memory_rebuild_cancel_not_found_error()

    assert payload["status_code"] == 404
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory-rebuild/control-plane/error/cancel-not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_memory_rebuild_start_enqueue_failure_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 500, "detail": "Failed to start rebuild job"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_memory_rebuild_start_enqueue_failure_error()

    assert payload["status_code"] == 500
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory-rebuild/control-plane/error/start-enqueue-failure/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_memory_table_fill_scheme_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Scheme not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_memory_table_fill_scheme_not_found_detail()

    assert payload == {"status_code": 404, "detail": "Scheme not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-fill/error/scheme-not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_memory_table_fill_block_not_found_materialize_calls_generic_control_plane_upstream():
    client = _successful_async_client({"status_code": 404, "detail": "Block not found"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await materialize_candidate_memory_table_fill_block_not_found_detail()

    assert payload == {"status_code": 404, "detail": "Block not found"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-fill/error/block-not-found/materialize",
        json={},
    )


@pytest.mark.asyncio
async def test_memory_table_fill_scheme_create_preflight_posts_internal_boundary_payload():
    client = _successful_async_client({"create_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_fill_scheme_create(
            user_id=USER_ID,
            name="Daily memory",
            prompt_text="prompt",
            temperature=0.7,
            blocks=[
                {
                    "role": "system",
                    "title": "Main Prompt",
                    "content": "prompt",
                    "enabled": True,
                    "order_no": 0,
                }
            ],
        )

    assert payload == {"create_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-fill/schemes/create-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "name": "Daily memory",
            "prompt_text": "prompt",
            "temperature": 0.7,
            "block_count": 1,
            "blocks": [
                {
                    "role": "system",
                    "title": "Main Prompt",
                    "content": "prompt",
                    "enabled": True,
                    "order_no": 0,
                }
            ],
        },
    )


@pytest.mark.asyncio
async def test_memory_vector_clear_preflight_posts_internal_boundary_payload():
    character_id = uuid.UUID("00000000-0000-0000-0000-000000000222")
    client = _successful_async_client({"clear_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_vector_clear(
            user_id=USER_ID,
            character_id=character_id,
        )

    assert payload == {"clear_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/vectors/clear-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "character_id": str(character_id),
        },
    )


@pytest.mark.asyncio
async def test_memory_table_scheme_create_preflight_posts_internal_boundary_payload():
    client = _successful_async_client({"create_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_scheme_create(
            user_id=USER_ID,
            name="Custom scheme",
            description="description",
            tables={"tasks": {"display_name": "Tasks", "columns": []}},
        )

    assert payload == {"create_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-schemes/create-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "name": "Custom scheme",
            "description": "description",
            "tables": {"tasks": {"display_name": "Tasks", "columns": []}},
        },
    )


@pytest.mark.asyncio
async def test_memory_table_scheme_update_preflight_posts_internal_boundary_payload():
    scheme_id = uuid.UUID("00000000-0000-0000-0000-000000000222")
    client = _successful_async_client({"update_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_scheme_update(
            user_id=USER_ID,
            scheme_id=scheme_id,
            update_fields=["name", "tables"],
            name="Updated scheme",
            description=None,
            tables={"tasks": {"display_name": "Tasks", "columns": []}},
        )

    assert payload == {"update_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-schemes/update-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "scheme_id": str(scheme_id),
            "update_fields": ["name", "tables"],
            "name": "Updated scheme",
            "description": None,
            "tables": {"tasks": {"display_name": "Tasks", "columns": []}},
        },
    )


@pytest.mark.asyncio
async def test_memory_table_scheme_delete_preflight_posts_internal_boundary_payload():
    scheme_id = uuid.UUID("00000000-0000-0000-0000-000000000222")
    client = _successful_async_client({"delete_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_scheme_delete(
            user_id=USER_ID,
            scheme_id=scheme_id,
        )

    assert payload == {"delete_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-schemes/delete-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "scheme_id": str(scheme_id),
        },
    )


@pytest.mark.asyncio
async def test_memory_table_scheme_duplicate_preflight_posts_internal_boundary_payload():
    scheme_id = uuid.UUID("00000000-0000-0000-0000-000000000222")
    client = _successful_async_client({"duplicate_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_scheme_duplicate(
            user_id=USER_ID,
            scheme_id=scheme_id,
        )

    assert payload == {"duplicate_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-schemes/duplicate-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "scheme_id": str(scheme_id),
        },
    )


@pytest.mark.asyncio
async def test_memory_table_fill_scheme_update_preflight_posts_internal_boundary_payload():
    scheme_id = uuid.UUID("00000000-0000-0000-0000-000000000222")
    client = _successful_async_client({"update_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_fill_scheme_update(
            user_id=USER_ID,
            scheme_id=scheme_id,
            update_fields=["name", "temperature"],
        )

    assert payload == {"update_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-fill/schemes/update-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "scheme_id": str(scheme_id),
            "update_fields": ["name", "temperature"],
        },
    )


@pytest.mark.asyncio
async def test_memory_table_fill_auto_config_upsert_preflight_posts_internal_boundary_payload():
    scheme_id = uuid.UUID("00000000-0000-0000-0000-000000000222")
    client = _successful_async_client({"upsert_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_fill_auto_config_upsert(
            user_id=USER_ID,
            character_id=CHAR_ID,
            enabled=True,
            scheme_id=scheme_id,
            table_scheme_id=None,
            context_depth=3,
            update_frequency=1,
            table_configs={"chat_summaries": {"enabled": True, "context_depth": 5}},
        )

    assert payload == {"upsert_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-fill/auto-config/upsert-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
            "enabled": True,
            "scheme_id": str(scheme_id),
            "table_scheme_id": None,
            "context_depth": 3,
            "update_frequency": 1,
            "table_configs": {"chat_summaries": {"enabled": True, "context_depth": 5}},
        },
    )


@pytest.mark.asyncio
async def test_memory_table_fill_scheme_block_create_preflight_posts_internal_boundary_payload():
    scheme_id = uuid.UUID("00000000-0000-0000-0000-000000000222")
    client = _successful_async_client({"create_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_fill_scheme_block_create(
            user_id=USER_ID,
            scheme_id=scheme_id,
            role="system",
            title="Main Prompt",
            content="prompt",
            enabled=True,
            order_no=0,
        )

    assert payload == {"create_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-fill/schemes/blocks/create-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "scheme_id": str(scheme_id),
            "role": "system",
            "title": "Main Prompt",
            "content": "prompt",
            "enabled": True,
            "order_no": 0,
        },
    )


@pytest.mark.asyncio
async def test_memory_table_fill_scheme_block_update_preflight_posts_internal_boundary_payload():
    block_id = uuid.UUID("00000000-0000-0000-0000-000000000333")
    client = _successful_async_client({"update_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_fill_scheme_block_update(
            user_id=USER_ID,
            block_id=block_id,
            update_fields=["title", "enabled"],
            title="Updated",
            enabled=False,
        )

    assert payload == {"update_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-fill/schemes/blocks/update-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "block_id": str(block_id),
            "update_fields": ["title", "enabled"],
            "role": None,
            "title": "Updated",
            "content": None,
            "enabled": False,
            "order_no": None,
        },
    )


@pytest.mark.asyncio
async def test_memory_table_fill_scheme_block_delete_preflight_posts_internal_boundary_payload():
    block_id = uuid.UUID("00000000-0000-0000-0000-000000000333")
    client = _successful_async_client({"delete_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_fill_scheme_block_delete(
            user_id=USER_ID,
            block_id=block_id,
        )

    assert payload == {"delete_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-fill/schemes/blocks/delete-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "block_id": str(block_id),
        },
    )


@pytest.mark.asyncio
async def test_memory_table_fill_scheme_block_reorder_preflight_posts_internal_boundary_payload():
    scheme_id = uuid.UUID("00000000-0000-0000-0000-000000000222")
    block_id = uuid.UUID("00000000-0000-0000-0000-000000000333")
    client = _successful_async_client({"reorder_allowed": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await preflight_candidate_memory_table_fill_scheme_block_reorder(
            user_id=USER_ID,
            scheme_id=scheme_id,
            block_ids=[block_id],
        )

    assert payload == {"reorder_allowed": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/memory/table-fill/schemes/blocks/reorder-boundary/preflight",
        json={
            "user_id": str(USER_ID),
            "scheme_id": str(scheme_id),
            "block_ids": [str(block_id)],
        },
    )


@pytest.mark.asyncio
async def test_memory_table_fill_embedding_posts_json_safe_candidate_payload():
    record_id = uuid.UUID("00000000-0000-0000-0000-000000000011")
    event_date = datetime(2026, 5, 16, 12, 30, tzinfo=timezone.utc)
    client = _successful_async_client({"results": []})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await apply_candidate_memory_table_fill_embeddings(
            user_id=USER_ID,
            character_id=CHAR_ID,
            conversation_id=uuid.UUID("00000000-0000-0000-0000-000000000012"),
            candidates=[
                {
                    "index": 0,
                    "op": "insert",
                    "table": "events",
                    "record_id": record_id,
                    "typed_fields": {"title": "Demo", "event_date": event_date},
                }
            ],
        )

    assert payload == {"results": []}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/memory-table-fill-embedding",
        json={
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
            "conversation_id": "00000000-0000-0000-0000-000000000012",
            "candidates": [
                {
                    "index": 0,
                    "op": "insert",
                    "table": "events",
                    "record_id": str(record_id),
                    "typed_fields": {"title": "Demo", "event_date": event_date.isoformat()},
                }
            ],
        },
    )


@pytest.mark.asyncio
async def test_memory_table_fill_batch_plan_posts_candidate_cadence_payload():
    client = _successful_async_client(
        {
            "batches": [
                {"start": 0, "end": 2},
                {"start": 0, "end": 4},
            ],
            "total_batches": 2,
            "stop_line": "candidate planning only",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await plan_candidate_memory_table_fill_batches(
            total_messages=4,
            window=6,
            step=2,
        )

    assert payload["total_batches"] == 2
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/memory-table-fill-batch-plan",
        json={
            "total_messages": 4,
            "window": 6,
            "step": 2,
        },
    )


@pytest.mark.asyncio
async def test_memory_table_fill_finalize_plan_posts_progress_shape_payload():
    progress_message_id = uuid.UUID("00000000-0000-0000-0000-000000000013")
    client = _successful_async_client(
        {
            "auto_fill_step_status": "completed",
            "done_status": "error",
            "result_status": "partial_error",
            "auto_fill_detail": {"updated": True},
            "done_detail": {"chunks_stored": 2},
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await plan_candidate_memory_table_fill_finalize(
            execute_status="partial_error",
            chunks_stored=2,
            error=None,
            auto_fill_updated=True,
            auto_fill_error=False,
            progress_message_id=progress_message_id,
        )

    assert payload["result_status"] == "partial_error"
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/memory-table-fill-finalize-plan",
        json={
            "execute_status": "partial_error",
            "chunks_stored": 2,
            "error": None,
            "auto_fill_updated": True,
            "auto_fill_error": False,
            "progress_message_id": str(progress_message_id),
        },
    )


@pytest.mark.asyncio
async def test_handoff_evidence_evaluators_post_payloads_to_expected_routes():
    phase2_payload = {
        "stop_line": "Phase 2 decision evidence only",
        "owner_flip_decision": {"missing_evidence": []},
    }
    client = _successful_async_client_sequence(
        [
            phase2_payload,
            phase2_payload,
            phase2_payload,
            _cleanup_handoff_evidence_response(),
        ]
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            MEMORY_WRITEBACK_API_UPSTREAM="memory-switch.internal:38080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        memory_payload = await evaluate_candidate_memory_rebuild_table_fill_handoff_evidence(
            {"mode": "table_fill", "user_id": USER_ID}
        )
        scheduler_payload = await evaluate_candidate_scheduler_handoff_evidence(
            {"domain": "backup_cron"}
        )
        worker_payload = await evaluate_candidate_worker_handoff_evidence(
            {"domain": "backup_artifact_execute"}
        )
        cleanup_payload = await evaluate_candidate_cleanup_handoff_evidence(
            {"domain": "cleanup_authority"}
        )

    assert memory_payload["stop_line"] == "Phase 2 decision evidence only"
    assert scheduler_payload["owner_flip_decision"]["missing_evidence"] == []
    assert worker_payload["stop_line"] == "Phase 2 decision evidence only"
    assert "Phase 3 decision evidence only" in cleanup_payload["stop_line"]
    assert cleanup_payload["artifact_class_evidence"][0] == {
        "artifact_class": "backup_artifact",
        "rust_write_ready": True,
        "rust_discover_or_serve_ready": True,
        "old_owner_stop_writing_ready": False,
        "old_cleanup_path_disabled_ready": False,
        "no_duplicate_deletion_or_orphan_ready": False,
        "artifact_class_cleanup_handoff_ready": False,
    }
    assert client.post.await_count == 4
    assert (
        client.post.await_args_list[0].args[0]
        == "http://memory-switch.internal:38080/_internal/candidate-write/memory-rebuild/table-fill-handoff/evaluate"
    )
    assert client.post.await_args_list[0].kwargs["json"] == {
        "mode": "table_fill",
        "user_id": str(USER_ID),
    }
    assert (
        client.post.await_args_list[1].args[0]
        == "http://rust-control-plane.internal:58080/_internal/candidate-write/scheduler/handoff/evaluate"
    )
    assert client.post.await_args_list[1].kwargs["json"] == {
        "domain": "backup_cron",
    }
    assert (
        client.post.await_args_list[2].args[0]
        == "http://rust-control-plane.internal:58080/_internal/candidate-write/worker/handoff/evaluate"
    )
    assert client.post.await_args_list[2].kwargs["json"] == {
        "domain": "backup_artifact_execute",
    }
    assert (
        client.post.await_args_list[3].args[0]
        == "http://backup-shadow.internal:48080/_internal/candidate-write/cleanup/handoff/evaluate"
    )
    assert client.post.await_args_list[3].kwargs["json"] == {
        "domain": "cleanup_authority",
    }


@pytest.mark.asyncio
async def test_cleanup_handoff_evaluator_rejects_missing_artifact_matrix():
    payload = _cleanup_handoff_evidence_response()
    payload.pop("artifact_class_evidence")
    client = _successful_async_client(payload)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="Rust cleanup handoff evidence response validation failed",
        ):
            await evaluate_candidate_cleanup_handoff_evidence(
                {"domain": "cleanup_authority"}
            )


@pytest.mark.asyncio
async def test_cleanup_handoff_evaluator_rejects_overclaiming_artifact_status():
    payload = _cleanup_handoff_evidence_response()
    artifact_rows = payload["artifact_class_evidence"]
    assert isinstance(artifact_rows, list)
    first = artifact_rows[0]
    assert isinstance(first, dict)
    first["artifact_class_cleanup_handoff_ready"] = True
    client = _successful_async_client(payload)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="Rust cleanup handoff evidence response validation failed",
        ):
            await evaluate_candidate_cleanup_handoff_evidence(
                {"domain": "cleanup_authority"}
            )


@pytest.mark.asyncio
async def test_cleanup_handoff_evaluator_rejects_export_artifact_status_overclaim():
    payload = _cleanup_handoff_evidence_response()
    artifact_rows = payload["artifact_class_evidence"]
    assert isinstance(artifact_rows, list)
    export_row = artifact_rows[1]
    assert isinstance(export_row, dict)
    export_row.update(
        {
            "rust_write_ready": True,
            "rust_discover_or_serve_ready": True,
            "old_owner_stop_writing_ready": True,
            "old_cleanup_path_disabled_ready": False,
            "no_duplicate_deletion_or_orphan_ready": False,
            "artifact_class_cleanup_handoff_ready": True,
        }
    )
    client = _successful_async_client(payload)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="Rust cleanup handoff evidence response validation failed",
        ):
            await evaluate_candidate_cleanup_handoff_evidence(
                {"domain": "cleanup_authority"}
            )


@pytest.mark.asyncio
async def test_cleanup_handoff_evaluator_rejects_global_ready_with_export_row_incomplete():
    payload = _cleanup_handoff_evidence_response(
        cleanup_handoff_evidence_ready=True,
        missing_evidence=[],
    )
    artifact_rows = payload["artifact_class_evidence"]
    assert isinstance(artifact_rows, list)
    export_row = artifact_rows[1]
    assert isinstance(export_row, dict)
    export_row.update(
        {
            "rust_write_ready": True,
            "rust_discover_or_serve_ready": True,
            "old_owner_stop_writing_ready": True,
            "old_cleanup_path_disabled_ready": False,
            "no_duplicate_deletion_or_orphan_ready": False,
            "artifact_class_cleanup_handoff_ready": False,
        }
    )
    client = _successful_async_client(payload)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="Rust cleanup handoff evidence response validation failed",
        ):
            await evaluate_candidate_cleanup_handoff_evidence(
                {"domain": "cleanup_authority"}
            )


@pytest.mark.asyncio
async def test_cleanup_handoff_evaluator_rejects_handoff_stop_line_without_nonclaims():
    payload = _cleanup_handoff_evidence_response(
        stop_line="Cleanup handoff evidence is ready for owner transfer."
    )
    client = _successful_async_client(payload)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080"),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="Rust cleanup handoff evidence response validation failed",
        ):
            await evaluate_candidate_cleanup_handoff_evidence(
                {"domain": "cleanup_authority"}
            )


@pytest.mark.asyncio
async def test_backup_start_calls_generic_candidate_write_upstream():
    client = _successful_async_client(
        {"job_id": str(JOB_ID), "status": "pending", "target_date": "2026-04-15"}
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        payload = await create_candidate_backup_start(
            user_id=USER_ID,
            target_date="2026-04-15",
        )

    assert payload == {
        "job_id": str(JOB_ID),
        "status": "pending",
        "target_date": "2026-04-15",
    }
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/backup/start",
        json={"user_id": str(USER_ID), "target_date": "2026-04-15"},
    )


@pytest.mark.asyncio
async def test_backup_start_rejects_malformed_target_date():
    client = _successful_async_client(
        {"job_id": str(JOB_ID), "status": "pending", "target_date": 20260415}
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="backup start response validation failed",
        ):
            await create_candidate_backup_start(
                user_id=USER_ID,
                target_date="2026-04-15",
            )


@pytest.mark.asyncio
async def test_export_start_calls_generic_candidate_write_upstream():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        payload = await create_candidate_export_start(user_id=USER_ID)

    assert payload == {
        "job_id": str(JOB_ID),
        "status": "pending",
        "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
    }
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/export/start",
        json={"user_id": str(USER_ID)},
    )


@pytest.mark.asyncio
async def test_export_start_rejects_malformed_message():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": 123,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="export start response validation failed",
        ):
            await create_candidate_export_start(user_id=USER_ID)


@pytest.mark.asyncio
async def test_restore_start_calls_generic_candidate_write_upstream():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": "Restore job started. Your data will be read-only during restore.",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        payload = await create_candidate_restore_start(
            user_id=USER_ID,
            filename="2026-04-15.tar.gz",
        )

    assert payload == {
        "job_id": str(JOB_ID),
        "status": "pending",
        "message": "Restore job started. Your data will be read-only during restore.",
    }
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/restore/start",
        json={"user_id": str(USER_ID), "filename": "2026-04-15.tar.gz"},
    )


@pytest.mark.asyncio
async def test_restore_start_rejects_malformed_message():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": 123,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="restore start response validation failed",
        ):
            await create_candidate_restore_start(
                user_id=USER_ID,
                filename="2026-04-15.tar.gz",
            )


@pytest.mark.asyncio
async def test_cleanup_retention_preview_posts_payload_to_backup_upstream():
    client = _successful_async_client(
        {
            "artifact_class": "backup",
            "owner_user_id": str(USER_ID),
            "directory": "/app/storage/backups/user",
            "directory_exists": True,
            "keep": 2,
            "retained_count": 2,
            "removal_count": 1,
            "ignored_non_archive_count": 0,
            "retained_candidates": [],
            "removal_candidates": [{"filename": "old.tar.gz", "path": "/app/storage/backups/user/old.tar.gz"}],
            "preview_only": True,
            "stop_line": "preview-only: does not delete files",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        payload = await preview_candidate_cleanup_retention(
            user_id=USER_ID,
            artifact_class="backup",
            keep=2,
        )

    assert payload["preview_only"] is True
    assert payload["removal_count"] == 1
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/candidate-write/cleanup/retention-preview",
        json={"user_id": str(USER_ID), "artifact_class": "backup", "keep": 2},
    )


@pytest.mark.asyncio
async def test_cleanup_retention_preview_accepts_restore_and_generated_image_artifact_classes():
    client = _successful_async_client(
        {
            "artifact_class": "restore_artifact",
            "owner_user_id": str(USER_ID),
            "directory": "/app/storage/uploads",
            "directory_exists": True,
            "keep": 1,
            "retained_count": 1,
            "removal_count": 1,
            "ignored_non_archive_count": 0,
            "retained_candidates": [],
            "removal_candidates": [
                {
                    "filename": f".restore-stage-{USER_ID}-2026-04-01.tar.gz",
                    "path": f"/app/storage/uploads/.restore-stage-{USER_ID}-2026-04-01.tar.gz",
                }
            ],
            "preview_only": True,
            "stop_line": "preview-only: restore staging and generated-image cleanup candidates",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        payload = await preview_candidate_cleanup_retention(
            user_id=USER_ID,
            artifact_class="restore_artifact",
            keep=1,
        )

    assert payload["artifact_class"] == "restore_artifact"
    assert payload["owner_user_id"] == str(USER_ID)
    assert payload["removal_candidates"][0]["filename"].startswith(".restore-stage-")
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/candidate-write/cleanup/retention-preview",
        json={"user_id": str(USER_ID), "artifact_class": "restore_artifact", "keep": 1},
    )

    generated_client = _successful_async_client(
        {
            "artifact_class": "upload_media_generated_image",
            "owner_user_id": str(USER_ID),
            "directory": f"/app/storage/uploads/{USER_ID}",
            "directory_exists": True,
            "keep": 100,
            "retained_count": 100,
            "removal_count": 1,
            "ignored_non_archive_count": 2,
            "retained_candidates": [],
            "removal_candidates": [
                {
                    "filename": "11111111_generated_old.png",
                    "path": f"/app/storage/uploads/{USER_ID}/2026/05/11111111_generated_old.png",
                }
            ],
            "preview_only": True,
            "stop_line": "preview-only: restore staging and generated-image cleanup candidates",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=generated_client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        generated_payload = await preview_candidate_cleanup_retention(
            user_id=USER_ID,
            artifact_class="upload_media_generated_image",
        )

    assert generated_payload["artifact_class"] == "upload_media_generated_image"
    assert generated_payload["keep"] == 100
    assert (
        generated_payload["removal_candidates"][0]["filename"]
        == "11111111_generated_old.png"
    )
    generated_client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/candidate-write/cleanup/retention-preview",
        json={"user_id": str(USER_ID), "artifact_class": "upload_media_generated_image"},
    )


@pytest.mark.asyncio
async def test_cleanup_retention_preview_rejects_malformed_preview_only_flag():
    client = _successful_async_client(
        {
            "artifact_class": "backup",
            "owner_user_id": str(USER_ID),
            "directory": "/app/storage/backups/user",
            "directory_exists": True,
            "keep": 2,
            "retained_count": 2,
            "removal_count": 1,
            "ignored_non_archive_count": 0,
            "retained_candidates": [],
            "removal_candidates": [],
            "preview_only": "yes",
            "stop_line": "preview-only: does not delete files",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="cleanup retention preview response validation failed",
        ):
            await preview_candidate_cleanup_retention(
                user_id=USER_ID,
                artifact_class="backup",
                keep=2,
            )


@pytest.mark.asyncio
async def test_cleanup_retention_execute_posts_payload_to_backup_upstream():
    client = _successful_async_client(
        {
            "artifact_class": "backup",
            "owner_user_id": str(USER_ID),
            "directory": "/app/storage/backups/user",
            "keep": 2,
            "removed_count": 1,
            "skipped_count": 0,
            "ignored_non_archive_count": 0,
            "retained_count": 2,
            "retained_candidates": [
                {"filename": "newer.tar.gz", "path": "/app/storage/backups/user/newer.tar.gz"}
            ],
            "removed_candidates": [
                {"filename": "old.tar.gz", "path": "/app/storage/backups/user/old.tar.gz"}
            ],
            "skipped_candidates": [],
            "skipped_candidate_reasons": [],
            "cleanup": _cleanup_summary_payload(),
            "executed": True,
            "stop_line": "candidate_write-gated: does not disable Python cleanup",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        payload = await execute_candidate_cleanup_retention(
            user_id=USER_ID,
            artifact_class="backup",
            keep=2,
        )

    assert payload["executed"] is True
    assert payload["cleanup"]["removed_count"] == 1
    assert payload["cleanup"]["safety"]["duplicate_deletion_observed"] is False
    assert payload["cleanup"]["safety"]["visibility_orphan_observed"] is False
    assert payload["cleanup"]["safety"]["removed_candidates_confined_to_scope"] is True
    assert payload["cleanup"]["safety"]["owner_scope_enforced"] is True
    assert payload["cleanup"]["safety"]["outside_scope_skip_count"] == 0
    assert "does not prove" in payload["cleanup"]["safety"]["observation"]
    assert "same-user scope evidence" in payload["cleanup"]["safety"]["observation"]
    assert payload["removed_candidates"][0]["filename"] == "old.tar.gz"
    assert payload["retained_candidates"][0]["filename"] == "newer.tar.gz"
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/candidate-write/cleanup/retention-execute",
        json={"user_id": str(USER_ID), "artifact_class": "backup", "keep": 2},
    )


@pytest.mark.asyncio
async def test_cleanup_retention_execute_accepts_restore_and_generated_image_artifact_classes():
    client = _successful_async_client(
        {
            "artifact_class": "restore_artifact",
            "owner_user_id": str(USER_ID),
            "directory": "/app/storage/uploads",
            "keep": 1,
            "removed_count": 1,
            "skipped_count": 0,
            "ignored_non_archive_count": 0,
            "retained_count": 1,
            "retained_candidates": [],
            "removed_candidates": [
                {
                    "filename": f".restore-stage-{USER_ID}-2026-04-01.tar.gz",
                    "path": f"/app/storage/uploads/.restore-stage-{USER_ID}-2026-04-01.tar.gz",
                }
            ],
            "skipped_candidates": [],
            "skipped_candidate_reasons": [],
            "cleanup": _cleanup_summary_payload(),
            "executed": True,
            "stop_line": "candidate_write-gated: does not disable Python cleanup",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        payload = await execute_candidate_cleanup_retention(
            user_id=USER_ID,
            artifact_class="restore_artifact",
            keep=1,
        )

    assert payload["artifact_class"] == "restore_artifact"
    assert payload["removed_count"] == 1
    assert payload["cleanup"]["removed_count"] == 1
    client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/candidate-write/cleanup/retention-execute",
        json={"user_id": str(USER_ID), "artifact_class": "restore_artifact", "keep": 1},
    )

    generated_client = _successful_async_client(
        {
            "artifact_class": "upload_media_generated_image",
            "owner_user_id": str(USER_ID),
            "directory": f"/app/storage/uploads/{USER_ID}",
            "keep": 100,
            "removed_count": 1,
            "skipped_count": 0,
            "ignored_non_archive_count": 1,
            "retained_count": 100,
            "retained_candidates": [],
            "removed_candidates": [
                {
                    "filename": "11111111_generated_old.png",
                    "path": f"/app/storage/uploads/{USER_ID}/2026/05/11111111_generated_old.png",
                }
            ],
            "skipped_candidates": [],
            "skipped_candidate_reasons": [],
            "cleanup": _cleanup_summary_payload(),
            "executed": True,
            "stop_line": "candidate_write-gated: does not disable Python cleanup",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=generated_client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        generated_payload = await execute_candidate_cleanup_retention(
            user_id=USER_ID,
            artifact_class="upload_media_generated_image",
        )

    assert generated_payload["artifact_class"] == "upload_media_generated_image"
    assert generated_payload["keep"] == 100
    assert generated_payload["cleanup"]["safety"]["removed_candidate_paths_unique"] is True
    assert (
        generated_payload["cleanup"]["safety"]["removed_candidates_confined_to_scope"]
        is True
    )
    assert generated_payload["cleanup"]["safety"]["owner_scope_enforced"] is True
    assert generated_payload["removed_candidates"][0]["filename"] == "11111111_generated_old.png"
    generated_client.post.assert_awaited_once_with(
        "http://backup-shadow.internal:48080/_internal/candidate-write/cleanup/retention-execute",
        json={"user_id": str(USER_ID), "artifact_class": "upload_media_generated_image"},
    )


@pytest.mark.asyncio
async def test_cleanup_retention_execute_rejects_missing_cleanup_safety_observation():
    client = _successful_async_client(
        {
            "artifact_class": "backup",
            "owner_user_id": str(USER_ID),
            "directory": "/app/storage/backups/user",
            "keep": 2,
            "removed_count": 1,
            "skipped_count": 0,
            "ignored_non_archive_count": 0,
            "retained_count": 2,
            "retained_candidates": [
                {"filename": "newer.tar.gz", "path": "/app/storage/backups/user/newer.tar.gz"}
            ],
            "removed_candidates": [
                {"filename": "old.tar.gz", "path": "/app/storage/backups/user/old.tar.gz"}
            ],
            "skipped_candidates": [],
            "skipped_candidate_reasons": [],
            "cleanup": {"removed_count": 1, "skipped_count": 0, "skipped": []},
            "executed": True,
            "stop_line": "candidate_write-gated: does not disable Python cleanup",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="cleanup retention execute response validation failed",
        ):
            await execute_candidate_cleanup_retention(
                user_id=USER_ID,
                artifact_class="backup",
                keep=2,
            )


@pytest.mark.asyncio
async def test_cleanup_retention_execute_rejects_overclaiming_cleanup_safety_observation():
    cleanup = _cleanup_summary_payload(
        safety=_cleanup_safety_payload(
            observation="candidate_write cleanup summary proves cleanup handoff complete"
        )
    )
    client = _successful_async_client(
        {
            "artifact_class": "backup",
            "owner_user_id": str(USER_ID),
            "directory": "/app/storage/backups/user",
            "keep": 2,
            "removed_count": 1,
            "skipped_count": 0,
            "ignored_non_archive_count": 0,
            "retained_count": 2,
            "retained_candidates": [
                {"filename": "newer.tar.gz", "path": "/app/storage/backups/user/newer.tar.gz"}
            ],
            "removed_candidates": [
                {"filename": "old.tar.gz", "path": "/app/storage/backups/user/old.tar.gz"}
            ],
            "skipped_candidates": [],
            "skipped_candidate_reasons": [],
            "cleanup": cleanup,
            "executed": True,
            "stop_line": "candidate_write-gated: does not disable Python cleanup",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="cleanup retention execute response validation failed",
        ):
            await execute_candidate_cleanup_retention(
                user_id=USER_ID,
                artifact_class="backup",
                keep=2,
            )


@pytest.mark.asyncio
async def test_cleanup_retention_execute_rejects_malformed_candidate_lists():
    client = _successful_async_client(
        {
            "artifact_class": "backup",
            "owner_user_id": str(USER_ID),
            "directory": "/app/storage/backups/user",
            "keep": 2,
            "removed_count": 1,
            "skipped_count": 0,
            "ignored_non_archive_count": 0,
            "retained_count": 2,
            "retained_candidates": [{"filename": "newer.tar.gz", "path": "/app/storage/backups/user/newer.tar.gz"}],
            "removed_candidates": [{"filename": "old.tar.gz", "path": "/app/storage/backups/user/old.tar.gz"}],
            "skipped_candidates": [],
            "skipped_candidate_reasons": [{"candidate": {"filename": "bad.tar.gz"}, "reason": "missing_path"}],
            "cleanup": _cleanup_summary_payload(),
            "executed": True,
            "stop_line": "candidate_write-gated: does not disable Python cleanup",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
            BACKUP_READ_API_UPSTREAM="backup-shadow.internal:48080",
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="cleanup retention execute response validation failed",
        ):
            await execute_candidate_cleanup_retention(
                user_id=USER_ID,
                artifact_class="backup",
                keep=2,
            )


@pytest.mark.asyncio
async def test_cleanup_retention_preview_omits_keep_when_not_supplied():
    client = _successful_async_client(
        {
            "artifact_class": "export",
            "owner_user_id": str(USER_ID),
            "directory": "/app/storage/exports/user",
            "directory_exists": True,
            "keep": 2,
            "retained_count": 2,
            "removal_count": 1,
            "ignored_non_archive_count": 0,
            "retained_candidates": [],
            "removal_candidates": [
                {"filename": "old.tar.gz", "path": "/app/storage/exports/user/old.tar.gz"}
            ],
            "preview_only": True,
            "stop_line": "preview-only: does not delete files",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        await preview_candidate_cleanup_retention(
            user_id=USER_ID,
            artifact_class="export",
        )

    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/cleanup/retention-preview",
        json={"user_id": str(USER_ID), "artifact_class": "export"},
    )


@pytest.mark.asyncio
async def test_restore_archive_preflight_posts_filename_to_generic_candidate_write_upstream():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "filename": "2026-04-15.tar.gz",
            "data_json_tables": ["user", "messages"],
            "upload_file_entries": ["uploads/images/photo.png"],
            "import_table_rows": [{"table_name": "messages", "row_count": 1}],
            "rebuild_character_ids": [],
            "has_user_metadata": True,
            "has_user_profiles": False,
            "keep_existing_user_profiles": True,
            "normalization": {
                "restorable_user_metadata_fields": ["username"],
                "sticker_legacy_field_cleanup_rows": 0,
                "sticker_tag_migrations": [],
                "ai_character_profile_fields_to_clear": 0,
                "conversation_rows_needing_default_profile": 0,
            },
            "upload_stage_would_replace_existing": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        payload = await plan_candidate_restore_archive_preflight(
            user_id=USER_ID,
            filename="2026-04-15.tar.gz",
        )

    assert payload["upload_stage_would_replace_existing"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/restore/archive-preflight",
        json={"user_id": str(USER_ID), "filename": "2026-04-15.tar.gz"},
    )


@pytest.mark.asyncio
async def test_import_archive_preflight_posts_scoped_filename_to_generic_candidate_write_upstream():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "filename": f"import-{USER_ID}-incoming.tar.gz",
            "data_json_tables": ["user"],
            "upload_file_entries": [],
            "import_table_rows": [],
            "rebuild_character_ids": [],
            "has_user_metadata": True,
            "has_user_profiles": False,
            "keep_existing_user_profiles": True,
            "normalization": {
                "restorable_user_metadata_fields": [],
                "sticker_legacy_field_cleanup_rows": 0,
                "sticker_tag_migrations": [],
                "ai_character_profile_fields_to_clear": 0,
                "conversation_rows_needing_default_profile": 0,
            },
            "upload_stage_would_replace_existing": False,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        payload = await plan_candidate_import_archive_preflight(
            user_id=USER_ID,
            filename=f"import-{USER_ID}-incoming.tar.gz",
        )

    assert payload["keep_existing_user_profiles"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/restore/import-archive-preflight",
        json={"user_id": str(USER_ID), "filename": f"import-{USER_ID}-incoming.tar.gz"},
    )


@pytest.mark.asyncio
async def test_restore_upload_stage_posts_filename_to_generic_candidate_write_upstream():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "filename": "2026-04-15.tar.gz",
            "staged_files": ["uploads/images/photo.png"],
            "replaced_existing_uploads": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        payload = await stage_candidate_restore_upload_files(
            user_id=USER_ID,
            filename="2026-04-15.tar.gz",
        )

    assert payload["replaced_existing_uploads"] is True
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/restore/upload-stage",
        json={"user_id": str(USER_ID), "filename": "2026-04-15.tar.gz"},
    )


@pytest.mark.asyncio
async def test_import_upload_stage_posts_scoped_filename_to_generic_candidate_write_upstream():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "filename": f"import-{USER_ID}-incoming.tar.gz",
            "staged_files": ["uploads/images/photo.png"],
            "replaced_existing_uploads": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        payload = await stage_candidate_import_upload_files(
            user_id=USER_ID,
            filename=f"import-{USER_ID}-incoming.tar.gz",
        )

    assert payload["staged_files"] == ["uploads/images/photo.png"]
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/restore/import-upload-stage",
        json={"user_id": str(USER_ID), "filename": f"import-{USER_ID}-incoming.tar.gz"},
    )


@pytest.mark.asyncio
async def test_restore_archive_preflight_rejects_malformed_upload_stage_flag():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "filename": "2026-04-15.tar.gz",
            "data_json_tables": ["user"],
            "upload_file_entries": [],
            "import_table_rows": [{"table_name": "messages", "row_count": 1}],
            "rebuild_character_ids": [str(JOB_ID)],
            "has_user_metadata": True,
            "has_user_profiles": False,
            "keep_existing_user_profiles": True,
            "normalization": {
                "restorable_user_metadata_fields": [],
                "sticker_legacy_field_cleanup_rows": 0,
                "sticker_tag_migrations": [
                    {"row_id": None, "planned_tags": "tag1"},
                ],
                "ai_character_profile_fields_to_clear": 0,
                "conversation_rows_needing_default_profile": 0,
            },
            "upload_stage_would_replace_existing": "yes",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="restore archive preflight response validation failed",
        ):
            await plan_candidate_restore_archive_preflight(
                user_id=USER_ID,
                filename="2026-04-15.tar.gz",
            )


@pytest.mark.asyncio
async def test_restore_upload_stage_rejects_malformed_flag_shape():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "filename": "2026-04-15.tar.gz",
            "staged_files": ["uploads/images/photo.png"],
            "replaced_existing_uploads": "yes",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="restore upload stage response validation failed",
        ):
            await stage_candidate_restore_upload_files(
                user_id=USER_ID,
                filename="2026-04-15.tar.gz",
            )


@pytest.mark.asyncio
async def test_import_archive_preflight_rejects_malformed_upload_stage_flag():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "filename": f"import-{USER_ID}-incoming.tar.gz",
            "data_json_tables": ["user"],
            "upload_file_entries": [],
            "import_table_rows": [{"table_name": "messages", "row_count": 1}],
            "rebuild_character_ids": [str(JOB_ID)],
            "has_user_metadata": True,
            "has_user_profiles": False,
            "keep_existing_user_profiles": True,
            "normalization": {
                "restorable_user_metadata_fields": [],
                "sticker_legacy_field_cleanup_rows": 0,
                "sticker_tag_migrations": [
                    {"row_id": None, "planned_tags": "tag1"},
                ],
                "ai_character_profile_fields_to_clear": 0,
                "conversation_rows_needing_default_profile": 0,
            },
            "upload_stage_would_replace_existing": "yes",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="restore archive preflight response validation failed",
        ):
            await plan_candidate_import_archive_preflight(
                user_id=USER_ID,
                filename=f"import-{USER_ID}-incoming.tar.gz",
            )


@pytest.mark.asyncio
async def test_import_upload_stage_rejects_malformed_flag_shape():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "filename": f"import-{USER_ID}-incoming.tar.gz",
            "staged_files": ["uploads/images/photo.png"],
            "replaced_existing_uploads": "yes",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="restore upload stage response validation failed",
        ):
            await stage_candidate_import_upload_files(
                user_id=USER_ID,
                filename=f"import-{USER_ID}-incoming.tar.gz",
            )


@pytest.mark.asyncio
async def test_restore_closeout_plan_posts_result_to_generic_candidate_write_upstream():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "job_id": str(JOB_ID),
            "user_status_during_execution": "restoring",
            "user_status_after_closeout": "active",
            "job_closeout": {
                "job_status": "completed",
                "job_result": {"status": "ok", "message": "Restore completed successfully"},
                "error_message": None,
            },
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"
        ),
    ):
        payload = await plan_candidate_restore_closeout(
            user_id=USER_ID,
            job_id=JOB_ID,
            result={"status": "ok", "message": "Restore completed successfully"},
        )

    assert payload["user_status_after_closeout"] == "active"
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/restore/closeout-plan",
        json={
            "user_id": str(USER_ID),
            "job_id": str(JOB_ID),
            "result": {"status": "ok", "message": "Restore completed successfully"},
        },
    )


@pytest.mark.asyncio
async def test_restore_closeout_plan_rejects_malformed_job_closeout_shape():
    client = _successful_async_client(
        {
            "user_id": str(USER_ID),
            "job_id": str(JOB_ID),
            "user_status_during_execution": "restoring",
            "user_status_after_closeout": "active",
            "job_closeout": {
                "job_status": "pending",
                "job_result": None,
                "error_message": None,
            },
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(
            RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080",
        ),
    ):
        with pytest.raises(
            CandidateWriteClientError,
            match="restore closeout plan response validation failed",
        ):
            await plan_candidate_restore_closeout(
                user_id=USER_ID,
                job_id=JOB_ID,
                result={"status": "ok", "message": "Restore completed successfully"},
            )


@pytest.mark.asyncio
async def test_memory_rebuild_start_orchestration_calls_generic_control_plane_upstream():
    client = _successful_async_client({"job_id": str(JOB_ID), "status": "pending", "mode": "vectors"})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await orchestrate_candidate_memory_rebuild_start(
            user_id=USER_ID,
            character_id=CHAR_ID,
            mode="vectors",
            start_from=None,
        )

    assert payload == {"job_id": str(JOB_ID), "status": "pending", "mode": "vectors"}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/memory-rebuild-runtime/start",
        json={
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
            "mode": "vectors",
            "start_from": None,
        },
    )


@pytest.mark.asyncio
async def test_memory_rebuild_start_orchestration_routes_table_fill_to_rust_runtime_start():
    client = _successful_async_client(
        {
            "job_id": str(JOB_ID),
            "status": "pending",
            "mode": "table_fill",
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await orchestrate_candidate_memory_rebuild_start(
            user_id=USER_ID,
            character_id=CHAR_ID,
            mode="table_fill",
            start_from=None,
        )

    assert payload == {
        "job_id": str(JOB_ID),
        "status": "pending",
        "mode": "table_fill",
    }
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/memory-rebuild-runtime/start",
        json={
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
            "mode": "table_fill",
            "start_from": None,
        },
    )


@pytest.mark.asyncio
async def test_memory_rebuild_runtime_start_gate_materialize_calls_memory_upstream():
    client = _successful_async_client(
        {
            "mode": "all",
            "rust_runtime_start_allowed": False,
            "python_control_plane_required": True,
        }
    )

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(MEMORY_WRITEBACK_API_UPSTREAM="memory-switch.internal:38080"),
    ):
        payload = await materialize_candidate_memory_rebuild_runtime_start_gate(mode="all")

    assert payload["mode"] == "all"
    client.post.assert_awaited_once_with(
        "http://memory-switch.internal:38080/_internal/candidate-write/memory-rebuild-runtime/start-gate",
        json={"mode": "all"},
    )


@pytest.mark.asyncio
async def test_memory_rebuild_cancel_orchestration_calls_generic_control_plane_upstream():
    client = _successful_async_client({"ok": True, "discard": True})

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-control-plane.internal:58080"),
    ):
        payload = await orchestrate_candidate_memory_rebuild_cancel(
            user_id=USER_ID,
            character_id=CHAR_ID,
            job_id=JOB_ID,
            discard=True,
        )

    assert payload == {"ok": True, "discard": True}
    client.post.assert_awaited_once_with(
        "http://rust-control-plane.internal:58080/_internal/candidate-write/memory-rebuild-runtime/cancel",
        json={
            "user_id": str(USER_ID),
            "character_id": str(CHAR_ID),
            "job_id": str(JOB_ID),
            "discard": True,
        },
    )


def test_non_switch_scaffold_internal_routes_fall_back_to_generic_base_url():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="http://rust-control-plane:8080"),
    ):
        assert (
            _candidate_write_base_url_for_path("/_internal/memory-rebuild/control-plane/estimate")
            == "http://rust-control-plane:8080"
        )


def test_route_specific_upstream_falls_back_to_generic_base_url_when_missing():
    with patch(
        "app.services.rust_candidate_write.get_settings",
        return_value=_settings(RUST_CANDIDATE_WRITE_BASE_URL="rust-fallback.internal:8080"),
    ):
        assert (
            _candidate_write_base_url_for_path("/_internal/candidate-write/message-content")
            == "http://rust-fallback.internal:8080"
        )


@pytest.mark.asyncio
async def test_memory_rebuild_estimate_wraps_timeout_as_gateway_error():
    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient.post",
        new_callable=AsyncMock,
        side_effect=httpx.TimeoutException("timeout"),
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await get_candidate_memory_rebuild_estimate(
                user_id=USER_ID,
                character_id=CHAR_ID,
            )

    assert excinfo.value.status_code == 504
    assert excinfo.value.body == {"error": "Rust control-plane request timed out"}


@pytest.mark.asyncio
async def test_memory_rebuild_active_wraps_request_error_as_bad_gateway():
    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient.post",
        new_callable=AsyncMock,
        side_effect=httpx.ConnectError("connect failed"),
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await get_candidate_memory_rebuild_active(
                user_id=USER_ID,
                character_id=CHAR_ID,
            )

    assert excinfo.value.status_code == 502
    assert excinfo.value.body == {"error": "Rust control-plane request failed"}


@pytest.mark.asyncio
async def test_memory_rebuild_status_wraps_request_error_as_bad_gateway():
    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient.post",
        new_callable=AsyncMock,
        side_effect=httpx.RequestError(
            "network down",
            request=httpx.Request("POST", "http://rust-api/_internal/memory-rebuild/control-plane/status"),
        ),
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await get_candidate_memory_rebuild_status(
                user_id=USER_ID,
                character_id=CHAR_ID,
                job_id=JOB_ID,
            )

    assert excinfo.value.status_code == 502
    assert excinfo.value.body == {"error": "Rust control-plane request failed"}


@pytest.mark.asyncio
async def test_backup_job_status_wraps_timeout_as_gateway_error():
    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient.post",
        new_callable=AsyncMock,
        side_effect=httpx.TimeoutException("timeout"),
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await get_candidate_backup_job_status(
                user_id=USER_ID,
                job_id=JOB_ID,
            )

    assert excinfo.value.status_code == 504
    assert excinfo.value.body == {"error": "Rust control-plane request timed out"}


@pytest.mark.asyncio
async def test_backup_job_status_wraps_non_object_json():
    response = MagicMock()
    response.is_success = True
    response.json.return_value = ["not", "an", "object"]

    client = AsyncMock()
    client.post = AsyncMock(return_value=response)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await get_candidate_backup_job_status(
                user_id=USER_ID,
                job_id=JOB_ID,
            )

    assert "non-object JSON" in str(excinfo.value)


@pytest.mark.asyncio
async def test_export_history_wraps_timeout_as_gateway_error():
    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient.post",
        new_callable=AsyncMock,
        side_effect=httpx.TimeoutException("timeout"),
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await get_candidate_export_history(user_id=USER_ID)

    assert excinfo.value.status_code == 504
    assert excinfo.value.body == {"error": "Rust control-plane request timed out"}


@pytest.mark.asyncio
async def test_export_history_wraps_non_object_json():
    response = MagicMock()
    response.is_success = True
    response.json.return_value = ["not", "an", "object"]

    client = AsyncMock()
    client.post = AsyncMock(return_value=response)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await get_candidate_export_history(user_id=USER_ID)

    assert "non-object JSON" in str(excinfo.value)


@pytest.mark.asyncio
async def test_backup_list_wraps_timeout_as_gateway_error():
    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient.post",
        new_callable=AsyncMock,
        side_effect=httpx.TimeoutException("timeout"),
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await get_candidate_backup_list(user_id=USER_ID)

    assert excinfo.value.status_code == 504
    assert excinfo.value.body == {"error": "Rust control-plane request timed out"}


@pytest.mark.asyncio
async def test_backup_list_wraps_non_object_json():
    response = MagicMock()
    response.is_success = True
    response.json.return_value = ["not", "an", "object"]

    client = AsyncMock()
    client.post = AsyncMock(return_value=response)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await get_candidate_backup_list(user_id=USER_ID)

    assert "non-object JSON" in str(excinfo.value)


@pytest.mark.asyncio
async def test_backup_job_status_materialize_wraps_non_object_json():
    response = MagicMock()
    response.is_success = True
    response.json.return_value = ["not", "an", "object"]

    client = AsyncMock()
    client.post = AsyncMock(return_value=response)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await materialize_candidate_backup_job_status(
                job={
                    "id": str(JOB_ID),
                    "job_type": "export",
                    "status": "completed",
                    "result": {"filename": f"{JOB_ID}.tar.gz"},
                    "error_message": None,
                    "created_at": "2026-02-09T00:00:00Z",
                    "updated_at": "2026-02-09T00:00:00Z",
                    "export_file_exists": True,
                }
            )

    assert "non-object JSON" in str(excinfo.value)


@pytest.mark.asyncio
async def test_export_history_materialize_wraps_timeout_as_gateway_error():
    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient.post",
        new_callable=AsyncMock,
        side_effect=httpx.TimeoutException("timeout"),
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await materialize_candidate_export_history_response(exports=[])

    assert excinfo.value.status_code == 504
    assert excinfo.value.body == {"error": "Rust control-plane request timed out"}


@pytest.mark.asyncio
async def test_backup_list_materialize_wraps_timeout_as_gateway_error():
    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient.post",
        new_callable=AsyncMock,
        side_effect=httpx.TimeoutException("timeout"),
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await materialize_candidate_backup_list_response(backups=[])

    assert excinfo.value.status_code == 504
    assert excinfo.value.body == {"error": "Rust control-plane request timed out"}


@pytest.mark.asyncio
async def test_memory_rebuild_start_orchestration_wraps_non_object_json():
    response = MagicMock()
    response.is_success = True
    response.json.return_value = ["not", "an", "object"]

    client = AsyncMock()
    client.post = AsyncMock(return_value=response)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await orchestrate_candidate_memory_rebuild_start(
                user_id=USER_ID,
                character_id=CHAR_ID,
                mode="vectors",
                start_from=None,
            )

    assert "non-object JSON" in str(excinfo.value)


@pytest.mark.asyncio
async def test_memory_rebuild_cancel_orchestration_wraps_non_object_json():
    response = MagicMock()
    response.is_success = True
    response.json.return_value = ["not", "an", "object"]

    client = AsyncMock()
    client.post = AsyncMock(return_value=response)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.rust_candidate_write.httpx.AsyncClient",
        return_value=client,
    ), patch(
        "app.services.rust_candidate_write._candidate_write_base_url",
        return_value="http://rust-api",
    ):
        with pytest.raises(CandidateWriteClientError) as excinfo:
            await orchestrate_candidate_memory_rebuild_cancel(
                user_id=USER_ID,
                character_id=CHAR_ID,
                job_id=JOB_ID,
                discard=True,
            )

    assert "non-object JSON" in str(excinfo.value)
