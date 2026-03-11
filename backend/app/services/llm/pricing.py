from __future__ import annotations

TOKENS_PER_MILLION = 1_000_000


def normalize_cache_prompt_tokens(
    prompt_tokens: int,
    cache_write_prompt_tokens: int,
    cache_read_prompt_tokens: int,
) -> tuple[int, int]:
    if prompt_tokens <= 0:
        return 0, 0

    normalized_prompt = int(prompt_tokens)
    normalized_write = min(max(int(cache_write_prompt_tokens or 0), 0), normalized_prompt)
    remaining_prompt = max(normalized_prompt - normalized_write, 0)
    normalized_read = min(max(int(cache_read_prompt_tokens or 0), 0), remaining_prompt)
    return normalized_write, normalized_read


def calculate_estimated_cost(
    *,
    prompt_tokens: int,
    cache_write_prompt_tokens: int,
    cache_read_prompt_tokens: int,
    completion_tokens: int,
    input_price_per_million: float,
    cache_write_input_price_per_million: float,
    cache_read_input_price_per_million: float,
    output_price_per_million: float,
) -> float:
    normalized_write_tokens, normalized_read_tokens = normalize_cache_prompt_tokens(
        prompt_tokens,
        cache_write_prompt_tokens,
        cache_read_prompt_tokens,
    )
    regular_prompt_tokens = max(
        prompt_tokens - normalized_write_tokens - normalized_read_tokens,
        0,
    )
    prompt_cost = (
        regular_prompt_tokens * float(input_price_per_million or 0)
        + normalized_write_tokens * float(cache_write_input_price_per_million or 0)
        + normalized_read_tokens * float(cache_read_input_price_per_million or 0)
    ) / TOKENS_PER_MILLION
    completion_cost = (
        completion_tokens * float(output_price_per_million or 0)
    ) / TOKENS_PER_MILLION
    return prompt_cost + completion_cost
