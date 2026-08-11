"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import {
  assertSessionEpoch,
  getSessionEpoch,
  registerSessionReset,
} from "@/lib/session-reset";

export interface TableAutoFillConfig {
  enabled: boolean;
  context_depth: number | null;
  update_frequency: number | null;
}

export interface AutoFillConfig {
  id: string;
  user_id: string;
  character_id: string;
  enabled: boolean;
  scheme_id: string | null;
  table_scheme_id: string | null;
  context_depth: number;
  update_frequency: number;
  table_configs: Record<string, TableAutoFillConfig>;
  created_at: string;
  updated_at: string;
}

export interface AutoFillConfigUpsert {
  enabled: boolean;
  scheme_id?: string | null;
  table_scheme_id?: string | null;
  context_depth: number;
  update_frequency: number;
  table_configs: Record<string, TableAutoFillConfig>;
}

export function useAutoFillConfig(characterId: string | null) {
  const [config, setConfig] = useState<AutoFillConfig | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fetchIdRef = useRef(0);
  const saveIdRef = useRef(0);
  const invalidateRequests = useCallback(() => {
    fetchIdRef.current++;
    saveIdRef.current++;
  }, []);

  const refresh = useCallback(async () => {
    if (!characterId) return;
    const fetchId = ++fetchIdRef.current;
    const sessionEpoch = getSessionEpoch();
    setLoading(true);
    setError(null);
    try {
      const data = await api<AutoFillConfig | null>(
        `/v1/memory/table-fill/auto-config/${characterId}`
      );
      if (
        fetchId === fetchIdRef.current
        && sessionEpoch === getSessionEpoch()
      ) {
        setConfig(data);
      }
    } catch (error) {
      if (
        fetchId === fetchIdRef.current
        && sessionEpoch === getSessionEpoch()
      ) {
        setError(resolveAutoFillConfigErrorMessage(error, "Failed to load auto-fill config"));
      }
    } finally {
      if (
        fetchId === fetchIdRef.current
        && sessionEpoch === getSessionEpoch()
      ) {
        setLoading(false);
      }
    }
  }, [characterId]);

  useEffect(() => {
    invalidateRequests();
    setConfig(null);
    setError(null);
    setSaving(false);
    if (characterId) {
      void refresh();
    } else {
      setLoading(false);
    }

    return invalidateRequests;
  }, [characterId, invalidateRequests, refresh]);

  useEffect(() => {
    const reset = () => {
      invalidateRequests();
      setConfig(null);
      setError(null);
      setSaving(false);

      if (characterId && getAccessToken()) {
        void refresh();
      } else {
        setLoading(false);
      }
    };

    return registerSessionReset(reset);
  }, [characterId, invalidateRequests, refresh]);

  const save = useCallback(
    async (body: AutoFillConfigUpsert) => {
      if (!characterId) return;
      const saveId = ++saveIdRef.current;
      const sessionEpoch = getSessionEpoch();
      setSaving(true);
      try {
        setError(null);
        let data: AutoFillConfig;
        try {
          data = await api<AutoFillConfig>(
            `/v1/memory/table-fill/auto-config/${characterId}`,
            {
              method: "PUT",
              body: JSON.stringify(body),
            }
          );
        } catch (error) {
          assertSessionEpoch(sessionEpoch);
          throw error;
        }
        assertSessionEpoch(sessionEpoch);
        if (saveId !== saveIdRef.current) return;
        setConfig(data);
        return data;
      } finally {
        if (
          saveId === saveIdRef.current
          && sessionEpoch === getSessionEpoch()
        ) {
          setSaving(false);
        }
      }
    },
    [characterId]
  );

  return { config, loading, saving, error, refresh, save };
}

function resolveAutoFillConfigErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}
