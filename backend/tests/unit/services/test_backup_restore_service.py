import io
import json
import logging
import tarfile
from pathlib import Path
import uuid
from types import SimpleNamespace
from unittest.mock import ANY, AsyncMock, MagicMock

import pytest

from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, ChatMessage
from app.models.memory import MemoryGeneric
from app.models.user_profile import UserProfile
from app.services.backup_restore import (
    RebuildQueueResult,
    _candidate_import_upload_stage_or_false,
    _candidate_restore_upload_stage_or_false,
    _candidate_restore_same_effects_python_rollback_visibility_matches_packet,
    _candidate_restore_same_effects_python_rollback_visibility_packet,
    _expected_restore_archive_preflight_payload,
    _load_default_profile_id,
    _normalize_import_rows,
    _validate_accessible_restore_model_preset_references,
    _validate_accessible_restore_user_profile_references,
    _validate_message_import_graph as _validate_message_import_graph_impl,
    _validate_restore_import_graph as _validate_restore_import_graph_impl,
    _wipe_and_import,
    enqueue_vector_rebuilds,
    import_user_data,
    restore_from_backup,
)
from app.services.backup_catalog import CHAT_BACKUP_FORMAT_VERSION
from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import USER_ID


def _structured_archive(
    payload: dict[str, object],
    *,
    ensure_conversation_owners: bool = False,
) -> dict[str, object]:
    """Translate legacy-shaped test data into the versioned archive contract."""
    archive = {
        key: [dict(row) for row in value] if isinstance(value, list) else value
        for key, value in payload.items()
    }
    archive["chat_format_version"] = CHAT_BACKUP_FORMAT_VERSION

    if ensure_conversation_owners and isinstance(archive.get("conversations"), list):
        character_rows = archive.setdefault("ai_characters", [])
        known_character_ids = {
            row.get("id") for row in character_rows if isinstance(row, dict)
        }
        for conversation in archive["conversations"]:
            if conversation.get("character_id") is None:
                character_id = str(uuid.uuid4())
                conversation["character_id"] = character_id
                if character_id not in known_character_ids:
                    character_rows.append({"id": character_id})
                    known_character_ids.add(character_id)

    if "messages" in archive and "chat_messages" not in archive:
        structured_messages: list[dict[str, object]] = []
        for source in archive.pop("messages", []):
            row = dict(source)
            parts: list[dict[str, object]] = []
            thinking = row.pop("thinking", None)
            content = row.pop("content", None)
            if isinstance(thinking, str) and thinking:
                parts.append({"type": "reasoning", "text": thinking})
            if isinstance(content, str) and content:
                parts.append({"type": "text", "text": content})
            deleted = row.pop("is_deleted", False)
            row.pop("is_active", None)
            row.pop("regen_group_id", None)
            row.setdefault("parts", parts)
            row.setdefault("metadata", {})
            row.setdefault("status", "complete")
            row.setdefault("format_version", CHAT_BACKUP_FORMAT_VERSION)
            row.setdefault(
                "deleted_at",
                "2026-01-01T00:00:00+00:00" if deleted is True else None,
            )
            structured_messages.append(row)
        archive["chat_messages"] = structured_messages

    if "message_media" in archive and "chat_message_assets" not in archive:
        structured_assets: list[dict[str, object]] = []
        for source in archive.pop("message_media", []):
            row = dict(source)
            row.setdefault("part_index", 0)
            row.setdefault("display_order", 0)
            structured_assets.append(row)
        archive["chat_message_assets"] = structured_assets
    return archive


def _validate_message_import_graph(payload: dict[str, object]) -> None:
    _validate_message_import_graph_impl(_structured_archive(payload))


def _validate_restore_import_graph(payload: dict[str, object]):
    return _validate_restore_import_graph_impl(_structured_archive(payload))


def _write_restore_archive(path: Path, payload: dict[str, object]) -> None:
    with tarfile.open(path, "w:gz") as tar:
        encoded = json.dumps(
            _structured_archive(payload, ensure_conversation_owners=True)
        ).encode("utf-8")
        info = tarfile.TarInfo(name="data.json")
        info.size = len(encoded)
        tar.addfile(info, io.BytesIO(encoded))


def _restore_archive_preflight_payload(
    *,
    user_id: uuid.UUID = USER_ID,
    filename: str = "2026-04-18.tar.gz",
) -> dict[str, object]:
    return {
        "user_id": str(user_id),
        "filename": filename,
        "data_json_tables": ["ai_characters", "user"],
        "upload_file_entries": [],
        "import_table_rows": [
            {
                "table_name": "ai_characters",
                "row_count": 1,
            }
        ],
        "rebuild_character_ids": ["00000000-0000-0000-0000-000000000010"],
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
        "upload_stage_would_replace_existing": False,
    }


def test_normalize_import_rows_binds_direct_rows_to_authenticated_user():
    foreign_user_id = uuid.uuid4()
    rows = [
        {
            "id": str(uuid.uuid4()),
            "user_id": str(foreign_user_id),
            "username": "Imported",
        }
    ]

    normalized = _normalize_import_rows(UserProfile, rows, None, USER_ID)

    assert normalized[0]["user_id"] == str(USER_ID)
    assert rows[0]["user_id"] == str(foreign_user_id)

    generic_rows = [
        {
            "id": str(uuid.uuid4()),
            "user_id": str(foreign_user_id),
            "character_id": str(uuid.uuid4()),
            "table_name": "preferences",
        }
    ]
    normalized_generic = _normalize_import_rows(
        MemoryGeneric,
        generic_rows,
        None,
        USER_ID,
    )

    assert normalized_generic[0]["user_id"] == str(USER_ID)
    assert generic_rows[0]["user_id"] == str(foreign_user_id)


def test_normalize_import_rows_preserves_structured_messages_without_mutating_source():
    rows = [
        {
            "id": str(uuid.uuid4()),
            "conversation_id": str(uuid.uuid4()),
            "role": "user",
        }
    ]

    normalized = _normalize_import_rows(ChatMessage, rows, None, USER_ID)

    assert normalized == rows
    assert normalized is not rows
    assert normalized[0] is not rows[0]


def test_normalize_import_rows_applies_model_specific_rules_after_tenant_binding():
    foreign_user_id = uuid.uuid4()
    default_profile_id = uuid.uuid4()
    character_rows = [
        {
            "id": str(uuid.uuid4()),
            "user_id": str(foreign_user_id),
            "user_profile_id": str(uuid.uuid4()),
            "diary_profile_id": str(uuid.uuid4()),
        }
    ]
    conversation_rows = [
        {
            "id": str(uuid.uuid4()),
            "user_id": str(foreign_user_id),
            "user_profile_id": None,
        }
    ]

    normalized_characters = _normalize_import_rows(
        AICharacter,
        character_rows,
        default_profile_id,
        USER_ID,
    )
    normalized_conversations = _normalize_import_rows(
        Conversation,
        conversation_rows,
        default_profile_id,
        USER_ID,
    )

    assert normalized_characters == [
        {
            "id": character_rows[0]["id"],
            "user_id": str(USER_ID),
        }
    ]
    assert normalized_conversations[0]["user_id"] == str(USER_ID)
    assert normalized_conversations[0]["user_profile_id"] == str(default_profile_id)


@pytest.mark.asyncio
async def test_load_default_profile_id_locks_selected_default_profile(mock_db):
    profile_id = uuid.uuid4()
    result = MagicMock()
    result.scalar_one_or_none.return_value = profile_id
    mock_db.execute = AsyncMock(return_value=result)

    selected_id = await _load_default_profile_id(mock_db, USER_ID)

    assert selected_id == profile_id
    statement = mock_db.execute.await_args.args[0]
    assert statement._for_update_arg is not None
    assert statement._for_update_arg.read is False
    assert statement._for_update_arg.key_share is False


@pytest.mark.asyncio
async def test_load_default_profile_id_locks_fallback_profile(mock_db):
    profile_id = uuid.uuid4()
    default_result = MagicMock()
    default_result.scalar_one_or_none.return_value = None
    fallback_result = MagicMock()
    fallback_result.scalar_one_or_none.return_value = profile_id
    mock_db.execute = AsyncMock(side_effect=[default_result, fallback_result])

    selected_id = await _load_default_profile_id(mock_db, USER_ID)

    assert selected_id == profile_id
    statements = [call.args[0] for call in mock_db.execute.await_args_list]
    assert len(statements) == 2
    assert all(statement._for_update_arg is not None for statement in statements)
    fallback_statement = statements[1]
    assert list(fallback_statement._order_by_clause)
    assert fallback_statement._limit_clause is not None


def test_validate_message_import_graph_accepts_closed_multi_conversation_graph():
    first_conversation = uuid.uuid4()
    second_conversation = uuid.uuid4()
    root = uuid.uuid4()
    child = uuid.uuid4()

    _validate_message_import_graph(
        {
            "conversations": [
                {"id": str(first_conversation)},
                {"id": str(second_conversation)},
            ],
            "messages": [
                {
                    "id": str(root),
                    "conversation_id": str(first_conversation),
                    "parent_id": None,
                    "role": "user",
                },
                {
                    "id": str(child),
                    "conversation_id": str(first_conversation),
                    "parent_id": str(root),
                    "role": "assistant",
                },
                {
                    "id": str(uuid.uuid4()),
                    "conversation_id": str(first_conversation),
                    "parent_id": str(root),
                    "role": "assistant",
                    "is_active": False,
                },
                {
                    "id": str(uuid.uuid4()),
                    "conversation_id": str(first_conversation),
                    "parent_id": str(root),
                    "role": "assistant",
                    "is_deleted": True,
                },
                {
                    "id": str(uuid.uuid4()),
                    "conversation_id": str(second_conversation),
                    "parent_id": None,
                    "role": "user",
                },
                {
                    "id": str(uuid.uuid4()),
                    "conversation_id": str(second_conversation),
                    "parent_id": None,
                    "role": "user",
                    "is_active": False,
                },
                {
                    "id": str(uuid.uuid4()),
                    "conversation_id": str(second_conversation),
                    "parent_id": None,
                    "role": "user",
                    "is_deleted": True,
                },
            ],
        }
    )


def test_validate_message_import_graph_rejects_unversioned_legacy_archive():
    with pytest.raises(ValueError, match="Unsupported chat backup format"):
        _validate_message_import_graph_impl(
            {
                "conversations": [],
                "messages": [],
            }
        )


def test_validate_message_import_graph_accepts_long_forward_parent_chain():
    conversation_id = uuid.uuid4()
    message_ids = [uuid.uuid4() for _ in range(2048)]
    messages = []
    for index, message_id in enumerate(message_ids):
        row = {
            "id": str(message_id),
            "conversation_id": str(conversation_id),
            "role": "user" if index % 2 == 0 else "assistant",
        }
        if index > 0:
            row["parent_id"] = str(message_ids[index - 1])
        messages.append(row)

    _validate_message_import_graph(
        {
            "conversations": [{"id": str(conversation_id)}],
            "messages": list(reversed(messages)),
        }
    )


