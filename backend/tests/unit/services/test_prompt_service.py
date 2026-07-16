"""Unit tests for app.services.prompt -- variable resolver and assembler."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.prompt import (
    resolve_variables,
    resolve_variables_with_segments,
    extract_variables,
    extract_variables_with_params,
    assemble_prompt,
    assemble_prompt_with_segments,
    collect_template_params,
    get_int_param,
    RenderedBlock,
    rendered_blocks_to_messages,
    rendered_blocks_to_text,
    _parse_params,
    load_bound_template_blocks,
    load_template_config,
)
from app.exceptions import ValidationError


# ---------------------------------------------------------------------------
# resolve_variables
# ---------------------------------------------------------------------------

class TestResolveVariables:
    def test_basic_substitution(self):
        text = "Today is {{system.date}}"
        ctx = {"system": {"date": "2026-02-10"}}
        assert resolve_variables(text, ctx) == "Today is 2026-02-10"

    def test_multiple_namespaces(self):
        text = "Hello {{user.name}}, model={{api.model}}"
        ctx = {"user": {"name": "Alice"}, "api": {"model": "gpt-4"}}
        assert resolve_variables(text, ctx) == "Hello Alice, model=gpt-4"

    def test_unknown_namespace_left_asis(self):
        text = "{{unknown.key}} stays"
        ctx = {"system": {"date": "x"}}
        assert resolve_variables(text, ctx) == "{{unknown.key}} stays"

    def test_unknown_key_left_asis(self):
        text = "{{system.missing}} stays"
        ctx = {"system": {"date": "x"}}
        assert resolve_variables(text, ctx) == "{{system.missing}} stays"

    def test_empty_context(self):
        text = "{{a.b}} and {{c.d}}"
        assert resolve_variables(text, {}) == "{{a.b}} and {{c.d}}"

    def test_no_placeholders(self):
        text = "No variables here"
        assert resolve_variables(text, {"system": {"date": "2026"}}) == "No variables here"

    def test_empty_text(self):
        assert resolve_variables("", {"system": {"date": "x"}}) == ""

    def test_non_string_value_cast(self):
        text = "Count: {{stats.count}}"
        ctx = {"stats": {"count": 42}}
        assert resolve_variables(text, ctx) == "Count: 42"

    def test_multiple_same_placeholder(self):
        text = "{{x.y}} and {{x.y}}"
        ctx = {"x": {"y": "val"}}
        assert resolve_variables(text, ctx) == "val and val"

    def test_nested_braces_not_matched(self):
        text = "{{{system.date}}}"
        ctx = {"system": {"date": "OK"}}
        result = resolve_variables(text, ctx)
        # The regex matches the inner {{system.date}}, so result is "{OK}"
        assert "OK" in result

    def test_parameterized_variable_resolved(self):
        text = "Memory: {{memory.structured_hits(max_tokens=500)}}"
        ctx = {"memory": {"structured_hits": "short summary"}}
        assert resolve_variables(text, ctx) == "Memory: short summary"

    def test_parameterized_variable_unknown_left_asis(self):
        text = "{{unknown.key(count=5)}}"
        assert resolve_variables(text, {}) == "{{unknown.key(count=5)}}"

    def test_mixed_plain_and_parameterized(self):
        text = "{{system.date}} and {{chat.recent_messages(count=10)}}"
        ctx = {"system": {"date": "2026-02-14"}, "chat": {"recent_messages": "[msgs]"}}
        assert resolve_variables(text, ctx) == "2026-02-14 and [msgs]"

    def test_deprecated_memory_summary_raises(self):
        with pytest.raises(ValueError, match="memory.structured_hits"):
            resolve_variables("{{memory.summary}}", {"memory": {"structured_hits": "text"}})

    def test_deprecated_rag_context_raises(self):
        with pytest.raises(ValueError, match="memory.chat_hits"):
            resolve_variables("{{rag.context}}", {"memory": {"chat_hits": "text"}})


class TestResolveVariablesWithSegments:
    def test_marks_resolved_and_plain_segments(self):
        text = "Today {{system.date}} / {{chat.current_input}}"
        ctx = {"system": {"date": "2026-02-14"}}
        resolved, segments = resolve_variables_with_segments(text, ctx)

        assert resolved == "Today 2026-02-14 / {{chat.current_input}}"
        assert [s.kind for s in segments] == [
            "text",
            "resolved_variable",
            "text",
            "unresolved_variable",
        ]
        assert segments[1].full_key == "system.date"
        assert segments[3].full_key == "chat.current_input"

    def test_deprecated_variable_raises(self):
        with pytest.raises(ValueError, match="memory.structured_hits"):
            resolve_variables_with_segments("{{memory.summary}}", {"memory": {"structured_hits": "x"}})


# ---------------------------------------------------------------------------
# extract_variables
# ---------------------------------------------------------------------------

class TestExtractVariables:
    def test_extracts_pairs(self):
        text = "{{a.b}} and {{c.d}}"
        pairs = extract_variables(text)
        assert ("a", "b") in pairs
        assert ("c", "d") in pairs
        assert len(pairs) == 2

    def test_no_variables(self):
        assert extract_variables("plain text") == []

    def test_parameterized_returns_only_ns_key(self):
        text = "{{chat.recent_messages(count=10)}}"
        pairs = extract_variables(text)
        assert pairs == [("chat", "recent_messages")]


class TestExtractVariablesWithParams:
    def test_plain_variable(self):
        text = "{{system.date}}"
        result = extract_variables_with_params(text)
        assert result == [("system", "date", {})]

    def test_parameterized_variable(self):
        text = "{{memory.structured_hits(max_tokens=500)}}"
        result = extract_variables_with_params(text)
        assert result == [("memory", "structured_hits", {"max_tokens": "500"})]

    def test_multiple_params(self):
        text = "{{chat.recent_messages(count=10, format=short)}}"
        result = extract_variables_with_params(text)
        assert len(result) == 1
        ns, key, params = result[0]
        assert ns == "chat"
        assert key == "recent_messages"
        assert params == {"count": "10", "format": "short"}

    def test_mixed(self):
        text = "{{system.date}} and {{chat.recent_messages(count=5)}}"
        result = extract_variables_with_params(text)
        assert len(result) == 2
        assert result[0] == ("system", "date", {})
        assert result[1] == ("chat", "recent_messages", {"count": "5"})


class TestParseParams:
    def test_none(self):
        assert _parse_params(None) == {}

    def test_empty(self):
        assert _parse_params("") == {}

    def test_single_param(self):
        assert _parse_params("count=10") == {"count": "10"}

    def test_multiple_params(self):
        assert _parse_params("count=10,format=short") == {"count": "10", "format": "short"}

    def test_whitespace_tolerance(self):
        assert _parse_params(" count = 10 , format = short ") == {"count": "10", "format": "short"}


# ---------------------------------------------------------------------------
# Helper: create mock PromptBlock
# ---------------------------------------------------------------------------

def _make_block(
    order_no: int = 0,
    enabled: bool = True,
    content: str = "Hello",
    role: str = "system",
    title: str = "Block",
) -> MagicMock:
    block = MagicMock()
    block.id = uuid.uuid4()
    block.order_no = order_no
    block.enabled = enabled
    block.content = content
    block.role = role
    block.title = title
    return block


def _scalar_result(value) -> MagicMock:
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


def _scheme_with_template(template_id: uuid.UUID) -> MagicMock:
    scheme = MagicMock()
    scheme.template_id = template_id
    scheme.model_preset_id = None
    return scheme


def _template_record(
    template_id: uuid.UUID,
    *,
    model_preset_id: uuid.UUID | None = None,
) -> MagicMock:
    template = MagicMock()
    template.id = template_id
    template.model_preset_id = model_preset_id
    return template


def _scalars_result(values: list) -> MagicMock:
    result = MagicMock()
    result.scalars.return_value.all.return_value = values
    return result


def _assert_owned_template_query(db: MagicMock, call_index: int) -> None:
    statement = str(db.execute.await_args_list[call_index].args[0])
    assert "prompt_templates.user_id" in statement
    assert "prompt_templates.scope" in statement


class TestBoundTemplateOwnership:
    @pytest.mark.asyncio
    async def test_blocks_reject_external_direct_template_binding(self):
        db = MagicMock()
        db.execute = AsyncMock(
            side_effect=[
                _scalar_result(None),
                _scalar_result(uuid.uuid4()),
                _scalar_result(None),
            ]
        )

        with pytest.raises(ValidationError, match="Invalid chat prompt template"):
            await load_bound_template_blocks(
                db,
                user_id=uuid.uuid4(),
                character_id=uuid.uuid4(),
            )
        _assert_owned_template_query(db, 2)

    @pytest.mark.asyncio
    async def test_blocks_reject_external_scheme_binding(self):
        db = MagicMock()
        db.execute = AsyncMock(
            side_effect=[
                _scalar_result(uuid.uuid4()),
                _scalar_result(None),
                _scalar_result(None),
            ]
        )

        with pytest.raises(ValidationError, match="Invalid chat prompt scheme"):
            await load_bound_template_blocks(
                db,
                user_id=uuid.uuid4(),
                character_id=uuid.uuid4(),
            )

    @pytest.mark.asyncio
    async def test_blocks_reject_external_template_linked_by_owned_scheme(self):
        template_id = uuid.uuid4()
        db = MagicMock()
        db.execute = AsyncMock(
            side_effect=[
                _scalar_result(uuid.uuid4()),
                _scalar_result(_scheme_with_template(template_id)),
                _scalar_result(None),
            ]
        )

        with pytest.raises(ValidationError, match="Invalid chat prompt template"):
            await load_bound_template_blocks(
                db,
                user_id=uuid.uuid4(),
                character_id=uuid.uuid4(),
            )
        _assert_owned_template_query(db, 2)

    @pytest.mark.asyncio
    async def test_blocks_load_owned_direct_template(self):
        template_id = uuid.uuid4()
        template = _template_record(template_id)
        block = _make_block()
        db = MagicMock()
        db.execute = AsyncMock(
            side_effect=[
                _scalar_result(None),
                _scalar_result(template_id),
                _scalar_result(template),
                _scalars_result([block]),
            ]
        )

        result = await load_bound_template_blocks(
            db,
            user_id=uuid.uuid4(),
            character_id=uuid.uuid4(),
        )

        assert result == [block]
        _assert_owned_template_query(db, 2)

    @pytest.mark.asyncio
    async def test_config_rejects_external_direct_template_binding(self):
        db = MagicMock()
        db.execute = AsyncMock(
            side_effect=[
                _scalar_result(None),
                _scalar_result(uuid.uuid4()),
                _scalar_result(None),
            ]
        )

        with pytest.raises(ValidationError, match="Invalid chat prompt template"):
            await load_template_config(
                db,
                user_id=uuid.uuid4(),
                character_id=uuid.uuid4(),
            )
        _assert_owned_template_query(db, 2)

    @pytest.mark.asyncio
    async def test_config_rejects_external_scheme_binding(self):
        db = MagicMock()
        db.execute = AsyncMock(
            side_effect=[
                _scalar_result(uuid.uuid4()),
                _scalar_result(None),
                _scalar_result(None),
            ]
        )

        with pytest.raises(ValidationError, match="Invalid chat prompt scheme"):
            await load_template_config(
                db,
                user_id=uuid.uuid4(),
                character_id=uuid.uuid4(),
            )

    @pytest.mark.asyncio
    async def test_config_rejects_external_template_linked_by_owned_scheme(self):
        template_id = uuid.uuid4()
        db = MagicMock()
        db.execute = AsyncMock(
            side_effect=[
                _scalar_result(uuid.uuid4()),
                _scalar_result(_scheme_with_template(template_id)),
                _scalar_result(None),
            ]
        )

        with pytest.raises(ValidationError, match="Invalid chat prompt template"):
            await load_template_config(
                db,
                user_id=uuid.uuid4(),
                character_id=uuid.uuid4(),
            )
        _assert_owned_template_query(db, 2)

    @pytest.mark.asyncio
    async def test_config_loads_owned_template_linked_by_owned_scheme(self):
        template_id = uuid.uuid4()
        preset_id = uuid.uuid4()
        scheme = _scheme_with_template(template_id)
        scheme.id = uuid.uuid4()
        scheme.temperature = 0.7
        scheme.top_p = 0.9
        scheme.max_tokens = 2048
        scheme.reasoning_effort = "medium"
        scheme.enable_thinking = True
        template = _template_record(template_id, model_preset_id=preset_id)
        db = MagicMock()
        db.execute = AsyncMock(
            side_effect=[
                _scalar_result(scheme.id),
                _scalar_result(scheme),
                _scalar_result(template),
            ]
        )

        result = await load_template_config(
            db,
            user_id=uuid.uuid4(),
            character_id=uuid.uuid4(),
        )

        assert result == {
            "model_preset_id": preset_id,
            "temperature": 0.7,
            "top_p": 0.9,
            "max_tokens": 2048,
            "reasoning_effort": "medium",
            "enable_thinking": True,
            "template_id": template_id,
            "scheme_id": scheme.id,
        }
        _assert_owned_template_query(db, 2)


# ---------------------------------------------------------------------------
# assemble_prompt -- sorting and filtering
# ---------------------------------------------------------------------------

class TestAssemblePrompt:
    def test_filters_disabled_blocks(self):
        blocks = [
            _make_block(order_no=0, enabled=True, content="A"),
            _make_block(order_no=1, enabled=False, content="B"),
            _make_block(order_no=2, enabled=True, content="C"),
        ]
        rendered = assemble_prompt(blocks)
        assert len(rendered) == 2
        assert rendered[0].content == "A"
        assert rendered[1].content == "C"

    def test_sorts_by_order_no(self):
        blocks = [
            _make_block(order_no=3, content="Third"),
            _make_block(order_no=1, content="First"),
            _make_block(order_no=2, content="Second"),
        ]
        rendered = assemble_prompt(blocks)
        assert [r.content for r in rendered] == ["First", "Second", "Third"]

    def test_resolves_variables_in_content(self):
        blocks = [_make_block(content="Date: {{system.date}}")]
        ctx = {"system": {"date": "2026-02-10"}}
        rendered = assemble_prompt(blocks, context=ctx)
        assert rendered[0].content == "Date: 2026-02-10"

    def test_no_context_leaves_vars_unresolved(self):
        blocks = [_make_block(content="{{system.date}}")]
        rendered = assemble_prompt(blocks)
        assert rendered[0].content == "{{system.date}}"

    def test_empty_blocks(self):
        rendered = assemble_prompt([])
        assert rendered == []


class TestAssemblePromptWithSegments:
    def test_returns_segment_metadata(self):
        blocks = [_make_block(content="U={{user.name}} X={{chat.current_input}}")]
        ctx = {"user": {"name": "Alice"}}

        rendered = assemble_prompt_with_segments(blocks, context=ctx)

        assert len(rendered) == 1
        assert rendered[0].content == "U=Alice X={{chat.current_input}}"
        assert rendered[0].segments is not None
        kinds = [seg.kind for seg in rendered[0].segments or []]
        assert "resolved_variable" in kinds
        assert "unresolved_variable" in kinds


# ---------------------------------------------------------------------------
# rendered_blocks_to_text
# ---------------------------------------------------------------------------

class TestRenderedBlocksToText:
    def test_concatenates_system_blocks(self):
        blocks = [
            RenderedBlock(uuid.uuid4(), "system", "A", "Hello", 0),
            RenderedBlock(uuid.uuid4(), "user", "B", "World", 1),
            RenderedBlock(uuid.uuid4(), "system", "C", "Bye", 2),
        ]
        text = rendered_blocks_to_text(blocks)
        assert text == "Hello\n\nBye"

    def test_empty_blocks(self):
        assert rendered_blocks_to_text([]) == ""

    def test_no_system_blocks(self):
        blocks = [RenderedBlock(uuid.uuid4(), "user", "A", "text", 0)]
        assert rendered_blocks_to_text(blocks) == ""


class TestRenderedBlocksToMessages:
    def test_sorts_by_order_and_keeps_supported_roles(self):
        blocks = [
            RenderedBlock(uuid.uuid4(), "assistant", "A", "reply", 3),
            RenderedBlock(uuid.uuid4(), "user", "U", "hello", 2),
            RenderedBlock(uuid.uuid4(), "system", "S", "persona", 1),
        ]

        messages = rendered_blocks_to_messages(blocks)

        assert [(m.role, m.content) for m in messages] == [
            ("system", "persona"),
            ("user", "hello"),
            ("assistant", "reply"),
        ]

    def test_filters_unsupported_roles_and_empty_content(self):
        blocks = [
            RenderedBlock(uuid.uuid4(), "system", "S", "ok", 0),
            RenderedBlock(uuid.uuid4(), "tool", "T", "should drop", 1),
            RenderedBlock(uuid.uuid4(), "user", "U", "   ", 2),
            RenderedBlock(uuid.uuid4(), "assistant", "A", "  answer  ", 3),
        ]

        messages = rendered_blocks_to_messages(blocks)

        assert [(m.role, m.content) for m in messages] == [
            ("system", "ok"),
            ("assistant", "answer"),
        ]

    def test_normalizes_role_casing(self):
        blocks = [
            RenderedBlock(uuid.uuid4(), " User ", "U", "hi", 0),
        ]

        messages = rendered_blocks_to_messages(blocks)

        assert len(messages) == 1
        assert messages[0].role == "user"


# ---------------------------------------------------------------------------
# collect_template_params
# ---------------------------------------------------------------------------

class TestCollectTemplateParams:
    def test_single_block_with_params(self):
        blocks = [_make_block(content="{{memory.structured_hits(max_tokens=500)}}")]
        result = collect_template_params(blocks)
        assert result == {"memory.structured_hits": {"max_tokens": "500"}}

    def test_multiple_blocks(self):
        blocks = [
            _make_block(order_no=0, content="{{memory.structured_hits(max_tokens=300)}}"),
            _make_block(order_no=1, content="{{chat.recent_messages(count=20)}}"),
        ]
        result = collect_template_params(blocks)
        assert result == {
            "memory.structured_hits": {"max_tokens": "300"},
            "chat.recent_messages": {"count": "20"},
        }

    def test_later_occurrence_overrides(self):
        blocks = [
            _make_block(order_no=0, content="{{memory.structured_hits(max_tokens=300)}}"),
            _make_block(order_no=1, content="{{memory.structured_hits(max_tokens=800)}}"),
        ]
        result = collect_template_params(blocks)
        assert result == {"memory.structured_hits": {"max_tokens": "800"}}

    def test_disabled_blocks_excluded(self):
        blocks = [
            _make_block(enabled=False, content="{{memory.structured_hits(max_tokens=999)}}"),
            _make_block(enabled=True, content="{{system.date}}"),
        ]
        result = collect_template_params(blocks)
        assert result == {}

    def test_no_params_returns_empty(self):
        blocks = [_make_block(content="{{system.date}} and {{user.username}}")]
        result = collect_template_params(blocks)
        assert result == {}

    def test_empty_blocks(self):
        assert collect_template_params([]) == {}


# ---------------------------------------------------------------------------
# get_int_param
# ---------------------------------------------------------------------------

class TestGetIntParam:
    def test_returns_value_when_present(self):
        params = {"memory.structured_hits": {"max_tokens": "500"}}
        assert get_int_param(params, "memory.structured_hits", "max_tokens", 2000) == 500

    def test_returns_default_when_key_missing(self):
        params = {}
        assert get_int_param(params, "memory.structured_hits", "max_tokens", 2000) == 2000

    def test_returns_default_when_param_missing(self):
        params = {"memory.structured_hits": {"other": "x"}}
        assert get_int_param(params, "memory.structured_hits", "max_tokens", 2000) == 2000

    def test_returns_default_on_non_int(self):
        params = {"memory.structured_hits": {"max_tokens": "abc"}}
        assert get_int_param(params, "memory.structured_hits", "max_tokens", 2000) == 2000

    def test_clamps_below_min(self):
        params = {"chat.recent_messages": {"count": "0"}}
        assert get_int_param(
            params, "chat.recent_messages", "count", 10, min_val=1,
        ) == 1

    def test_clamps_above_max(self):
        params = {"chat.recent_messages": {"count": "200"}}
        assert get_int_param(
            params, "chat.recent_messages", "count", 10, min_val=1, max_val=100,
        ) == 100

    def test_no_clamp_when_bounds_none(self):
        params = {"memory.structured_hits": {"max_tokens": "99999"}}
        assert get_int_param(
            params, "memory.structured_hits", "max_tokens", 2000, min_val=1,
        ) == 99999

    def test_negative_value_clamped_to_min(self):
        params = {"memory.structured_hits": {"max_tokens": "-5"}}
        assert get_int_param(
            params, "memory.structured_hits", "max_tokens", 2000, min_val=1,
        ) == 1
