from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from app.services.token_estimation import PromptTokenCountService


@dataclass(frozen=True)
class PromptTextMetrics:
    char_count: int
    token_estimate: int
    mode: str
    source: str
    reason: str | None = None


def summarize_text_metrics(
    texts: Iterable[str | None],
    *,
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> PromptTextMetrics:
    materialized = [text for text in texts if text]
    token_count = PromptTokenCountService.count_texts(
        materialized,
        provider=provider,
        model=model,
        base_url=base_url,
    )
    return PromptTextMetrics(
        char_count=sum(len(text) for text in materialized),
        token_estimate=token_count.count,
        mode=token_count.mode,
        source=token_count.source,
        reason=token_count.reason,
    )


def summarize_single_text_metric(
    text: str | None,
    *,
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> PromptTextMetrics:
    return summarize_text_metrics(
        [text],
        provider=provider,
        model=model,
        base_url=base_url,
    )
