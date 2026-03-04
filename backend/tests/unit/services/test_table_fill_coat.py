"""Unit tests for CoAT parsing, data mapping, and variable substitution in table_fill."""

import uuid

import pytest

from app.services.table_fill import (
    _extract_coat_call,
    _map_coat_data,
    _parse_coat_instructions,
    _parse_coat_response,
    _substitute_vars,
    _record_to_coat_row,
    _build_coat_table_data,
    _build_coat_vars,
)
from app.schemas.table_fill import TableFillInstruction


# ---------------------------------------------------------------------------
# _extract_coat_call — JSON extraction with raw_decode
# ---------------------------------------------------------------------------


class TestExtractCoatCall:
    def test_simple_object(self):
        text = '{"0": "hello", "1": "world"}'
        result = _extract_coat_call(text, 0)
        assert result == {"0": "hello", "1": "world"}

    def test_nested_braces(self):
        text = '{"0": "f(x)={y})", "1": "ok"}'
        result = _extract_coat_call(text, 0)
        assert result == {"0": "f(x)={y})", "1": "ok"}

    def test_value_with_closing_paren(self):
        """Values containing }) should not break extraction."""
        text = 'insertRow(0, {"0": "func(a}) done", "1": "test"})'
        brace_pos = text.index("{")
        result = _extract_coat_call(text, brace_pos)
        assert result == {"0": "func(a}) done", "1": "test"}

    def test_invalid_json(self):
        text = "{invalid json"
        result = _extract_coat_call(text, 0)
        assert result is None

    def test_empty_object(self):
        result = _extract_coat_call("{}", 0)
        assert result == {}


# ---------------------------------------------------------------------------
# _parse_coat_instructions — instruction parsing
# ---------------------------------------------------------------------------


class TestParseCoatInstructions:
    def test_insert_row(self):
        text = 'insertRow(0, {"0": "hello", "1": "world"})'
        result = _parse_coat_instructions(text)
        assert len(result) == 1
        assert result[0] == ("insert", [0, {"0": "hello", "1": "world"}])

    def test_update_row(self):
        text = 'updateRow(1, 0, {"0": "updated"})'
        result = _parse_coat_instructions(text)
        assert len(result) == 1
        assert result[0] == ("update", [1, 0, {"0": "updated"}])

    def test_delete_row(self):
        text = "deleteRow(2, 1)"
        result = _parse_coat_instructions(text)
        assert len(result) == 1
        assert result[0] == ("delete", [2, 1])

    def test_multiple_instructions(self):
        text = """
insertRow(0, {"0": "new"})
updateRow(1, 0, {"0": "changed"})
deleteRow(2, 0)
"""
        result = _parse_coat_instructions(text)
        assert len(result) == 3
        assert result[0][0] == "insert"
        assert result[1][0] == "update"
        assert result[2][0] == "delete"

    def test_values_with_special_chars(self):
        """JSON values containing }) should be parsed correctly."""
        text = 'insertRow(0, {"0": "f(x)}) test", "1": "ok"})'
        result = _parse_coat_instructions(text)
        assert len(result) == 1
        assert result[0][1][1]["0"] == "f(x)}) test"

    def test_empty_content(self):
        result = _parse_coat_instructions("")
        assert result == []

    def test_no_instructions(self):
        result = _parse_coat_instructions("just some text without instructions")
        assert result == []


# ---------------------------------------------------------------------------
# _map_coat_data — column-index to field mapping
# ---------------------------------------------------------------------------


class TestMapCoatData:
    def test_basic_mapping(self):
        columns = [
            {"key": "name", "typed_field": "name"},
            {"key": "desc", "typed_field": None},
        ]
        result = _map_coat_data({"0": "Alice", "1": "A person"}, columns, builtin=True)
        assert result["name"] == "Alice"
        assert result["content"]["desc"] == "A person"

    def test_custom_table_no_typed_fields(self):
        """For custom tables, typed_field values go into content."""
        columns = [
            {"key": "name", "typed_field": "name"},
            {"key": "desc"},
        ]
        result = _map_coat_data({"0": "Alice", "1": "A person"}, columns, builtin=False)
        assert "name" not in result  # typed_field NOT extracted for custom
        assert result["content"]["name"] == "Alice"
        assert result["content"]["desc"] == "A person"

    def test_out_of_range_index(self):
        columns = [{"key": "name"}]
        result = _map_coat_data({"0": "ok", "5": "extra"}, columns, builtin=True)
        assert result["content"]["name"] == "ok"
        assert result["content"]["col_5"] == "extra"

    def test_non_numeric_key(self):
        columns = [{"key": "name"}]
        result = _map_coat_data({"0": "ok", "extra_key": "val"}, columns, builtin=True)
        assert result["content"]["name"] == "ok"
        assert result["content"]["extra_key"] == "val"

    def test_empty_data(self):
        result = _map_coat_data({}, [], builtin=True)
        assert result == {"content": {}}


