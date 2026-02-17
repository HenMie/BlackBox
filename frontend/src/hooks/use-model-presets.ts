"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, api } from "@/lib/api";

// --- Types ---

export interface ModelPreset {
  id: string;
  name: string;
  provider: string;
  base_url: string | null;
  key_hint: string | null;
  model_name: string;
  preset_type: string;
  is_valid: boolean;
  created_at: string;
  updated_at: string;
}

export type CanonicalPresetType = "text" | "embedding" | "image_generation" | "rerank";

export interface NormalizedModelPreset extends ModelPreset {
  preset_type: CanonicalPresetType;
}

export interface ModelPresetCreate {
  name: string;
  provider: string;
  base_url?: string;
  api_key: string;
  model_name: string;
  preset_type?: string;
}

export interface ModelPresetUpdate {
  name?: string;
  provider?: string;
  base_url?: string;
  api_key?: string;
  model_name?: string;
  preset_type?: string;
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

export function useModelPresets() {
  const [presets, setPresets] = useState<NormalizedModelPreset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api<ModelPreset[]>("/v1/model-presets");
      setPresets(data.map(normalizeModelPreset));
    } catch (err) {
      setPresets([]);
      if (err instanceof ApiError) {
        setError(err.message || "Request failed");
      } else {
        setError("Request failed");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return useMemo(() => ({ presets, loading, error, refresh }), [presets, loading, error, refresh]);
}

// --- API functions ---

export async function createModelPreset(body: ModelPresetCreate) {
  return api<ModelPreset>("/v1/model-presets", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateModelPreset(id: string, body: ModelPresetUpdate) {
  return api<ModelPreset>(`/v1/model-presets/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteModelPreset(id: string) {
  return api(`/v1/model-presets/${id}`, { method: "DELETE" });
}

export async function decryptPresetKey(id: string) {
  return api<{ id: string; api_key: string }>(`/v1/model-presets/${id}/decrypt`, {
    method: "POST",
  });
}

export async function validatePreset(id: string) {
  return api<{ id: string; is_valid: boolean; message: string }>(
    `/v1/model-presets/${id}/validate`,
    { method: "POST" },
  );
}
