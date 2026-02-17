from __future__ import annotations

from fastapi import HTTPException, status

from app.constants import PresetType

VALID_PRESET_TYPES = set(PresetType)
EMBEDDING_TYPE_ALIASES = {
    'embed',
    'embeddings',
}
IMAGE_TYPE_ALIASES = {
    'image',
    'images',
    'img',
    'image_gen',
    'imagegen',
    'image_generation',
    'image-generation',
}
TEXT_TYPE_ALIASES = {
    'chat',
    'llm',
    'main_chat',
    'text',
}
RERANK_TYPE_ALIASES = {
    'rerank',
    'reranker',
    'memory_rerank',
}
IMAGE_MODEL_HINTS = (
    'dall-e',
    'dalle',
    'diffusion',
    'stable-diffusion',
    'sdxl',
    'flux',
)


def _canonicalize_type_label(raw: str | None) -> str | None:
    normalized = (raw or '').strip().lower().replace('-', '_')
    if normalized in VALID_PRESET_TYPES:
        return normalized
    if normalized in EMBEDDING_TYPE_ALIASES:
        return PresetType.EMBEDDING
    if normalized in IMAGE_TYPE_ALIASES:
        return PresetType.IMAGE_GENERATION
    if normalized in TEXT_TYPE_ALIASES:
        return PresetType.TEXT
    if normalized in RERANK_TYPE_ALIASES:
        return PresetType.RERANK
    return None


def _infer_type_from_provider_model(provider: str, model_name: str) -> str:
    provider_key = (provider or '').strip().lower()
    model_key = (model_name or '').strip().lower()

    if provider_key == 'novelai':
        return PresetType.IMAGE_GENERATION
    if 'embedding' in model_key or model_key.startswith('text-embedding'):
        return PresetType.EMBEDDING
    if any(hint in model_key for hint in IMAGE_MODEL_HINTS):
        return PresetType.IMAGE_GENERATION
    return PresetType.TEXT


def _resolve_request_preset_type(raw: str | None) -> str:
    canonical = _canonicalize_type_label(raw)
    if canonical is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f'Invalid preset_type. Must be one of: {sorted(VALID_PRESET_TYPES)}',
        )
    return canonical


def _canonicalize_stored_preset_type(raw: str | None, provider: str, model_name: str) -> str:
    normalized = (raw or '').strip().lower().replace('-', '_')
    canonical = _canonicalize_type_label(raw)
    if canonical and normalized != PresetType.TEXT:
        return canonical
    return _infer_type_from_provider_model(provider, model_name)