def test_validate_restore_import_graph_accepts_closed_internal_foreign_keys():
    ids = {
        name: str(uuid.uuid4())
        for name in (
            "message",
            "conversation",
            "character",
            "unused_character",
            "media",
            "pack",
            "template",
            "prompt_scheme",
            "prompt_scheme_null_template",
            "prompt_scheme_missing_template",
            "scheme",
            "table_scheme",
            "moment",
            "auto_fill_config",
            "auto_fill_config_null_refs",
            "auto_fill_config_missing_refs",
            "festival_preference",
            "diary_entry",
            "world_anchor",
            "mental_state",
            "memory_character",
            "memory_task",
            "chat_summary",
            "chat_summary_null_conversation",
            "chat_summary_missing_conversation",
            "memory_event",
            "generic_memory",
            "visibility_config",
            "audit_log",
            "token_usage",
            "token_usage_null_conversation",
            "token_usage_missing_conversation",
        )
    }

    _validate_restore_import_graph(
        {
            "ai_characters": [
                {
                    "id": ids["character"],
                    "prompt_template_id": ids["template"],
                    "diary_template_id": ids["template"],
                    "moment_template_id": ids["template"],
                    "chat_scheme_id": ids["prompt_scheme"],
                    "diary_scheme_id": ids["prompt_scheme"],
                    "moment_scheme_id": ids["prompt_scheme"],
                },
                {
                    "id": ids["unused_character"],
                    "prompt_template_id": None,
                    "diary_template_id": None,
                    "moment_template_id": None,
                    "chat_scheme_id": None,
                    "diary_scheme_id": None,
                    "moment_scheme_id": None,
                },
            ],
            "conversations": [
                {
                    "id": ids["conversation"],
                    "character_id": ids["character"],
                }
            ],
            "messages": [
                {
                    "id": ids["message"],
                    "conversation_id": ids["conversation"],
                    "role": "user",
                }
            ],
            "media_assets": [{"id": ids["media"]}],
            "sticker_packs": [{"id": ids["pack"]}],
            "prompt_templates": [{"id": ids["template"]}],
            "prompt_schemes": [
                {"id": ids["prompt_scheme"], "template_id": ids["template"]},
                {
                    "id": ids["prompt_scheme_null_template"],
                    "template_id": None,
                },
                {"id": ids["prompt_scheme_missing_template"]},
            ],
            "table_fill_schemes": [{"id": ids["scheme"]}],
            "table_schemes": [{"id": ids["table_scheme"]}],
            "ai_moments": [
                {"id": ids["moment"], "character_id": ids["character"]}
            ],
            "auto_fill_configs": [
                {
                    "id": ids["auto_fill_config"],
                    "character_id": ids["character"],
                    "scheme_id": ids["scheme"],
                    "table_scheme_id": ids["table_scheme"],
                },
                {
                    "id": ids["auto_fill_config_null_refs"],
                    "character_id": ids["character"],
                    "scheme_id": None,
                    "table_scheme_id": None,
                },
                {
                    "id": ids["auto_fill_config_missing_refs"],
                    "character_id": ids["character"],
                },
            ],
            "calendar_festival_preferences": [
                {
                    "id": ids["festival_preference"],
                    "character_id": ids["character"],
                }
            ],
            "ai_diary_entries": [
                {"id": ids["diary_entry"], "character_id": ids["character"]}
            ],
            "memory_world_anchor": [
                {"id": ids["world_anchor"], "character_id": ids["character"]}
            ],
            "memory_mental_state": [
                {"id": ids["mental_state"], "character_id": ids["character"]}
            ],
            "memory_characters": [
                {"id": ids["memory_character"], "character_id": ids["character"]}
            ],
            "memory_tasks": [
                {"id": ids["memory_task"], "character_id": ids["character"]}
            ],
            "memory_chat_summaries": [
                {
                    "id": ids["chat_summary"],
                    "character_id": ids["character"],
                    "conversation_id": ids["conversation"],
                },
                {
                    "id": ids["chat_summary_null_conversation"],
                    "character_id": ids["character"],
                    "conversation_id": None,
                },
                {
                    "id": ids["chat_summary_missing_conversation"],
                    "character_id": ids["character"],
                },
            ],
            "memory_events": [
                {"id": ids["memory_event"], "character_id": ids["character"]}
            ],
            "memory_generic": [
                {"id": ids["generic_memory"], "character_id": ids["character"]}
            ],
            "memory_visibility_config": [
                {"id": ids["visibility_config"], "character_id": ids["character"]}
            ],
            "memory_audit_log": [
                {"id": ids["audit_log"], "character_id": ids["character"]}
            ],
            "token_usage_ledger": [
                {
                    "id": ids["token_usage"],
                    "conversation_id": ids["conversation"],
                },
                {
                    "id": ids["token_usage_null_conversation"],
                    "conversation_id": None,
                },
                {"id": ids["token_usage_missing_conversation"]},
            ],
            "message_media": [
                {
                    "id": str(uuid.uuid4()),
                    "message_id": ids["message"],
                    "media_asset_id": ids["media"],
                }
            ],
            "stickers": [
                {
                    "id": str(uuid.uuid4()),
                    "pack_id": ids["pack"],
                    "media_asset_id": ids["media"],
                }
            ],
            "prompt_blocks": [
                {"id": str(uuid.uuid4()), "template_id": ids["template"]}
            ],
            "table_fill_scheme_blocks": [
                {"id": str(uuid.uuid4()), "scheme_id": ids["scheme"]}
            ],
            "ai_moment_media": [
                {
                    "id": str(uuid.uuid4()),
                    "moment_id": ids["moment"],
                    "media_asset_id": ids["media"],
                }
            ],
            "ai_moment_interactions": [
                {"id": str(uuid.uuid4()), "moment_id": ids["moment"]}
            ],
        }
    )


def test_validate_restore_import_graph_collects_unique_model_preset_references():
    first_preset_id = uuid.uuid4()
    second_preset_id = uuid.uuid4()

    references = _validate_restore_import_graph(
        {
            "prompt_templates": [
                {
                    "id": str(uuid.uuid4()),
                    "model_preset_id": str(first_preset_id),
                },
                {
                    "id": str(uuid.uuid4()),
                    "model_preset_id": None,
                },
            ],
            "prompt_schemes": [
                {
                    "id": str(uuid.uuid4()),
                    "model_preset_id": str(first_preset_id),
                }
            ],
            "user_model_profiles": [
                {
                    "id": str(uuid.uuid4()),
                    "config": {"model_preset_id": str(second_preset_id)},
                },
                {
                    "id": str(uuid.uuid4()),
                    "config": {"model_preset_id": None},
                },
                {"id": str(uuid.uuid4()), "config": {}},
                {"id": str(uuid.uuid4()), "config": None},
                {"id": str(uuid.uuid4())},
            ],
        }
    )

    assert references.model_preset_ids == frozenset(
        {first_preset_id, second_preset_id}
    )
    assert references.retained_user_profile_ids == frozenset()


def test_validate_restore_import_graph_accepts_archive_closed_user_profile_references():
    character_id = uuid.uuid4()
    profile_id = uuid.uuid4()

    references = _validate_restore_import_graph(
        {
            "user_profiles": [{"id": str(profile_id)}],
            "ai_characters": [{"id": str(character_id)}],
            "conversations": [
                {
                    "id": str(uuid.uuid4()),
                    "character_id": str(character_id),
                    "user_profile_id": str(profile_id),
                }
            ],
        }
    )

    assert references.retained_user_profile_ids == frozenset()


def test_validate_restore_import_graph_collects_retained_user_profile_references():
    character_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    conversations = [
        {
            "id": str(uuid.uuid4()),
            "character_id": str(character_id),
            "user_profile_id": str(profile_id),
        },
        {
            "id": str(uuid.uuid4()),
            "character_id": str(character_id),
            "user_profile_id": str(profile_id),
        },
    ]
    for falsey_value in (None, "", False, 0, 0.0, [], {}):
        conversations.append(
            {
                "id": str(uuid.uuid4()),
                "character_id": str(character_id),
                "user_profile_id": falsey_value,
            }
        )
    conversations.append(
        {"id": str(uuid.uuid4()), "character_id": str(character_id)}
    )

    references = _validate_restore_import_graph(
        {
            "ai_characters": [{"id": str(character_id)}],
            "conversations": conversations,
        }
    )

    assert references.retained_user_profile_ids == frozenset({profile_id})


@pytest.mark.parametrize(
    "profile_value",
    [
        "not-a-uuid",
        "00000000-0000-0000-0000-000000000000",
        True,
        1,
        0.5,
        ["profile"],
        {"id": "profile"},
    ],
)
def test_validate_restore_import_graph_rejects_invalid_user_profile_references(
    profile_value,
):
    character_id = uuid.uuid4()

    with pytest.raises(ValueError, match="conversations.user_profile_id must be a UUID"):
        _validate_restore_import_graph(
            {
                "ai_characters": [{"id": str(character_id)}],
                "conversations": [
                    {
                        "id": str(uuid.uuid4()),
                        "character_id": str(character_id),
                        "user_profile_id": profile_value,
                    }
                ],
            }
        )


def test_validate_restore_import_graph_rejects_user_profile_outside_archive():
    character_id = uuid.uuid4()

    with pytest.raises(
        ValueError,
        match="references user_profiles outside the archive",
    ):
        _validate_restore_import_graph(
            {
                "user_profiles": [{"id": str(uuid.uuid4())}],
                "ai_characters": [{"id": str(character_id)}],
                "conversations": [
                    {
                        "id": str(uuid.uuid4()),
                        "character_id": str(character_id),
                        "user_profile_id": str(uuid.uuid4()),
                    }
                ],
            }
        )


@pytest.mark.parametrize(
    ("table_name", "row"),
    [
        ("prompt_templates", {"model_preset_id": ""}),
        ("prompt_schemes", {"model_preset_id": "not-a-uuid"}),
        (
            "user_model_profiles",
            {"config": {"model_preset_id": "00000000-0000-0000-0000-000000000000"}},
        ),
        ("user_model_profiles", {"config": {"model_preset_id": True}}),
        ("user_model_profiles", {"config": {"model_preset_id": 42}}),
        ("user_model_profiles", {"config": {"model_preset_id": []}}),
        ("user_model_profiles", {"config": {"model_preset_id": {}}}),
    ],
)
def test_validate_restore_import_graph_rejects_invalid_model_preset_references(
    table_name,
    row,
):
    with pytest.raises(ValueError, match="model_preset_id must be a UUID"):
        _validate_restore_import_graph(
            {table_name: [{"id": str(uuid.uuid4()), **row}]}
        )


@pytest.mark.parametrize("config", ["preset", 42, True, [], ["preset"]])
def test_validate_restore_import_graph_rejects_non_object_model_profile_config(config):
    with pytest.raises(
        ValueError,
        match="user_model_profiles.config must be a JSON object or null",
    ):
        _validate_restore_import_graph(
            {
                "user_model_profiles": [
                    {"id": str(uuid.uuid4()), "config": config}
                ]
            }
        )


@pytest.mark.asyncio
async def test_validate_accessible_restore_model_preset_references_accepts_exact_set(mock_db):
    preset_ids = {uuid.uuid4(), uuid.uuid4()}
    result = MagicMock()
    result.scalars.return_value.all.return_value = list(preset_ids)
    mock_db.execute = AsyncMock(return_value=result)

    await _validate_accessible_restore_model_preset_references(
        mock_db, USER_ID, preset_ids
    )

    mock_db.execute.assert_awaited_once()
    statement = mock_db.execute.await_args.args[0]
    selected_columns = list(statement.selected_columns)
    assert len(selected_columns) == 1
    assert selected_columns[0].table.name == "model_presets"
    assert selected_columns[0].key == "id"
    where_clause = str(statement.whereclause)
    assert "model_presets.id IN" in where_clause
    assert (
        " AND (model_presets.user_id IS NULL OR model_presets.user_id ="
        in where_clause
    )

    params = statement.compile().params
    assert USER_ID in params.values()
    preset_param_values = [
        value for value in params.values() if isinstance(value, (list, set, tuple))
    ]
    assert len(preset_param_values) == 1
    assert set(preset_param_values[0]) == preset_ids


