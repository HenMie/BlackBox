from __future__ import annotations

import json
import logging
import shutil
import tarfile
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import JobStatus, JobType, MemoryRebuildMode
from app.models.ai_character import AICharacter
from app.models.auto_fill_config import AutoFillConfig
from app.models.calendar import FestivalPreference
from app.models.conversation import Conversation, ChatMessage, ChatMessageAsset
from app.models.media import MediaAsset, Sticker, StickerPack
from app.models.memory import (
    MemoryCharacter,
    MemoryChatSummary,
    MemoryEvent,
    MemoryGeneric,
    MemoryMentalState,
    MemoryTask,
    MemoryWorldAnchor,
)
from app.models.memory_config import MemoryAuditLog, MemoryVisibilityConfig
from app.models.prompt import PromptBlock, PromptTemplate
from app.models.prompt_scheme import PromptScheme
from app.models.provider import (
    ExternalDataSource,
    ModelPreset,
    UserModelProfile,
    UserProviderCredential,
)
from app.models.social import AIDiaryEntry, AIMoment, AIMomentInteraction, AIMomentMedia
from app.models.table_fill_scheme import TableFillScheme, TableFillSchemeBlock
from app.models.table_scheme import TableScheme
from app.models.token_usage import AsyncJob, TokenUsageDaily, TokenUsageLedger
from app.models.user import User
from app.models.user_profile import UserProfile
from app.models.vector import ChatMemoryVector
from app.config import get_settings
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    enqueue_candidate_backup_restore_vector_rebuilds,
    materialize_candidate_restore_backup_not_found_detail,
    plan_candidate_import_archive_preflight,
    plan_candidate_restore_archive_preflight,
    rust_candidate_write_enabled,
    stage_candidate_import_upload_files,
    stage_candidate_restore_upload_files,
)

from .backup_catalog import (
    CHAT_BACKUP_FORMAT_VERSION,
    RESTORABLE_USER_FIELDS,
    _backup_dir,
    _uploads_dir,
)

logger = logging.getLogger(__name__)
settings = get_settings()
_RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR = (
    "Rust restore archive preflight response validation failed"
)
_RESTORE_UPLOAD_STAGE_VALIDATION_ERROR = "Rust restore upload-stage response validation failed"
_RESTORE_PYTHON_ROLLBACK_ROUTE_TARGET = "POST /api/v1/data/restore -> Python API rollback"


@dataclass(slots=True)
class RebuildQueueResult:
    queued_jobs: list[dict]
    warnings: list[str]


@dataclass(frozen=True, slots=True)
class _RestoreReferenceIds:
    model_preset_ids: frozenset[uuid.UUID]
    retained_user_profile_ids: frozenset[uuid.UUID]


def _validate_backup_restore_rebuild_queue_result(
    payload: object,
    *,
    error_message: str,
    expected_character_ids: list[uuid.UUID] | None = None,
) -> RebuildQueueResult:
    def invalid_payload() -> CandidateWriteClientError:
        return CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )

    if not isinstance(payload, dict):
        raise invalid_payload()
    if set(payload.keys()) != {"queued_jobs", "warnings"}:
        raise invalid_payload()

    queued_jobs_raw = payload.get("queued_jobs")
    warnings_raw = payload.get("warnings")
    if not isinstance(queued_jobs_raw, list) or not isinstance(warnings_raw, list):
        raise invalid_payload()

    expected_character_id_sequence = expected_character_ids or []
    expected_character_id_set = (
        set(expected_character_id_sequence) if expected_character_ids is not None else None
    )
    queued_character_ids: set[uuid.UUID] = set()
    queued_character_id_sequence: list[uuid.UUID] = []
    queued_jobs: list[dict[str, str]] = []
    for item in queued_jobs_raw:
        if not isinstance(item, dict):
            raise invalid_payload()
        if set(item.keys()) != {"character_id", "job_id"}:
            raise invalid_payload()
        character_id = item.get("character_id")
        job_id = item.get("job_id")
        if not isinstance(character_id, str) or not isinstance(job_id, str):
            raise invalid_payload()
        try:
            character_uuid = uuid.UUID(character_id)
            job_uuid = uuid.UUID(job_id)
        except (TypeError, ValueError, AttributeError) as exc:
            raise invalid_payload() from exc
        if character_uuid.int == 0 or job_uuid.int == 0:
            raise invalid_payload()
        if expected_character_id_set is not None:
            if character_uuid not in expected_character_id_set:
                raise invalid_payload()
            if character_uuid in queued_character_ids:
                raise invalid_payload()
            queued_character_ids.add(character_uuid)
            queued_character_id_sequence.append(character_uuid)
        queued_jobs.append(
            {
                "character_id": character_id,
                "job_id": job_id,
            }
        )

    warnings: list[str] = []
    for warning in warnings_raw:
        if not isinstance(warning, str):
            raise invalid_payload()
        warnings.append(warning)

    if expected_character_ids is not None:
        expected_order = {
            character_id: index for index, character_id in enumerate(expected_character_id_sequence)
        }
        queued_positions = [expected_order[character_id] for character_id in queued_character_id_sequence]
        if queued_positions != sorted(queued_positions):
            raise invalid_payload()

        missing_character_ids = [
            character_id
            for character_id in expected_character_id_sequence
            if character_id not in queued_character_ids
        ]
        if len(warnings) != len(missing_character_ids):
            raise invalid_payload()
        for warning, character_id in zip(warnings, missing_character_ids, strict=True):
            if str(character_id) not in warning:
                raise invalid_payload()

    return RebuildQueueResult(queued_jobs=queued_jobs, warnings=warnings)


def _validate_restore_backup_http_error_detail(
    payload: object,
    *,
    error_message: str,
    expected_status_code: int,
    expected_detail: str,
) -> str:
    if not isinstance(payload, dict):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    if set(payload.keys()) != {"status_code", "detail"}:
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if type(status_code) is not int or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    if not 400 <= status_code <= 599:
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    if status_code != expected_status_code:
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    if detail != expected_detail:
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return detail


async def _materialize_restore_backup_not_found_detail() -> str:
    payload = await materialize_candidate_restore_backup_not_found_detail()
    return _validate_restore_backup_http_error_detail(
        payload,
        error_message="Rust restore backup-not-found response validation failed",
        expected_status_code=404,
        expected_detail="Backup not found",
    )


