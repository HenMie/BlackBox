from __future__ import annotations

TOKENS_PER_MILLION = 1_000_000


def normalize_cached_prompt_tokens(
    prompt_tokens: int,
    cached_prompt_tokens: int,
) -> int:
    if prompt_tokens <= 0 or cached_prompt_tokens <= 0:
        return 0
    return min(prompt_tokens, cached_prompt_tokens)


def calculate_estimated_cost(
    *,
    prompt_tokens: int,
    cached_prompt_tokens: int,
    completion_tokens: int,
    input_price_per_million: float,
    cached_input_price_per_million: float,
    output_price_per_million: float,
) -> float:
    cached_tokens = normalize_cached_prompt_tokens(
        prompt_tokens,
        cached_prompt_tokens,
    )
    regular_prompt_tokens = max(prompt_tokens - cached_tokens, 0)
    prompt_cost = (
        regular_prompt_tokens * float(input_price_per_million or 0)
        + cached_tokens * float(cached_input_price_per_million or 0)
    ) / TOKENS_PER_MILLION
    completion_cost = (
        completion_tokens * float(output_price_per_million or 0)
    ) / TOKENS_PER_MILLION
    return prompt_cost + completion_cost