@pytest.mark.asyncio
async def test_validate_accessible_restore_model_preset_references_rejects_partial_set(
    mock_db,
):
    preset_ids = {uuid.uuid4(), uuid.uuid4()}
    result = MagicMock()
    result.scalars.return_value.all.return_value = [next(iter(preset_ids))]
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.raises(
        ValueError,
        match="Restore archive references unavailable model presets",
    ):
        await _validate_accessible_restore_model_preset_references(
            mock_db, USER_ID, preset_ids
        )


@pytest.mark.asyncio
async def test_validate_accessible_restore_model_preset_references_skips_empty_set(
    mock_db,
):
    await _validate_accessible_restore_model_preset_references(mock_db, USER_ID, set())

    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_validate_accessible_restore_user_profile_references_accepts_exact_set(
    mock_db,
):
    profile_ids = {uuid.uuid4(), uuid.uuid4()}
    result = MagicMock()
    result.scalars.return_value.all.return_value = list(profile_ids)
    mock_db.execute = AsyncMock(return_value=result)

    await _validate_accessible_restore_user_profile_references(
        mock_db, USER_ID, profile_ids, lock_for_update=False
    )

    mock_db.execute.assert_awaited_once()
    statement = mock_db.execute.await_args.args[0]
    selected_columns = list(statement.selected_columns)
    assert len(selected_columns) == 1
    assert selected_columns[0].table.name == "user_profiles"
    assert selected_columns[0].key == "id"
    where_clause = str(statement.whereclause)
    assert "user_profiles.id IN" in where_clause
    assert " AND user_profiles.user_id =" in where_clause
    assert statement._for_update_arg is None

    params = statement.compile().params
    assert USER_ID in params.values()
    profile_param_values = [
        value for value in params.values() if isinstance(value, (list, set, tuple))
    ]
    assert len(profile_param_values) == 1
    assert set(profile_param_values[0]) == profile_ids


@pytest.mark.asyncio
async def test_validate_accessible_restore_user_profile_references_rejects_partial_set(
    mock_db,
):
    profile_ids = {uuid.uuid4(), uuid.uuid4()}
    result = MagicMock()
    result.scalars.return_value.all.return_value = [next(iter(profile_ids))]
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.raises(
        ValueError,
        match="Restore archive references unavailable user profiles",
    ):
        await _validate_accessible_restore_user_profile_references(
            mock_db, USER_ID, profile_ids, lock_for_update=False
        )


@pytest.mark.asyncio
async def test_validate_accessible_restore_user_profile_references_skips_empty_set(
    mock_db,
):
    await _validate_accessible_restore_user_profile_references(
        mock_db, USER_ID, set(), lock_for_update=False
    )

    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_validate_accessible_restore_user_profile_references_locks_rows_for_update(
    mock_db,
):
    profile_ids = {uuid.uuid4(), uuid.uuid4()}
    result = MagicMock()
    result.scalars.return_value.all.return_value = list(profile_ids)
    mock_db.execute = AsyncMock(return_value=result)

    await _validate_accessible_restore_user_profile_references(
        mock_db,
        USER_ID,
        profile_ids,
        lock_for_update=True,
    )

    statement = mock_db.execute.await_args.args[0]
    assert statement._for_update_arg is not None
    assert statement._for_update_arg.read is False
    assert statement._for_update_arg.key_share is False


@pytest.mark.asyncio
async def test_restore_rejects_unavailable_model_preset_before_status_or_wipe(
    mock_db,
    monkeypatch,
    tmp_path,
):
    preset_id = uuid.uuid4()
    backup_dir = tmp_path / "backups" / str(USER_ID)
    backup_dir.mkdir(parents=True)
    filename = "unavailable-preset.tar.gz"
    _write_restore_archive(
        backup_dir / filename,
        {
            "prompt_templates": [
                {
                    "id": str(uuid.uuid4()),
                    "model_preset_id": str(preset_id),
                }
            ]
        },
    )
    user = SimpleNamespace(status="suspended")
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = user
    preset_result = MagicMock()
    preset_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(side_effect=[user_result, preset_result])
    preflight = AsyncMock()
    wipe_and_import = AsyncMock()
    monkeypatch.setattr("app.services.backup_restore._backup_dir", lambda _: backup_dir)
    monkeypatch.setattr(
        "app.services.backup_restore._candidate_restore_archive_preflight_matches_python_plan_or_none",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await restore_from_backup(mock_db, USER_ID, filename)

    assert result == {
        "status": "error",
        "error": "Restore archive references unavailable model presets",
    }
    assert user.status == "suspended"
    assert mock_db.execute.await_count == 2
    mock_db.commit.assert_not_awaited()
    preflight.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.asyncio
async def test_import_rejects_unavailable_model_preset_before_status_or_wipe(
    mock_db,
    monkeypatch,
    tmp_path,
):
    preset_id = uuid.uuid4()
    archive_path = tmp_path / "unavailable-preset.tar.gz"
    _write_restore_archive(
        archive_path,
        {
            "user_model_profiles": [
                {
                    "id": str(uuid.uuid4()),
                    "config": {"model_preset_id": str(preset_id)},
                }
            ]
        },
    )
    user = SimpleNamespace(status="suspended")
    user_result = MagicMock()
    user_result.scalar_one.return_value = user
    preset_result = MagicMock()
    preset_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(side_effect=[user_result, preset_result])
    preflight = AsyncMock()
    wipe_and_import = AsyncMock()
    monkeypatch.setattr(
        "app.services.backup_restore._candidate_import_archive_preflight_matches_python_plan_or_none",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await import_user_data(
        mock_db, USER_ID, str(archive_path), mode="replace"
    )

    assert result == {
        "status": "error",
        "error": "Restore archive references unavailable model presets",
    }
    assert user.status == "suspended"
    assert mock_db.execute.await_count == 2
    mock_db.commit.assert_not_awaited()
    preflight.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.asyncio
async def test_restore_rejects_unavailable_user_profile_before_status_or_wipe(
    mock_db,
    monkeypatch,
    tmp_path,
):
    character_id = uuid.uuid4()
    backup_dir = tmp_path / "backups" / str(USER_ID)
    backup_dir.mkdir(parents=True)
    filename = "unavailable-profile.tar.gz"
    _write_restore_archive(
        backup_dir / filename,
        {
            "ai_characters": [{"id": str(character_id)}],
            "conversations": [
                {
                    "id": str(uuid.uuid4()),
                    "character_id": str(character_id),
                    "user_profile_id": str(uuid.uuid4()),
                }
            ],
        },
    )
    user = SimpleNamespace(status="suspended")
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = user
    profile_result = MagicMock()
    profile_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(side_effect=[user_result, profile_result])
    preflight = AsyncMock()
    wipe_and_import = AsyncMock()
    monkeypatch.setattr("app.services.backup_restore._backup_dir", lambda _: backup_dir)
    monkeypatch.setattr(
        "app.services.backup_restore._candidate_restore_archive_preflight_matches_python_plan_or_none",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await restore_from_backup(mock_db, USER_ID, filename)

    assert result == {
        "status": "error",
        "error": "Restore archive references unavailable user profiles",
    }
    assert user.status == "suspended"
    assert mock_db.execute.await_count == 2
    mock_db.commit.assert_not_awaited()
    preflight.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.asyncio
async def test_import_rejects_unavailable_user_profile_before_status_or_wipe(
    mock_db,
    monkeypatch,
    tmp_path,
):
    character_id = uuid.uuid4()
    archive_path = tmp_path / "unavailable-profile.tar.gz"
    _write_restore_archive(
        archive_path,
        {
            "ai_characters": [{"id": str(character_id)}],
            "conversations": [
                {
                    "id": str(uuid.uuid4()),
                    "character_id": str(character_id),
                    "user_profile_id": str(uuid.uuid4()),
                }
            ],
        },
    )
    user = SimpleNamespace(status="suspended")
    user_result = MagicMock()
    user_result.scalar_one.return_value = user
    profile_result = MagicMock()
    profile_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(side_effect=[user_result, profile_result])
    preflight = AsyncMock()
    wipe_and_import = AsyncMock()
    monkeypatch.setattr(
        "app.services.backup_restore._candidate_import_archive_preflight_matches_python_plan_or_none",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await import_user_data(
        mock_db, USER_ID, str(archive_path), mode="replace"
    )

    assert result == {
        "status": "error",
        "error": "Restore archive references unavailable user profiles",
    }
    assert user.status == "suspended"
    assert mock_db.execute.await_count == 2
    mock_db.commit.assert_not_awaited()
    preflight.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.parametrize(
    ("child_table", "field_name", "parent_table"),
    [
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
        ("ai_characters", "prompt_template_id", "prompt_templates"),
        ("ai_characters", "diary_template_id", "prompt_templates"),
        ("ai_characters", "moment_template_id", "prompt_templates"),
        ("ai_characters", "chat_scheme_id", "prompt_schemes"),
        ("ai_characters", "diary_scheme_id", "prompt_schemes"),
        ("ai_characters", "moment_scheme_id", "prompt_schemes"),
        ("prompt_schemes", "template_id", "prompt_templates"),
        ("memory_chat_summaries", "conversation_id", "conversations"),
        ("auto_fill_configs", "scheme_id", "table_fill_schemes"),
        ("auto_fill_configs", "table_scheme_id", "table_schemes"),
        ("token_usage_ledger", "conversation_id", "conversations"),
        ("chat_message_assets", "message_id", "chat_messages"),
        ("chat_message_assets", "media_asset_id", "media_assets"),
        ("stickers", "pack_id", "sticker_packs"),
        ("stickers", "media_asset_id", "media_assets"),
        ("prompt_blocks", "template_id", "prompt_templates"),
        ("table_fill_scheme_blocks", "scheme_id", "table_fill_schemes"),
        ("ai_moment_media", "moment_id", "ai_moments"),
        ("ai_moment_media", "media_asset_id", "media_assets"),
        ("ai_moment_interactions", "moment_id", "ai_moments"),
    ],
)
def test_validate_restore_import_graph_rejects_external_internal_foreign_keys(
    child_table,
    field_name,
    parent_table,
):
    child_id = str(uuid.uuid4())
    child_row = {"id": child_id, field_name: str(uuid.uuid4())}
    payload = {child_table: [child_row]}
    if child_table == "chat_message_assets" and field_name == "media_asset_id":
        conversation_id = str(uuid.uuid4())
        character_id = str(uuid.uuid4())
        message_id = str(uuid.uuid4())
        child_row["message_id"] = message_id
        payload.update(
            {
                "ai_characters": [{"id": character_id}],
                "conversations": [
                    {"id": conversation_id, "character_id": character_id}
                ],
                "chat_messages": [
                    {
                        "id": message_id,
                        "conversation_id": conversation_id,
                        "role": "user",
                        "parts": [],
                        "metadata": {},
                        "status": "complete",
                        "format_version": CHAT_BACKUP_FORMAT_VERSION,
                    }
                ],
            }
        )
    elif child_table == "stickers" and field_name == "media_asset_id":
        pack_id = str(uuid.uuid4())
        child_row["pack_id"] = pack_id
        payload["sticker_packs"] = [{"id": pack_id}]
    elif child_table == "ai_moment_media" and field_name == "media_asset_id":
        moment_id = str(uuid.uuid4())
        character_id = str(uuid.uuid4())
        child_row["moment_id"] = moment_id
        payload.update(
            {
                "ai_characters": [{"id": character_id}],
                "ai_moments": [
                    {"id": moment_id, "character_id": character_id}
                ],
            }
        )
    elif child_table == "memory_chat_summaries" and field_name == "conversation_id":
        character_id = str(uuid.uuid4())
        child_row["character_id"] = character_id
        payload["ai_characters"] = [{"id": character_id}]
    elif child_table == "auto_fill_configs" and field_name != "character_id":
        character_id = str(uuid.uuid4())
        child_row["character_id"] = character_id
        payload["ai_characters"] = [{"id": character_id}]

    with pytest.raises(ValueError, match=f"references {parent_table} outside the archive"):
        _validate_restore_import_graph(payload)


@pytest.mark.parametrize(
    ("child_table", "field_name"),
    [
        ("memory_chat_summaries", "conversation_id"),
        ("auto_fill_configs", "scheme_id"),
        ("auto_fill_configs", "table_scheme_id"),
        ("token_usage_ledger", "conversation_id"),
        ("ai_characters", "prompt_template_id"),
        ("ai_characters", "diary_template_id"),
        ("ai_characters", "moment_template_id"),
        ("ai_characters", "chat_scheme_id"),
        ("ai_characters", "diary_scheme_id"),
        ("ai_characters", "moment_scheme_id"),
        ("prompt_schemes", "template_id"),
    ],
)
@pytest.mark.parametrize(
    "invalid_value",
    [
        "",
        "not-a-uuid",
        "00000000-0000-0000-0000-000000000000",
        42,
        True,
        [],
        {},
    ],
)
def test_validate_restore_import_graph_rejects_invalid_optional_internal_foreign_key(
    child_table,
    field_name,
    invalid_value,
):
    character_id = str(uuid.uuid4())
    with pytest.raises(ValueError, match=f"{child_table}.{field_name} must be a UUID"):
        _validate_restore_import_graph(
            {
                "ai_characters": [{"id": character_id}],
                child_table: [
                    {
                        "id": str(uuid.uuid4()),
                        "character_id": character_id,
                        field_name: invalid_value,
                    }
                ],
            }
        )


@pytest.mark.parametrize(
    "character_rows",
    [
        [{}],
        [{"id": "not-a-uuid"}],
        [{"id": "00000000-0000-0000-0000-000000000000"}],
        [
            {"id": "00000000-0000-0000-0000-000000000010"},
            {"id": "00000000-0000-0000-0000-000000000010"},
        ],
    ],
)
def test_validate_restore_import_graph_rejects_invalid_character_ids_without_conversations(
    character_rows,
):
    with pytest.raises(ValueError, match="ai_characters"):
        _validate_restore_import_graph({"ai_characters": character_rows})


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        (
            {
                "conversations": [{"id": "00000000-0000-0000-0000-000000000001"}],
                "messages": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000002",
                    }
                ],
            },
            "conversation outside the archive",
        ),
        (
            {
                "conversations": [{"id": "00000000-0000-0000-0000-000000000001"}],
                "messages": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000011",
                    }
                ],
            },
            "parent outside the archive",
        ),
        (
            {
                "conversations": [
                    {"id": "00000000-0000-0000-0000-000000000001"},
                    {"id": "00000000-0000-0000-0000-000000000002"},
                ],
                "messages": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000011",
                    },
                    {
                        "id": "00000000-0000-0000-0000-000000000011",
                        "conversation_id": "00000000-0000-0000-0000-000000000002",
                    },
                ],
            },
            "parent from another conversation",
        ),
        (
            {
                "conversations": [
                    {"id": "00000000-0000-0000-0000-000000000001"},
                    {"id": "00000000-0000-0000-0000-000000000001"},
                ]
            },
            "Duplicate restore conversation id",
        ),
        (
            {
                "conversations": [
                    {"id": "00000000-0000-0000-0000-000000000001"}
                ],
                "messages": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                    },
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                    },
                ],
            },
            "Duplicate restore message id",
        ),
        (
            {
                "conversations": [
                    {"id": "00000000-0000-0000-0000-000000000001"}
                ],
                "messages": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000010",
                        "role": "user",
                    }
                ],
            },
            "parent graph contains a cycle",
        ),
        (
            {
                "conversations": [
                    {"id": "00000000-0000-0000-0000-000000000001"}
                ],
                "messages": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000010",
                        "role": "user",
                        "is_active": False,
                    }
                ],
            },
            "parent graph contains a cycle",
        ),
        (
            {
                "conversations": [
                    {"id": "00000000-0000-0000-0000-000000000001"}
                ],
                "messages": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000010",
                        "role": "user",
                        "is_deleted": True,
                    }
                ],
            },
            "parent graph contains a cycle",
        ),
        (
            {
                "conversations": [
                    {"id": "00000000-0000-0000-0000-000000000001"}
                ],
                "messages": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000011",
                        "role": "user",
                        "is_active": False,
                    },
                    {
                        "id": "00000000-0000-0000-0000-000000000011",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000010",
                        "role": "assistant",
                        "is_deleted": True,
                    },
                ],
            },
            "parent graph contains a cycle",
        ),
        (
            {
                "conversations": [
                    {"id": "00000000-0000-0000-0000-000000000001"}
                ],
                "messages": [
                    {
                        "id": "00000000-0000-0000-0000-000000000012",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000010",
                        "role": "user",
                    },
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000011",
                        "role": "assistant",
                        "is_active": False,
                    },
                    {
                        "id": "00000000-0000-0000-0000-000000000011",
                        "conversation_id": "00000000-0000-0000-0000-000000000001",
                        "parent_id": "00000000-0000-0000-0000-000000000012",
                        "role": "user",
                        "is_deleted": True,
                    },
                ],
            },
            "parent graph contains a cycle",
        ),
    ],
)
def test_validate_message_import_graph_rejects_invalid_graphs(payload, error):
    with pytest.raises(ValueError, match=error):
        _validate_message_import_graph(payload)