# ---------------------------------------------------------------------------
# _parse_coat_response — full CoAT response parsing
# ---------------------------------------------------------------------------


class TestParseCoatResponse:
    def test_full_response(self):
        uid1 = uuid.uuid4()
        uid2 = uuid.uuid4()
        content = """
<thought>User mentioned a new friend.</thought>
<content>
<tableEdit>
<!-- insertRow(0, {"0": "Bob", "1": "friend"}) -->
<!-- updateRow(1, 0, {"0": "updated mood"}) -->
<!-- deleteRow(0, 0) -->
</tableEdit>
</content>
"""
        table_index_map = {0: "characters", 1: "mental_state"}
        row_id_map = {"characters": [uid1], "mental_state": [uid2]}
        column_maps = {
            "characters": [
                {"key": "name", "typed_field": "name"},
                {"key": "relationship"},
            ],
            "mental_state": [{"key": "mood"}],
        }
        result = _parse_coat_response(content, table_index_map, row_id_map, column_maps)

        assert result.thought == "User mentioned a new friend."
        assert len(result.instructions) == 3

        ins = result.instructions[0]
        assert ins.op == "insert"
        assert ins.table == "characters"
        assert ins.data["name"] == "Bob"

        upd = result.instructions[1]
        assert upd.op == "update"
        assert upd.table == "mental_state"
        assert upd.record_id == uid2

        dlt = result.instructions[2]
        assert dlt.op == "delete"
        assert dlt.table == "characters"
        assert dlt.record_id == uid1

    def test_no_thought(self):
        content = "<tableEdit>insertRow(0, {\"0\": \"test\"})</tableEdit>"
        result = _parse_coat_response(
            content, {0: "tasks"}, {}, {"tasks": [{"key": "title"}]},
        )
        assert result.thought is None
        assert len(result.instructions) == 1

    def test_empty_table_edit(self):
        content = "<thought>Nothing to do.</thought><tableEdit></tableEdit>"
        result = _parse_coat_response(content, {}, {}, {})
        assert result.thought == "Nothing to do."
        assert result.instructions == []

    def test_unknown_table_index_skipped(self):
        content = '<tableEdit>insertRow(99, {"0": "test"})</tableEdit>'
        result = _parse_coat_response(
            content, {0: "tasks"}, {}, {"tasks": [{"key": "title"}]},
        )
        assert result.instructions == []

    def test_out_of_range_row_skipped(self):
        content = '<tableEdit>updateRow(0, 5, {"0": "test"})</tableEdit>'
        result = _parse_coat_response(
            content, {0: "tasks"}, {"tasks": [uuid.uuid4()]},
            {"tasks": [{"key": "title"}]},
        )
        assert result.instructions == []

    def test_think_tag_alternative(self):
        """<think> should also be recognized as thought."""
        content = "<think>Analyzing...</think><tableEdit></tableEdit>"
        result = _parse_coat_response(content, {}, {}, {})
        assert result.thought == "Analyzing..."


# ---------------------------------------------------------------------------
# _substitute_vars — single-pass CoAT variable replacement
# ---------------------------------------------------------------------------


class TestSubstituteVars:
    def test_legacy_vars(self):
        result = _substitute_vars(
            "Hello {character_name}, {table_desc}",
            {"name": "Alice"},
            "world_anchor",
        )
        assert result == "Hello Alice, world_anchor"

    def test_magic_vars_basic(self):
        result = _substitute_vars(
            "Tables: {{table_data}}\nStory: {{conversation}}\nExtra: {{character_extra}}",
            {"name": "Alice"},
            "desc",
            coat_vars={
                "{{table_data}}": "TABLE_DATA",
                "{{conversation}}": "STORY",
                "{{user_profile}}": "",
                "{{user_name}}": "Tester",
                "{{character_extra}}": "EXTRA",
                "{{extension}}": "",
            },
        )
        assert "TABLE_DATA" in result
        assert "STORY" in result
        assert "EXTRA" in result

    def test_legacy_dollar_vars_backward_compat(self):
        """Legacy $X placeholders should still be resolved via magic var mapping."""
        result = _substitute_vars(
            "Tables: $0\nStory: $1\nExtra: $4",
            {"name": "Alice"},
            "desc",
            coat_vars={
                "{{table_data}}": "TABLE_DATA",
                "{{conversation}}": "STORY",
                "{{user_profile}}": "",
                "{{user_name}}": "Tester",
                "{{character_extra}}": "EXTRA",
                "{{extension}}": "",
            },
        )
        assert "TABLE_DATA" in result
        assert "STORY" in result
        assert "EXTRA" in result

    def test_no_cascading_expansion(self):
        """If {{table_data}} expands to content containing '{{conversation}}', it must NOT be expanded."""
        result = _substitute_vars(
            "Data: {{table_data}} | Story: {{conversation}}",
            {"name": "X"},
            "",
            coat_vars={
                "{{table_data}}": "evil content with {{conversation}} inside",
                "{{conversation}}": "REAL_STORY",
                "{{user_profile}}": "",
                "{{user_name}}": "Tester",
                "{{character_extra}}": "",
                "{{extension}}": "",
            },
        )
        # {{table_data}} should contain the literal "{{conversation}}", not "REAL_STORY"
        assert "evil content with {{conversation}} inside" in result
        assert result.count("REAL_STORY") == 1  # only the actual {{conversation}} replacement

    def test_no_cascading_expansion_legacy(self):
        """Legacy $0 expanding to content with $1 must not cascade."""
        result = _substitute_vars(
            "Data: $0 | Story: $1",
            {"name": "X"},
            "",
            coat_vars={
                "{{table_data}}": "evil content with $1 inside",
                "{{conversation}}": "REAL_STORY",
                "{{user_profile}}": "",
                "{{user_name}}": "Tester",
                "{{character_extra}}": "",
                "{{extension}}": "",
            },
        )
        assert "evil content with $1 inside" in result
        assert result.count("REAL_STORY") == 1

    def test_coat_vars_none_skips(self):
        result = _substitute_vars(
            "{{table_data}} should remain",
            {"name": "X"},
            "",
            coat_vars=None,
        )
        assert "{{table_data}} should remain" == result


