from __future__ import annotations

import io
import zipfile
from typing import AsyncIterator

import httpx

from app.services.llm.base import (
    EmbeddingResponse,
    ImageResponse,
    LLMAdapter,
    LLMMessage,
    LLMResponse,
    LLMRuntimePricing,
    LLMStreamEvent,
    UsageInfo,
)

_BASE_URL = "https://image.novelai.net"
_DEFAULT_MODEL = "nai-diffusion-4-5-full"


class NovelAIAdapter(LLMAdapter):
    """Adapter for NovelAI image generation API (image-only)."""

    provider = "novelai"

    def __init__(
        self,
        api_key: str,
        model: str = _DEFAULT_MODEL,
        base_url: str | None = None,
        *,
        pricing: LLMRuntimePricing | None = None,
    ):
        super().__init__(
            api_key,
            model,
            base_url or _BASE_URL,
            pricing=pricing,
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def generate_image(
        self,
        prompt: str,
        *,
        negative_prompt: str = "",
        character_prompts: list[dict] | None = None,
        width: int = 832,
        height: int = 1216,
        steps: int = 28,
        cfg_scale: float = 5.0,
        seed: int | None = None,
        **kwargs,
    ) -> ImageResponse:
        """Generate an image using NovelAI's v4/v4.5 prompt structure.

        character_prompts: list of dicts with keys:
            - prompt: str (character description)
            - negative_prompt: str
            - center: {"x": float, "y": float} (0.0-1.0 coordinates)
        """
        params: dict = {
            "width": width,
            "height": height,
            "steps": steps,
            "scale": cfg_scale,
            "sampler": "k_euler_ancestral",
            "n_samples": 1,
            "v4_prompt": {
                "caption": {"base_caption": prompt, "char_captions": []},
                "use_coords": bool(character_prompts),
                "use_order": True,
            },
            "v4_negative_prompt": {
                "caption": {
                    "base_caption": negative_prompt or "lowres, bad anatomy, bad hands, text, error",
                    "char_captions": [],
                },
            },
        }
        if seed is not None:
            params["seed"] = seed

        if character_prompts:
            for cp in character_prompts:
                params["v4_prompt"]["caption"]["char_captions"].append({
                    "char_caption": cp.get("prompt", ""),
                    "centers": [cp.get("center", {"x": 0.5, "y": 0.5})],
                })
                params["v4_negative_prompt"]["caption"]["char_captions"].append({
                    "char_caption": cp.get("negative_prompt", ""),
                })

        payload = {
            "input": prompt,
            "model": self.model,
            "action": "generate",
            "parameters": params,
        }

        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(
                f"{self.base_url}/ai/generate-image",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()

            # Response is a ZIP file containing the PNG
            zip_buffer = io.BytesIO(resp.content)
            with zipfile.ZipFile(zip_buffer) as zf:
                png_name = next(n for n in zf.namelist() if n.endswith(".png"))
                image_data = zf.read(png_name)

        return ImageResponse(
            image_data=image_data,
            content_type="image/png",
            usage=UsageInfo(
                provider=self.provider,
                model=self.model,
                task_type="image_generation",
            ),
        )

    # -- LLMAdapter interface (NovelAI is image-only) --

    async def generate(self, messages: list[LLMMessage], **kwargs) -> LLMResponse:
        raise NotImplementedError("NovelAI is image-generation only")

    async def stream(
        self,
        messages: list[LLMMessage],
        **kwargs,
    ) -> AsyncIterator[LLMStreamEvent]:
        raise NotImplementedError("NovelAI is image-generation only")
        yield LLMStreamEvent(type="content")  # pragma: no cover

    async def embed(self, text: str, **kwargs) -> EmbeddingResponse:
        raise NotImplementedError("NovelAI is image-generation only")

    def normalize_usage(self, raw_usage: dict) -> UsageInfo:
        return UsageInfo(
            provider=self.provider,
            model=self.model,
            task_type="image_generation",
        )
