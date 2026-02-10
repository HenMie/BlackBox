"use client";

import { useState, useEffect, useCallback } from "react";
import { api } from "@/lib/api";

export interface MemoryRecord {
  id: string;
  user_id: string;
  character_id: string;
  content: Record<string, unknown> | null;
  version: number;
  created_at: string;
  updated_at: string | null;
  // Typed fields (optional, depends on table type)
  name?: string;
  relationship?: string;
  description?: string;
  recent_dynamics?: string;
  title?: string;
  status?: string;
  summary?: string;
  source_date?: string;
  event_date?: string;
  recent_life_track?: string;
}

export interface AuditLogRecord {
  id: string;
  table_name: string;
  record_id: string;
  source: string;
  change_patch: Record<string, unknown> | null;
  created_at: string;
}

export interface VisibilityConfig {
  id: string;
  table_name: string;
  visible: boolean;
  display_order: number;
  trigger_mode: string;
}

export const MEMORY_TABLES = [
  { key: "world_anchor", label: "World Anchor" },
  { key: "mental_state", label: "Mental State" },
  { key: "characters", label: "Characters" },
  { key: "tasks", label: "Tasks" },
  { key: "chat_summaries", label: "Chat Summaries" },
  { key: "events", label: "Events" },
] as const;

export type MemoryTableKey = (typeof MEMORY_TABLES)[number]["key"];

export const SINGLE_ROW_TABLES: MemoryTableKey[] = ["world_anchor", "mental_state"];

export function useMemoryTable(tableName: MemoryTableKey, characterId: string | null) {
  const [records, setRecords] = useState<MemoryRecord[]>([]);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    if (!characterId) return;
    setLoading(true);
    try {
      const data = await api<MemoryRecord[]>(`/v1/memory/${tableName}/${characterId}`);
      setRecords(data);
    } catch {
      setRecords([]);
    } finally {
      setLoading(false);
    }
  }, [tableName, characterId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const create = useCallback(async (data: Record<string, unknown>) => {
    if (!characterId) return;
    await api(`/v1/memory/${tableName}/${characterId}`, {
      method: "POST",
      body: JSON.stringify(data),
    });
    await refresh();
  }, [tableName, characterId, refresh]);

  const update = useCallback(async (recordId: string, data: Record<string, unknown>) => {
    await api(`/v1/memory/${tableName}/${recordId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
    await refresh();
  }, [tableName, refresh]);

  const remove = useCallback(async (recordId: string) => {
    await api(`/v1/memory/${tableName}/${recordId}`, {
      method: "DELETE",
    });
    await refresh();
  }, [tableName, refresh]);

  return { records, loading, refresh, create, update, remove };
}

export function useMemorySearch(tableName: MemoryTableKey, characterId: string | null, keyword: string) {
  const [results, setResults] = useState<MemoryRecord[]>([]);
  const [loading, setLoading] = useState(false);

  const search = useCallback(async () => {
    if (!characterId || !keyword.trim()) {
      setResults([]);
      return;
    }
    setLoading(true);
    try {
      const data = await api<MemoryRecord[]>(
        `/v1/memory/${tableName}/${characterId}/search?q=${encodeURIComponent(keyword.trim())}`
      );
      setResults(data);
    } catch {
      setResults([]);
    } finally {
      setLoading(false);
    }
  }, [tableName, characterId, keyword]);

  useEffect(() => {
    search();
  }, [search]);

  return { results, loading, search };
}

export function useMemoryAuditLog(characterId: string | null, tableName?: MemoryTableKey) {
  const [logs, setLogs] = useState<AuditLogRecord[]>([]);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    if (!characterId) return;
    setLoading(true);
    try {
      let url = `/v1/memory/audit-log/${characterId}`;
      if (tableName) url += `?table_name=${tableName}`;
      const data = await api<AuditLogRecord[]>(url);
      setLogs(data);
    } catch {
      setLogs([]);
    } finally {
      setLoading(false);
    }
  }, [characterId, tableName]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { logs, loading, refresh };
}

export function useMemoryVisibility(characterId: string | null) {
  const [configs, setConfigs] = useState<VisibilityConfig[]>([]);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    if (!characterId) return;
    setLoading(true);
    try {
      const data = await api<VisibilityConfig[]>(`/v1/memory/visibility/${characterId}`);
      setConfigs(data);
    } catch {
      setConfigs([]);
    } finally {
      setLoading(false);
    }
  }, [characterId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const updateVisibility = useCallback(async (
    tblName: string,
    data: { visible?: boolean; display_order?: number; trigger_mode?: string }
  ) => {
    if (!characterId) return;
    await api(`/v1/memory/visibility/${characterId}/${tblName}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
    await refresh();
  }, [characterId, refresh]);

  return { configs, loading, refresh, updateVisibility };
}
