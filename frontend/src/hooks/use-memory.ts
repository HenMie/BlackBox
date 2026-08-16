"use client";

import { useState, useEffect, useCallback, useRef, type RefObject } from "react";
import { api } from "@/lib/api";
import { registerSessionReset } from "@/lib/session-reset";

// When no pagination is requested, fetch all records in one shot.
const UNPAGINATED_LIMIT = 9999;
const AUDIT_LOG_PAGE_SIZE = 50;
const AUDIT_LOG_FETCH_LIMIT = AUDIT_LOG_PAGE_SIZE + 1;

type InflightRequest = Readonly<{
  generation: number;
  promise: Promise<unknown>;
}>;

let memorySessionGeneration = 0;
const inflight = new Map<string, InflightRequest>();
const memorySessionListeners = new Set<() => void>();

function deduped<T>(
  key: string,
  fetcher: () => Promise<T>,
  force = false,
): Promise<T> {
  const generation = memorySessionGeneration;
  const currentRequest = inflight.get(key);
  if (!force && currentRequest?.generation === generation) {
    return currentRequest.promise as Promise<T>;
  }

  const promise = fetcher().finally(() => {
    if (inflight.get(key)?.promise === promise) {
      inflight.delete(key);
    }
  });
  inflight.set(key, { generation, promise });
  return promise;
}

function invalidateDeduped(prefix: string) {
  for (const key of inflight.keys()) {
    if (key.startsWith(prefix)) {
      inflight.delete(key);
    }
  }
}

export function resetMemorySession() {
  memorySessionGeneration += 1;
  inflight.clear();
  memorySessionListeners.forEach((listener) => listener());
}

registerSessionReset(resetMemorySession);

function useMemorySessionReset(listener: () => void) {
  useEffect(() => {
    memorySessionListeners.add(listener);
    return () => {
      memorySessionListeners.delete(listener);
    };
  }, [listener]);
}

function resolveMemoryErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

function buildMemoryContextKey(parts: Array<number | string | null | undefined>): string {
  return parts.map((part) => (part === null || part === undefined ? "" : String(part))).join("\u001f");
}

function isCurrentMemoryRequest(
  requestSeqRef: RefObject<number>,
  latestContextKeyRef: RefObject<string>,
  requestSeq: number,
  contextKey: string,
): boolean {
  return requestSeqRef.current === requestSeq && latestContextKeyRef.current === contextKey;
}