def _validate_restore_archive_preflight_payload(
    payload: object,
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, object]:
    def invalid_payload() -> CandidateWriteClientError:
        return CandidateWriteClientError(
            _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR},
        )

    if not isinstance(payload, dict):
        raise invalid_payload()
    if set(payload.keys()) != {
        "user_id",
        "filename",
        "data_json_tables",
        "upload_file_entries",
        "import_table_rows",
        "rebuild_character_ids",
        "has_user_metadata",
        "has_user_profiles",
        "keep_existing_user_profiles",
        "normalization",
        "upload_stage_would_replace_existing",
    }:
        raise invalid_payload()
    if payload["user_id"] != str(user_id) or payload["filename"] != filename:
        raise invalid_payload()
    if not isinstance(payload["data_json_tables"], list) or not all(
        isinstance(item, str) for item in payload["data_json_tables"]
    ):
        raise invalid_payload()
    if not isinstance(payload["upload_file_entries"], list) or not all(
        isinstance(item, str) for item in payload["upload_file_entries"]
    ):
        raise invalid_payload()
    if not isinstance(payload["import_table_rows"], list):
        raise invalid_payload()
    for item in payload["import_table_rows"]:
        if not isinstance(item, dict):
            raise invalid_payload()
        if set(item.keys()) != {"table_name", "row_count"}:
            raise invalid_payload()
        if not isinstance(item["table_name"], str) or type(item["row_count"]) is not int:
            raise invalid_payload()
        if item["row_count"] < 0:
            raise invalid_payload()
    if not isinstance(payload["rebuild_character_ids"], list) or not all(
        isinstance(item, str) for item in payload["rebuild_character_ids"]
    ):
        raise invalid_payload()
    for raw_character_id in payload["rebuild_character_ids"]:
        try:
            character_id = uuid.UUID(raw_character_id)
        except ValueError as exc:
            raise invalid_payload() from exc
        if character_id.int == 0:
            raise invalid_payload()
    for key in (
        "has_user_metadata",
        "has_user_profiles",
        "keep_existing_user_profiles",
        "upload_stage_would_replace_existing",
    ):
        if type(payload[key]) is not bool:
            raise invalid_payload()

    normalization = payload["normalization"]
    if not isinstance(normalization, dict):
        raise invalid_payload()
    if set(normalization.keys()) != {
        "restorable_user_metadata_fields",
        "sticker_legacy_field_cleanup_rows",
        "sticker_tag_migrations",
        "ai_character_profile_fields_to_clear",
        "conversation_rows_needing_default_profile",
    }:
        raise invalid_payload()
    if not isinstance(normalization["restorable_user_metadata_fields"], list) or not all(
        isinstance(item, str) for item in normalization["restorable_user_metadata_fields"]
    ):
        raise invalid_payload()
    if not isinstance(normalization["sticker_tag_migrations"], list):
        raise invalid_payload()
    for item in normalization["sticker_tag_migrations"]:
        if not isinstance(item, dict):
            raise invalid_payload()
        if set(item.keys()) != {"row_id", "planned_tags"}:
            raise invalid_payload()
        if item["row_id"] is not None and not isinstance(item["row_id"], str):
            raise invalid_payload()
        if not isinstance(item["planned_tags"], str):
            raise invalid_payload()
    for key in (
        "sticker_legacy_field_cleanup_rows",
        "ai_character_profile_fields_to_clear",
        "conversation_rows_needing_default_profile",
    ):
        if type(normalization[key]) is not int or normalization[key] < 0:
            raise invalid_payload()

    return payload


def _archive_upload_file_entries(tar: tarfile.TarFile) -> list[str]:
    upload_file_entries: list[str] = []
    for member in tar.getmembers():
        normalized = member.name.replace("\\", "/")
        if normalized.startswith("uploads/") and member.isfile():
            upload_file_entries.append(normalized)
    upload_file_entries.sort()
    return upload_file_entries


def _request_scoped_import_candidate_filename(
    *,
    user_id: uuid.UUID,
    archive_path: Path,
) -> str | None:
    filename = archive_path.name
    if not filename.startswith(f"import-{user_id}-") or not filename.endswith(".tar.gz"):
        return None
    try:
        if archive_path.resolve().parent != (Path(settings.STORAGE_PATH) / "tmp").resolve():
            return None
    except OSError:
        return None
    return filename


def _python_truthy_import_value(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, bool | int | float | str | list | dict):
        return bool(value)
    return True


def _import_rows_from_backup_data(backup_data: dict) -> list[dict[str, object]]:
    table_rows: list[dict[str, object]] = []
    for _, table_name in _IMPORT_ORDER:
        rows = backup_data.get(table_name)
        if not isinstance(rows, list) or not rows:
            continue
        table_rows.append(
            {
                "table_name": table_name,
                "row_count": len(rows),
            }
        )
    return table_rows


def _normalization_plan_from_backup_data(backup_data: dict) -> dict[str, object]:
    user_metadata = backup_data.get("user")
    restorable_user_metadata_fields = (
        [
            field_name
            for field_name in sorted(RESTORABLE_USER_FIELDS)
            if isinstance(user_metadata.get(field_name), str)
            and user_metadata[field_name].strip()
        ]
        if isinstance(user_metadata, dict)
        else []
    )

    sticker_rows = backup_data.get("stickers")
    if not isinstance(sticker_rows, list):
        sticker_rows = []
    sticker_legacy_field_cleanup_rows = 0
    sticker_tag_migrations: list[dict[str, object]] = []
    for row in sticker_rows:
        if not isinstance(row, dict):
            continue
        if any(field_name in row for field_name in ("label", "trigger_keywords", "emotion_tags")):
            sticker_legacy_field_cleanup_rows += 1
        if "label" in row and "tags" not in row:
            parts = [
                value
                for field_name in ("label", "trigger_keywords", "emotion_tags")
                if isinstance((value := row.get(field_name)), str) and value
            ]
            row_id = row.get("id")
            sticker_tag_migrations.append(
                {
                    "row_id": row_id if isinstance(row_id, str) else None,
                    "planned_tags": ", ".join(parts),
                }
            )

    ai_character_rows = backup_data.get("ai_characters")
    if not isinstance(ai_character_rows, list):
        ai_character_rows = []
    ai_character_profile_fields_to_clear = sum(
        int("user_profile_id" in row) + int("diary_profile_id" in row)
        for row in ai_character_rows
        if isinstance(row, dict)
    )

    conversation_rows = backup_data.get("conversations")
    if not isinstance(conversation_rows, list):
        conversation_rows = []
    conversation_rows_needing_default_profile = sum(
        1
        for row in conversation_rows
        if isinstance(row, dict) and not _python_truthy_import_value(row.get("user_profile_id"))
    )

    return {
        "restorable_user_metadata_fields": restorable_user_metadata_fields,
        "sticker_legacy_field_cleanup_rows": sticker_legacy_field_cleanup_rows,
        "sticker_tag_migrations": sticker_tag_migrations,
        "ai_character_profile_fields_to_clear": ai_character_profile_fields_to_clear,
        "conversation_rows_needing_default_profile": conversation_rows_needing_default_profile,
    }


def _expected_restore_archive_preflight_payload(
    *,
    user_id: uuid.UUID,
    filename: str,
    backup_data: dict,
    upload_file_entries: list[str],
    uploads_dir_exists: bool,
) -> dict[str, object]:
    user_profiles = backup_data.get("user_profiles")
    has_user_profiles = isinstance(user_profiles, list) and bool(user_profiles)
    return {
        "user_id": str(user_id),
        "filename": filename,
        "data_json_tables": sorted(backup_data.keys()),
        "upload_file_entries": upload_file_entries,
        "import_table_rows": _import_rows_from_backup_data(backup_data),
        "rebuild_character_ids": [
            str(character_id) for character_id in _character_ids_from_backup(backup_data)
        ],
        "has_user_metadata": isinstance(backup_data.get("user"), dict),
        "has_user_profiles": has_user_profiles,
        "keep_existing_user_profiles": not has_user_profiles,
        "normalization": _normalization_plan_from_backup_data(backup_data),
        "upload_stage_would_replace_existing": bool(upload_file_entries) and uploads_dir_exists,
    }