@pytest.mark.parametrize(
    "role_fields",
    [
        pytest.param({}, id="missing"),
        pytest.param({"role": None}, id="null"),
        {"role": 1},
        {"role": ""},
        {"role": "tool"},
        {"role": "tool", "is_deleted": True},
        {"role": "User"},
        {"role": " user"},
    ],
)
def test_validate_message_import_graph_rejects_invalid_roles(role_fields):
    message = {
        "id": "00000000-0000-0000-0000-000000000010",
        "conversation_id": "00000000-0000-0000-0000-000000000001",
        **role_fields,
    }

    with pytest.raises(
        ValueError,
        match="Restore chat_messages.role must be 'user', 'assistant', or 'system'",
    ):
        _validate_message_import_graph(
            {
                "conversations": [
                    {"id": "00000000-0000-0000-0000-000000000001"}
                ],
                "messages": [message],
            }
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("message_fields", "expected_error"),
    [
        (
            {"role": "tool"},
            "chat_messages.role must be 'user', 'assistant', or 'system'",
        ),
        (
            {
                "role": "user",
                "parent_id": "00000000-0000-0000-0000-000000000010",
            },
            "parent graph contains a cycle",
        ),
    ],
)
async def test_import_rejects_invalid_message_graph_before_user_or_data_mutation(
    mock_db,
    monkeypatch,
    tmp_path,
    message_fields,
    expected_error,
):
    archive_path = tmp_path / "invalid-message-graph.tar.gz"
    _write_restore_archive(
        archive_path,
        {
            "conversations": [
                {"id": "00000000-0000-0000-0000-000000000001"}
            ],
            "messages": [
                {
                    "id": "00000000-0000-0000-0000-000000000010",
                    "conversation_id": "00000000-0000-0000-0000-000000000001",
                    **message_fields,
                }
            ],
        },
    )
    wipe_and_import = AsyncMock()
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await import_user_data(mock_db, USER_ID, str(archive_path), mode="replace")

    assert result["status"] == "error"
    assert expected_error in result["error"]
    mock_db.execute.assert_not_awaited()
    mock_db.commit.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("message_fields", "expected_error"),
    [
        (
            {"role": "tool"},
            "chat_messages.role must be 'user', 'assistant', or 'system'",
        ),
        (
            {
                "role": "user",
                "parent_id": "00000000-0000-0000-0000-000000000010",
            },
            "parent graph contains a cycle",
        ),
    ],
)
async def test_restore_rejects_invalid_message_graph_without_changing_user_status(
    mock_db,
    monkeypatch,
    tmp_path,
    message_fields,
    expected_error,
):
    backup_dir = tmp_path / "backups" / str(USER_ID)
    backup_dir.mkdir(parents=True)
    filename = "invalid-message-graph.tar.gz"
    _write_restore_archive(
        backup_dir / filename,
        {
            "conversations": [
                {"id": "00000000-0000-0000-0000-000000000001"}
            ],
            "messages": [
                {
                    "id": "00000000-0000-0000-0000-000000000010",
                    "conversation_id": "00000000-0000-0000-0000-000000000001",
                    **message_fields,
                }
            ],
        },
    )
    user = SimpleNamespace(status="suspended")
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = user
    mock_db.execute = AsyncMock(return_value=user_result)
    preflight = AsyncMock()
    wipe_and_import = AsyncMock()
    monkeypatch.setattr("app.services.backup_restore._backup_dir", lambda _: backup_dir)
    monkeypatch.setattr(
        "app.services.backup_restore._candidate_restore_archive_preflight_matches_python_plan_or_none",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await restore_from_backup(mock_db, USER_ID, filename)

    assert result["status"] == "error"
    assert expected_error in result["error"]
    assert user.status == "suspended"
    mock_db.commit.assert_not_awaited()
    preflight.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("payload", "expected_error"),
    [
        (
            {
                "message_media": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "message_id": "00000000-0000-0000-0000-000000000011",
                    }
                ]
            },
            "references chat_messages outside the archive",
        ),
        (
            {
                "conversations": [
                    {
                        "id": "00000000-0000-0000-0000-000000000020",
                        "character_id": "00000000-0000-0000-0000-000000000021",
                    }
                ]
            },
            "references ai_characters outside the archive",
        ),
        (
            {
                "ai_moments": [
                    {
                        "id": "00000000-0000-0000-0000-000000000030",
                        "character_id": "00000000-0000-0000-0000-000000000031",
                    }
                ]
            },
            "references ai_characters outside the archive",
        ),
        (
            {
                "ai_characters": [
                    {"id": "00000000-0000-0000-0000-000000000040"}
                ],
                "memory_chat_summaries": [
                    {
                        "id": "00000000-0000-0000-0000-000000000041",
                        "character_id": "00000000-0000-0000-0000-000000000040",
                        "conversation_id": "00000000-0000-0000-0000-000000000042",
                    }
                ],
            },
            "references conversations outside the archive",
        ),
        (
            {
                "ai_characters": [
                    {"id": "00000000-0000-0000-0000-000000000050"}
                ],
                "auto_fill_configs": [
                    {
                        "id": "00000000-0000-0000-0000-000000000051",
                        "character_id": "00000000-0000-0000-0000-000000000050",
                        "scheme_id": "00000000-0000-0000-0000-000000000052",
                    }
                ],
            },
            "references table_fill_schemes outside the archive",
        ),
        (
            {
                "ai_characters": [
                    {"id": "00000000-0000-0000-0000-000000000060"}
                ],
                "auto_fill_configs": [
                    {
                        "id": "00000000-0000-0000-0000-000000000061",
                        "character_id": "00000000-0000-0000-0000-000000000060",
                        "table_scheme_id": "00000000-0000-0000-0000-000000000062",
                    }
                ],
            },
            "references table_schemes outside the archive",
        ),
        (
            {
                "token_usage_ledger": [
                    {
                        "id": "00000000-0000-0000-0000-000000000070",
                        "conversation_id": "00000000-0000-0000-0000-000000000071",
                    }
                ]
            },
            "references conversations outside the archive",
        ),
    ],
)
async def test_import_rejects_external_internal_foreign_key_before_data_mutation(
    mock_db,
    monkeypatch,
    tmp_path,
    payload,
    expected_error,
):
    archive_path = tmp_path / "external-media-reference.tar.gz"
    _write_restore_archive(archive_path, payload)
    wipe_and_import = AsyncMock()
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await import_user_data(mock_db, USER_ID, str(archive_path), mode="replace")

    assert result["status"] == "error"
    assert expected_error in result["error"]
    mock_db.execute.assert_not_awaited()
    mock_db.commit.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("payload", "expected_error"),
    [
        (
            {
                "message_media": [
                    {
                        "id": "00000000-0000-0000-0000-000000000010",
                        "message_id": "00000000-0000-0000-0000-000000000011",
                    }
                ]
            },
            "references chat_messages outside the archive",
        ),
        (
            {
                "conversations": [
                    {
                        "id": "00000000-0000-0000-0000-000000000020",
                        "character_id": "00000000-0000-0000-0000-000000000021",
                    }
                ]
            },
            "references ai_characters outside the archive",
        ),
        (
            {
                "ai_moments": [
                    {
                        "id": "00000000-0000-0000-0000-000000000030",
                        "character_id": "00000000-0000-0000-0000-000000000031",
                    }
                ]
            },
            "references ai_characters outside the archive",
        ),
        (
            {
                "ai_characters": [
                    {"id": "00000000-0000-0000-0000-000000000040"}
                ],
                "memory_chat_summaries": [
                    {
                        "id": "00000000-0000-0000-0000-000000000041",
                        "character_id": "00000000-0000-0000-0000-000000000040",
                        "conversation_id": "00000000-0000-0000-0000-000000000042",
                    }
                ],
            },
            "references conversations outside the archive",
        ),
        (
            {
                "ai_characters": [
                    {"id": "00000000-0000-0000-0000-000000000050"}
                ],
                "auto_fill_configs": [
                    {
                        "id": "00000000-0000-0000-0000-000000000051",
                        "character_id": "00000000-0000-0000-0000-000000000050",
                        "scheme_id": "00000000-0000-0000-0000-000000000052",
                    }
                ],
            },
            "references table_fill_schemes outside the archive",
        ),
        (
            {
                "ai_characters": [
                    {"id": "00000000-0000-0000-0000-000000000060"}
                ],
                "auto_fill_configs": [
                    {
                        "id": "00000000-0000-0000-0000-000000000061",
                        "character_id": "00000000-0000-0000-0000-000000000060",
                        "table_scheme_id": "00000000-0000-0000-0000-000000000062",
                    }
                ],
            },
            "references table_schemes outside the archive",
        ),
        (
            {
                "token_usage_ledger": [
                    {
                        "id": "00000000-0000-0000-0000-000000000070",
                        "conversation_id": "00000000-0000-0000-0000-000000000071",
                    }
                ]
            },
            "references conversations outside the archive",
        ),
    ],
)
async def test_restore_rejects_external_internal_foreign_key_before_data_mutation(
    mock_db,
    monkeypatch,
    tmp_path,
    payload,
    expected_error,
):
    backup_dir = tmp_path / "backups" / str(USER_ID)
    backup_dir.mkdir(parents=True)
    filename = "external-media-reference.tar.gz"
    _write_restore_archive(backup_dir / filename, payload)
    user = SimpleNamespace(status="suspended")
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = user
    mock_db.execute = AsyncMock(return_value=user_result)
    preflight = AsyncMock()
    wipe_and_import = AsyncMock()
    monkeypatch.setattr("app.services.backup_restore._backup_dir", lambda _: backup_dir)
    monkeypatch.setattr(
        "app.services.backup_restore._candidate_restore_archive_preflight_matches_python_plan_or_none",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await restore_from_backup(mock_db, USER_ID, filename)

    assert result["status"] == "error"
    assert expected_error in result["error"]
    assert user.status == "suspended"
    mock_db.execute.assert_awaited_once()
    mock_db.commit.assert_not_awaited()
    mock_db.rollback.assert_awaited_once()
    preflight.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.asyncio
async def test_import_rejects_foreign_conversation_before_user_or_data_mutation(
    mock_db,
    monkeypatch,
    tmp_path,
):
    archive_path = tmp_path / "foreign-conversation.tar.gz"
    _write_restore_archive(
        archive_path,
        {
            "conversations": [{"id": "00000000-0000-0000-0000-000000000001"}],
            "messages": [
                {
                    "id": "00000000-0000-0000-0000-000000000010",
                    "conversation_id": "00000000-0000-0000-0000-000000000002",
                }
            ],
        },
    )
    wipe_and_import = AsyncMock()
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await import_user_data(mock_db, USER_ID, str(archive_path), mode="replace")

    assert result["status"] == "error"
    assert "conversation outside the archive" in result["error"]
    mock_db.execute.assert_not_awaited()
    mock_db.commit.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.asyncio
async def test_restore_rejects_foreign_conversation_without_changing_user_status(
    mock_db,
    monkeypatch,
    tmp_path,
):
    backup_dir = tmp_path / "backups" / str(USER_ID)
    backup_dir.mkdir(parents=True)
    filename = "foreign-conversation.tar.gz"
    _write_restore_archive(
        backup_dir / filename,
        {
            "conversations": [{"id": "00000000-0000-0000-0000-000000000001"}],
            "messages": [
                {
                    "id": "00000000-0000-0000-0000-000000000010",
                    "conversation_id": "00000000-0000-0000-0000-000000000002",
                }
            ],
        },
    )
    user = SimpleNamespace(status="suspended")
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = user
    mock_db.execute = AsyncMock(return_value=user_result)
    preflight = AsyncMock()
    wipe_and_import = AsyncMock()
    monkeypatch.setattr("app.services.backup_restore._backup_dir", lambda _: backup_dir)
    monkeypatch.setattr(
        "app.services.backup_restore._candidate_restore_archive_preflight_matches_python_plan_or_none",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)

    result = await restore_from_backup(mock_db, USER_ID, filename)

    assert result["status"] == "error"
    assert "conversation outside the archive" in result["error"]
    assert user.status == "suspended"
    mock_db.execute.assert_awaited_once()
    mock_db.commit.assert_not_awaited()
    mock_db.rollback.assert_awaited_once()
    preflight.assert_not_awaited()
    wipe_and_import.assert_not_awaited()


@pytest.mark.asyncio
async def test_wipe_and_import_rebinds_rows_before_persistence(monkeypatch, tmp_path):
    archive_path = tmp_path / "tenant-binding.tar.gz"
    _write_restore_archive(archive_path, {"user": {"username": "Imported"}})
    foreign_user_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    delete_user_data = AsyncMock()
    load_default_profile_id = AsyncMock(return_value=None)
    import_table_data = AsyncMock()
    extract_upload_files = MagicMock()

    monkeypatch.setattr("app.services.backup_restore._delete_user_data", delete_user_data)
    monkeypatch.setattr(
        "app.services.backup_restore._load_default_profile_id",
        load_default_profile_id,
    )
    monkeypatch.setattr("app.services.backup_restore._import_table_data", import_table_data)
    monkeypatch.setattr("app.services.backup_restore._extract_upload_files", extract_upload_files)

    db = MagicMock()
    db.flush = AsyncMock()
    await _wipe_and_import(
        db,
        USER_ID,
        {
            "user_profiles": [
                {
                    "id": str(profile_id),
                    "user_id": str(foreign_user_id),
                    "username": "Imported",
                }
            ]
        },
        lambda: tarfile.open(archive_path, "r:gz"),
        retained_user_profile_ids=frozenset(),
    )

    import_table_data.assert_awaited_once_with(
        ANY,
        UserProfile,
        [
            {
                "id": str(profile_id),
                "user_id": str(USER_ID),
                "username": "Imported",
            }
        ],
    )


@pytest.mark.asyncio
async def test_wipe_and_import_locks_retained_profiles_before_deleting_rows(
    monkeypatch,
    tmp_path,
):
    archive_path = tmp_path / "retained-profile-lock.tar.gz"
    _write_restore_archive(archive_path, {"user": {"username": "Imported"}})
    profile_ids = frozenset({uuid.uuid4(), uuid.uuid4()})
    events: list[str] = []

    async def validate_profiles(*args, **kwargs):
        events.append("lock_profiles")
        assert args == (ANY, USER_ID, profile_ids)
        assert kwargs == {"lock_for_update": True}

    async def delete_user_data(*args, **kwargs):
        events.append("delete_rows")

    monkeypatch.setattr(
        "app.services.backup_restore._validate_accessible_restore_user_profile_references",
        validate_profiles,
    )
    monkeypatch.setattr(
        "app.services.backup_restore._delete_user_data",
        delete_user_data,
    )
    monkeypatch.setattr(
        "app.services.backup_restore._load_default_profile_id",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.services.backup_restore._extract_upload_files",
        MagicMock(),
    )

    db = MagicMock()
    db.flush = AsyncMock()
    await _wipe_and_import(
        db,
        USER_ID,
        {"user": {"username": "Imported"}},
        lambda: tarfile.open(archive_path, "r:gz"),
        retained_user_profile_ids=profile_ids,
    )

    assert events == ["lock_profiles", "delete_rows"]


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_keeps_legacy_detail_when_candidate_write_disabled(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-off"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: False,
    )

    result = await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")

    assert result == {"status": "error", "error": "Backup file not found"}
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_uses_rust_detail_when_candidate_write_enabled(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-on"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    materialize = AsyncMock(return_value={"status_code": 404, "detail": "Backup not found"})
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        materialize,
    )

    result = await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")

    assert result == {"status": "error", "error": "Backup not found"}
    materialize.assert_awaited_once_with()
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_invalid_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-invalid"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": "404", "detail": None}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_non_object_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-list"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value=["invalid-payload"]),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_bool_status_code_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-bool"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": True, "detail": "Backup not found"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_out_of_range_status_code_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-range"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": 42, "detail": "Backup not found"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_success_status_code_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-success"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": 200, "detail": "Backup not found"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_wrong_error_status_code_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-wrong-error"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": 500, "detail": "Backup not found"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_wrong_detail_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-wrong-detail"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": 404, "detail": "Restore source missing"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_unexpected_extra_key_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-extra-key"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(
            return_value={
                "status_code": 404,
                "detail": "Backup not found",
                "extra": "unexpected",
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_candidate_write_uses_rust_archive_preflight_shape_guard(
    mock_db,
    monkeypatch,
    tmp_path,
):
    backup_root = tmp_path / "backups"
    backup_dir = backup_root / str(USER_ID)
    backup_dir.mkdir(parents=True)
    filename = "2026-04-18.tar.gz"
    _write_restore_archive(
        backup_dir / filename,
        {
            "user": {"username": "Recovered"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        },
    )
    user = SimpleNamespace(status="active", username="Old")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=user)
    mock_db.execute = AsyncMock(return_value=result)
    archive_payload = _structured_archive(
        {
            "user": {"username": "Recovered"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        }
    )
    preflight = AsyncMock(
        return_value=_expected_restore_archive_preflight_payload(
            user_id=USER_ID,
            filename=filename,
            backup_data=archive_payload,
            upload_file_entries=[],
            uploads_dir_exists=False,
        )
    )
    wipe_and_import = AsyncMock()
    enqueue = AsyncMock(
        return_value=RebuildQueueResult(
            queued_jobs=[
                {
                    "character_id": "00000000-0000-0000-0000-000000000010",
                    "job_id": "00000000-0000-0000-0000-000000000110",
                }
            ],
            warnings=[],
        )
    )

    monkeypatch.setattr("app.services.backup_restore._backup_dir", lambda _: backup_dir)
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.plan_candidate_restore_archive_preflight",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)
    monkeypatch.setattr("app.services.backup_restore.enqueue_vector_rebuilds", enqueue)

    response = await restore_from_backup(mock_db, USER_ID, filename)

    assert response == {
        "status": "ok",
        "message": "Restore completed successfully",
        "queued_rebuild_jobs": [
            {
                "character_id": "00000000-0000-0000-0000-000000000010",
                "job_id": "00000000-0000-0000-0000-000000000110",
            }
        ],
    }
    preflight.assert_awaited_once_with(user_id=USER_ID, filename=filename)
    wipe_and_import.assert_awaited_once()
    assert wipe_and_import.await_args.kwargs == {
        "retained_user_profile_ids": frozenset(),
        "candidate_restore_filename": filename,
        "candidate_restore_upload_file_entries": [],
    }
    enqueue.assert_awaited_once_with(
        mock_db,
        USER_ID,
        [uuid.UUID("00000000-0000-0000-0000-000000000010")],
    )
    assert user.status == "active"
    assert user.username == "Recovered"
    mock_db.rollback.assert_not_awaited()


@pytest.mark.asyncio
async def test_restore_from_backup_candidate_write_falls_back_when_rust_preflight_identity_mismatches(
    mock_db,
    monkeypatch,
    tmp_path,
    caplog,
):
    backup_root = tmp_path / "backups"
    backup_dir = backup_root / str(USER_ID)
    backup_dir.mkdir(parents=True)
    filename = "2026-04-18.tar.gz"
    _write_restore_archive(
        backup_dir / filename,
        {
            "user": {"username": "Recovered"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        },
    )
    user = SimpleNamespace(status="active", username="Old")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=user)
    mock_db.execute = AsyncMock(return_value=result)
    preflight = AsyncMock(
        return_value=_restore_archive_preflight_payload(user_id=uuid.uuid4(), filename=filename)
    )
    wipe_and_import = AsyncMock()
    enqueue = AsyncMock(return_value=RebuildQueueResult(queued_jobs=[], warnings=[]))

    monkeypatch.setattr("app.services.backup_restore._backup_dir", lambda _: backup_dir)
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.plan_candidate_restore_archive_preflight",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)
    monkeypatch.setattr("app.services.backup_restore.enqueue_vector_rebuilds", enqueue)
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    response = await restore_from_backup(mock_db, USER_ID, filename)

    assert response == {
        "status": "ok",
        "message": "Restore completed successfully",
        "queued_rebuild_jobs": [],
    }
    preflight.assert_awaited_once_with(user_id=USER_ID, filename=filename)
    wipe_and_import.assert_awaited_once()
    assert wipe_and_import.await_args.kwargs == {
        "retained_user_profile_ids": frozenset()
    }
    assert "Rust restore archive preflight failed; falling back to Python restore archive handling" in caplog.text
    assert user.status == "active"


@pytest.mark.asyncio
async def test_candidate_restore_upload_stage_falls_back_when_rust_payload_invalid(
    monkeypatch,
    caplog,
):
    filename = "2026-04-18.tar.gz"
    upload_stage = AsyncMock(return_value={"unexpected": "shape"})

    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.stage_candidate_restore_upload_files",
        upload_stage,
    )
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    staged = await _candidate_restore_upload_stage_or_false(
        user_id=USER_ID,
        filename=filename,
        upload_file_entries=[],
        uploads_dir_existed_before_stage=False,
    )

    assert staged is False
    upload_stage.assert_awaited_once_with(user_id=USER_ID, filename=filename)
    assert "Rust restore upload-stage failed; falling back to Python upload extraction" in caplog.text


@pytest.mark.asyncio
async def test_candidate_restore_upload_stage_falls_back_when_rust_identity_echo_mismatches(
    monkeypatch,
    caplog,
):
    filename = "2026-04-18.tar.gz"
    upload_stage = AsyncMock(
        return_value={
            "user_id": str(uuid.uuid4()),
            "filename": filename,
            "staged_files": [],
            "replaced_existing_uploads": False,
        }
    )

    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.stage_candidate_restore_upload_files",
        upload_stage,
    )
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    staged = await _candidate_restore_upload_stage_or_false(
        user_id=USER_ID,
        filename=filename,
        upload_file_entries=[],
        uploads_dir_existed_before_stage=False,
    )

    assert staged is False
    upload_stage.assert_awaited_once_with(user_id=USER_ID, filename=filename)
    assert "Rust restore upload-stage failed; falling back to Python upload extraction" in caplog.text


@pytest.mark.asyncio
async def test_candidate_restore_upload_stage_falls_back_when_rust_stage_drifts_from_python_plan(
    monkeypatch,
    caplog,
):
    filename = "2026-04-18.tar.gz"
    upload_stage = AsyncMock(
        return_value={
            "user_id": str(USER_ID),
            "filename": filename,
            "staged_files": [],
            "replaced_existing_uploads": False,
        }
    )

    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.stage_candidate_restore_upload_files",
        upload_stage,
    )
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    staged = await _candidate_restore_upload_stage_or_false(
        user_id=USER_ID,
        filename=filename,
        upload_file_entries=["uploads/images/photo.png"],
        uploads_dir_existed_before_stage=True,
    )

    assert staged is False
    upload_stage.assert_awaited_once_with(user_id=USER_ID, filename=filename)
    assert "Rust restore upload-stage response drifted from Python restore upload plan" in caplog.text


