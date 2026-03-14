from app.services.token_estimation import (
    PromptTokenCountService,
    estimate_text_tokens,
    sum_estimated_tokens,
)


def test_estimate_text_tokens_uses_shared_four_char_rule():
    assert estimate_text_tokens("") == 0
    assert estimate_text_tokens("abc") == 0
    assert estimate_text_tokens("abcd") == 1
    assert estimate_text_tokens("abcdefgh") == 2


def test_sum_estimated_tokens_aggregates_multiple_texts():
    assert sum_estimated_tokens(["abcd", None, "abcdefgh"]) == 3


def test_prompt_token_count_service_uses_tiktoken_for_openai_compat_models():
    result = PromptTokenCountService.count_text(
        "abcdefgh",
        provider="openai",
        model="gpt-4o",
        base_url="https://compat.example/v1",
    )

    assert result.count == 1
    assert result.mode == "exact_local"
    assert result.provider == "openai"
    assert result.model == "gpt-4o"
    assert result.source == "tiktoken_openai_compat"
    assert result.reason == "encoding:o200k_base_openai_compat"


def test_prompt_token_count_service_marks_official_openai_as_exact_local():
    result = PromptTokenCountService.count_text(
        "abcdefgh",
        provider="openai",
        model="gpt-4o",
        base_url="https://api.openai.com/v1",
    )

    assert result.count == 1
    assert result.mode == "exact_local"
    assert result.source == "tiktoken"
    assert result.reason == "encoding:o200k_base"


def test_prompt_token_count_service_defaults_openai_without_base_url_to_official():
    result = PromptTokenCountService.count_text(
        "abcdefgh",
        provider="openai",
        model="gpt-4o",
    )

    assert result.count == 1
    assert result.mode == "exact_local"
    assert result.source == "tiktoken"


def test_prompt_token_count_service_keeps_non_openai_as_estimated():
    result = PromptTokenCountService.count_text(
        "abcdefgh",
        provider="gemini",
        model="gemini-2.5-pro",
    )

    assert result.mode == "estimated"
    assert result.source == "local_chars_per_token"
    assert result.reason == "heuristic:4_chars_per_token"


def test_prompt_token_count_service_count_texts_reuses_truth_metadata():
    result = PromptTokenCountService.count_texts(
        ["abcd", "abcdefgh"],
        provider="openai",
        model="gpt-4o",
        base_url="https://compat.example/v1",
    )

    assert result.count == 2
    assert result.mode == "exact_local"
    assert result.source == "tiktoken_openai_compat"
    assert result.reason == "encoding:o200k_base_openai_compat"


def test_prompt_token_count_service_uses_embedding_encoding_for_embedding_models():
    result = PromptTokenCountService.count_text(
        "abcdefgh",
        provider="openai",
        model="text-embedding-3-small",
        base_url="https://compat.example/v1",
    )

    assert result.count == 1
    assert result.mode == "exact_local"
    assert result.source == "tiktoken_openai_compat"
    assert result.reason == "encoding:cl100k_base_openai_compat"