def _candidate_restore_archive_preflight_matches_python_plan(
    preflight: dict[str, object],
    *,
    user_id: uuid.UUID,
    filename: str,
    backup_data: dict,
    upload_file_entries: list[str],
    uploads_dir_exists: bool,
) -> bool:
    expected = _expected_restore_archive_preflight_payload(
        user_id=user_id,
        filename=filename,
        backup_data=backup_data,
        upload_file_entries=upload_file_entries,
        uploads_dir_exists=uploads_dir_exists,
    )
    if preflight == expected:
        return True
    logger.warning(
        "Rust restore archive preflight drifted from Python restore import plan; "
        "falling back to Python restore archive handling"
    )
    return False


def _candidate_import_archive_preflight_matches_python_plan(
    preflight: dict[str, object],
    *,
    user_id: uuid.UUID,
    filename: str,
    backup_data: dict,
    upload_file_entries: list[str],
    uploads_dir_exists: bool,
) -> bool:
    expected = _expected_restore_archive_preflight_payload(
        user_id=user_id,
        filename=filename,
        backup_data=backup_data,
        upload_file_entries=upload_file_entries,
        uploads_dir_exists=uploads_dir_exists,
    )
    if preflight == expected:
        return True
    logger.warning(
        "Rust import archive preflight drifted from Python import plan; "
        "falling back to Python import archive handling"
    )
    return False


def _validate_restore_upload_stage_payload(
    payload: object,
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, object]:
    def invalid_payload() -> CandidateWriteClientError:
        return CandidateWriteClientError(
            _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR},
        )

    if not isinstance(payload, dict):
        raise invalid_payload()
    if set(payload.keys()) != {
        "user_id",
        "filename",
        "staged_files",
        "replaced_existing_uploads",
    }:
        raise invalid_payload()
    if payload["user_id"] != str(user_id) or payload["filename"] != filename:
        raise invalid_payload()
    if not isinstance(payload["staged_files"], list) or not all(
        isinstance(item, str) for item in payload["staged_files"]
    ):
        raise invalid_payload()
    if type(payload["replaced_existing_uploads"]) is not bool:
        raise invalid_payload()
    return payload


def _candidate_restore_upload_stage_matches_python_plan(
    payload: dict[str, object],
    *,
    user_id: uuid.UUID,
    filename: str,
    upload_file_entries: list[str],
    uploads_dir_existed_before_stage: bool,
) -> bool:
    expected = {
        "user_id": str(user_id),
        "filename": filename,
        "staged_files": upload_file_entries,
        "replaced_existing_uploads": bool(upload_file_entries) and uploads_dir_existed_before_stage,
    }
    if payload == expected:
        return True
    logger.warning(
        "Rust restore upload-stage response drifted from Python restore upload plan; "
        "falling back to Python upload extraction"
    )
    return False


def _candidate_import_upload_stage_matches_python_plan(
    payload: dict[str, object],
    *,
    user_id: uuid.UUID,
    filename: str,
    upload_file_entries: list[str],
    uploads_dir_existed_before_stage: bool,
) -> bool:
    expected = {
        "user_id": str(user_id),
        "filename": filename,
        "staged_files": upload_file_entries,
        "replaced_existing_uploads": bool(upload_file_entries) and uploads_dir_existed_before_stage,
    }
    if payload == expected:
        return True
    logger.warning(
        "Rust import upload-stage response drifted from Python import upload plan; "
        "falling back to Python upload extraction"
    )
    return False


def _candidate_upload_stage_visible_files(
    *,
    user_id: uuid.UUID,
    upload_file_entries: list[str],
) -> list[str]:
    if not upload_file_entries:
        return []

    uploads_dir = _uploads_dir(user_id)
    try:
        uploads_root = uploads_dir.resolve(strict=False)
    except OSError:
        return []

    visible_files: list[str] = []
    for entry in upload_file_entries:
        normalized = entry.replace("\\", "/")
        if not normalized.startswith("uploads/"):
            continue
        rel_path = normalized[len("uploads/") :].lstrip("/")
        if not rel_path:
            continue
        candidate_path = (uploads_root / rel_path).resolve(strict=False)
        if not candidate_path.is_relative_to(uploads_root):
            continue
        if candidate_path.is_file():
            visible_files.append(normalized)
    return visible_files


def _candidate_upload_stage_files_are_visible(
    *,
    user_id: uuid.UUID,
    upload_file_entries: list[str],
) -> bool:
    return (
        _candidate_upload_stage_visible_files(
            user_id=user_id,
            upload_file_entries=upload_file_entries,
        )
        == upload_file_entries
    )


def _candidate_restore_same_effects_python_rollback_visibility_packet(
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID | str,
    filename: str,
    staged_upload_files: list[str],
    replaced_existing_uploads: bool,
    queued_rebuild_jobs: list[dict[str, object]],
    fallback_reextraction_observed: bool = False,
    orphan_upload_paths_observed: bool = False,
) -> dict[str, object]:
    return {
        "user_id": str(user_id),
        "job_id": str(job_id),
        "filename": filename,
        "staged_upload_files": staged_upload_files,
        "replaced_existing_uploads": replaced_existing_uploads,
        "queued_rebuild_jobs": queued_rebuild_jobs,
        "python_rollback_route_target": _RESTORE_PYTHON_ROLLBACK_ROUTE_TARGET,
        "python_visible_upload_paths": _candidate_upload_stage_visible_files(
            user_id=user_id,
            upload_file_entries=staged_upload_files,
        ),
        "fallback_reextraction_observed": fallback_reextraction_observed,
        "orphan_upload_paths_observed": orphan_upload_paths_observed,
    }


def _candidate_restore_same_effects_python_rollback_visibility_matches_packet(
    payload: dict[str, object],
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID | str,
    filename: str,
    staged_upload_files: list[str],
    replaced_existing_uploads: bool,
    queued_rebuild_jobs: list[dict[str, object]],
) -> bool:
    expected_keys = {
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
    }
    if set(payload.keys()) != expected_keys:
        logger.warning(
            "Rust restore same-effects rollback visibility packet had unexpected shape; "
            "not treating Python rollback visibility as proven"
        )
        return False
    if payload != {
        "user_id": str(user_id),
        "job_id": str(job_id),
        "filename": filename,
        "staged_upload_files": staged_upload_files,
        "replaced_existing_uploads": replaced_existing_uploads,
        "queued_rebuild_jobs": queued_rebuild_jobs,
        "python_rollback_route_target": _RESTORE_PYTHON_ROLLBACK_ROUTE_TARGET,
        "python_visible_upload_paths": staged_upload_files,
        "fallback_reextraction_observed": False,
        "orphan_upload_paths_observed": False,
    }:
        logger.warning(
            "Rust restore same-effects rollback visibility packet drifted from restore execution effects; "
            "not treating Python rollback visibility as proven"
        )
        return False
    if not _candidate_upload_stage_files_are_visible(
        user_id=user_id,
        upload_file_entries=staged_upload_files,
    ):
        logger.warning(
            "Rust restore same-effects rollback visibility packet matched execution effects but staged files "
            "were not visible under the Python uploads directory; not treating Python rollback visibility as proven"
        )
        return False
    return True


