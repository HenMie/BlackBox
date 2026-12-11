"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

export interface ModelCatalogStatus {
  schema_version: string | null;
  source_url: string;
  status: "never" | "syncing" | "current" | "stale" | "failed";
  source_hash: string | null;
  last_attempt_at: string | null;
  last_success_at: string | null;
  error: string | null;
  provider_count: number;
  model_count: number;
}

export interface ModelCatalogProvider {
  provider_id: string;
  name: string;
  api_url: string | null;
  model_count?: number;
}

export interface ModelCatalogModel {
  provider_id: string;
  provider_name: string;
  provider_api_url: string | null;
  model_id: string;
  name: string;
  family: string | null;
  capabilities: Record<string, unknown>;
  modalities: Record<string, unknown>;
  context_window: number | null;
  max_output_tokens: number | null;
  pricing: Record<string, unknown>;
  reasoning_options?: unknown[];
  interleaved: boolean | { field: string } | null;
  input_limit: number | null;
  metadata: {
    schema_version: string;
    source_hash: string;
    price_unit: { currency: "USD"; tokens: 1000000 };
    capabilities: Record<string, unknown>;
    modalities: Record<string, unknown> | null;
    limit: Record<string, number> | null;
    cost: Record<string, unknown> | null;
    reasoning_options: unknown[] | null;
    interleaved: boolean | { field: string } | null;
  } | null;
  raw: Record<string, unknown>;
  available: boolean;
  last_seen_at: string;
}

export function useAdminModelCatalog() {
  const [status, setStatus] = useState<ModelCatalogStatus | null>(null);
  const [providers, setProviders] = useState<ModelCatalogProvider[]>([]);
  const [models, setModels] = useState<ModelCatalogModel[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const refresh = useCallback(async (query = "", providerId = "") => {
    const seq = ++requestSeqRef.current;
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ limit: "100" });
      if (query.trim()) params.set("q", query.trim());
      if (providerId.trim()) params.set("provider_id", providerId.trim());
      const [nextStatus, nextModels, nextProviders] = await Promise.all([
        api<ModelCatalogStatus>("/v1/admin/model-catalog/status"),
        api<ModelCatalogModel[]>(`/v1/admin/model-catalog/models?${params.toString()}`),
        api<ModelCatalogProvider[]>("/v1/admin/model-catalog/providers?limit=200").catch(() => []),
      ]);
      if (requestSeqRef.current !== seq) return;
      setStatus(nextStatus);
      setModels(nextModels);
      setProviders(nextProviders);
    } catch (cause) {
      if (requestSeqRef.current !== seq) return;
      setError(cause instanceof Error ? cause.message : "Failed to load model catalog");
    } finally {
      if (requestSeqRef.current === seq) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const unregister = registerSessionReset(() => {
      requestSeqRef.current += 1;
      setStatus(null);
      setProviders([]);
      setModels([]);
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

  const syncNow = useCallback(async (query = "", providerId = "") => {
    setSyncing(true);
    try {
      await api("/v1/admin/model-catalog/sync", { method: "POST" });
      await refresh(query, providerId);
    } finally {
      setSyncing(false);
    }
  }, [refresh]);

  return { status, providers, models, loading, syncing, error, refresh, syncNow };
}
