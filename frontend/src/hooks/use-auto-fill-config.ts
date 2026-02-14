"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { api } from "@/lib/api";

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
  const fetchIdRef = useRef(0);

  const refresh = useCallback(async () => {
    if (!characterId) return;
    const fetchId = ++fetchIdRef.current;
    setLoading(true);
    try {
      const data = await api<AutoFillConfig | null>(
        `/v1/memory/table-fill/auto-config/${characterId}`
      );
      if (fetchId === fetchIdRef.current) {
        setConfig(data);
      }
    } catch {
      if (fetchId === fetchIdRef.current) {
        setConfig(null);
      }
    } finally {
      if (fetchId === fetchIdRef.current) {
        setLoading(false);
      }
    }
  }, [characterId]);

  useEffect(() => {
    fetchIdRef.current++;
    setConfig(null);
    refresh();
  }, [refresh]);

  const save = useCallback(
    async (body: AutoFillConfigUpsert) => {
      if (!characterId) return;
      setSaving(true);
      try {
        const data = await api<AutoFillConfig>(
          `/v1/memory/table-fill/auto-config/${characterId}`,
          {
            method: "PUT",
            body: JSON.stringify(body),
          }
        );
        setConfig(data);
        return data;
      } finally {
        setSaving(false);
      }
    },
    [characterId]
  );

  return { config, loading, saving, refresh, save };
}
