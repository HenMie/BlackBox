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
  context_window?: number | null;
  max_output_tokens?: number;
  capabilities?: {
    temperature: boolean;
    top_p: boolean;
    reasoning: boolean;
    thinking: boolean;
    reasoning_efforts?: string[];
  };
  reasoning_efforts?: string[];
  is_enabled?: boolean;
  catalog_available?: boolean;
  preset_type: string;
  input_price_per_million: number;
  cache_write_input_price_per_million: number;
  cache_read_input_price_per_million: number;
  output_price_per_million: number;
  is_valid: boolean;
  created_at: string;
  updated_at: string;
}

export type CanonicalPresetType = "text" | "image_generation";

export interface NormalizedModelPreset extends ModelPreset {
  preset_type: CanonicalPresetType;
}

export function normalizePresetType(raw: string): CanonicalPresetType {
  if (raw === "text" || raw === "image_generation") {
    return raw;
  }
  throw new Error(`Unsupported model preset type: ${raw}`);
}

export function normalizeModelPreset(preset: ModelPreset): NormalizedModelPreset {
  return {
    ...preset,
    preset_type: normalizePresetType(preset.preset_type),
  };
}

export function isModelPresetAssignable(preset: ModelPreset): boolean {
  return (
    preset.is_valid &&
    preset.is_enabled !== false &&
    preset.catalog_available !== false
  );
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
