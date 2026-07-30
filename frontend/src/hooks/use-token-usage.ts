"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

export interface TokenUsageEntry {
  id: string;
  conversation_id: string | null;
  provider: string;
  model: string;
  task_type: string;
  prompt_tokens: number;
  cache_write_prompt_tokens?: number;
  cache_read_prompt_tokens?: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost: number;
  created_at: string;
}

export interface TokenUsageSummary {
  date: string;
  task_type: string;
  prompt_tokens: number;
  cache_write_prompt_tokens?: number;
  cache_read_prompt_tokens?: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost: number;
}

function resolveTokenUsageErrorMessage(error: unknown, fallback: string) {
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

interface TokenHistoryParams {
  from_date?: string;
  to_date?: string;
  limit?: number;
  offset?: number;
}

interface TokenSummaryParams {
  from_date?: string;
  to_date?: string;
}

function tokenHistoryQueryKey(params?: Readonly<TokenHistoryParams>) {
  return JSON.stringify([
    params?.from_date ?? null,
    params?.to_date ?? null,
    params?.limit || null,
    params?.offset || null,
  ]);
}

function tokenSummaryQueryKey(params?: Readonly<TokenSummaryParams>) {
  return JSON.stringify([
    params?.from_date ?? null,
    params?.to_date ?? null,
  ]);
}

export function useTokenHistory() {
  const [entries, setEntries] = useState<TokenUsageEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentQueryKey, setCurrentQueryKey] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const hasFetchedRef = useRef(false);
  const latestQueryKeyRef = useRef<string | null>(null);
  const lastParamsRef = useRef<Readonly<TokenHistoryParams> | undefined>(undefined);

  const fetch = useCallback(async (params?: Readonly<TokenHistoryParams>) => {
    const queryKey = tokenHistoryQueryKey(params);
    const queryChanged = hasFetchedRef.current && latestQueryKeyRef.current !== queryKey;
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    hasFetchedRef.current = true;
    latestQueryKeyRef.current = queryKey;
    lastParamsRef.current = params ? { ...params } : undefined;
    setCurrentQueryKey(queryKey);
    if (queryChanged) {
      setEntries([]);
    }
    setLoading(true);
    setError(null);
    try {
      const query = new URLSearchParams();
      if (params?.from_date) query.set("from_date", params.from_date);
      if (params?.to_date) query.set("to_date", params.to_date);
      if (params?.limit) query.set("limit", String(params.limit));
      if (params?.offset) query.set("offset", String(params.offset));
      const qs = query.toString();
      const data = await api<TokenUsageEntry[]>(`/v1/usage/tokens/history${qs ? `?${qs}` : ""}`);
      if (requestSeqRef.current !== requestSeq) return;

      setEntries(data);
    } catch (error) {
      if (requestSeqRef.current !== requestSeq) return;

      setError(resolveTokenUsageErrorMessage(error, "Failed to load token usage history"));
    } finally {
      if (requestSeqRef.current === requestSeq) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const reset = () => {
      requestSeqRef.current += 1;
      setEntries([]);
      setError(null);
      setCurrentQueryKey(null);
      if (getAccessToken() && hasFetchedRef.current) {
        void fetch(lastParamsRef.current);
      } else {
        setLoading(false);
      }
    };
    const unregister = registerSessionReset(reset);

    return () => {
      requestSeqRef.current += 1;
      unregister();
    };
  }, [fetch]);

  const isCurrentQuery = useCallback(
    (params?: Readonly<TokenHistoryParams>) => (
      currentQueryKey === tokenHistoryQueryKey(params)
    ),
    [currentQueryKey],
  );

  return { entries, loading, error, fetch, isCurrentQuery };
}

export function useTokenSummary() {
  const [summary, setSummary] = useState<TokenUsageSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentQueryKey, setCurrentQueryKey] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const hasFetchedRef = useRef(false);
  const latestQueryKeyRef = useRef<string | null>(null);
  const lastParamsRef = useRef<Readonly<TokenSummaryParams> | undefined>(undefined);

  const fetch = useCallback(async (params?: Readonly<TokenSummaryParams>) => {
    const queryKey = tokenSummaryQueryKey(params);
    const queryChanged = hasFetchedRef.current && latestQueryKeyRef.current !== queryKey;
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    hasFetchedRef.current = true;
    latestQueryKeyRef.current = queryKey;
    lastParamsRef.current = params ? { ...params } : undefined;
    setCurrentQueryKey(queryKey);
    if (queryChanged) {
      setSummary([]);
    }
    setLoading(true);
    setError(null);
    try {
      const query = new URLSearchParams();
      if (params?.from_date) query.set("from_date", params.from_date);
      if (params?.to_date) query.set("to_date", params.to_date);
      const qs = query.toString();
      const data = await api<TokenUsageSummary[]>(`/v1/usage/tokens/summary${qs ? `?${qs}` : ""}`);
      if (requestSeqRef.current !== requestSeq) return;

      setSummary(data);
    } catch (error) {
      if (requestSeqRef.current !== requestSeq) return;

      setError(resolveTokenUsageErrorMessage(error, "Failed to load token usage summary"));
    } finally {
      if (requestSeqRef.current === requestSeq) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const reset = () => {
      requestSeqRef.current += 1;
      setSummary([]);
      setError(null);
      setCurrentQueryKey(null);
      if (getAccessToken() && hasFetchedRef.current) {
        void fetch(lastParamsRef.current);
      } else {
        setLoading(false);
      }
    };
    const unregister = registerSessionReset(reset);

    return () => {
      requestSeqRef.current += 1;
      unregister();
    };
  }, [fetch]);

  const isCurrentQuery = useCallback(
    (params?: Readonly<TokenSummaryParams>) => (
      currentQueryKey === tokenSummaryQueryKey(params)
    ),
    [currentQueryKey],
  );

  return { summary, loading, error, fetch, isCurrentQuery };
}
