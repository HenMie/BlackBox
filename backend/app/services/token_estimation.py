from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import tiktoken

CHARS_PER_ESTIMATED_TOKEN = 4
OPENAI_PROVIDER = "openai"
OFFICIAL_OPENAI_HOST = "api.openai.com"
EXACT_LOCAL_MODE = "exact_local"
ESTIMATED_MODE = "estimated"
EXACT_LOCAL_SOURCE = "tiktoken"
EXACT_LOCAL_COMPAT_SOURCE = "tiktoken_openai_compat"
ESTIMATED_SOURCE = "local_chars_per_token"
DEFAULT_OPENAI_ENCODING = "o200k_base"
DEFAULT_EMBEDDING_ENCODING = "cl100k_base"


@dataclass(frozen=True)
class PromptTokenCountResult:
    count: int
    mode: str
    provider: str | None
    model: str | None
    source: str
    reason: str | None = None


def _is_official_openai(
    *,
    provider: str | None,
    base_url: str | None,
) -> bool:
    if provider != OPENAI_PROVIDER:
        return False
    if base_url is None:
        return True
    return OFFICIAL_OPENAI_HOST in base_url.lower()


def _uses_openai_tokenizer(*, provider: str | None) -> bool:
    return provider == OPENAI_PROVIDER


def _resolve_openai_encoding_name(model: str | None) -> str:
    if not model:
        return DEFAULT_OPENAI_ENCODING
    lowered_model = model.lower()
    if lowered_model.startswith(("text-embedding-3", "text-embedding-ada")):
        return DEFAULT_EMBEDDING_ENCODING
    try:
        return tiktoken.encoding_for_model(model).name
    except KeyError:
        return DEFAULT_OPENAI_ENCODING


def _count_text_tokens(
    text: str | None,
    *,
    provider: str | None,
    model: str | None,
    base_url: str | None,
) -> int:
    if not text:
        return 0
    if not _uses_openai_tokenizer(provider=provider):
        return len(text) // CHARS_PER_ESTIMATED_TOKEN
    encoding_name = _resolve_openai_encoding_name(model)
    encoding = tiktoken.get_encoding(encoding_name)
    return len(encoding.encode(text))


def _resolve_openai_truth_metadata(
    *,
    provider: str | None,
    model: str | None,
    base_url: str | None,
) -> tuple[str, str, str]:
    encoding_name = _resolve_openai_encoding_name(model)
    if _is_official_openai(provider=provider, base_url=base_url):
        return (
            EXACT_LOCAL_MODE,
            EXACT_LOCAL_SOURCE,
            f"encoding:{encoding_name}",
        )
    return (
        EXACT_LOCAL_MODE,
        EXACT_LOCAL_COMPAT_SOURCE,
        f"encoding:{encoding_name}_openai_compat",
    )


def _resolve_truth_metadata(
    *,
    provider: str | None,
    model: str | None,
    base_url: str | None,
) -> tuple[str, str, str]:
    if not _uses_openai_tokenizer(provider=provider):
        return (
            ESTIMATED_MODE,
            ESTIMATED_SOURCE,
            f"heuristic:{CHARS_PER_ESTIMATED_TOKEN}_chars_per_token",
        )
    return _resolve_openai_truth_metadata(
        provider=provider,
        model=model,
        base_url=base_url,
    )


class PromptTokenCountService:
    @staticmethod
    def count_text(
        text: str | None,
        *,
        provider: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ) -> PromptTokenCountResult:
        count = _count_text_tokens(
            text,
            provider=provider,
            model=model,
            base_url=base_url,
        )
        mode, source, reason = _resolve_truth_metadata(
            provider=provider,
            model=model,
            base_url=base_url,
        )
        return PromptTokenCountResult(
            count=count,
            mode=mode,
            provider=provider,
            model=model,
            source=source,
            reason=reason,
        )

    @classmethod
    def count_texts(
        cls,
        texts: Iterable[str | None],
        *,
        provider: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ) -> PromptTokenCountResult:
        materialized = list(texts)
        mode, source, reason = _resolve_truth_metadata(
            provider=provider,
            model=model,
            base_url=base_url,
        )
        return PromptTokenCountResult(
            count=sum(
                cls.count_text(
                    text,
                    provider=provider,
                    model=model,
                    base_url=base_url,
                ).count
                for text in materialized
            ),
            mode=mode,
            provider=provider,
            model=model,
            source=source,
            reason=reason,
        )


def estimate_text_tokens(text: str | None) -> int:
    return PromptTokenCountService.count_text(text).count


def sum_estimated_tokens(texts: Iterable[str | None]) -> int:
    return PromptTokenCountService.count_texts(texts).count
