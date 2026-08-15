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
  const [error, setError] = useState<{ characterKey: string; message: string } | null>(null);
  const requestIdRef = useRef(0);
  const characterKey = characterId ?? "none";
  const latestCharacterKeyRef = useRef(characterKey);
  latestCharacterKeyRef.current = characterKey;

  const fetchHealth = useCallback(async () => {
    const requestCharacterKey = characterKey;
    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;

    if (!characterId) {
      setHealth(null);
      setError(null);
      setLoading(false);
      return null;
    }

    setLoading(true);

    try {
      const data = await api<MemoryHealthSummary>(`/v1/memory/health/${characterId}`);
      if (
        latestCharacterKeyRef.current !== requestCharacterKey ||
        requestIdRef.current !== requestId
      ) {
        return null;
      }
      setHealth(data);
      setError(null);
      return data;
    } catch (error) {
      if (
        latestCharacterKeyRef.current !== requestCharacterKey ||
        requestIdRef.current !== requestId
      ) {
        return null;
      }
      setError({
        characterKey: requestCharacterKey,
        message: resolveMemoryHealthErrorMessage(error, ERROR_FETCH_HEALTH),
      });
      return null;
    } finally {
      if (
        latestCharacterKeyRef.current === requestCharacterKey &&
        requestIdRef.current === requestId
      ) {
        setLoading(false);
      }
    }
  }, [characterId, characterKey]);

  useEffect(() => {
    void fetchHealth();
  }, [fetchHealth]);

  const currentHealth = health?.character_id === characterId ? health : null;
  const currentError = error?.characterKey === characterKey ? error.message : null;

  return {
    health: currentHealth,
    loading,
    error: currentError,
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
