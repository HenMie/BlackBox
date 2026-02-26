"""Unit tests for app.services.prompt_variables -- registry and context builder."""

import pytest

from app.services.prompt_variables import (
    VARIABLE_DEFINITIONS,
    VariableDefinition,
    ParameterDefinition,
    get_variable_definitions,
)


class TestVariableDefinitions:
    def test_total_count(self):
        assert len(VARIABLE_DEFINITIONS) == 16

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


    def test_current_input_scope_is_chat_only(self):
        current_input = next(
            v for v in VARIABLE_DEFINITIONS
            if v.namespace == "chat" and v.key == "current_input"
        )
        assert current_input.scopes == ("chat",)


class TestGetVariableDefinitions:
    def test_no_scope_returns_all(self):
        result = get_variable_definitions()
        assert len(result) == 16

    def test_chat_scope(self):
        result = get_variable_definitions("chat")
        assert len(result) > 0
        for v in result:
            assert "chat" in v.scopes

    def test_diary_scope(self):
        result = get_variable_definitions("diary")
        assert len(result) > 0
        for v in result:
            assert "diary" in v.scopes
        # api.model and api.provider are chat-only
        keys = {f"{v.namespace}.{v.key}" for v in result}
        assert "api.model" not in keys
        assert "api.provider" not in keys

    def test_moment_scope(self):
        result = get_variable_definitions("moment")
        assert len(result) > 0
        for v in result:
            assert "moment" in v.scopes

    def test_unknown_scope_returns_empty(self):
        result = get_variable_definitions("nonexistent")
        assert result == []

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
