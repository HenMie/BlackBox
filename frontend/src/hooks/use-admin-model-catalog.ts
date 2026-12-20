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

export interface CatalogCardMetadata {
  schema_version?: string;
  source_hash?: string;
  price_unit?: { currency: string; tokens: number };
  capabilities?: Record<string, unknown>;
  modalities?: Record<string, unknown> | null;
  limit?: Record<string, number> | null;
  cost?: Record<string, unknown> | null;
  reasoning_options?: unknown[] | null;
  interleaved?: boolean | { field: string } | null;
}

export interface CatalogModelCard {
  provider_id: string;
  provider_name: string;
  model_id: string;
  name: string;
  family: string | null;
  preset_type: string;
  context_window: number | null;
  max_output_tokens: number | null;
  capabilities: Record<string, unknown>;
  pricing: Record<string, unknown>;
  metadata: CatalogCardMetadata | null;
}

export interface CatalogMatchCandidate extends CatalogModelCard {
  match_kind: "exact" | "normalized" | "suggestion" | string;
  score: number;
}

export interface CatalogMatchResult {
  auto_match: CatalogMatchCandidate | null;
  suggestions: CatalogMatchCandidate[];
}

export function matchAdminModelCatalog(
  query: string,
  options?: { providerHint?: string; limit?: number; signal?: AbortSignal },
) {
  const params = new URLSearchParams({ q: query });
  if (options?.providerHint?.trim()) {
    params.set("provider_hint", options.providerHint.trim());
  }
  if (typeof options?.limit === "number") {
    params.set("limit", String(options.limit));
  }
  return api<CatalogMatchResult>(
    `/v1/admin/model-catalog/match?${params.toString()}`,
    { signal: options?.signal },
  );
}

export function useAdminModelCatalog() {
  const [status, setStatus] = useState<ModelCatalogStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const refresh = useCallback(async () => {
    const seq = ++requestSeqRef.current;
    setLoading(true);
    setError(null);
    try {
      const nextStatus = await api<ModelCatalogStatus>(
        "/v1/admin/model-catalog/status",
      );
      if (requestSeqRef.current !== seq) return;
      setStatus(nextStatus);
    } catch (cause) {
      if (requestSeqRef.current !== seq) return;
      setError(
        cause instanceof Error ? cause.message : "Failed to load model catalog",
      );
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

  const syncNow = useCallback(async () => {
    setSyncing(true);
    try {
      await api("/v1/admin/model-catalog/sync", { method: "POST" });
      await refresh();
    } finally {
      setSyncing(false);
    }
  }, [refresh]);

  return { status, loading, syncing, error, refresh, syncNow };
}
