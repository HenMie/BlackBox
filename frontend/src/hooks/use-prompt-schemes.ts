"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

// Request dedup cache – not a data source. Call invalidatePromptSchemeCache() after writes.
let _cache: PromptScheme[] | null = null;
let _cacheTime = 0;
let _cacheScope: string | undefined = undefined;
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;
const promptSchemeSessionListeners = new Set<(hasSession: boolean) => void>();

export function invalidatePromptSchemeCache() {
  _cache = null;
  _cacheTime = 0;
  _cacheScope = undefined;
}

export function resetPromptSchemeSession() {
  invalidatePromptSchemeCache();
  const hasSession = Boolean(getAccessToken());
  promptSchemeSessionListeners.forEach((listener) => listener(hasSession));
}

registerSessionReset(resetPromptSchemeSession);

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
  const scopeKey = scope ?? "all";
  const requestSeqRef = useRef(0);
  const latestScopeKeyRef = useRef(scopeKey);
  const loadedScopeKeyRef = useRef<string | null>(null);

  useEffect(() => {
    latestScopeKeyRef.current = scopeKey;
    requestSeqRef.current += 1;
  }, [scopeKey]);

  const refresh = useCallback(async () => {
    const requestScopeKey = scopeKey;
    if (latestScopeKeyRef.current !== requestScopeKey) return;

    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    if (loadedScopeKeyRef.current !== requestScopeKey) {
      setSchemes([]);
    }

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
      if (latestScopeKeyRef.current !== requestScopeKey || requestSeqRef.current !== requestSeq) return;

      _cache = data;
      _cacheTime = Date.now();
      _cacheScope = scope;
      setSchemes(data);
      loadedScopeKeyRef.current = requestScopeKey;
    } catch (error) {
      if (latestScopeKeyRef.current !== requestScopeKey || requestSeqRef.current !== requestSeq) return;

      setError(resolvePromptSchemeErrorMessage(error, "Failed to load prompt schemes"));
    } finally {
      if (latestScopeKeyRef.current !== requestScopeKey || requestSeqRef.current !== requestSeq) return;

      setLoading(false);
    }
  }, [scope, scopeKey]);

  const resetSession = useCallback((hasSession: boolean) => {
    requestSeqRef.current += 1;
    loadedScopeKeyRef.current = null;
    setSchemes([]);
    setError(null);
    if (hasSession) {
      void refresh();
    } else {
      setLoading(false);
    }
  }, [refresh]);

  useEffect(() => {
    promptSchemeSessionListeners.add(resetSession);
    return () => {
      promptSchemeSessionListeners.delete(resetSession);
    };
  }, [resetSession]);

  useEffect(() => {
    if (_cache && Date.now() - _cacheTime < STALE_MS && _cacheScope === scope) {
      setSchemes(_cache);
      loadedScopeKeyRef.current = scopeKey;
      setLoading(false);
      setError(null);
      return;
    }
    refresh();
  }, [refresh, scope, scopeKey]);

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
