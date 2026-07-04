"use client";

import { useState, useCallback } from "react";
import { ApiError, api } from "@/lib/api";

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

export function useTokenHistory() {
  const [entries, setEntries] = useState<TokenUsageEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetch = useCallback(async (params?: {
    from_date?: string;
    to_date?: string;
    limit?: number;
    offset?: number;
  }) => {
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
      setEntries(data);
    } catch (error) {
      setError(resolveTokenUsageErrorMessage(error, "Failed to load token usage history"));
    } finally {
      setLoading(false);
    }
  }, []);

  return { entries, loading, error, fetch };
}

export function useTokenSummary() {
  const [summary, setSummary] = useState<TokenUsageSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetch = useCallback(async (params?: {
    from_date?: string;
    to_date?: string;
  }) => {
    setLoading(true);
    setError(null);
    try {
      const query = new URLSearchParams();
      if (params?.from_date) query.set("from_date", params.from_date);
      if (params?.to_date) query.set("to_date", params.to_date);
      const qs = query.toString();
      const data = await api<TokenUsageSummary[]>(`/v1/usage/tokens/summary${qs ? `?${qs}` : ""}`);
      setSummary(data);
    } catch (error) {
      setError(resolveTokenUsageErrorMessage(error, "Failed to load token usage summary"));
    } finally {
      setLoading(false);
    }
  }, []);

  return { summary, loading, error, fetch };
}
