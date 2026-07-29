"use client";

import { useMemo } from "react";
import { api } from "@/lib/api";
import { useSessionScopedCollection } from "@/hooks/use-session-scoped-collection";

// --- Types ---

export interface ModelPreset {
  id: string;
  name: string;
  provider: string;
  base_url: string | null;
  key_hint: string | null;
  model_name: string;
  preset_type: string;
  input_price_per_million: number;
  cache_write_input_price_per_million: number;
  cache_read_input_price_per_million: number;
  output_price_per_million: number;
  is_valid: boolean;
  created_at: string;
  updated_at: string;
}

export type CanonicalPresetType = "text" | "embedding" | "image_generation" | "rerank";

export interface NormalizedModelPreset extends ModelPreset {
  preset_type: CanonicalPresetType;
}


const EMBEDDING_ALIASES = new Set(["embed", "embeddings"]);
const IMAGE_ALIASES = new Set([
  "image",
  "images",
  "img",
  "image_gen",
  "imagegen",
  "image_generation",
  "image-generation",
]);

const IMAGE_MODEL_HINTS = [
  "dall-e",
  "dalle",
  "diffusion",
  "stable-diffusion",
  "sdxl",
  "flux",
];

export function normalizePresetType(raw: string, provider?: string, modelName?: string): CanonicalPresetType {
  const normalized = (raw || "").trim().toLowerCase().replaceAll("-", "_");
  if (normalized === "embedding" || normalized === "image_generation" || normalized === "rerank") {
    return normalized;
  }
  if (EMBEDDING_ALIASES.has(normalized)) {
    return "embedding";
  }
  if (IMAGE_ALIASES.has(normalized)) {
    return "image_generation";
  }

  const providerKey = (provider || "").trim().toLowerCase();
  const modelKey = (modelName || "").trim().toLowerCase();

  if (providerKey === "novelai") {
    return "image_generation";
  }
  if (modelKey.includes("embedding") || modelKey.startsWith("text-embedding")) {
    return "embedding";
  }
  if (IMAGE_MODEL_HINTS.some((hint) => modelKey.includes(hint))) {
    return "image_generation";
  }

  return "text";
}

export function normalizeModelPreset(preset: ModelPreset): NormalizedModelPreset {
  return {
    ...preset,
    preset_type: normalizePresetType(
      preset.preset_type,
      preset.provider,
      preset.model_name,
    ),
  };
}

export function filterPresetsByType(
  presets: ModelPreset[],
  targetType: CanonicalPresetType,
): NormalizedModelPreset[] {
  return presets
    .map(normalizeModelPreset)
    .filter((preset) => preset.preset_type === targetType);
}

// --- Hook ---

function loadModelPresets() {
  return api<ModelPreset[]>("/v1/model-presets");
}

function normalizeModelPresets(presets: readonly ModelPreset[]) {
  return presets.map(normalizeModelPreset);
}

export function useModelPresets() {
  const { items, loading, error, refresh } = useSessionScopedCollection(
    loadModelPresets,
    normalizeModelPresets,
  );

  return useMemo(
    () => ({ presets: items, loading, error, refresh }),
    [items, loading, error, refresh],
  );
}

// --- API functions ---

export async function validatePreset(id: string) {
  return api<{ id: string; is_valid: boolean; message: string }>(
    `/v1/model-presets/${id}/validate`,
    { method: "POST" },
  );
}
