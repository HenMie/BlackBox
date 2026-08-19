"use client";

import { useMemo } from "react";
import { api } from "@/lib/api";
import {
  normalizeModelPreset,
  type ModelPreset,
} from "@/hooks/use-model-presets";
import { useSessionScopedCollection } from "@/hooks/use-session-scoped-collection";

const ADMIN_PRESETS_PATH = "/v1/admin/model-presets";

export interface AdminModelPresetCreate {
  name: string;
  provider: string;
  base_url?: string;
  api_key: string;
  model_name: string;
  catalog_provider_id?: string;
  catalog_model_id?: string;
  max_output_tokens?: number;
  capabilities?: Record<string, unknown>;
  is_enabled?: boolean;
  preset_type?: string;
  input_price_per_million?: number;
  cache_write_input_price_per_million?: number;
  cache_read_input_price_per_million?: number;
  output_price_per_million?: number;
}

export interface AdminModelPresetUpdate {
  name?: string;
  provider?: string;
  base_url?: string;
  api_key?: string;
  model_name?: string;
  max_output_tokens?: number;
  capabilities?: Record<string, unknown>;
  is_enabled?: boolean;
  preset_type?: string;
  input_price_per_million?: number;
  cache_write_input_price_per_million?: number;
  cache_read_input_price_per_million?: number;
  output_price_per_million?: number;
}

function loadAdminModelPresets() {
  return api<ModelPreset[]>(ADMIN_PRESETS_PATH);
}

function normalizeAdminModelPresets(presets: readonly ModelPreset[]) {
  return presets.map(normalizeModelPreset);
}

export function useAdminModelPresets() {
  const { items, loading, error, refresh } = useSessionScopedCollection(
    loadAdminModelPresets,
    normalizeAdminModelPresets,
  );

  return useMemo(
    () => ({ presets: items, loading, error, refresh }),
    [items, loading, error, refresh],
  );
}

export async function createAdminModelPreset(body: AdminModelPresetCreate) {
  const preset = await api<ModelPreset>(ADMIN_PRESETS_PATH, {
    method: "POST",
    body: JSON.stringify(body),
  });

  return normalizeModelPreset(preset);
}

export async function updateAdminModelPreset(
  id: string,
  body: AdminModelPresetUpdate,
) {
  const preset = await api<ModelPreset>(`${ADMIN_PRESETS_PATH}/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });

  return normalizeModelPreset(preset);
}

export async function deleteAdminModelPreset(id: string) {
  await api(`${ADMIN_PRESETS_PATH}/${id}`, { method: "DELETE" });
}

export async function validateAdminPreset(id: string) {
  return api<{ id: string; is_valid: boolean; message: string }>(
    `${ADMIN_PRESETS_PATH}/${id}/validate`,
    { method: "POST" },
  );
}

export async function decryptAdminPresetKey(id: string) {
  return api<{ id: string; api_key: string }>(
    `${ADMIN_PRESETS_PATH}/${id}/decrypt`,
    { method: "POST" },
  );
}