function syncMemoryRequestContext(
  requestSeqRef: RefObject<number>,
  latestContextKeyRef: RefObject<string>,
  contextKey: string,
) {
  if (latestContextKeyRef.current === contextKey) return;
  latestContextKeyRef.current = contextKey;
  requestSeqRef.current += 1;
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
  const [error, setError] = useState<string | null>(null);
  const lastRefreshKey = useRef<number | undefined>(undefined);
  const requestSeqRef = useRef(0);
  const contextKey = buildMemoryContextKey([
    tableName,
    characterId,
    pagination?.limit,
    pagination?.offset,
  ]);
  const latestContextKeyRef = useRef(contextKey);
  const loadedContextKeyRef = useRef<string | null>(null);

  useEffect(() => {
    syncMemoryRequestContext(requestSeqRef, latestContextKeyRef, contextKey);
  }, [contextKey]);

  const refresh = useCallback(async (options?: { force?: boolean }) => {
    const requestContextKey = contextKey;
    if (latestContextKeyRef.current !== requestContextKey) return;
    const force = options?.force ?? true;

    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;

    if (!characterId) {
      setRecords([]);
      setTotal(0);
      setError(null);
      setLoading(false);
      loadedContextKeyRef.current = requestContextKey;
      return;
    }

    if (loadedContextKeyRef.current !== requestContextKey) {
      setRecords([]);
      setTotal(0);
      setError(null);
    }

    setLoading(true);
    try {
      if (pagination) {
        const key = `${tableName}:${characterId}:${pagination.limit}:${pagination.offset}`;
        const data = await deduped(
          key,
          () => api<PaginatedMemoryResponse>(
            `/v1/memory/${tableName}/${characterId}?limit=${pagination.limit}&offset=${pagination.offset}`,
          ),
          force,
        );
        if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
        setRecords(data.items);
        setTotal(data.total);
      } else {
        const key = `${tableName}:${characterId}`;
        const data = await deduped(
          key,
          () => api<PaginatedMemoryResponse>(
            `/v1/memory/${tableName}/${characterId}?limit=${UNPAGINATED_LIMIT}&offset=0`,
          ),
          force,
        );
        if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
        setRecords(data.items);
        setTotal(data.total);
      }
      loadedContextKeyRef.current = requestContextKey;
      setError(null);
    } catch (error) {
      if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
      setError(resolveMemoryErrorMessage(error, "Failed to load memory records"));
    } finally {
      if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
      setLoading(false);
    }
  }, [tableName, characterId, pagination, contextKey]);

  const resetSession = useCallback(() => {
    requestSeqRef.current += 1;
    loadedContextKeyRef.current = null;
    lastRefreshKey.current = undefined;
    setRecords([]);
    setTotal(0);
    setError(null);
    setLoading(false);
  }, []);

  useMemorySessionReset(resetSession);

  useEffect(() => {
    // Only re-fetch when refreshKey actually changes (skip duplicate triggers)
    if (refreshKey === lastRefreshKey.current && lastRefreshKey.current !== undefined) return;
    lastRefreshKey.current = refreshKey;
    void refresh({ force: false });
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

  const hasLoaded = loadedContextKeyRef.current === contextKey;

  return { records, total, loading, error, hasLoaded, refresh, create, update, remove };
}

export function useMemorySearch(tableName: string, characterId: string | null, keyword: string) {
  const trimmedKeyword = keyword.trim();
  const [results, setResults] = useState<MemoryRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const contextKey = buildMemoryContextKey([tableName, characterId, trimmedKeyword]);
  const latestContextKeyRef = useRef(contextKey);
  const loadedContextKeyRef = useRef<string | null>(null);

  useEffect(() => {
    syncMemoryRequestContext(requestSeqRef, latestContextKeyRef, contextKey);
  }, [contextKey]);

  const search = useCallback(async () => {
    const requestContextKey = contextKey;
    if (latestContextKeyRef.current !== requestContextKey) return;

    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;

    if (!characterId || !trimmedKeyword) {
      setResults([]);
      setError(null);
      setLoading(false);
      loadedContextKeyRef.current = requestContextKey;
      return;
    }

    if (loadedContextKeyRef.current !== requestContextKey) {
      setResults([]);
      setError(null);
    }

    setLoading(true);
    try {
      const data = await api<MemoryRecord[]>(
        `/v1/memory/${tableName}/${characterId}/search?q=${encodeURIComponent(trimmedKeyword)}`
      );
      if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
      setResults(data);
      loadedContextKeyRef.current = requestContextKey;
      setError(null);
    } catch (error) {
      if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
      setError(resolveMemoryErrorMessage(error, "Failed to search memory records"));
    } finally {
      if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
      setLoading(false);
    }
  }, [tableName, characterId, trimmedKeyword, contextKey]);

  const resetSession = useCallback(() => {
    requestSeqRef.current += 1;
    loadedContextKeyRef.current = null;
    setResults([]);
    setError(null);
    setLoading(false);
  }, []);

  useMemorySessionReset(resetSession);

  useEffect(() => {
    search();
  }, [search]);

  return { results, loading, error, search };
}

export function useMemoryAuditLog(characterId: string | null, tableName?: string) {
  const [logs, setLogs] = useState<AuditLogRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const nextOffsetRef = useRef(0);
  const loadMoreRequestRef = useRef<Promise<void> | null>(null);
  const contextKey = buildMemoryContextKey([characterId, tableName]);
  const latestContextKeyRef = useRef(contextKey);
  const loadedContextKeyRef = useRef<string | null>(null);

  useEffect(() => {
    syncMemoryRequestContext(requestSeqRef, latestContextKeyRef, contextKey);
  }, [contextKey]);

  const fetchPage = useCallback(async (offset: number, append: boolean) => {
    const requestContextKey = contextKey;
    if (latestContextKeyRef.current !== requestContextKey) return;

    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;

    if (!characterId) {
      setLogs([]);
      nextOffsetRef.current = 0;
      setHasMore(false);
      setError(null);
      setLoading(false);
      setLoadingMore(false);
      loadedContextKeyRef.current = requestContextKey;
      return;
    }

    if (loadedContextKeyRef.current !== requestContextKey) {
      setLogs([]);
      nextOffsetRef.current = 0;
      setHasMore(false);
      setError(null);
    }

    if (append) {
      setLoadingMore(true);
    } else {
      setLoading(true);
      setLoadingMore(false);
    }
    try {
      const params = new URLSearchParams({
        limit: String(AUDIT_LOG_FETCH_LIMIT),
        offset: String(offset),
      });
      if (tableName) params.set("table_name", tableName);
      const url = `/v1/memory/audit-log/${characterId}?${params.toString()}`;
      const data = await api<AuditLogRecord[]>(url);
      if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
      const page = data.slice(0, AUDIT_LOG_PAGE_SIZE);
      setLogs((previous) => {
        const existingIds = new Set(previous.map((log) => log.id));
        const next = append
          ? [...previous, ...page.filter((log) => !existingIds.has(log.id))]
          : page;
        return next;
      });
      nextOffsetRef.current = offset + page.length;
      setHasMore(data.length > AUDIT_LOG_PAGE_SIZE);
      loadedContextKeyRef.current = requestContextKey;
      setError(null);
    } catch (error) {
      if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
      setError(resolveMemoryErrorMessage(error, "Failed to load memory audit log"));
    } finally {
      if (!isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)) return;
      if (append) setLoadingMore(false);
      else setLoading(false);
    }
  }, [characterId, tableName, contextKey]);

  const refresh = useCallback(async () => {
    await fetchPage(0, false);
  }, [fetchPage]);

  const loadMore = useCallback((): Promise<void> => {
    if (!characterId || loading || !hasMore) return Promise.resolve();
    if (loadMoreRequestRef.current) return loadMoreRequestRef.current;

    const request = fetchPage(nextOffsetRef.current, true);
    const trackedRequest = request.finally(() => {
      if (loadMoreRequestRef.current === trackedRequest) {
        loadMoreRequestRef.current = null;
      }
    });
    loadMoreRequestRef.current = trackedRequest;
    return trackedRequest;
  }, [characterId, fetchPage, hasMore, loading]);

  const resetSession = useCallback(() => {
    requestSeqRef.current += 1;
    loadedContextKeyRef.current = null;
    loadMoreRequestRef.current = null;
    nextOffsetRef.current = 0;
    setLogs([]);
    setHasMore(false);
    setError(null);
    setLoading(false);
    setLoadingMore(false);
  }, []);

  useMemorySessionReset(resetSession);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { logs, loading, loadingMore, hasMore, error, refresh, loadMore };
}

export interface VectorRecord {
  id: string;
  content: string;
  source_type: string;
  chunk_metadata: string | null;
  user_profile_id?: string | null;
  source_message_ids?: string[] | null;
  content_preview?: string | null;
  created_at: string;
}

export interface VectorPaginatedResponse {
  items: VectorRecord[];
  total: number;
  limit: number;
  offset: number;
}

export type VectorSourceType = "all" | "chat" | "diary" | "moment";
export type VectorOrderType = "asc" | "desc";

export interface UseMemoryVectorsOptions {
  sourceType?: VectorSourceType;
  keyword?: string;
  order?: VectorOrderType;
  pageSize?: number;
}

function buildVectorPageUrl(
  characterId: string,
  options: Required<Omit<UseMemoryVectorsOptions, "pageSize">>,
  limit: number,
  offset: number,
): string {
  const params = new URLSearchParams();
  params.set("limit", String(limit));
  params.set("offset", String(offset));
  if (options.sourceType !== "all") params.set("source_type", options.sourceType);
  if (options.keyword) params.set("q", options.keyword);
  params.set("order", options.order);
  return `/v1/memory/vectors/${characterId}/page?${params.toString()}`;
}

export function useMemoryVectors(
  characterId: string | null,
  options?: UseMemoryVectorsOptions,
) {
  const pageSize = options?.pageSize ?? 50;
  const sourceType = options?.sourceType ?? "all";
  const keyword = (options?.keyword ?? "").trim();
  const order = options?.order ?? "desc";

  const [vectors, setVectors] = useState<VectorRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const dataRevisionRef = useRef(0);
  const clearRequestRef = useRef<Readonly<{
    characterId: string;
    promise: Promise<void>;
  }> | null>(null);
  const contextKey = buildMemoryContextKey([characterId, sourceType, keyword, order, pageSize]);
  const latestContextKeyRef = useRef(contextKey);
  const loadedContextKeyRef = useRef<string | null>(null);
  const latestCharacterIdRef = useRef(characterId);
  latestCharacterIdRef.current = characterId;

  useEffect(() => {
    syncMemoryRequestContext(requestSeqRef, latestContextKeyRef, contextKey);
  }, [contextKey]);

  const fetchPage = useCallback(async (offset: number, append: boolean, force = true) => {
    if (!characterId) return;
    const requestContextKey = contextKey;
    if (latestContextKeyRef.current !== requestContextKey) return;

    const clearInFlight = clearRequestRef.current?.characterId === characterId;

    if (!append && loadedContextKeyRef.current !== requestContextKey) {
      setVectors([]);
      setTotal(0);
      setError(null);
      if (!clearInFlight) {
        setClearing(false);
      }
    }

    if (clearInFlight) return;

    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    const requestRevision = dataRevisionRef.current;

    if (append) {
      setLoadingMore(true);
    } else {
      setLoading(true);
    }
    try {
      const url = buildVectorPageUrl(
        characterId,
        { sourceType, keyword, order },
        pageSize,
        offset,
      );
      const key = `memory-vectors:${characterId}:${url}`;
      const data = await deduped(key, () => api<VectorPaginatedResponse>(url), force);
      if (
        dataRevisionRef.current !== requestRevision ||
        !isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)
      ) return;
      setVectors((prev) => (append ? [...prev, ...data.items] : data.items));
      setTotal(data.total);
      loadedContextKeyRef.current = requestContextKey;
      setError(null);
    } catch (error) {
      if (
        dataRevisionRef.current !== requestRevision ||
        !isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)
      ) return;
      setError(resolveMemoryErrorMessage(error, "Failed to load memory vectors"));
    } finally {
      if (
        dataRevisionRef.current !== requestRevision ||
        !isCurrentMemoryRequest(requestSeqRef, latestContextKeyRef, requestSeq, requestContextKey)
      ) return;
      if (append) setLoadingMore(false);
      else setLoading(false);
    }
  }, [characterId, sourceType, keyword, order, pageSize, contextKey]);

  const refresh = useCallback(async (options?: { force?: boolean }) => {
    if (!characterId) return;
    await fetchPage(0, false, options?.force ?? true);
  }, [characterId, fetchPage]);

  const resetSession = useCallback(() => {
    requestSeqRef.current += 1;
    dataRevisionRef.current += 1;
    clearRequestRef.current = null;
    loadedContextKeyRef.current = null;
    setVectors([]);
    setTotal(0);
    setError(null);
    setLoading(false);
    setLoadingMore(false);
    setClearing(false);
  }, []);

  useMemorySessionReset(resetSession);

  useEffect(() => {
    if (!characterId) {
      requestSeqRef.current += 1;
      setVectors([]);
      setTotal(0);
      setError(null);
      setLoading(false);
      setLoadingMore(false);
      setClearing(false);
      loadedContextKeyRef.current = contextKey;
      return;
    }
    void refresh({ force: false });
  }, [characterId, contextKey, refresh]);

  const hasMore = vectors.length < total;

  const loadMore = useCallback(async () => {
    if (!characterId || loading || loadingMore || !hasMore) return;
    await fetchPage(vectors.length, true, false);
  }, [characterId, loading, loadingMore, hasMore, fetchPage, vectors.length]);

  const clearAll = useCallback((): Promise<void> => {
    if (!characterId) return Promise.resolve();
    const currentRequest = clearRequestRef.current;
    if (currentRequest?.characterId === characterId) {
      return currentRequest.promise;
    }

    const requestCharacterId = characterId;
    const requestGeneration = memorySessionGeneration;
    requestSeqRef.current += 1;
    dataRevisionRef.current += 1;
    invalidateDeduped(`memory-vectors:${requestCharacterId}:`);
    setLoading(false);
    setLoadingMore(false);
    setClearing(true);

    const request = (async () => {
      try {
        await api(`/v1/memory/vectors/${requestCharacterId}`, { method: "DELETE" });
        if (
          memorySessionGeneration !== requestGeneration ||
          latestCharacterIdRef.current !== requestCharacterId
        ) return;
        dataRevisionRef.current += 1;
        requestSeqRef.current += 1;
        setVectors([]);
        setTotal(0);
        loadedContextKeyRef.current = latestContextKeyRef.current;
        setError(null);
      } finally {
        if (
          memorySessionGeneration === requestGeneration &&
          latestCharacterIdRef.current === requestCharacterId
        ) {
          setClearing(false);
        }
      }
    })();
    const trackedRequest = request.finally(() => {
      if (clearRequestRef.current?.promise === trackedRequest) {
        clearRequestRef.current = null;
      }
    });
    clearRequestRef.current = { characterId: requestCharacterId, promise: trackedRequest };
    return trackedRequest;
  }, [characterId]);

  return {
    vectors,
    total,
    loading,
    loadingMore,
    hasMore,
    clearing,
    error,
    refresh,
    loadMore,
    clearAll,
  };
}

