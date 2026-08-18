from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

import pytest


MIGRATION_PATH = (
    Path(__file__).resolve().parents[3]
    / "alembic"
    / "versions"
    / "0039_remove_retired_model_configuration.py"
)


def _load_module() -> ModuleType:
    spec = spec_from_file_location(
        "migration_0039_remove_retired_model_configuration",
        MIGRATION_PATH,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load migration module")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_upgrade_removes_retired_data_and_enforces_current_types() -> None:
    module = _load_module()
    mock_op = MagicMock()
    module.op = mock_op

    assert len(module.revision) <= 32
    module.upgrade()

    statements = "\n".join(call.args[0] for call in mock_op.execute.call_args_list)
    assert "DELETE FROM user_model_profiles" in statements
    assert "DELETE FROM admin_model_task_defaults" in statements
    assert "DELETE FROM token_usage_ledger" in statements
    assert "DELETE FROM admin_audit_logs" in statements
    assert "DELETE FROM model_presets" in statements
    assert "SET model_preset_id = (config->>'model_preset_id')::uuid" in statements
    assert "'embedding', 'embed', 'embeddings', 'rerank', 'reranker'" in statements

    mock_op.add_column.assert_called_once()
    assert mock_op.add_column.call_args.args[0] == "user_model_profiles"
    assert mock_op.add_column.call_args.args[1].name == "model_preset_id"
    assert [call.args[1] for call in mock_op.drop_column.call_args_list] == [
        "provider",
        "model",
        "config",
    ]
    mock_op.create_foreign_key.assert_called_once_with(
        "fk_user_model_profiles_model_preset_id",
        "user_model_profiles",
        "model_presets",
        ["model_preset_id"],
        ["id"],
        ondelete="CASCADE",
    )
    mock_op.create_unique_constraint.assert_called_once_with(
        "uq_user_model_profiles_user_task",
        "user_model_profiles",
        ["user_id", "task_type"],
    )

    assert [call.args[0] for call in mock_op.create_check_constraint.call_args_list] == [
        "ck_model_presets_preset_type_current",
        "ck_user_model_profiles_task_type_current",
        "ck_admin_model_task_defaults_task_type_current",
    ]


def test_downgrade_is_explicitly_irreversible() -> None:
    module = _load_module()

    with pytest.raises(RuntimeError, match="cannot be reconstructed"):
        module.downgrade()