async def _candidate_restore_upload_stage_or_false(
    *,
    user_id: uuid.UUID,
    filename: str,
    upload_file_entries: list[str],
    uploads_dir_existed_before_stage: bool,
) -> bool:
    if not rust_candidate_write_enabled():
        return False
    try:
        payload = await stage_candidate_restore_upload_files(
            user_id=user_id,
            filename=filename,
        )
        stage_result = _validate_restore_upload_stage_payload(
            payload,
            user_id=user_id,
            filename=filename,
        )
        if not _candidate_restore_upload_stage_matches_python_plan(
            stage_result,
            user_id=user_id,
            filename=filename,
            upload_file_entries=upload_file_entries,
            uploads_dir_existed_before_stage=uploads_dir_existed_before_stage,
        ):
            return False
        if not _candidate_upload_stage_files_are_visible(
            user_id=user_id,
            upload_file_entries=upload_file_entries,
        ):
            logger.warning(
                "Rust restore upload-stage response matched Python restore upload plan but staged files were not visible under the Python uploads directory; "
                "falling back to Python upload extraction"
            )
            return False
        return True
    except CandidateWriteClientError as exc:
        logger.warning(
            "Rust restore upload-stage failed; falling back to Python upload extraction: %s",
            exc,
        )
        return False


async def _candidate_import_upload_stage_or_false(
    *,
    user_id: uuid.UUID,
    filename: str,
    upload_file_entries: list[str],
    uploads_dir_existed_before_stage: bool,
) -> bool:
    if not rust_candidate_write_enabled():
        return False
    try:
        payload = await stage_candidate_import_upload_files(
            user_id=user_id,
            filename=filename,
        )
        stage_result = _validate_restore_upload_stage_payload(
            payload,
            user_id=user_id,
            filename=filename,
        )
        if not _candidate_import_upload_stage_matches_python_plan(
            stage_result,
            user_id=user_id,
            filename=filename,
            upload_file_entries=upload_file_entries,
            uploads_dir_existed_before_stage=uploads_dir_existed_before_stage,
        ):
            return False
        if not _candidate_upload_stage_files_are_visible(
            user_id=user_id,
            upload_file_entries=upload_file_entries,
        ):
            logger.warning(
                "Rust import upload-stage response matched Python import upload plan but staged files were not visible under the Python uploads directory; "
                "falling back to Python upload extraction"
            )
            return False
        return True
    except CandidateWriteClientError as exc:
        logger.warning(
            "Rust import upload-stage failed; falling back to Python upload extraction: %s",
            exc,
        )
        return False


async def _candidate_restore_archive_preflight_matches_python_plan_or_none(
    *,
    user_id: uuid.UUID,
    filename: str,
    backup_data: dict,
    upload_file_entries: list[str],
    uploads_dir_exists: bool,
) -> dict[str, object] | None:
    preflight = await _candidate_restore_archive_preflight_or_none(
        user_id=user_id,
        filename=filename,
    )
    if preflight is None:
        return None
    if _candidate_restore_archive_preflight_matches_python_plan(
        preflight,
        user_id=user_id,
        filename=filename,
        backup_data=backup_data,
        upload_file_entries=upload_file_entries,
        uploads_dir_exists=uploads_dir_exists,
    ):
        return preflight
    return None


async def _candidate_import_archive_preflight_matches_python_plan_or_none(
    *,
    user_id: uuid.UUID,
    filename: str,
    backup_data: dict,
    upload_file_entries: list[str],
    uploads_dir_exists: bool,
) -> dict[str, object] | None:
    preflight = await _candidate_import_archive_preflight_or_none(
        user_id=user_id,
        filename=filename,
    )
    if preflight is None:
        return None
    if _candidate_import_archive_preflight_matches_python_plan(
        preflight,
        user_id=user_id,
        filename=filename,
        backup_data=backup_data,
        upload_file_entries=upload_file_entries,
        uploads_dir_exists=uploads_dir_exists,
    ):
        return preflight
    return None


async def _candidate_restore_archive_preflight_or_none(
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, object] | None:
    if not rust_candidate_write_enabled():
        return None

    try:
        preflight = await plan_candidate_restore_archive_preflight(
            user_id=user_id,
            filename=filename,
        )
        return _validate_restore_archive_preflight_payload(
            preflight,
            user_id=user_id,
            filename=filename,
        )
    except CandidateWriteClientError as exc:
        logger.warning(
            "Rust restore archive preflight failed; falling back to Python restore archive handling: %s",
            exc,
        )
        return None


async def _candidate_import_archive_preflight_or_none(
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, object] | None:
    if not rust_candidate_write_enabled():
        return None

    try:
        preflight = await plan_candidate_import_archive_preflight(
            user_id=user_id,
            filename=filename,
        )
        return _validate_restore_archive_preflight_payload(
            preflight,
            user_id=user_id,
            filename=filename,
        )
    except CandidateWriteClientError as exc:
        logger.warning(
            "Rust import archive preflight failed; falling back to Python import archive handling: %s",
            exc,
        )
        return None


_IMPORT_ORDER = [
    (UserProfile, "user_profiles"),
    (PromptTemplate, "prompt_templates"),
    (PromptScheme, "prompt_schemes"),
    (TableScheme, "table_schemes"),
    (TableFillScheme, "table_fill_schemes"),
    (AICharacter, "ai_characters"),
    (Conversation, "conversations"),
    (MediaAsset, "media_assets"),
    (StickerPack, "sticker_packs"),
    (AIMoment, "ai_moments"),
    (AutoFillConfig, "auto_fill_configs"),
    (FestivalPreference, "calendar_festival_preferences"),
    (ChatMessage, "chat_messages"),
    (ChatMessageAsset, "chat_message_assets"),
    (Sticker, "stickers"),
    (PromptBlock, "prompt_blocks"),
    (TableFillSchemeBlock, "table_fill_scheme_blocks"),
    (AIMomentMedia, "ai_moment_media"),
    (AIMomentInteraction, "ai_moment_interactions"),
    (MemoryWorldAnchor, "memory_world_anchor"),
    (MemoryMentalState, "memory_mental_state"),
    (MemoryCharacter, "memory_characters"),
    (MemoryTask, "memory_tasks"),
    (MemoryChatSummary, "memory_chat_summaries"),
    (MemoryEvent, "memory_events"),
    (MemoryGeneric, "memory_generic"),
    (MemoryVisibilityConfig, "memory_visibility_config"),
    (MemoryAuditLog, "memory_audit_log"),
    (AIDiaryEntry, "ai_diary_entries"),
    (TokenUsageLedger, "token_usage_ledger"),
    (TokenUsageDaily, "token_usage_daily"),
    (UserProviderCredential, "user_provider_credentials"),
    (UserModelProfile, "user_model_profiles"),
    (ExternalDataSource, "external_data_sources"),
]

_RESTORE_INTERNAL_FOREIGN_KEYS = (
    ("conversations", "character_id", "ai_characters"),
    ("ai_moments", "character_id", "ai_characters"),
    ("auto_fill_configs", "character_id", "ai_characters"),
    ("calendar_festival_preferences", "character_id", "ai_characters"),
    ("ai_diary_entries", "character_id", "ai_characters"),
    ("memory_world_anchor", "character_id", "ai_characters"),
    ("memory_mental_state", "character_id", "ai_characters"),
    ("memory_characters", "character_id", "ai_characters"),
    ("memory_tasks", "character_id", "ai_characters"),
    ("memory_chat_summaries", "character_id", "ai_characters"),
    ("memory_events", "character_id", "ai_characters"),
    ("memory_generic", "character_id", "ai_characters"),
    ("memory_visibility_config", "character_id", "ai_characters"),
    ("memory_audit_log", "character_id", "ai_characters"),
    ("chat_messages", "conversation_id", "conversations"),
    ("chat_message_assets", "message_id", "chat_messages"),
    ("chat_message_assets", "media_asset_id", "media_assets"),
    ("stickers", "pack_id", "sticker_packs"),
    ("stickers", "media_asset_id", "media_assets"),
    ("prompt_blocks", "template_id", "prompt_templates"),
    ("table_fill_scheme_blocks", "scheme_id", "table_fill_schemes"),
    ("ai_moment_media", "moment_id", "ai_moments"),
    ("ai_moment_media", "media_asset_id", "media_assets"),
    ("ai_moment_interactions", "moment_id", "ai_moments"),
)

