import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.services.llm.claude_adapter import ClaudeAdapter
from app.services.llm.gemini_adapter import GeminiAdapter
from app.services.llm.gateway import _normalize_base_url, _resolve_adapter
from app.services.llm.novelai_adapter import NovelAIAdapter
from app.services.llm.openai_compat_adapter import OpenAICompatAdapter
from app.services.llm.openai_compat_litellm_adapter import OpenAICompatLiteLLMAdapter
from app.services.llm.openai_official_adapter import OfficialOpenAIAdapter

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MODEL_POLICY_FIXTURE = json.loads(
    (FIXTURES_DIR / "provider_model_policy_contracts.json").read_text()
)

ADAPTER_KEYS = {
    OfficialOpenAIAdapter: "official_openai",
    OpenAICompatAdapter: "openai_compat",
    OpenAICompatLiteLLMAdapter: "openai_compat_litellm",
    GeminiAdapter: "gemini",
    ClaudeAdapter: "claude",
    NovelAIAdapter: "novelai",
}


@pytest.mark.parametrize(
    "case",
    MODEL_POLICY_FIXTURE["normalize_cases"],
    ids=lambda case: case["name"],
)
def test_provider_model_policy_normalize_contracts(case):
    actual = _normalize_base_url(case["provider"], case["raw_url"])
    assert actual == case["expected"]


@pytest.mark.parametrize(
    "case",
    MODEL_POLICY_FIXTURE["adapter_cases"],
    ids=lambda case: case["name"],
)
def test_provider_model_policy_adapter_contracts(case):
    with patch(
        "app.services.llm.gateway.get_settings",
        return_value=MagicMock(
            OPENAI_COMPAT_LITELLM_ENABLED=case["openai_compat_litellm_enabled"]
        ),
    ):
        adapter_cls = _resolve_adapter(case["provider"], case["base_url"])

    assert adapter_cls is not None
    assert ADAPTER_KEYS[adapter_cls] == case["expected"]
