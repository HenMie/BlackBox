"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

export interface MemoryHealthTableStatus {
  table_name: string;
  status: string;
  reason: string | null;
  updated_at: string;
  source: string;
}

export interface MemoryHealthSummary {
  character_id: string;
  is_stale: boolean;
  stale_tables: string[];
  tables: MemoryHealthTableStatus[];
}

const ERROR_FETCH_HEALTH = "Failed to fetch memory health";

export function useMemoryHealth(characterId: string | null) {
  const [health, setHealth] = useState<MemoryHealthSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestIdRef = useRef(0);

  const fetchHealth = useCallback(async () => {
    if (!characterId) {
      setHealth(null);
      setError(null);
      setLoading(false);
      return null;
    }

    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;
    setLoading(true);
    setError(null);

    try {
      const data = await api<MemoryHealthSummary>(`/v1/memory/health/${characterId}`);
      if (requestIdRef.current !== requestId) {
        return null;
      }
      setHealth(data);
      return data;
    } catch (error) {
      if (requestIdRef.current !== requestId) {
        return null;
      }
      setError(resolveMemoryHealthErrorMessage(error, ERROR_FETCH_HEALTH));
      return null;
    } finally {
      if (requestIdRef.current === requestId) {
        setLoading(false);
      }
    }
  }, [characterId]);

  useEffect(() => {
    void fetchHealth();
  }, [fetchHealth]);

  return {
    health,
    loading,
    error,
    fetchHealth,
  };
}

function resolveMemoryHealthErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}