@pytest.mark.asyncio
async def test_candidate_import_upload_stage_uses_rust_payload_when_response_matches_python_plan(
    monkeypatch,
    tmp_path,
):
    filename = "import-user-incoming.tar.gz"
    upload_entries = ["uploads/rust-truth/photo.png"]
    storage_root = tmp_path / "storage"
    staged_file = storage_root / "uploads" / str(USER_ID) / "rust-truth" / "photo.png"
    staged_file.parent.mkdir(parents=True)
    staged_file.write_bytes(b"rust-staged")
    upload_stage = AsyncMock(
        return_value={
            "user_id": str(USER_ID),
            "filename": filename,
            "staged_files": upload_entries,
            "replaced_existing_uploads": False,
        }
    )

    monkeypatch.setattr(
        "app.services.backup_restore.stage_candidate_import_upload_files",
        upload_stage,
    )
    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)

    staged = await _candidate_import_upload_stage_or_false(
        user_id=USER_ID,
        filename=filename,
        upload_file_entries=upload_entries,
        uploads_dir_existed_before_stage=False,
    )

    assert staged is True
    upload_stage.assert_awaited_once_with(user_id=USER_ID, filename=filename)


@pytest.mark.asyncio
async def test_candidate_restore_upload_stage_falls_back_when_staged_files_are_not_visible(
    monkeypatch,
    tmp_path,
    caplog,
):
    filename = "2026-04-18.tar.gz"
    upload_entries = ["uploads/rust-truth/photo.png"]
    storage_root = tmp_path / "storage"
    upload_stage = AsyncMock(
        return_value={
            "user_id": str(USER_ID),
            "filename": filename,
            "staged_files": upload_entries,
            "replaced_existing_uploads": False,
        }
    )

    monkeypatch.setattr(
        "app.services.backup_restore.stage_candidate_restore_upload_files",
        upload_stage,
    )
    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    staged = await _candidate_restore_upload_stage_or_false(
        user_id=USER_ID,
        filename=filename,
        upload_file_entries=upload_entries,
        uploads_dir_existed_before_stage=False,
    )

    assert staged is False
    upload_stage.assert_awaited_once_with(user_id=USER_ID, filename=filename)
    assert (
        "Rust restore upload-stage response matched Python restore upload plan "
        "but staged files were not visible under the Python uploads directory"
    ) in caplog.text


