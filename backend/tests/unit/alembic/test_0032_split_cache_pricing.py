from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock


MIGRATION_PATH = (
    Path(__file__).resolve().parents[3]
    / "alembic"
    / "versions"
    / "0032_split_cache_pricing.py"
)


def _load_module() -> ModuleType:
    spec = spec_from_file_location("migration_0032_split_cache_pricing", MIGRATION_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load migration module")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_upgrade_splits_cache_pricing_columns() -> None:
    module = _load_module()
    mock_op = MagicMock()
    module.op = mock_op

    module.upgrade()

    renamed_columns = {
        (call.args[0], call.args[1], call.kwargs.get("new_column_name"))
        for call in mock_op.alter_column.call_args_list
    }
    added_columns = {
        (call.args[0], call.args[1].name)
        for call in mock_op.add_column.call_args_list
    }

    assert (
        "model_presets",
        "cached_input_price_per_million",
        "cache_read_input_price_per_million",
    ) in renamed_columns
    assert (
        "token_usage_ledger",
        "cached_prompt_tokens",
        "cache_read_prompt_tokens",
    ) in renamed_columns
    assert (
        "token_usage_daily",
        "total_cached_prompt_tokens",
        "total_cache_read_prompt_tokens",
    ) in renamed_columns
    assert (
        "model_presets",
        "cache_write_input_price_per_million",
    ) in added_columns
    assert (
        "token_usage_ledger",
        "cache_write_prompt_tokens",
    ) in added_columns
    assert (
        "token_usage_ledger",
        "has_split_cache_tokens",
    ) in added_columns
    assert (
        "token_usage_daily",
        "total_cache_write_prompt_tokens",
    ) in added_columns


def test_downgrade_restores_legacy_column_names() -> None:
    module = _load_module()
    mock_op = MagicMock()
    module.op = mock_op

    module.downgrade()

    renamed_columns = {
        (call.args[0], call.args[1], call.kwargs.get("new_column_name"))
        for call in mock_op.alter_column.call_args_list
    }
    dropped_columns = {
        (call.args[0], call.args[1])
        for call in mock_op.drop_column.call_args_list
    }

    assert (
        "model_presets",
        "cache_read_input_price_per_million",
        "cached_input_price_per_million",
    ) in renamed_columns
    assert (
        "token_usage_ledger",
        "cache_read_prompt_tokens",
        "cached_prompt_tokens",
    ) in renamed_columns
    assert (
        "token_usage_daily",
        "total_cache_read_prompt_tokens",
        "total_cached_prompt_tokens",
    ) in renamed_columns
    assert ("model_presets", "cache_write_input_price_per_million") in dropped_columns
    assert ("token_usage_ledger", "cache_write_prompt_tokens") in dropped_columns
    assert ("token_usage_ledger", "has_split_cache_tokens") in dropped_columns
    assert ("token_usage_daily", "total_cache_write_prompt_tokens") in dropped_columns
