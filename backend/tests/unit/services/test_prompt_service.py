"""Unit tests for app.services.prompt -- variable resolver, assembler, token trimmer."""

import uuid
from unittest.mock import MagicMock

import pytest

from app.services.prompt import (
    resolve_variables,
    extract_variables,
    extract_variables_with_params,
    estimate_tokens,
    assemble_prompt,
    trim_to_budget,
    RenderedBlock,
    rendered_blocks_to_text,
    _parse_params,
)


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
        text = "Memory: {{memory.summary(max_tokens=500)}}"
        ctx = {"memory": {"summary": "short summary"}}
        assert resolve_variables(text, ctx) == "Memory: short summary"

    def test_parameterized_variable_unknown_left_asis(self):
        text = "{{unknown.key(count=5)}}"
        assert resolve_variables(text, {}) == "{{unknown.key(count=5)}}"

    def test_mixed_plain_and_parameterized(self):
        text = "{{system.date}} and {{chat.recent_messages(count=10)}}"
        ctx = {"system": {"date": "2026-02-14"}, "chat": {"recent_messages": "[msgs]"}}
        assert resolve_variables(text, ctx) == "2026-02-14 and [msgs]"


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
        text = "{{memory.summary(max_tokens=500)}}"
        result = extract_variables_with_params(text)
        assert result == [("memory", "summary", {"max_tokens": "500"})]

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
# estimate_tokens
# ---------------------------------------------------------------------------

class TestEstimateTokens:
    def test_basic_estimate(self):
        # ~4 chars per token
        text = "a" * 100
        result = estimate_tokens(text)
        assert result == 25

    def test_minimum_is_one(self):
        assert estimate_tokens("") == 1
        assert estimate_tokens("ab") == 1

    def test_longer_text(self):
        text = "x" * 400
        assert estimate_tokens(text) == 100


# ---------------------------------------------------------------------------
# Helper: create mock PromptBlock
# ---------------------------------------------------------------------------

def _make_block(
    order_no: int = 0,
    priority: int = 50,
    enabled: bool = True,
    content: str = "Hello",
    role: str = "system",
    title: str = "Block",
) -> MagicMock:
    block = MagicMock()
    block.id = uuid.uuid4()
    block.order_no = order_no
    block.priority = priority
    block.enabled = enabled
    block.content = content
    block.role = role
    block.title = title
    return block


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

    def test_with_max_tokens_triggers_trimming(self):
        blocks = [
            _make_block(order_no=0, priority=100, content="x" * 100),  # ~25 tokens
            _make_block(order_no=1, priority=10, content="y" * 100),   # ~25 tokens
        ]
        # Budget only allows ~25 tokens, so the low-priority block should be trimmed
        rendered = assemble_prompt(blocks, max_tokens=26)
        assert len(rendered) == 1
        assert rendered[0].content == "x" * 100

    def test_without_max_tokens_no_trimming(self):
        blocks = [
            _make_block(order_no=0, priority=10, content="a" * 100),
            _make_block(order_no=1, priority=10, content="b" * 100),
        ]
        rendered = assemble_prompt(blocks, max_tokens=None)
        assert len(rendered) == 2


# ---------------------------------------------------------------------------
# trim_to_budget
# ---------------------------------------------------------------------------

class TestTrimToBudget:
    def _rb(self, content: str, priority: int, order_no: int = 0) -> RenderedBlock:
        return RenderedBlock(
            block_id=uuid.uuid4(),
            role="system",
            title="t",
            content=content,
            priority=priority,
            order_no=order_no,
        )

    def test_no_trimming_needed(self):
        blocks = [self._rb("short", 50)]
        result = trim_to_budget(blocks, max_tokens=100)
        assert len(result) == 1
        assert result[0].trimmed is False

    def test_trims_lowest_priority_first(self):
        blocks = [
            self._rb("a" * 40, priority=100, order_no=0),  # 10 tokens
            self._rb("b" * 40, priority=10, order_no=1),   # 10 tokens
            self._rb("c" * 40, priority=50, order_no=2),   # 10 tokens
        ]
        # Total = 30 tokens, budget = 20 -> trim 10 tokens
        result = trim_to_budget(blocks, max_tokens=20)
        # Should trim priority=10 first
        assert len(result) == 2
        contents = [r.content for r in result]
        assert "b" * 40 not in contents
        assert "a" * 40 in contents
        assert "c" * 40 in contents

    def test_preserves_original_order(self):
        blocks = [
            self._rb("first", priority=100, order_no=0),
            self._rb("second" * 100, priority=10, order_no=1),
            self._rb("third", priority=80, order_no=2),
        ]
        result = trim_to_budget(blocks, max_tokens=10)
        # Result should maintain original order of kept blocks
        orders = [r.order_no for r in result]
        assert orders == sorted(orders)

    def test_trim_all_if_budget_zero(self):
        blocks = [self._rb("text", priority=50)]
        result = trim_to_budget(blocks, max_tokens=0)
        assert len(result) == 0

    def test_sets_trimmed_flag(self):
        blocks = [
            self._rb("a" * 40, priority=100),
            self._rb("b" * 40, priority=10),
        ]
        trim_to_budget(blocks, max_tokens=11)
        # The trimmed block should have trimmed=True
        assert blocks[1].trimmed is True


# ---------------------------------------------------------------------------
# rendered_blocks_to_text
# ---------------------------------------------------------------------------

class TestRenderedBlocksToText:
    def test_concatenates_system_blocks(self):
        blocks = [
            RenderedBlock(uuid.uuid4(), "system", "A", "Hello", 50, 0),
            RenderedBlock(uuid.uuid4(), "user", "B", "World", 50, 1),
            RenderedBlock(uuid.uuid4(), "system", "C", "Bye", 50, 2),
        ]
        text = rendered_blocks_to_text(blocks)
        assert text == "Hello\n\nBye"

    def test_empty_blocks(self):
        assert rendered_blocks_to_text([]) == ""

    def test_no_system_blocks(self):
        blocks = [RenderedBlock(uuid.uuid4(), "user", "A", "text", 50, 0)]
        assert rendered_blocks_to_text(blocks) == ""