@pytest.mark.asyncio
async def test_candidate_restore_upload_stage_uses_rust_payload_when_staged_files_are_visible(
    monkeypatch,
    tmp_path,
):
    filename = "2026-04-18.tar.gz"
    upload_entries = ["uploads/rust-truth/photo.png"]
    storage_root = tmp_path / "storage"
    staged_file = storage_root / "uploads" / str(USER_ID) / "rust-truth" / "photo.png"
    staged_file.parent.mkdir(parents=True)
    staged_file.write_bytes(b"rust-staged")
    upload_stage = AsyncMock(
        return_value={
            "user_id": str(USER_ID),
            "filename": filename,
            "staged_files": upload_entries,
            "replaced_existing_uploads": False,
        }
    )

    monkeypatch.setattr(
        "app.services.backup_restore.stage_candidate_restore_upload_files",
        upload_stage,
    )
    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)

    staged = await _candidate_restore_upload_stage_or_false(
        user_id=USER_ID,
        filename=filename,
        upload_file_entries=upload_entries,
        uploads_dir_existed_before_stage=False,
    )

    assert staged is True
    upload_stage.assert_awaited_once_with(user_id=USER_ID, filename=filename)


def test_same_effects_python_rollback_visibility_packet_matches_same_restore_effects(
    monkeypatch,
    tmp_path,
):
    staged_upload_files = ["uploads/rust-truth/photo.png"]
    storage_root = tmp_path / "storage"
    staged_file = storage_root / "uploads" / str(USER_ID) / "rust-truth" / "photo.png"
    staged_file.parent.mkdir(parents=True)
    staged_file.write_bytes(b"rust-staged")
    queued_rebuild_jobs = [
        {
            "character_id": "00000000-0000-0000-0000-000000000010",
            "job_id": "00000000-0000-0000-0000-000000000110",
        }
    ]

    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))

    packet = _candidate_restore_same_effects_python_rollback_visibility_packet(
        user_id=USER_ID,
        job_id="00000000-0000-0000-0000-000000000210",
        filename="2026-04-18.tar.gz",
        staged_upload_files=staged_upload_files,
        replaced_existing_uploads=True,
        queued_rebuild_jobs=queued_rebuild_jobs,
    )

    assert packet["python_visible_upload_paths"] == staged_upload_files
    assert _candidate_restore_same_effects_python_rollback_visibility_matches_packet(
        packet,
        user_id=USER_ID,
        job_id="00000000-0000-0000-0000-000000000210",
        filename="2026-04-18.tar.gz",
        staged_upload_files=staged_upload_files,
        replaced_existing_uploads=True,
        queued_rebuild_jobs=queued_rebuild_jobs,
    )