_RESTORE_OPTIONAL_INTERNAL_FOREIGN_KEYS = (
    ("conversations", "active_message_id", "chat_messages"),
    ("chat_messages", "parent_id", "chat_messages"),
    ("memory_chat_summaries", "conversation_id", "conversations"),
    ("auto_fill_configs", "scheme_id", "table_fill_schemes"),
    ("auto_fill_configs", "table_scheme_id", "table_schemes"),
    ("token_usage_ledger", "conversation_id", "conversations"),
    ("ai_characters", "prompt_template_id", "prompt_templates"),
    ("ai_characters", "diary_template_id", "prompt_templates"),
    ("ai_characters", "moment_template_id", "prompt_templates"),
    ("ai_characters", "chat_scheme_id", "prompt_schemes"),
    ("ai_characters", "diary_scheme_id", "prompt_schemes"),
    ("ai_characters", "moment_scheme_id", "prompt_schemes"),
    ("prompt_schemes", "template_id", "prompt_templates"),
)


def _parse_value(column, value):
    if value is None:
        return None
    col_type = str(column.type)
    if "UUID" in col_type:
        return uuid.UUID(value)
    if "DATETIME" in col_type or "TIMESTAMP" in col_type:
        return datetime.fromisoformat(value)
    if col_type == "DATE":
        return date.fromisoformat(value)
    return value


async def _import_table_data(db: AsyncSession, model, rows: list[dict]):
    for row_dict in rows:
        obj = model()
        for column in model.__table__.columns:
            if column.key in row_dict:
                setattr(obj, column.key, _parse_value(column, row_dict[column.key]))
        db.add(obj)
    await db.flush()


async def _delete_user_data(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    keep_user_profiles: bool = False,
):
    await db.execute(delete(ChatMemoryVector).where(ChatMemoryVector.user_id == user_id))

    moment_ids = select(AIMoment.id).where(AIMoment.user_id == user_id)
    await db.execute(delete(AIMomentMedia).where(AIMomentMedia.moment_id.in_(moment_ids)))
    await db.execute(delete(AIMomentInteraction).where(AIMomentInteraction.moment_id.in_(moment_ids)))

    conv_ids = select(Conversation.id).where(Conversation.user_id == user_id)
    msg_ids = select(ChatMessage.id).where(ChatMessage.conversation_id.in_(conv_ids))
    await db.execute(delete(ChatMessageAsset).where(ChatMessageAsset.message_id.in_(msg_ids)))
    await db.execute(delete(ChatMessage).where(ChatMessage.conversation_id.in_(conv_ids)))

    tmpl_ids = select(PromptTemplate.id).where(PromptTemplate.user_id == user_id)
    await db.execute(delete(PromptBlock).where(PromptBlock.template_id.in_(tmpl_ids)))

    scheme_ids = select(TableFillScheme.id).where(TableFillScheme.user_id == user_id)
    await db.execute(delete(TableFillSchemeBlock).where(TableFillSchemeBlock.scheme_id.in_(scheme_ids)))

    pack_ids = select(StickerPack.id).where(StickerPack.user_id == user_id)
    await db.execute(delete(Sticker).where(Sticker.pack_id.in_(pack_ids)))

    delete_order = [
        AutoFillConfig,
        FestivalPreference,
        AIMoment,
        AIDiaryEntry,
        MemoryAuditLog,
        MemoryVisibilityConfig,
        MemoryEvent,
        MemoryGeneric,
        MemoryChatSummary,
        MemoryTask,
        MemoryCharacter,
        MemoryMentalState,
        MemoryWorldAnchor,
        TokenUsageLedger,
        TokenUsageDaily,
        StickerPack,
        MediaAsset,
        Conversation,
        PromptScheme,
        PromptTemplate,
        TableFillScheme,
        TableScheme,
        UserProviderCredential,
        UserModelProfile,
        ExternalDataSource,
        AICharacter,
    ]
    if not keep_user_profiles:
        delete_order.append(UserProfile)

    for model in delete_order:
        await db.execute(delete(model).where(model.user_id == user_id))

    await db.flush()


def _extract_upload_files(tar: tarfile.TarFile, uploads_dir: Path):
    members = [member for member in tar.getmembers() if member.name.replace("\\", "/").startswith("uploads/")]
    if not members:
        return

    parent_dir = uploads_dir.parent
    stage_dir = parent_dir / f".restore-stage-{uuid.uuid4().hex}"
    backup_dir = parent_dir / f".restore-backup-{uuid.uuid4().hex}"
    stage_root = stage_dir.resolve()
    stage_dir.mkdir(parents=True, exist_ok=True)

    def member_target(member_name: str) -> Path:
        normalized = member_name.replace("\\", "/")
        rel_path = normalized[len("uploads/") :].lstrip("/")
        if not rel_path:
            raise ValueError("Invalid upload archive entry")
        target = (stage_root / rel_path).resolve()
        if not target.is_relative_to(stage_root):
            raise ValueError(f"Unsafe upload archive path: {member_name}")
        return target

    try:
        for member in members:
            if not member.isfile():
                continue
            target = member_target(member.name)
            target.parent.mkdir(parents=True, exist_ok=True)
            extracted = tar.extractfile(member)
            if extracted is None:
                continue
            try:
                target.write_bytes(extracted.read())
            finally:
                extracted.close()
        if uploads_dir.exists():
            uploads_dir.replace(backup_dir)
        stage_dir.replace(uploads_dir)
        if backup_dir.exists():
            shutil.rmtree(str(backup_dir))
    except Exception:
        if stage_dir.exists():
            shutil.rmtree(str(stage_dir), ignore_errors=True)
        if backup_dir.exists():
            if uploads_dir.exists():
                shutil.rmtree(str(uploads_dir), ignore_errors=True)
            backup_dir.replace(uploads_dir)
        raise


def _migrate_old_sticker_rows(rows: list[dict]) -> list[dict]:
    for row in rows:
        if "label" in row and "tags" not in row:
            parts = list(
                filter(
                    None,
                    [
                        row.pop("label", None),
                        row.pop("trigger_keywords", None),
                        row.pop("emotion_tags", None),
                    ],
                )
            )
            row["tags"] = ", ".join(parts) or ""
        for old_key in ("label", "trigger_keywords", "emotion_tags"):
            row.pop(old_key, None)
    return rows


def _apply_user_metadata(user: User, raw_user: object):
    if not isinstance(raw_user, dict):
        return
    for field_name in RESTORABLE_USER_FIELDS:
        value = raw_user.get(field_name)
        if isinstance(value, str) and value.strip():
            setattr(user, field_name, value)


def _character_ids_from_backup(backup_data: dict) -> list[uuid.UUID]:
    result: list[uuid.UUID] = []
    for row in backup_data.get("ai_characters", []):
        if not isinstance(row, dict):
            continue
        raw_id = row.get("id")
        if not isinstance(raw_id, str):
            continue
        try:
            character_id = uuid.UUID(raw_id)
        except ValueError:
            continue
        if character_id.int == 0:
            continue
        result.append(character_id)
    return result


