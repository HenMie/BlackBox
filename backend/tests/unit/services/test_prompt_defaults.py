"""Unit tests for the prompt_defaults service layer."""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.prompt import PromptBlock, PromptTemplate
from app.services.prompt_defaults import (
    DEFAULT_BLOCKS_HASH,
    DEFAULT_PROMPT_TEMPLATE_CONFIG,
    _compute_blocks_hash,
    check_template_not_default,
    ensure_default_prompt_templates,
)
from tests.conftest import USER_ID


def _make_template(**overrides) -> PromptTemplate:
    defaults = dict(
        id=uuid.UUID("00000000-0000-0000-0000-000000000050"),
        user_id=USER_ID,
        name="Test Template",
        scope="chat",
        is_default=False,
        temperature=0.7,
        top_p=1.0,
        max_tokens=4096,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    tpl = PromptTemplate()
    for k, v in defaults.items():
        setattr(tpl, k, v)
    return tpl


# ---------------------------------------------------------------------------
# check_template_not_default
# ---------------------------------------------------------------------------

class TestCheckTemplateNotDefault:
    """Tests for the immutability guard."""

    def test_non_default_passes(self):
        tpl = _make_template(is_default=False)
        # Should not raise
        check_template_not_default(tpl)

    def test_default_raises_value_error(self):
        tpl = _make_template(is_default=True)
        with pytest.raises(ValueError, match="Cannot modify default template"):
            check_template_not_default(tpl)


# ---------------------------------------------------------------------------
# _compute_blocks_hash
# ---------------------------------------------------------------------------

class TestComputeBlocksHash:
    """Tests for deterministic block hashing."""

    def test_same_blocks_same_hash(self):
        blocks = [
            {"role": "system", "title": "A", "content": "Hello", "enabled": True, "order_no": 0, "priority": 100},
            {"role": "system", "title": "B", "content": "World", "enabled": True, "order_no": 1, "priority": 90},
        ]
        assert _compute_blocks_hash(blocks) == _compute_blocks_hash(blocks)

    def test_different_content_different_hash(self):
        blocks_a = [
            {"role": "system", "title": "A", "content": "Hello", "enabled": True, "order_no": 0, "priority": 100},
        ]
        blocks_b = [
            {"role": "system", "title": "A", "content": "Changed", "enabled": True, "order_no": 0, "priority": 100},
        ]
        assert _compute_blocks_hash(blocks_a) != _compute_blocks_hash(blocks_b)

    def test_order_independence(self):
        """Blocks are sorted by order_no before hashing, so input order doesn't matter."""
        blocks_ordered = [
            {"role": "system", "title": "A", "content": "First", "enabled": True, "order_no": 0, "priority": 100},
            {"role": "system", "title": "B", "content": "Second", "enabled": True, "order_no": 1, "priority": 90},
        ]
        blocks_reversed = list(reversed(blocks_ordered))
        assert _compute_blocks_hash(blocks_ordered) == _compute_blocks_hash(blocks_reversed)

    def test_hash_is_sha256(self):
        blocks = [
            {"role": "system", "title": "A", "content": "Test", "enabled": True, "order_no": 0, "priority": 50},
        ]
        h = _compute_blocks_hash(blocks)
        assert len(h) == 64  # SHA-256 hex digest


# ---------------------------------------------------------------------------
# JSON config loading
# ---------------------------------------------------------------------------

class TestDefaultConfigLoading:
    """Tests for the JSON config at module load time."""

    def test_config_loads_three_scopes(self):
        assert len(DEFAULT_PROMPT_TEMPLATE_CONFIG) == 3
        scopes = {cfg["scope"] for cfg in DEFAULT_PROMPT_TEMPLATE_CONFIG}
        assert scopes == {"chat", "diary", "moment"}

    def test_each_scope_has_blocks(self):
        for cfg in DEFAULT_PROMPT_TEMPLATE_CONFIG:
            assert len(cfg["blocks"]) > 0, f"Scope {cfg['scope']} has no blocks"
            for block in cfg["blocks"]:
                for key in ("role", "title", "content", "enabled", "order_no", "priority"):
                    assert key in block, f"Block missing key '{key}' in scope {cfg['scope']}"

    def test_blocks_hash_precomputed_for_all_scopes(self):
        assert set(DEFAULT_BLOCKS_HASH.keys()) == {"chat", "diary", "moment"}
        for scope, h in DEFAULT_BLOCKS_HASH.items():
            assert len(h) == 64, f"Hash for {scope} is not SHA-256"


# ---------------------------------------------------------------------------
# ensure_default_prompt_templates
# ---------------------------------------------------------------------------

class TestEnsureDefaultPromptTemplates:
    """Tests for auto-create logic."""

    @pytest.mark.asyncio
    async def test_creates_missing_scopes(self):
        session = AsyncMock()
        session.commit = AsyncMock()
        session.flush = AsyncMock()
        added_objects: list[object] = []
        session.add = MagicMock(side_effect=lambda obj: added_objects.append(obj))

        # Simulate: no existing defaults
        exists_result = MagicMock()
        exists_result.all = MagicMock(return_value=[])
        session.execute = AsyncMock(return_value=exists_result)

        async def _flush_side_effect():
            for obj in added_objects:
                if isinstance(obj, PromptTemplate) and getattr(obj, "id", None) is None:
                    obj.id = uuid.uuid4()

        session.flush = AsyncMock(side_effect=_flush_side_effect)

        created = await ensure_default_prompt_templates(session, USER_ID)

        template_count = sum(isinstance(obj, PromptTemplate) for obj in added_objects)
        block_count = sum(isinstance(obj, PromptBlock) for obj in added_objects)
        expected_block_count = sum(len(cfg["blocks"]) for cfg in DEFAULT_PROMPT_TEMPLATE_CONFIG)

        assert created is True
        assert template_count == 3
        assert block_count == expected_block_count
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_skips_existing_scopes(self):
        session = AsyncMock()
        session.commit = AsyncMock()
        session.add = MagicMock()

        # All 3 scopes already exist
        exists_result = MagicMock()
        exists_result.all = MagicMock(return_value=[("chat",), ("diary",), ("moment",)])
        session.execute = AsyncMock(return_value=exists_result)

        created = await ensure_default_prompt_templates(session, USER_ID)

        assert created is False
        session.add.assert_not_called()
        session.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_creates_only_missing_scope(self):
        session = AsyncMock()
        session.commit = AsyncMock()
        session.flush = AsyncMock()
        added_objects: list[object] = []
        session.add = MagicMock(side_effect=lambda obj: added_objects.append(obj))

        # chat and diary exist, moment is missing
        exists_result = MagicMock()
        exists_result.all = MagicMock(return_value=[("chat",), ("diary",)])
        session.execute = AsyncMock(return_value=exists_result)

        async def _flush_side_effect():
            for obj in added_objects:
                if isinstance(obj, PromptTemplate) and getattr(obj, "id", None) is None:
                    obj.id = uuid.uuid4()

        session.flush = AsyncMock(side_effect=_flush_side_effect)

        created = await ensure_default_prompt_templates(session, USER_ID)

        template_count = sum(isinstance(obj, PromptTemplate) for obj in added_objects)
        assert created is True
        assert template_count == 1  # Only moment created

        # Verify it was the moment template
        tpl = next(obj for obj in added_objects if isinstance(obj, PromptTemplate))
        assert tpl.scope == "moment"
