"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";
import type { CatalogMatchCandidate } from "@/hooks/use-admin-model-catalog";

export type ProviderConfig = Readonly<{
  id: string;
  provider_key: string;
  display_name: string;
  adapter_kind: string;
  base_url: string | null;
  key_hint: string | null;
  is_enabled: boolean;
  is_valid: boolean;
  catalog_provider_id: string | null;
  model_count: number;
  created_at: string;
  updated_at: string;
}>;

export type ModelEntry = Readonly<{
  id: string;
  provider_config_id: string;
  provider_key: string;
  provider_display_name: string;
  name: string;
  model_name: string;
  catalog_provider_id: string | null;
  catalog_model_id: string | null;
  preset_type: string;
  max_output_tokens: number;
  capabilities: Record<string, unknown>;
  catalog_metadata: Record<string, unknown> | null;
  metadata_overrides: Record<string, unknown>;
  is_enabled: boolean;
  is_valid: boolean;
  catalog_available: boolean;
  input_price_per_million: number;
  cache_write_input_price_per_million: number;
  cache_read_input_price_per_million: number;
  output_price_per_million: number;
  created_at: string;
  updated_at: string;
}>;

const PROVIDERS_PATH = "/v1/admin/model-providers";

export type ProviderConfigCreate = {
  provider_key: string;
  display_name: string;
  adapter_kind: string;
  base_url?: string;
  api_key: string;
  is_enabled?: boolean;
  catalog_provider_id?: string;
};

export type ProviderConfigUpdate = Partial<
  Omit<ProviderConfigCreate, "api_key" | "base_url">
> & {
  base_url?: string | null;
  api_key?: string;
};

export type ModelEntryCreate = {
  name: string;
  model_id: string;
  preset_type?: string;
  catalog_provider_id?: string;
  catalog_model_id?: string;
  max_output_tokens?: number;
  capabilities?: Record<string, unknown>;
  is_enabled?: boolean;
  input_price_per_million?: number;
  cache_write_input_price_per_million?: number;
  cache_read_input_price_per_million?: number;
  output_price_per_million?: number;
};

export type ModelEntryUpdate = Partial<ModelEntryCreate>;

export function useAdminModelProviders() {
  const [providers, setProviders] = useState<ProviderConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const refresh = useCallback(async () => {
    const seq = ++requestSeqRef.current;
    setLoading(true);
    setError(null);
    try {
      const next = await api<ProviderConfig[]>(PROVIDERS_PATH);
      if (requestSeqRef.current !== seq) return;
      setProviders(next);
    } catch (cause) {
      if (requestSeqRef.current !== seq) return;
      setError(cause instanceof Error ? cause.message : "Failed to load model providers");
    } finally {
      if (requestSeqRef.current === seq) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const unregister = registerSessionReset(() => {
      requestSeqRef.current += 1;
      setProviders([]);
      setError(null);
      if (getAccessToken()) {
        void refresh();
      } else {
        setLoading(false);
      }
    });
    void refresh();
    return () => {
      requestSeqRef.current += 1;
      unregister();
    };
  }, [refresh]);

  return { providers, loading, error, refresh };
}

export function useAdminModelEntries(providerId: string | null) {
  const [models, setModels] = useState<ModelEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const refresh = useCallback(async () => {
    const seq = ++requestSeqRef.current;
    if (!providerId) {
      setModels([]);
      setError(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const next = await api<ModelEntry[]>(`${PROVIDERS_PATH}/${providerId}/models`);
      if (requestSeqRef.current !== seq) return;
      setModels(next);
    } catch (cause) {
      if (requestSeqRef.current !== seq) return;
      setError(cause instanceof Error ? cause.message : "Failed to load model entries");
    } finally {
      if (requestSeqRef.current === seq) {
        setLoading(false);
      }
    }
  }, [providerId]);

  useEffect(() => {
    const unregister = registerSessionReset(() => {
      requestSeqRef.current += 1;
      setModels([]);
      setError(null);
      if (getAccessToken() && providerId) {
        void refresh();
      } else {
        setLoading(false);
      }
    });
    void refresh();
    return () => {
      requestSeqRef.current += 1;
      unregister();
    };
  }, [providerId, refresh]);

  return { models, loading, error, refresh };
}

export type ModelReferenceImpact = Readonly<{
  model_entries_count: number;
  conversations_count: number;
  user_profiles_count: number;
  task_defaults_count: number;
  prompt_templates_count: number;
}>;

export function fetchAdminModelProviderImpact(id: string) {
  return api<ModelReferenceImpact>(`${PROVIDERS_PATH}/${id}/impact`);
}

export function fetchAdminModelPresetImpact(id: string) {
  return api<ModelReferenceImpact>(`/v1/admin/model-presets/${id}/impact`);
}

export function createAdminModelProvider(body: ProviderConfigCreate) {
  return api<ProviderConfig>(PROVIDERS_PATH, { method: "POST", body: JSON.stringify(body) });
}

export function updateAdminModelProvider(id: string, body: ProviderConfigUpdate) {
  return api<ProviderConfig>(`${PROVIDERS_PATH}/${id}`, { method: "PATCH", body: JSON.stringify(body) });
}

export function deleteAdminModelProvider(id: string) {
  return api(`${PROVIDERS_PATH}/${id}`, { method: "DELETE" });
}

export function validateAdminModelProvider(id: string) {
  return api<{ id: string; is_valid: boolean; message: string }>(`${PROVIDERS_PATH}/${id}/validate`, { method: "POST" });
}

export function decryptAdminModelProviderKey(id: string) {
  return api<{ id: string; api_key: string }>(`${PROVIDERS_PATH}/${id}/decrypt`, { method: "POST" });
}

export type DiscoveredProviderModel = Readonly<{
  model_id: string;
  display_name: string;
  owned_by: string | null;
  already_added: boolean;
  matched_catalog: CatalogMatchCandidate | null;
}>;

export type ProviderModelDiscoveryResult = Readonly<{
  provider_id: string;
  models: DiscoveredProviderModel[];
  matched_count: number;
  already_added_count: number;
}>;

export function discoverAdminModelProviderModels(
  providerId: string,
  options?: { signal?: AbortSignal },
) {
  return api<ProviderModelDiscoveryResult>(
    `${PROVIDERS_PATH}/${providerId}/discover-models`,
    { method: "POST", signal: options?.signal },
  );
}

export function createAdminModelEntry(providerId: string, body: ModelEntryCreate) {
  return api<ModelEntry>(`${PROVIDERS_PATH}/${providerId}/models`, { method: "POST", body: JSON.stringify(body) });
}

export function updateAdminModelEntry(providerId: string, id: string, body: ModelEntryUpdate) {
  return api<ModelEntry>(`${PROVIDERS_PATH}/${providerId}/models/${id}`, { method: "PATCH", body: JSON.stringify(body) });
}

export function deleteAdminModelEntry(providerId: string, id: string) {
  return api(`${PROVIDERS_PATH}/${providerId}/models/${id}`, { method: "DELETE" });
}