async def _load_default_profile_id(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    default_result = await db.execute(
        select(UserProfile.id).where(
            UserProfile.user_id == user_id,
            UserProfile.is_default == True,  # noqa: E712
        ).with_for_update()
    )
    default_profile_id = default_result.scalar_one_or_none()
    if default_profile_id is not None:
        return default_profile_id
    fallback_result = await db.execute(
        select(UserProfile.id)
        .where(UserProfile.user_id == user_id)
        .order_by(UserProfile.created_at.asc())
        .limit(1)
        .with_for_update()
    )
    return fallback_result.scalar_one_or_none()


def _normalize_import_rows(
    model,
    rows: list[dict],
    default_profile_id: uuid.UUID | None,
    user_id: uuid.UUID,
) -> list[dict]:
    normalized_rows = [dict(row) for row in rows]
    if "user_id" in model.__table__.columns:
        for row in normalized_rows:
            row["user_id"] = str(user_id)
    if model is Sticker:
        return _migrate_old_sticker_rows(normalized_rows)
    if model is AICharacter:
        for row in normalized_rows:
            row.pop("user_profile_id", None)
            row.pop("diary_profile_id", None)
    if model is Conversation and default_profile_id is not None:
        for row in normalized_rows:
            row["user_profile_id"] = row.get("user_profile_id") or str(default_profile_id)
            # Messages must exist before this circular reference can be restored.
            row.pop("active_message_id", None)
    elif model is Conversation:
        for row in normalized_rows:
            row.pop("active_message_id", None)
    return normalized_rows


def _required_restore_uuid(row: dict, table_name: str, field_name: str) -> uuid.UUID:
    value = row.get(field_name)
    if not isinstance(value, str):
        raise ValueError(f"Restore {table_name}.{field_name} must be a UUID")
    try:
        parsed = uuid.UUID(value)
    except ValueError as exc:
        raise ValueError(f"Restore {table_name}.{field_name} must be a UUID") from exc
    if parsed.int == 0:
        raise ValueError(f"Restore {table_name}.{field_name} must be a UUID")
    return parsed


def _restore_table_rows(backup_data: dict, table_name: str) -> list[dict]:
    raw_rows = backup_data.get(table_name, [])
    if raw_rows is None:
        return []
    if not isinstance(raw_rows, list):
        raise ValueError(f"Restore table {table_name} must be a JSON array")
    if not all(isinstance(row, dict) for row in raw_rows):
        raise ValueError(f"Restore table {table_name} rows must be JSON objects")
    return raw_rows


def _validate_restore_message_role(row: dict) -> None:
    role = row.get("role")
    if not isinstance(role, str) or role not in {"user", "assistant", "system"}:
        raise ValueError(
            "Restore chat_messages.role must be 'user', 'assistant', or 'system'"
        )


def _validate_restore_message_payload(row: dict) -> None:
    parts = row.get("parts")
    if not isinstance(parts, list) or not all(isinstance(part, dict) for part in parts):
        raise ValueError("Restore chat_messages.parts must be an array of objects")
    status = row.get("status")
    if status not in {"complete", "running", "cancelled", "error", "incomplete"}:
        raise ValueError("Restore chat_messages.status is invalid")
    if row.get("format_version") != CHAT_BACKUP_FORMAT_VERSION:
        raise ValueError(
            f"Restore chat_messages.format_version must be {CHAT_BACKUP_FORMAT_VERSION}"
        )
    metadata = row.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("Restore chat_messages.metadata must be a JSON object")


def _validate_restore_message_parent_chains(
    message_parents: dict[uuid.UUID, uuid.UUID | None],
) -> None:
    resolved: set[uuid.UUID] = set()
    for start_id in message_parents:
        if start_id in resolved:
            continue
        path: set[uuid.UUID] = set()
        current_id: uuid.UUID | None = start_id
        while current_id is not None and current_id not in resolved:
            if current_id in path:
                raise ValueError(
                    f"Restore message parent graph contains a cycle at {current_id}"
                )
            path.add(current_id)
            current_id = message_parents[current_id]
        resolved.update(path)


def _validate_message_import_graph(backup_data: dict) -> None:
    if backup_data.get("chat_format_version") != CHAT_BACKUP_FORMAT_VERSION:
        raise ValueError(
            "Unsupported chat backup format. Convert legacy archives with the explicit "
            "legacy importer before restoring."
        )

    conversation_ids: set[uuid.UUID] = set()
    conversation_heads: dict[uuid.UUID, uuid.UUID | None] = {}
    for row in _restore_table_rows(backup_data, "conversations"):
        conversation_id = _required_restore_uuid(row, "conversations", "id")
        if conversation_id in conversation_ids:
            raise ValueError(f"Duplicate restore conversation id: {conversation_id}")
        conversation_ids.add(conversation_id)
        head_value = row.get("active_message_id")
        conversation_heads[conversation_id] = (
            _required_restore_uuid(row, "conversations", "active_message_id")
            if head_value is not None
            else None
        )

    message_conversations: dict[uuid.UUID, uuid.UUID] = {}
    message_rows = _restore_table_rows(backup_data, "chat_messages")
    for row in message_rows:
        message_id = _required_restore_uuid(row, "chat_messages", "id")
        if message_id in message_conversations:
            raise ValueError(f"Duplicate restore message id: {message_id}")
        conversation_id = _required_restore_uuid(
            row, "chat_messages", "conversation_id"
        )
        if conversation_id not in conversation_ids:
            raise ValueError(
                f"Restore message {message_id} references a conversation outside the archive"
            )
        message_conversations[message_id] = conversation_id

    message_parents: dict[uuid.UUID, uuid.UUID | None] = {}
    for row in message_rows:
        parent_value = row.get("parent_id")
        message_id = _required_restore_uuid(row, "chat_messages", "id")
        parent_id = None
        if parent_value is not None:
            parent_id = _required_restore_uuid(row, "chat_messages", "parent_id")
            parent_conversation_id = message_conversations.get(parent_id)
            if parent_conversation_id is None:
                raise ValueError(
                    f"Restore message {message_id} references a parent outside the archive"
                )
            if parent_conversation_id != message_conversations[message_id]:
                raise ValueError(
                    f"Restore message {message_id} references a parent from another conversation"
                )
        message_parents[message_id] = parent_id

    _validate_restore_message_parent_chains(message_parents)

    for row in message_rows:
        _validate_restore_message_role(row)
        _validate_restore_message_payload(row)

    for conversation_id, head_id in conversation_heads.items():
        if head_id is None:
            continue
        if message_conversations.get(head_id) != conversation_id:
            raise ValueError(
                f"Restore conversation {conversation_id} has an invalid active_message_id"
            )


def _restore_table_ids(backup_data: dict, table_name: str) -> set[uuid.UUID]:
    result: set[uuid.UUID] = set()
    for row in _restore_table_rows(backup_data, table_name):
        row_id = _required_restore_uuid(row, table_name, "id")
        if row_id in result:
            raise ValueError(f"Duplicate restore {table_name} id: {row_id}")
        result.add(row_id)
    return result


def _validate_restore_internal_foreign_keys(backup_data: dict) -> None:
    table_ids: dict[str, set[uuid.UUID]] = {}

    def ids_for(table_name: str) -> set[uuid.UUID]:
        if table_name not in table_ids:
            table_ids[table_name] = _restore_table_ids(backup_data, table_name)
        return table_ids[table_name]

    def validate_rules(rules, *, optional: bool) -> None:
        for child_table, field_name, parent_table in rules:
            child_rows = _restore_table_rows(backup_data, child_table)
            if not child_rows:
                continue
            ids_for(child_table)
            parent_ids = ids_for(parent_table)
            for row in child_rows:
                row_id = _required_restore_uuid(row, child_table, "id")
                if optional and row.get(field_name) is None:
                    continue
                reference_id = _required_restore_uuid(row, child_table, field_name)
                if reference_id not in parent_ids:
                    raise ValueError(
                        f"Restore {child_table} {row_id} references {parent_table} "
                        "outside the archive"
                    )

    ids_for("ai_characters")
    validate_rules(_RESTORE_INTERNAL_FOREIGN_KEYS, optional=False)
    validate_rules(_RESTORE_OPTIONAL_INTERNAL_FOREIGN_KEYS, optional=True)


def _restore_model_preset_reference_ids(backup_data: dict) -> set[uuid.UUID]:
    preset_ids: set[uuid.UUID] = set()
    for table_name in ("prompt_templates", "prompt_schemes"):
        for row in _restore_table_rows(backup_data, table_name):
            if row.get("model_preset_id") is None:
                continue
            preset_ids.add(
                _required_restore_uuid(row, table_name, "model_preset_id")
            )

    for row in _restore_table_rows(backup_data, "user_model_profiles"):
        config = row.get("config")
        if config is None:
            continue
        if not isinstance(config, dict):
            raise ValueError(
                "Restore user_model_profiles.config must be a JSON object or null"
            )
        if config.get("model_preset_id") is None:
            continue
        preset_ids.add(
            _required_restore_uuid(
                config,
                "user_model_profiles.config",
                "model_preset_id",
            )
        )
    return preset_ids


def _restore_retained_user_profile_reference_ids(
    backup_data: dict,
) -> set[uuid.UUID]:
    archived_profile_ids = _restore_table_ids(backup_data, "user_profiles")
    referenced_profile_ids: set[uuid.UUID] = set()
    for row in _restore_table_rows(backup_data, "conversations"):
        if not _python_truthy_import_value(row.get("user_profile_id")):
            continue
        profile_id = _required_restore_uuid(
            row,
            "conversations",
            "user_profile_id",
        )
        if archived_profile_ids and profile_id not in archived_profile_ids:
            conversation_id = _required_restore_uuid(row, "conversations", "id")
            raise ValueError(
                f"Restore conversations {conversation_id} references user_profiles "
                "outside the archive"
            )
        referenced_profile_ids.add(profile_id)

    if archived_profile_ids:
        return set()
    return referenced_profile_ids


def _validate_restore_import_graph(backup_data: dict) -> _RestoreReferenceIds:
    _validate_message_import_graph(backup_data)
    _validate_restore_internal_foreign_keys(backup_data)
    return _RestoreReferenceIds(
        model_preset_ids=frozenset(
            _restore_model_preset_reference_ids(backup_data)
        ),
        retained_user_profile_ids=frozenset(
            _restore_retained_user_profile_reference_ids(backup_data)
        ),
    )


async def _validate_accessible_restore_model_preset_references(
    db: AsyncSession,
    user_id: uuid.UUID,
    preset_ids: set[uuid.UUID] | frozenset[uuid.UUID],
) -> None:
    if not preset_ids:
        return
    result = await db.execute(
        select(ModelPreset.id).where(
            ModelPreset.id.in_(preset_ids),
            or_(ModelPreset.user_id.is_(None), ModelPreset.user_id == user_id),
        )
    )
    accessible_ids = set(result.scalars().all())
    if accessible_ids != preset_ids:
        raise ValueError("Restore archive references unavailable model presets")


async def _validate_accessible_restore_user_profile_references(
    db: AsyncSession,
    user_id: uuid.UUID,
    profile_ids: set[uuid.UUID] | frozenset[uuid.UUID],
    *,
    lock_for_update: bool,
) -> None:
    if not profile_ids:
        return
    statement = select(UserProfile.id).where(
        UserProfile.id.in_(profile_ids),
        UserProfile.user_id == user_id,
    )
    if lock_for_update:
        statement = statement.with_for_update()
    result = await db.execute(statement)
    accessible_ids = set(result.scalars().all())
    if accessible_ids != profile_ids:
        raise ValueError("Restore archive references unavailable user profiles")


async def _wipe_and_import(
    db: AsyncSession,
    user_id: uuid.UUID,
    backup_data: dict,
    tar_opener,
    *,
    retained_user_profile_ids: frozenset[uuid.UUID],
    candidate_restore_filename: str | None = None,
    candidate_restore_upload_file_entries: list[str] | None = None,
    candidate_import_filename: str | None = None,
    candidate_import_upload_file_entries: list[str] | None = None,
):
    await _validate_accessible_restore_user_profile_references(
        db,
        user_id,
        retained_user_profile_ids,
        lock_for_update=True,
    )
    has_user_profiles = bool(backup_data.get("user_profiles"))
    await _delete_user_data(db, user_id, keep_user_profiles=not has_user_profiles)

    default_profile_id = await _load_default_profile_id(db, user_id)
    for model, table_name in _IMPORT_ORDER:
        rows = backup_data.get(table_name, [])
        if not rows:
            continue
        normalized_rows = _normalize_import_rows(model, rows, default_profile_id, user_id)
        await _import_table_data(db, model, normalized_rows)
        if model is UserProfile:
            default_profile_id = await _load_default_profile_id(db, user_id)

    for row in _restore_table_rows(backup_data, "conversations"):
        head_value = row.get("active_message_id")
        if head_value is None:
            continue
        conversation_id = _required_restore_uuid(row, "conversations", "id")
        active_message_id = _required_restore_uuid(
            row, "conversations", "active_message_id"
        )
        await db.execute(
            update(Conversation)
            .where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
            .values(active_message_id=active_message_id)
        )
    await db.flush()

    uploads_staged_by_rust = False
    if candidate_restore_filename is not None and candidate_restore_upload_file_entries is not None:
        uploads_staged_by_rust = await _candidate_restore_upload_stage_or_false(
            user_id=user_id,
            filename=candidate_restore_filename,
            upload_file_entries=candidate_restore_upload_file_entries,
            uploads_dir_existed_before_stage=_uploads_dir(user_id).exists(),
        )
    elif candidate_import_filename is not None and candidate_import_upload_file_entries is not None:
        uploads_staged_by_rust = await _candidate_import_upload_stage_or_false(
            user_id=user_id,
            filename=candidate_import_filename,
            upload_file_entries=candidate_import_upload_file_entries,
            uploads_dir_existed_before_stage=_uploads_dir(user_id).exists(),
        )

    if not uploads_staged_by_rust:
        with tar_opener() as tar:
            _extract_upload_files(tar, _uploads_dir(user_id))


async def enqueue_vector_rebuilds(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_ids: list[uuid.UUID],
) -> RebuildQueueResult:
    queued_jobs: list[dict] = []
    warnings: list[str] = []
    unique_character_ids = [
        character_id for character_id in dict.fromkeys(character_ids) if character_id.int != 0
    ]
    if not unique_character_ids:
        return RebuildQueueResult(queued_jobs=queued_jobs, warnings=warnings)

    if settings.RUST_RUNTIME_MODE == "candidate_write":
        payload = await enqueue_candidate_backup_restore_vector_rebuilds(
            user_id=user_id,
            character_ids=unique_character_ids,
        )
        return _validate_backup_restore_rebuild_queue_result(
            payload,
            error_message="Rust backup-restore vector rebuild enqueue response validation failed",
            expected_character_ids=unique_character_ids,
        )

    if not settings.PYTHON_MEMORY_REBUILD_EMITTER_ENABLED:
        warnings.extend(
            "Failed to queue vector rebuild for character "
            f"{character_id}: python_memory_rebuild_emitter_disabled"
            for character_id in unique_character_ids
        )
        return RebuildQueueResult(queued_jobs=queued_jobs, warnings=warnings)

    from app.services.memory_rebuild import memory_rebuild_task

    for character_id in unique_character_ids:
        try:
            job = AsyncJob(
                user_id=user_id,
                job_type=JobType.MEMORY_REBUILD,
                status=JobStatus.PENDING,
                payload={
                    "character_id": str(character_id),
                    "mode": MemoryRebuildMode.VECTORS,
                    "start_from": 0,
                },
            )
            db.add(job)
            await db.commit()
            await db.refresh(job)
            await memory_rebuild_task.kiq(
                user_id=str(user_id),
                character_id=str(character_id),
                job_id=str(job.id),
                mode=MemoryRebuildMode.VECTORS,
                start_from=0,
            )
            queued_jobs.append({"character_id": str(character_id), "job_id": str(job.id)})
        except Exception as exc:
            await db.rollback()
            warnings.append(f"Failed to queue vector rebuild for character {character_id}: {exc}")
            logger.exception("Failed to queue vector rebuild for character %s", character_id)

    return RebuildQueueResult(queued_jobs=queued_jobs, warnings=warnings)


async def restore_from_backup(
    db: AsyncSession,
    user_id: uuid.UUID,
    filename: str,
) -> dict:
    backup_path = _backup_dir(user_id) / filename
    if not backup_path.exists():
        if rust_candidate_write_enabled():
            detail = await _materialize_restore_backup_not_found_detail()
            return {"status": "error", "error": detail}
        return {"status": "error", "error": "Backup file not found"}

    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        return {"status": "error", "error": "User not found"}

    original_user_status = user.status
    restore_status_committed = False
    try:
        with tarfile.open(str(backup_path), "r:gz") as tar:
            data_file = tar.extractfile("data.json")
            if not data_file:
                raise ValueError("Backup missing data.json")
            try:
                backup_data = json.loads(data_file.read().decode("utf-8"))
            finally:
                data_file.close()
            upload_file_entries = _archive_upload_file_entries(tar)

        reference_ids = _validate_restore_import_graph(backup_data)
        await _validate_accessible_restore_model_preset_references(
            db, user_id, reference_ids.model_preset_ids
        )
        await _validate_accessible_restore_user_profile_references(
            db,
            user_id,
            reference_ids.retained_user_profile_ids,
            lock_for_update=False,
        )

        matched_rust_preflight = await _candidate_restore_archive_preflight_matches_python_plan_or_none(
            user_id=user_id,
            filename=filename,
            backup_data=backup_data,
            upload_file_entries=upload_file_entries,
            uploads_dir_exists=_uploads_dir(user_id).exists(),
        )

        user.status = "restoring"
        await db.commit()
        restore_status_committed = True

        def tar_opener():
            return tarfile.open(str(backup_path), "r:gz")

        if matched_rust_preflight is not None:
            await _wipe_and_import(
                db,
                user_id,
                backup_data,
                tar_opener,
                retained_user_profile_ids=reference_ids.retained_user_profile_ids,
                candidate_restore_filename=filename,
                candidate_restore_upload_file_entries=upload_file_entries,
            )
        else:
            await _wipe_and_import(
                db,
                user_id,
                backup_data,
                tar_opener,
                retained_user_profile_ids=reference_ids.retained_user_profile_ids,
            )
        _apply_user_metadata(user, backup_data.get("user"))
        rebuild_result = await enqueue_vector_rebuilds(db, user_id, _character_ids_from_backup(backup_data))
        user.status = "active"
        await db.commit()

        result = {
            "status": "ok",
            "message": "Restore completed successfully",
            "queued_rebuild_jobs": rebuild_result.queued_jobs,
        }
        if rebuild_result.warnings:
            result["warnings"] = rebuild_result.warnings
        return result
    except Exception as exc:
        logger.error("Restore failed for user %s: %s", user_id, exc)
        await db.rollback()
        if restore_status_committed:
            try:
                user.status = original_user_status
                await db.commit()
            except Exception:
                pass
        return {"status": "error", "error": str(exc)}


async def import_user_data(
    db: AsyncSession,
    user_id: uuid.UUID,
    archive_path: str,
    mode: str = "replace",
) -> dict:
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            data_file = tar.extractfile("data.json")
            if not data_file:
                return {"status": "error", "error": "Archive missing data.json"}
            try:
                import_data = json.loads(data_file.read().decode("utf-8"))
            finally:
                data_file.close()
            upload_file_entries = _archive_upload_file_entries(tar)

        if mode != "replace":
            return {"status": "error", "error": f"Unsupported import mode: {mode}"}

        reference_ids = _validate_restore_import_graph(import_data)

        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one()
        original_user_status = user.status
        await _validate_accessible_restore_model_preset_references(
            db, user_id, reference_ids.model_preset_ids
        )
        await _validate_accessible_restore_user_profile_references(
            db,
            user_id,
            reference_ids.retained_user_profile_ids,
            lock_for_update=False,
        )

        import_archive_path = Path(archive_path)
        import_filename = _request_scoped_import_candidate_filename(
            user_id=user_id,
            archive_path=import_archive_path,
        )
        matched_rust_preflight = None
        if import_filename is not None:
            matched_rust_preflight = (
                await _candidate_import_archive_preflight_matches_python_plan_or_none(
                    user_id=user_id,
                    filename=import_filename,
                    backup_data=import_data,
                    upload_file_entries=upload_file_entries,
                    uploads_dir_exists=_uploads_dir(user_id).exists(),
                )
            )

        user.status = "restoring"
        await db.commit()

        try:
            def tar_opener():
                return tarfile.open(archive_path, "r:gz")

            if matched_rust_preflight is not None:
                assert import_filename is not None
                await _wipe_and_import(
                    db,
                    user_id,
                    import_data,
                    tar_opener,
                    retained_user_profile_ids=reference_ids.retained_user_profile_ids,
                    candidate_import_filename=import_filename,
                    candidate_import_upload_file_entries=upload_file_entries,
                )
            else:
                await _wipe_and_import(
                    db,
                    user_id,
                    import_data,
                    tar_opener,
                    retained_user_profile_ids=reference_ids.retained_user_profile_ids,
                )
            _apply_user_metadata(user, import_data.get("user"))
            rebuild_result = await enqueue_vector_rebuilds(
                db,
                user_id,
                _character_ids_from_backup(import_data),
            )
            user.status = "active"
            await db.commit()

            result = {
                "status": "ok",
                "message": "Import (replace) completed",
                "queued_rebuild_jobs": rebuild_result.queued_jobs,
            }
            if rebuild_result.warnings:
                result["warnings"] = rebuild_result.warnings
            return result
        except Exception:
            await db.rollback()
            user.status = original_user_status
            await db.commit()
            raise
    except Exception as exc:
        logger.error("Import failed for user %s: %s", user_id, exc)
        return {"status": "error", "error": str(exc)}
