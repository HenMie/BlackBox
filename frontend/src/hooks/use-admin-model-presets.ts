"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, api } from "@/lib/api";
import {
  normalizeModelPreset,
  type ModelPreset,
  type NormalizedModelPreset,
} from "@/hooks/use-model-presets";

const ADMIN_PRESETS_PATH = "/v1/admin/model-presets";

export interface AdminModelPresetCreate {
  name: string;
  provider: string;
  base_url?: string;
  api_key: string;
  model_name: string;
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
  preset_type?: string;
  input_price_per_million?: number;
  cache_write_input_price_per_million?: number;
  cache_read_input_price_per_million?: number;
  output_price_per_million?: number;
}

function resolveAdminModelPresetErrorMessage(error: unknown) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return "Request failed";
}

export function useAdminModelPresets() {
  const [presets, setPresets] = useState<NormalizedModelPreset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const data = await api<ModelPreset[]>(ADMIN_PRESETS_PATH);
      setPresets(data.map(normalizeModelPreset));
    } catch (err) {
      setError(resolveAdminModelPresetErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return useMemo(
    () => ({ presets, loading, error, refresh }),
    [presets, loading, error, refresh],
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
