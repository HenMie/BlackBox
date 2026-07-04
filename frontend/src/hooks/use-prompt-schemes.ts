"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";

// Request dedup cache – not a data source. Call invalidatePromptSchemeCache() after writes.
let _cache: PromptScheme[] | null = null;
let _cacheTime = 0;
let _cacheScope: string | undefined = undefined;
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;

export function invalidatePromptSchemeCache() {
  _cache = null;
  _cacheTime = 0;
  _cacheScope = undefined;
}

export interface PromptScheme {
  id: string;
  user_id: string;
  name: string;
  scope: "chat" | "diary" | "moment";
  template_id: string | null;
  model_preset_id: string | null;
  temperature: number;
  top_p: number;
  max_tokens: number;
  reasoning_effort: "low" | "medium" | "high" | null;
  enable_thinking: boolean;
  is_default: boolean;
  bound_character_count: number;
  created_at: string;
  updated_at: string;
}

export interface PromptSchemeCreate {
  name: string;
  scope: "chat" | "diary" | "moment";
  template_id?: string | null;
  model_preset_id?: string | null;
  temperature?: number;
  top_p?: number;
  max_tokens?: number;
  reasoning_effort?: "low" | "medium" | "high" | null;
  enable_thinking?: boolean;
}

export interface PromptSchemeUpdate {
  name?: string;
  scope?: "chat" | "diary" | "moment";
  template_id?: string | null;
  model_preset_id?: string | null;
  temperature?: number;
  top_p?: number;
  max_tokens?: number;
  reasoning_effort?: "low" | "medium" | "high" | null;
  enable_thinking?: boolean;
}

function resolvePromptSchemeErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function usePromptSchemes(scope?: "chat" | "diary" | "moment") {
  const [schemes, setSchemes] = useState<PromptScheme[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (scope) {
        params.set("scope", scope);
      }
      const query = params.toString();
      const data = await api<PromptScheme[]>(
        `/v1/prompt-schemes${query ? `?${query}` : ""}`
      );
      _cache = data;
      _cacheTime = Date.now();
      _cacheScope = scope;
      setSchemes(data);
    } catch (error) {
      setError(resolvePromptSchemeErrorMessage(error, "Failed to load prompt schemes"));
    } finally {
      setLoading(false);
    }
  }, [scope]);

  useEffect(() => {
    if (_cache && Date.now() - _cacheTime < STALE_MS && _cacheScope === scope) {
      setSchemes(_cache);
      setLoading(false);
      setError(null);
      return;
    }
    refresh();
  }, [refresh, scope]);

  return { schemes, loading, error, refresh };
}

export async function createPromptScheme(body: PromptSchemeCreate) {
  invalidatePromptSchemeCache();
  return api<PromptScheme>("/v1/prompt-schemes", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updatePromptScheme(id: string, body: PromptSchemeUpdate) {
  invalidatePromptSchemeCache();
  return api<PromptScheme>(`/v1/prompt-schemes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deletePromptScheme(id: string) {
  invalidatePromptSchemeCache();
  return api(`/v1/prompt-schemes/${id}`, {
    method: "DELETE",
  });
}

export async function fetchSchemeBoundCharacters(
  schemeId: string
): Promise<Array<{ id: string; name: string; avatar_url: string | null }>> {
  return api(`/v1/prompt-schemes/${schemeId}/bound-characters`);
}
