"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { api } from "@/lib/api";

// When no pagination is requested, fetch all records in one shot.
const UNPAGINATED_LIMIT = 9999;

// Module-level concurrent request deduplication
const inflight = new Map<string, Promise<any>>();

function deduped<T>(key: string, fetcher: () => Promise<T>): Promise<T> {
  if (inflight.has(key)) return inflight.get(key)! as Promise<T>;
  const p = fetcher().finally(() => inflight.delete(key));
  inflight.set(key, p);
  return p;
}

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

interface PaginatedMemoryResponse {
  items: MemoryRecord[];
  total: number;
  limit: number;
  offset: number;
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
}

export type MemoryTableKey = string;

export function useMemoryTable(
  tableName: string,
  characterId: string | null,
  refreshKey?: number,
  pagination?: { limit: number; offset: number },
) {
  const [records, setRecords] = useState<MemoryRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const lastRefreshKey = useRef<number | undefined>(undefined);

  const refresh = useCallback(async () => {
    if (!characterId) return;
    setLoading(true);
    try {
      if (pagination) {
        const key = `${tableName}:${characterId}:${pagination.limit}:${pagination.offset}`;
        const data = await deduped(key, () =>
          api<PaginatedMemoryResponse>(
            `/v1/memory/${tableName}/${characterId}?limit=${pagination.limit}&offset=${pagination.offset}`
          )
        );
        setRecords(data.items);
        setTotal(data.total);
      } else {
        const key = `${tableName}:${characterId}`;
        const data = await deduped(key, () =>
          api<PaginatedMemoryResponse>(
            `/v1/memory/${tableName}/${characterId}?limit=${UNPAGINATED_LIMIT}&offset=0`
          )
        );
        setRecords(data.items);
        setTotal(data.total);
      }
    } catch {
      setRecords([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [tableName, characterId, pagination?.limit, pagination?.offset]);

  useEffect(() => {
    // Only re-fetch when refreshKey actually changes (skip duplicate triggers)
    if (refreshKey === lastRefreshKey.current && lastRefreshKey.current !== undefined) return;
    lastRefreshKey.current = refreshKey;
    refresh();
  }, [refresh, refreshKey]);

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

  return { records, total, loading, refresh, create, update, remove };
}

export function useMemorySearch(tableName: string, characterId: string | null, keyword: string) {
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

export function useMemoryAuditLog(characterId: string | null, tableName?: string) {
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

export interface VectorRecord {
  id: string;
  content: string;
  source_type: string;
  chunk_metadata: string | null;
  created_at: string;
}

export function useMemoryVectors(characterId: string | null) {
  const [vectors, setVectors] = useState<VectorRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [clearing, setClearing] = useState(false);

  const refresh = useCallback(async () => {
    if (!characterId) return;
    setLoading(true);
    try {
      const data = await api<VectorRecord[]>(`/v1/memory/vectors/${characterId}`);
      setVectors(data);
    } catch {
      setVectors([]);
    } finally {
      setLoading(false);
    }
  }, [characterId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const clearAll = useCallback(async () => {
    if (!characterId) return;
    setClearing(true);
    try {
      await api(`/v1/memory/vectors/${characterId}`, { method: "DELETE" });
      setVectors([]);
    } finally {
      setClearing(false);
    }
  }, [characterId]);

  return { vectors, loading, clearing, refresh, clearAll };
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
    data: { visible?: boolean }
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
