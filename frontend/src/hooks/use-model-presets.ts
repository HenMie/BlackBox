"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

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

// --- Hook ---

export function useModelPresets() {
  const [presets, setPresets] = useState<ModelPreset[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api<ModelPreset[]>("/v1/model-presets");
      setPresets(data);
    } catch {
      setPresets([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { presets, loading, refresh };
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
    { method: "POST" }
  );
}
