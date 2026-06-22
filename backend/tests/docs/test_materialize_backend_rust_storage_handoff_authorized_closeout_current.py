from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_storage_handoff_authorized_closeout_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_handoff_authorized_closeout_current",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _target_summaries(module):
    return {key: module._read_json(path) for key, path in module.TARGETS.items()}


def _target_refs(module):
    return {key: module._display(path) for key, path in module.TARGETS.items()}


def test_storage_handoff_authorized_closeout_current_finalizes_all_targets():
    module = _load_module()
    authorization_ref = ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"

    summary, finalized = module.build_summary(
        authorization_summary=module._read_json(module.AUTHORIZATION_CURRENT),
        target_summaries=_target_summaries(module),
        authorization_ref=authorization_ref,
        target_refs=_target_refs(module),
    )

    assert summary["summary_kind"] == "storage_handoff_authorized_closeout_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"] == {
        "storage_handoff_human_authorization_current_bound": True,
        "all_authorized_gates_ready": True,
        "post_retirement_rollback_still_separate": True,
        "migration_strategy_still_separate": True,
        "no_sample_verdict_used": True,
    }
    for gate in module.REQUIRED_AUTHORIZATION_GATES:
        assert summary["stop_line"][gate] is True
    assert summary["stop_line"]["post_retirement_rollback_ready"] is False
    assert summary["stop_line"]["migration_strategy_ready"] is False
    assert sorted(finalized) == summary["finalized_targets"]

    for payload in finalized.values():
        assert payload["current_binding_ready"] is True
        assert payload["authorized_by"] == authorization_ref
        assert payload["authorized_closeout"] == {
            "ready": True,
            "authorization_ref": authorization_ref,
            "sample_verdict_used": False,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
        }
        assert payload["storage_handoff_human_authorization_current"][
            "storage_handoff_human_authorization_ready"
        ] is True
        assert payload["checks"]["authorized_closeout_bound"] is True
        assert payload["checks"]["no_sample_verdict_used"] is True

    assert finalized["python_retirement_current"]["stop_line"][
        "python_retirement_ready"
    ] is True
    assert finalized["python_retirement_current"]["stop_line"][
        "post_retirement_rollback_ready"
    ] is False
    assert finalized["python_retirement_current"]["stop_line"][
        "migration_strategy_ready"
    ] is False


def test_storage_handoff_authorized_closeout_current_rejects_unbound_authorization():
    module = _load_module()
    authorization = module._read_json(module.AUTHORIZATION_CURRENT)
    authorization["authorization_decision"]["sample_verdict_used"] = True

    with pytest.raises(ValueError, match="authorization is not ready"):
        module.build_summary(
            authorization_summary=authorization,
            target_summaries=_target_summaries(module),
            authorization_ref=(
                ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
            ),
            target_refs=_target_refs(module),
        )
