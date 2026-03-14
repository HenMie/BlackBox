from __future__ import annotations

from app.services.llm.openai_adapter import OpenAIAdapter


class OpenAICompatAdapter(OpenAIAdapter):
    """Adapter for custom OpenAI-compatible gateways."""

    def uses_official_openai_api(self) -> bool:
        return False
