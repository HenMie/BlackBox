from __future__ import annotations

import httpx

from app.services.llm.openai_httpx_adapter import OpenAIHTTPXAdapter


class OpenAIAdapter(OpenAIHTTPXAdapter):
    """Backwards-compatible adapter that auto-detects official vs compat."""

    def uses_official_openai_api(self) -> bool:
        return "api.openai.com" in self.base_url.lower()

__all__ = ["OpenAIAdapter"]
