"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

export interface ModelCatalogStatus {
  source_url: string;
  status: "ready" | "syncing" | "stale" | "error";
  source_hash: string | null;
  last_attempt_at: string | null;
  last_success_at: string | null;
  error: string | null;
  provider_count: number;
  model_count: number;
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
  available: boolean;
  last_seen_at: string;
}

export function useAdminModelCatalog() {
  const [status, setStatus] = useState<ModelCatalogStatus | null>(null);
  const [models, setModels] = useState<ModelCatalogModel[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const mounted = useRef(true);

  const refresh = useCallback(async (query = "") => {
    if (!mounted.current) return;
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ limit: "100" });
      if (query.trim()) params.set("q", query.trim());
      const [nextStatus, nextModels] = await Promise.all([
        api<ModelCatalogStatus>("/v1/admin/model-catalog/status"),
        api<ModelCatalogModel[]>(`/v1/admin/model-catalog/models?${params.toString()}`),
      ]);
      if (!mounted.current) return;
      setStatus(nextStatus);
      setModels(nextModels);
    } catch (cause) {
      if (mounted.current) setError(cause instanceof Error ? cause.message : "Failed to load model catalog");
    } finally {
      if (mounted.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    mounted.current = true;
    void refresh();
    return () => { mounted.current = false; };
  }, [refresh]);

  const syncNow = useCallback(async () => {
    await api("/v1/admin/model-catalog/sync", { method: "POST" });
    await refresh();
  }, [refresh]);

  return { status, models, loading, error, refresh, syncNow };
}
