"""Unit tests for app.services.prompt_variables -- registry and context builder."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.prompt_variables import (
    VARIABLE_DEFINITIONS,
    VariableDefinition,
    ParameterDefinition,
    build_system_time_context,
    build_variable_context,
    get_variable_definitions,
)
from tests.conftest import CHAR_ID, USER_ID


class TestVariableDefinitions:
    def test_total_count(self):
        assert len(VARIABLE_DEFINITIONS) == 15

    def test_all_have_required_fields(self):
        for v in VARIABLE_DEFINITIONS:
            assert v.namespace, f"Missing namespace for {v}"
            assert v.key, f"Missing key for {v}"
            assert v.description_key, f"Missing description_key for {v}"
            assert len(v.scopes) > 0, f"Empty scopes for {v.namespace}.{v.key}"

    def test_full_key_format(self):
        for v in VARIABLE_DEFINITIONS:
            expected = f"{v.namespace}.{v.key}"
            assert expected == f"{v.namespace}.{v.key}"

    def test_namespaces_present(self):
        namespaces = {v.namespace for v in VARIABLE_DEFINITIONS}
        assert namespaces == {"system", "user", "api", "memory", "chat"}

    def test_parameterized_variables_exist(self):
        with_params = [v for v in VARIABLE_DEFINITIONS if v.parameters]
        assert len(with_params) == 2
        keys = {f"{v.namespace}.{v.key}" for v in with_params}
        assert keys == {"memory.structured_hits", "chat.recent_messages"}

    def test_parameter_definitions(self):
        memory_structured_hits = next(
            v for v in VARIABLE_DEFINITIONS
            if v.namespace == "memory" and v.key == "structured_hits"
        )
        assert len(memory_structured_hits.parameters) == 1
        p = memory_structured_hits.parameters[0]
        assert p.name == "max_tokens"
        assert p.type == "int"
        assert p.default == "2000"
        assert p.min_value is None
        assert p.max_value is None

    def test_recent_messages_parameter_definitions(self):
        recent_msgs = next(
            v for v in VARIABLE_DEFINITIONS
            if v.namespace == "chat" and v.key == "recent_messages"
        )
        assert len(recent_msgs.parameters) == 1
        p = recent_msgs.parameters[0]
        assert p.name == "count"
        assert p.type == "int"
        assert p.default == "10"
        assert p.min_value == 1
        assert p.max_value == 100


    def test_all_variables_are_unified_across_scopes(self):
        expected_scopes = ("chat", "diary", "moment")
        for v in VARIABLE_DEFINITIONS:
            assert v.scopes == expected_scopes

    def test_current_input_scope_is_unified(self):
        current_input = next(
            v for v in VARIABLE_DEFINITIONS
            if v.namespace == "chat" and v.key == "current_input"
        )
        assert current_input.scopes == ("chat", "diary", "moment")


class TestGetVariableDefinitions:
    def test_no_scope_returns_all(self):
        result = get_variable_definitions()
        assert len(result) == 15

    def test_chat_scope(self):
        result = get_variable_definitions("chat")
        assert len(result) == 15

    def test_diary_scope(self):
        result = get_variable_definitions("diary")
        assert len(result) == 15

    def test_moment_scope(self):
        result = get_variable_definitions("moment")
        assert len(result) == 15

    def test_unknown_scope_still_returns_full_catalog(self):
        result = get_variable_definitions("nonexistent")
        assert len(result) == 15

    def test_chat_includes_all_expected(self):
        result = get_variable_definitions("chat")
        keys = {f"{v.namespace}.{v.key}" for v in result}
        assert "system.date" in keys
        assert "system.character_name" in keys
        assert "user.username" in keys
        assert "api.model" in keys
        assert "memory.structured_hits" in keys
        assert "memory.chat_hits" in keys
        assert "chat.recent_messages" in keys
        assert "chat.current_input" in keys
        assert "chat.recent_summary" in keys


class TestBuildVariableContext:
    @pytest.mark.asyncio
    async def test_defaults_to_empty_strings_for_defined_variables(self, mock_db):
        mock_character = MagicMock()
        mock_character.name = "TestChar"
        char_result = MagicMock()
        char_result.scalar_one_or_none = MagicMock(return_value=mock_character)
        mock_db.execute = AsyncMock(return_value=char_result)

        with patch(
            "app.services.user_profile.load_user_profile_context",
            new_callable=AsyncMock,
            return_value={},
        ):
            context = await build_variable_context(
                mock_db,
                USER_ID,
                CHAR_ID,
                scope="chat",
            )

        assert context["api"]["model"] == ""
        assert context["api"]["provider"] == ""
        assert context["memory"]["structured_hits"] == ""
        assert context["memory"]["chat_hits"] == ""
        assert context["chat"]["recent_messages"] == ""
        assert context["chat"]["recent_summary"] == ""
        assert context["chat"]["current_input"] == ""

    @pytest.mark.asyncio
    async def test_overrides_defaults_with_provided_values(self, mock_db):
        mock_character = MagicMock()
        mock_character.name = "TestChar"
        char_result = MagicMock()
        char_result.scalar_one_or_none = MagicMock(return_value=mock_character)
        mock_db.execute = AsyncMock(return_value=char_result)

        with patch(
            "app.services.user_profile.load_user_profile_context",
            new_callable=AsyncMock,
            return_value={"username": "Alice"},
        ):
            context = await build_variable_context(
                mock_db,
                USER_ID,
                CHAR_ID,
                scope="diary",
                adapter=MagicMock(model="gpt-test", provider="openai"),
                structured_hits_text="structured",
                chat_hits_text="chat-hits",
                recent_messages_text="[user] hello",
                recent_summary_text="summary",
                current_input_text="input",
            )

        assert context["user"]["username"] == "Alice"
        assert context["api"]["model"] == "gpt-test"
        assert context["memory"]["structured_hits"] == "structured"
        assert context["memory"]["chat_hits"] == "chat-hits"
        assert context["chat"]["recent_messages"] == "[user] hello"
        assert context["chat"]["recent_summary"] == "summary"
        assert context["chat"]["current_input"] == "input"

    @pytest.mark.asyncio
    async def test_system_timezone_respects_user_timezone(self, mock_db):
        char_result = MagicMock()
        char_result.scalar_one_or_none = MagicMock(return_value=None)
        mock_db.execute = AsyncMock(return_value=char_result)

        with patch(
            "app.services.user_profile.load_user_profile_context",
            new_callable=AsyncMock,
            return_value={},
        ):
            context = await build_variable_context(
                mock_db,
                USER_ID,
                None,
                scope="chat",
                user_timezone="Asia/Shanghai",
            )

        assert context["system"]["timezone"] == "Asia/Shanghai"


class TestBuildSystemTimeContext:
    def test_invalid_timezone_falls_back_to_utc(self):
        ctx = build_system_time_context("Invalid/Timezone")
        assert ctx["timezone"] == "UTC"