export function useMemoryVisibility(characterId: string | null) {
  const [configs, setConfigs] = useState<VisibilityConfig[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);
  const dataRevisionRef = useRef(0);
  const mutationSeqRef = useRef<Readonly<Record<string, number>>>({});
  const refreshRequestRef = useRef<Readonly<{
    contextKey: string;
    promise: Promise<void>;
  }> | null>(null);
  const contextKey = buildMemoryContextKey([characterId]);
  const latestContextKeyRef = useRef(contextKey);
  const loadedContextKeyRef = useRef<string | null>(null);

  useEffect(() => {
    if (latestContextKeyRef.current !== contextKey) {
      dataRevisionRef.current += 1;
      mutationSeqRef.current = {};
    }
    syncMemoryRequestContext(requestSeqRef, latestContextKeyRef, contextKey);
  }, [contextKey]);

  const refresh = useCallback((): Promise<void> => {
    const requestContextKey = contextKey;
    if (latestContextKeyRef.current !== requestContextKey) {
      return Promise.resolve();
    }

    const currentRequest = refreshRequestRef.current;
    if (currentRequest?.contextKey === requestContextKey) {
      return currentRequest.promise;
    }

    const promise = (async () => {
      const requestSeq = requestSeqRef.current + 1;
      requestSeqRef.current = requestSeq;
      const requestRevision = dataRevisionRef.current;
      const isCurrentVisibilityRead = () => (
        dataRevisionRef.current === requestRevision &&
        isCurrentMemoryRequest(
          requestSeqRef,
          latestContextKeyRef,
          requestSeq,
          requestContextKey,
        )
      );

      if (!characterId) {
        setConfigs([]);
        setError(null);
        setLoading(false);
        loadedContextKeyRef.current = requestContextKey;
        return;
      }

      if (loadedContextKeyRef.current !== requestContextKey) {
        setConfigs([]);
        setError(null);
      }

      setLoading(true);
      try {
        const data = await api<VisibilityConfig[]>(`/v1/memory/visibility/${characterId}`);
        if (!isCurrentVisibilityRead()) return;
        setConfigs(data);
        loadedContextKeyRef.current = requestContextKey;
        setError(null);
      } catch (error) {
        if (!isCurrentVisibilityRead()) return;
        setError(resolveMemoryErrorMessage(error, "Failed to load memory visibility config"));
      } finally {
        if (!isCurrentVisibilityRead()) return;
        setLoading(false);
      }
    })();

    refreshRequestRef.current = { contextKey: requestContextKey, promise };
    void promise.finally(() => {
      if (refreshRequestRef.current?.promise === promise) {
        refreshRequestRef.current = null;
      }
    });
    return promise;
  }, [characterId, contextKey]);

  const resetSession = useCallback(() => {
    requestSeqRef.current += 1;
    dataRevisionRef.current += 1;
    mutationSeqRef.current = {};
    refreshRequestRef.current = null;
    loadedContextKeyRef.current = null;
    setConfigs([]);
    setError(null);
    setLoading(false);
  }, []);

  useMemorySessionReset(resetSession);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const updateVisibility = useCallback(async (
    tblName: string,
    data: { visible?: boolean }
  ) => {
    if (!characterId) return;
    const requestContextKey = contextKey;
    if (latestContextKeyRef.current !== requestContextKey) return;
    const requestGeneration = memorySessionGeneration;
    const mutationSeq = (mutationSeqRef.current[tblName] ?? 0) + 1;
    mutationSeqRef.current = {
      ...mutationSeqRef.current,
      [tblName]: mutationSeq,
    };

    const updatedConfig = await api<VisibilityConfig>(
      `/v1/memory/visibility/${characterId}/${tblName}`,
      {
        method: "PATCH",
        body: JSON.stringify(data),
      },
    );
    if (
      requestGeneration !== memorySessionGeneration ||
      latestContextKeyRef.current !== requestContextKey ||
      mutationSeqRef.current[tblName] !== mutationSeq
    ) {
      return updatedConfig;
    }

    dataRevisionRef.current += 1;
    if (refreshRequestRef.current?.contextKey === requestContextKey) {
      refreshRequestRef.current = null;
    }
    setConfigs((previousConfigs) => {
      const existingIndex = previousConfigs.findIndex(
        (config) => config.table_name === updatedConfig.table_name,
      );
      if (existingIndex === -1) return [...previousConfigs, updatedConfig];
      return previousConfigs.map((config, index) =>
        index === existingIndex ? updatedConfig : config
      );
    });
    loadedContextKeyRef.current = requestContextKey;
    setLoading(false);
    setError(null);
    return updatedConfig;
  }, [characterId, contextKey]);

  return { configs, loading, error, refresh, updateVisibility };
}