# ---------------------------------------------------------------------------
# _record_to_coat_row
# ---------------------------------------------------------------------------


class TestRecordToCoatRow:
    def test_basic(self):
        record = {
            "id": str(uuid.uuid4()),
            "version": 1,
            "content": {"location": "Tokyo", "time_period": "modern"},
            "name": "Alice",
        }
        columns = [
            {"key": "name", "typed_field": "name"},
            {"key": "location"},
            {"key": "time_period"},
        ]
        result = _record_to_coat_row(record, columns)
        assert result["0"] == "Alice"
        assert result["1"] == "Tokyo"
        assert result["2"] == "modern"

    def test_missing_values(self):
        record = {"id": str(uuid.uuid4()), "version": 1, "content": {}}
        columns = [{"key": "missing_col"}]
        result = _record_to_coat_row(record, columns)
        assert result["0"] == ""


# ---------------------------------------------------------------------------
# _build_coat_table_data
# ---------------------------------------------------------------------------


class TestBuildCoatTableData:
    def test_basic_output_format(self):
        table_names = ["tasks"]
        memory_data = {
            "tasks": [
                {"id": str(uuid.uuid4()), "version": 1, "content": {"detail": "test"}, "title": "Buy milk"},
            ],
        }
        scheme_tables = {
            "tasks": {
                "display_name": "任务与计划",
                "columns": [
                    {"key": "task_code", "typed_field": "title", "name": "任务", "description": "任务描述"},
                    {"key": "detail", "name": "详情", "description": "任务详情"},
                ],
                "rules": {},
                "checks": "",
            },
        }
        result = _build_coat_table_data(table_names, memory_data, scheme_tables)
        assert "[0:任务与计划]" in result

    def test_contains_column_keys_and_rows(self):
        result = _build_coat_table_data(
            ["tasks"],
            {"tasks": [{"id": str(uuid.uuid4()), "version": 1, "content": {}, "task_code": "T-1"}]},
            {
                "tasks": {
                    "display_name": "任务",
                    "columns": [{"key": "task_code", "name": "任务编号", "description": ""}],
                    "rules": {},
                    "checks": "",
                },
            },
        )
        assert "task_code" in result
        assert "Row 0:" in result

    def test_empty_table(self):
        result = _build_coat_table_data(
            ["custom"],
            {"custom": []},
            {"custom": {"display_name": "自定义", "columns": [], "rules": {}, "checks": ""}},
        )
        assert "为空" in result or "初始化" in result


# ---------------------------------------------------------------------------
# _build_coat_vars
# ---------------------------------------------------------------------------


class TestBuildCoatVars:
    def test_injects_bound_profile_name_and_character_name(self):
        vars_map = _build_coat_vars(
            messages=[{"role": "user", "content": "你好"}],
            memory_data={},
            table_names=[],
            character_info={"name": "小夜"},
            table_scheme_tables=None,
            user_context={
                "username": "测试人设",
                "persona": "理性",
                "signature": "保持冷静",
                "birthday": "2000-01-01",
            },
        )

        assert vars_map["{{user_name}}"] == "测试人设"
        assert "当前会话绑定人设用户名：测试人设" in vars_map["{{user_profile}}"]
        assert "当前会话绑定角色名：小夜" in vars_map["{{user_profile}}"]
        assert "不得使用“User”或“用户”等泛称" in vars_map["{{user_profile}}"]

    def test_fallback_user_name_when_user_context_missing(self):
        vars_map = _build_coat_vars(
            messages=[],
            memory_data={},
            table_names=[],
            character_info={"name": "角色A"},
            table_scheme_tables=None,
            user_context={},
        )

        assert vars_map["{{user_name}}"] == "用户"
        assert "当前会话绑定人设用户名：用户" in vars_map["{{user_profile}}"]