def test_same_effects_python_rollback_visibility_packet_rejects_fallback_reextraction(
    monkeypatch,
    tmp_path,
    caplog,
):
    staged_upload_files = ["uploads/rust-truth/photo.png"]
    storage_root = tmp_path / "storage"
    staged_file = storage_root / "uploads" / str(USER_ID) / "rust-truth" / "photo.png"
    staged_file.parent.mkdir(parents=True)
    staged_file.write_bytes(b"rust-staged")

    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    assert not _candidate_restore_same_effects_python_rollback_visibility_matches_packet(
        {
            "user_id": str(USER_ID),
            "job_id": "00000000-0000-0000-0000-000000000210",
            "filename": "2026-04-18.tar.gz",
            "staged_upload_files": staged_upload_files,
            "replaced_existing_uploads": True,
            "queued_rebuild_jobs": [],
            "python_rollback_route_target": "POST /api/v1/data/restore -> Python API rollback",
            "python_visible_upload_paths": staged_upload_files,
            "fallback_reextraction_observed": True,
            "orphan_upload_paths_observed": False,
        },
        user_id=USER_ID,
        job_id="00000000-0000-0000-0000-000000000210",
        filename="2026-04-18.tar.gz",
        staged_upload_files=staged_upload_files,
        replaced_existing_uploads=True,
        queued_rebuild_jobs=[],
    )
    assert "drifted from restore execution effects" in caplog.text


def test_same_effects_python_rollback_visibility_packet_reports_visible_subset(
    monkeypatch,
    tmp_path,
):
    staged_upload_files = [
        "uploads/rust-truth/photo.png",
        "uploads/rust-truth/missing.png",
        "uploads/../escape.png",
    ]
    storage_root = tmp_path / "storage"
    staged_file = storage_root / "uploads" / str(USER_ID) / "rust-truth" / "photo.png"
    staged_file.parent.mkdir(parents=True)
    staged_file.write_bytes(b"rust-staged")

    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))

    packet = _candidate_restore_same_effects_python_rollback_visibility_packet(
        user_id=USER_ID,
        job_id="00000000-0000-0000-0000-000000000210",
        filename="2026-04-18.tar.gz",
        staged_upload_files=staged_upload_files,
        replaced_existing_uploads=False,
        queued_rebuild_jobs=[],
    )

    assert packet["python_visible_upload_paths"] == ["uploads/rust-truth/photo.png"]
    assert not _candidate_restore_same_effects_python_rollback_visibility_matches_packet(
        packet,
        user_id=USER_ID,
        job_id="00000000-0000-0000-0000-000000000210",
        filename="2026-04-18.tar.gz",
        staged_upload_files=staged_upload_files,
        replaced_existing_uploads=False,
        queued_rebuild_jobs=[],
    )


def test_same_effects_python_rollback_visibility_packet_requires_visible_upload_paths(
    monkeypatch,
    tmp_path,
    caplog,
):
    staged_upload_files = ["uploads/rust-truth/missing.png"]
    storage_root = tmp_path / "storage"

    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    assert not _candidate_restore_same_effects_python_rollback_visibility_matches_packet(
        {
            "user_id": str(USER_ID),
            "job_id": "00000000-0000-0000-0000-000000000210",
            "filename": "2026-04-18.tar.gz",
            "staged_upload_files": staged_upload_files,
            "replaced_existing_uploads": False,
            "queued_rebuild_jobs": [],
            "python_rollback_route_target": "POST /api/v1/data/restore -> Python API rollback",
            "python_visible_upload_paths": staged_upload_files,
            "fallback_reextraction_observed": False,
            "orphan_upload_paths_observed": False,
        },
        user_id=USER_ID,
        job_id="00000000-0000-0000-0000-000000000210",
        filename="2026-04-18.tar.gz",
        staged_upload_files=staged_upload_files,
        replaced_existing_uploads=False,
        queued_rebuild_jobs=[],
    )
    assert "were not visible under the Python uploads directory" in caplog.text


@pytest.mark.asyncio
async def test_candidate_import_upload_stage_falls_back_when_rust_stage_drifts_from_python_plan(
    monkeypatch,
    caplog,
):
    filename = "import-user-incoming.tar.gz"
    upload_entries = ["uploads/rust-truth/photo.png"]
    upload_stage = AsyncMock(
        return_value={
            "user_id": str(USER_ID),
            "filename": filename,
            "staged_files": [],
            "replaced_existing_uploads": False,
        }
    )

    monkeypatch.setattr(
        "app.services.backup_restore.stage_candidate_import_upload_files",
        upload_stage,
    )
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    staged = await _candidate_import_upload_stage_or_false(
        user_id=USER_ID,
        filename=filename,
        upload_file_entries=upload_entries,
        uploads_dir_existed_before_stage=False,
    )

    assert staged is False
    upload_stage.assert_awaited_once_with(user_id=USER_ID, filename=filename)
    assert "Rust import upload-stage response drifted from Python import upload plan" in caplog.text


@pytest.mark.asyncio
async def test_wipe_and_import_candidate_import_uses_rust_upload_stage_when_upload_entries_exist(
    monkeypatch,
    tmp_path,
):
    archive_path = tmp_path / "import-user-incoming.tar.gz"
    _write_restore_archive(
        archive_path,
        {
            "user": {"username": "Recovered"},
        },
    )
    upload_entries = ["uploads/rust-truth/photo.png"]
    storage_root = tmp_path / "storage"
    staged_file = storage_root / "uploads" / str(USER_ID) / "rust-truth" / "photo.png"

    async def stage_import_upload_files(*, user_id, filename):
        staged_file.parent.mkdir(parents=True)
        staged_file.write_bytes(b"rust-staged")
        return {
            "user_id": str(USER_ID),
            "filename": archive_path.name,
            "staged_files": upload_entries,
            "replaced_existing_uploads": False,
        }

    upload_stage = AsyncMock(side_effect=stage_import_upload_files)
    delete_user_data = AsyncMock()
    load_default_profile_id = AsyncMock(return_value=None)
    import_table_data = AsyncMock()
    extract_upload_files = MagicMock()

    monkeypatch.setattr("app.services.backup_restore._delete_user_data", delete_user_data)
    monkeypatch.setattr(
        "app.services.backup_restore._load_default_profile_id",
        load_default_profile_id,
    )
    monkeypatch.setattr("app.services.backup_restore._import_table_data", import_table_data)
    monkeypatch.setattr("app.services.backup_restore._extract_upload_files", extract_upload_files)
    monkeypatch.setattr(
        "app.services.backup_restore.stage_candidate_import_upload_files",
        upload_stage,
    )
    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)

    db = MagicMock()
    db.flush = AsyncMock()
    await _wipe_and_import(
        db,
        USER_ID,
        {"user": {"username": "Recovered"}},
        lambda: tarfile.open(archive_path, "r:gz"),
        retained_user_profile_ids=frozenset(),
        candidate_import_filename=archive_path.name,
        candidate_import_upload_file_entries=upload_entries,
    )

    upload_stage.assert_awaited_once_with(user_id=USER_ID, filename=archive_path.name)
    extract_upload_files.assert_not_called()


@pytest.mark.asyncio
async def test_restore_from_backup_candidate_write_warns_when_rust_preflight_drifts_from_python_plan(
    mock_db,
    monkeypatch,
    tmp_path,
    caplog,
):
    backup_root = tmp_path / "backups"
    backup_dir = backup_root / str(USER_ID)
    backup_dir.mkdir(parents=True)
    filename = "2026-04-18.tar.gz"
    _write_restore_archive(
        backup_dir / filename,
        {
            "user": {"username": "Recovered"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        },
    )
    user = SimpleNamespace(status="active", username="Old")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=user)
    mock_db.execute = AsyncMock(return_value=result)
    drifted_payload = _restore_archive_preflight_payload()
    drifted_payload["import_table_rows"] = [
        {
            "table_name": "ai_characters",
            "row_count": 2,
        }
    ]
    preflight = AsyncMock(return_value=drifted_payload)
    wipe_and_import = AsyncMock()
    enqueue = AsyncMock(return_value=RebuildQueueResult(queued_jobs=[], warnings=[]))

    monkeypatch.setattr("app.services.backup_restore._backup_dir", lambda _: backup_dir)
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.plan_candidate_restore_archive_preflight",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)
    monkeypatch.setattr("app.services.backup_restore.enqueue_vector_rebuilds", enqueue)
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    response = await restore_from_backup(mock_db, USER_ID, filename)

    assert response == {
        "status": "ok",
        "message": "Restore completed successfully",
        "queued_rebuild_jobs": [],
    }
    preflight.assert_awaited_once_with(user_id=USER_ID, filename=filename)
    wipe_and_import.assert_awaited_once()
    assert wipe_and_import.await_args.kwargs == {
        "retained_user_profile_ids": frozenset()
    }
    assert user.status == "active"
    assert "Rust restore archive preflight drifted from Python restore import plan" in caplog.text


