from app.services.prompt_metrics import (
    summarize_single_text_metric,
    summarize_text_metrics,
)


def test_summarize_text_metrics_aggregates_chars_and_tokens():
    metrics = summarize_text_metrics(["abcd", None, "abcdefgh"])

    assert metrics.char_count == 12
    assert metrics.token_estimate == 3
    assert metrics.mode == "estimated"
    assert metrics.source == "local_chars_per_token"


def test_summarize_text_metrics_uses_tiktoken_for_openai_compat():
    metrics = summarize_text_metrics(
        ["abcdefgh"],
        provider="openai",
        model="gpt-4o",
        base_url="https://compat.example/v1",
    )

    assert metrics.token_estimate == 1
    assert metrics.mode == "exact_local"
    assert metrics.source == "tiktoken_openai_compat"
    assert metrics.reason == "encoding:o200k_base_openai_compat"


def test_summarize_single_text_metric_reuses_provider_truth_path():
    metrics = summarize_single_text_metric(
        "abcdefgh",
        provider="openai",
        model="gpt-4o",
        base_url="https://compat.example/v1",
    )

    assert metrics.char_count == 8
    assert metrics.token_estimate == 1
    assert metrics.mode == "exact_local"
    assert metrics.source == "tiktoken_openai_compat"