@pytest.mark.asyncio
async def test_import_user_data_candidate_write_warns_when_rust_archive_preflight_drifts_from_python_plan(
    mock_db,
    monkeypatch,
    tmp_path,
    caplog,
):
    storage_root = tmp_path / "storage"
    tmp_dir = storage_root / "tmp"
    tmp_dir.mkdir(parents=True)
    archive_path = tmp_dir / f"import-{USER_ID}-incoming.tar.gz"
    _write_restore_archive(
        archive_path,
        {
            "user": {"username": "Recovered"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        },
    )
    user = SimpleNamespace(status="active", username="Old")
    result = MagicMock()
    result.scalar_one = MagicMock(return_value=user)
    mock_db.execute = AsyncMock(return_value=result)
    drifted_payload = _restore_archive_preflight_payload(filename=archive_path.name)
    drifted_payload["upload_stage_would_replace_existing"] = True
    preflight = AsyncMock(return_value=drifted_payload)
    wipe_and_import = AsyncMock()
    enqueue = AsyncMock(return_value=RebuildQueueResult(queued_jobs=[], warnings=[]))

    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.plan_candidate_import_archive_preflight",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)
    monkeypatch.setattr("app.services.backup_restore.enqueue_vector_rebuilds", enqueue)
    caplog.set_level(logging.WARNING, logger="app.services.backup_restore")

    response = await import_user_data(mock_db, USER_ID, str(archive_path), mode="replace")

    assert response == {
        "status": "ok",
        "message": "Import (replace) completed",
        "queued_rebuild_jobs": [],
    }
    preflight.assert_awaited_once_with(user_id=USER_ID, filename=archive_path.name)
    wipe_and_import.assert_awaited_once()
    assert wipe_and_import.await_args.kwargs == {
        "retained_user_profile_ids": frozenset()
    }
    enqueue.assert_awaited_once_with(
        mock_db,
        USER_ID,
        [uuid.UUID("00000000-0000-0000-0000-000000000010")],
    )
    assert user.status == "active"
    assert user.username == "Recovered"
    assert "Rust import archive preflight drifted from Python import plan" in caplog.text


@pytest.mark.asyncio
async def test_restore_from_backup_candidate_write_falls_back_when_rust_archive_preflight_invalid(
    mock_db,
    monkeypatch,
    tmp_path,
):
    backup_root = tmp_path / "backups"
    backup_dir = backup_root / str(USER_ID)
    backup_dir.mkdir(parents=True)
    filename = "2026-04-18.tar.gz"
    _write_restore_archive(
        backup_dir / filename,
        {
            "user": {"username": "Recovered"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        },
    )
    user = SimpleNamespace(status="active", username="Old")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=user)
    mock_db.execute = AsyncMock(return_value=result)
    preflight = AsyncMock(return_value={"unexpected": "shape"})
    wipe_and_import = AsyncMock()
    enqueue = AsyncMock(return_value=RebuildQueueResult(queued_jobs=[], warnings=[]))

    monkeypatch.setattr("app.services.backup_restore._backup_dir", lambda _: backup_dir)
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.plan_candidate_restore_archive_preflight",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)
    monkeypatch.setattr("app.services.backup_restore.enqueue_vector_rebuilds", enqueue)

    response = await restore_from_backup(mock_db, USER_ID, filename)

    assert response == {
        "status": "ok",
        "message": "Restore completed successfully",
        "queued_rebuild_jobs": [],
    }
    preflight.assert_awaited_once_with(user_id=USER_ID, filename=filename)
    wipe_and_import.assert_awaited_once()
    assert wipe_and_import.await_args.kwargs == {
        "retained_user_profile_ids": frozenset()
    }
    enqueue.assert_awaited_once_with(
        mock_db,
        USER_ID,
        [uuid.UUID("00000000-0000-0000-0000-000000000010")],
    )
    assert user.status == "active"
    assert user.username == "Recovered"
    mock_db.rollback.assert_not_awaited()


@pytest.mark.asyncio
async def test_import_user_data_candidate_write_uses_rust_archive_preflight_shape_guard(
    mock_db,
    monkeypatch,
    tmp_path,
):
    storage_root = tmp_path / "storage"
    tmp_dir = storage_root / "tmp"
    tmp_dir.mkdir(parents=True)
    archive_path = tmp_dir / f"import-{USER_ID}-incoming.tar.gz"
    _write_restore_archive(
        archive_path,
        {
            "user": {"username": "Recovered"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        },
    )
    user = SimpleNamespace(status="active", username="Old")
    result = MagicMock()
    result.scalar_one = MagicMock(return_value=user)
    mock_db.execute = AsyncMock(return_value=result)
    archive_payload = _structured_archive(
        {
            "user": {"username": "Recovered"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        }
    )
    preflight = AsyncMock(
        return_value=_expected_restore_archive_preflight_payload(
            user_id=USER_ID,
            filename=archive_path.name,
            backup_data=archive_payload,
            upload_file_entries=[],
            uploads_dir_exists=False,
        )
    )
    wipe_and_import = AsyncMock()
    enqueue = AsyncMock(
        return_value=RebuildQueueResult(
            queued_jobs=[
                {
                    "character_id": "00000000-0000-0000-0000-000000000010",
                    "job_id": "00000000-0000-0000-0000-000000000110",
                }
            ],
            warnings=[],
        )
    )

    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.plan_candidate_import_archive_preflight",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)
    monkeypatch.setattr("app.services.backup_restore.enqueue_vector_rebuilds", enqueue)

    response = await import_user_data(mock_db, USER_ID, str(archive_path), mode="replace")

    assert response == {
        "status": "ok",
        "message": "Import (replace) completed",
        "queued_rebuild_jobs": [
            {
                "character_id": "00000000-0000-0000-0000-000000000010",
                "job_id": "00000000-0000-0000-0000-000000000110",
            }
        ],
    }
    preflight.assert_awaited_once_with(user_id=USER_ID, filename=archive_path.name)
    wipe_and_import.assert_awaited_once()
    assert wipe_and_import.await_args.kwargs == {
        "retained_user_profile_ids": frozenset(),
        "candidate_import_filename": archive_path.name,
        "candidate_import_upload_file_entries": [],
    }
    enqueue.assert_awaited_once_with(
        mock_db,
        USER_ID,
        [uuid.UUID("00000000-0000-0000-0000-000000000010")],
    )
    assert user.status == "active"
    assert user.username == "Recovered"
    mock_db.rollback.assert_not_awaited()


@pytest.mark.asyncio
async def test_import_user_data_candidate_write_falls_back_when_rust_archive_preflight_invalid(
    mock_db,
    monkeypatch,
    tmp_path,
):
    storage_root = tmp_path / "storage"
    tmp_dir = storage_root / "tmp"
    tmp_dir.mkdir(parents=True)
    archive_path = tmp_dir / f"import-{USER_ID}-incoming.tar.gz"
    _write_restore_archive(
        archive_path,
        {
            "user": {"username": "Recovered"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        },
    )
    user = SimpleNamespace(status="active", username="Old")
    result = MagicMock()
    result.scalar_one = MagicMock(return_value=user)
    mock_db.execute = AsyncMock(return_value=result)
    preflight = AsyncMock(return_value={"unexpected": "shape"})
    wipe_and_import = AsyncMock()
    enqueue = AsyncMock(return_value=RebuildQueueResult(queued_jobs=[], warnings=[]))

    monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(storage_root))
    monkeypatch.setattr("app.services.backup_restore.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.backup_restore.plan_candidate_import_archive_preflight",
        preflight,
    )
    monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)
    monkeypatch.setattr("app.services.backup_restore.enqueue_vector_rebuilds", enqueue)

    response = await import_user_data(mock_db, USER_ID, str(archive_path), mode="replace")

    assert response == {
        "status": "ok",
        "message": "Import (replace) completed",
        "queued_rebuild_jobs": [],
    }
    preflight.assert_awaited_once_with(user_id=USER_ID, filename=archive_path.name)
    wipe_and_import.assert_awaited_once()
    assert wipe_and_import.await_args.kwargs == {
        "retained_user_profile_ids": frozenset()
    }
    enqueue.assert_awaited_once_with(
        mock_db,
        USER_ID,
        [uuid.UUID("00000000-0000-0000-0000-000000000010")],
    )
    assert user.status == "active"
    assert user.username == "Recovered"
    mock_db.rollback.assert_not_awaited()


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_uses_batch_rust_followup(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    rust_enqueue = AsyncMock(
        return_value={
            "queued_jobs": [
                {
                    "character_id": "00000000-0000-0000-0000-000000000010",
                    "job_id": "00000000-0000-0000-0000-000000000110",
                },
                {
                    "character_id": "00000000-0000-0000-0000-000000000011",
                    "job_id": "00000000-0000-0000-0000-000000000111",
                },
            ],
            "warnings": [],
        }
    )
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        rust_enqueue,
    )

    result = await enqueue_vector_rebuilds(
        mock_db,
        USER_ID,
        [
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
            uuid.UUID("00000000-0000-0000-0000-000000000011"),
        ],
    )

    rust_enqueue.assert_awaited_once_with(
        user_id=USER_ID,
        character_ids=[
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
            uuid.UUID("00000000-0000-0000-0000-000000000011"),
        ],
    )
    assert result.queued_jobs == [
        {
            "character_id": "00000000-0000-0000-0000-000000000010",
            "job_id": "00000000-0000-0000-0000-000000000110",
        },
        {
            "character_id": "00000000-0000-0000-0000-000000000011",
            "job_id": "00000000-0000-0000-0000-000000000111",
        },
    ]
    assert result.warnings == []
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_invalid_rust_followup_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [{"character_id": "00000000-0000-0000-0000-000000000010"}],
                "warnings": ["warn"],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_unexpected_top_level_key(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [],
                "extra": "unexpected",
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_missing_warnings_key(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ]
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_unexpected_queued_job_key(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                        "extra": "unexpected",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_invalid_character_id_uuid(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "not-a-uuid",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_invalid_job_id_uuid(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "not-a-uuid",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_nil_followup_ids(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000000",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_filters_nil_character_ids_before_rust_followup(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    rust_enqueue = AsyncMock(
        return_value={
            "queued_jobs": [
                {
                    "character_id": "00000000-0000-0000-0000-000000000010",
                    "job_id": "00000000-0000-0000-0000-000000000110",
                }
            ],
            "warnings": [],
        }
    )
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        rust_enqueue,
    )

    result = await enqueue_vector_rebuilds(
        mock_db,
        USER_ID,
        [
            uuid.UUID("00000000-0000-0000-0000-000000000000"),
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
        ],
    )

    rust_enqueue.assert_awaited_once_with(
        user_id=USER_ID,
        character_ids=[uuid.UUID("00000000-0000-0000-0000-000000000010")],
    )
    assert result.queued_jobs == [
        {
            "character_id": "00000000-0000-0000-0000-000000000010",
            "job_id": "00000000-0000-0000-0000-000000000110",
        }
    ]
    assert result.warnings == []


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_unrequested_character_id(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000099",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_duplicate_character_id(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    },
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000111",
                    },
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_reordered_queued_jobs(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000011",
                        "job_id": "00000000-0000-0000-0000-000000000111",
                    },
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    },
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [
                uuid.UUID("00000000-0000-0000-0000-000000000010"),
                uuid.UUID("00000000-0000-0000-0000-000000000011"),
            ],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_missing_job_without_warning(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [
                uuid.UUID("00000000-0000-0000-0000-000000000010"),
                uuid.UUID("00000000-0000-0000-0000-000000000011"),
            ],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_spurious_warning(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": ["warning without a missing requested character"],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_accepts_partial_requested_jobs(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [
                    "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000011: ownership gate violation"
                ],
            }
        ),
    )

    result = await enqueue_vector_rebuilds(
        mock_db,
        USER_ID,
        [
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
            uuid.UUID("00000000-0000-0000-0000-000000000011"),
        ],
    )

    assert result.queued_jobs == [
        {
            "character_id": "00000000-0000-0000-0000-000000000010",
            "job_id": "00000000-0000-0000-0000-000000000110",
        }
    ]
    assert result.warnings == [
        "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000011: ownership gate violation"
    ]


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_returns_empty_without_characters(mock_db, monkeypatch):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    rust_enqueue = AsyncMock()
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        rust_enqueue,
    )

    result = await enqueue_vector_rebuilds(mock_db, USER_ID, [])

    assert result.queued_jobs == []
    assert result.warnings == []
    rust_enqueue.assert_not_awaited()


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_disabled_python_emitter_returns_warnings(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "shadow")
    monkeypatch.setattr(
        "app.services.backup_restore.settings.PYTHON_MEMORY_REBUILD_EMITTER_ENABLED",
        False,
    )
    kiq = AsyncMock()
    monkeypatch.setattr(
        "app.services.memory_rebuild.memory_rebuild_task.kiq",
        kiq,
    )

    result = await enqueue_vector_rebuilds(
        mock_db,
        USER_ID,
        [
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
            uuid.UUID("00000000-0000-0000-0000-000000000011"),
        ],
    )

    assert result.queued_jobs == []
    assert result.warnings == [
        "Failed to queue vector rebuild for character "
        "00000000-0000-0000-0000-000000000010: "
        "python_memory_rebuild_emitter_disabled",
        "Failed to queue vector rebuild for character "
        "00000000-0000-0000-0000-000000000011: "
        "python_memory_rebuild_emitter_disabled",
    ]
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    kiq.assert_not_awaited()
