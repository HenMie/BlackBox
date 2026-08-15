"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { ApiError, api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

let _cache: TableScheme[] | null = null;
let _cacheTime = 0;
let _sessionGeneration = 0;
let _requestSequence = 0;
type TableSchemeFetchResult =
  | { status: "applied"; schemes: TableScheme[] }
  | { status: "superseded" };
let _inFlight: {
  generation: number;
  promise: Promise<TableSchemeFetchResult>;
} | null = null;
const _listeners = new Set<(hasSession: boolean) => void>();
const _schemeListeners = new Set<(schemes: TableScheme[]) => void>();
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;

function hasFreshCache() {
  return _cache !== null && Date.now() - _cacheTime < STALE_MS;
}

function supersedeTableSchemeReads() {
  _requestSequence += 1;
  _inFlight = null;
}

function updateCachedTableSchemes(
  update: (schemes: TableScheme[]) => TableScheme[],
) {
  if (_cache === null) return;
  const nextSchemes = update(_cache);
  _cache = nextSchemes;
  _schemeListeners.forEach((listener) => listener(nextSchemes));
}

function upsertCachedTableScheme(nextScheme: TableScheme) {
  updateCachedTableSchemes((schemes) => {
    const existingIndex = schemes.findIndex((scheme) => scheme.id === nextScheme.id);
    if (existingIndex === -1) return [...schemes, nextScheme];
    return schemes.map((scheme) => scheme.id === nextScheme.id ? nextScheme : scheme);
  });
}

async function fetchTableSchemes(force = false) {
  if (!force && hasFreshCache()) {
    return { status: "applied", schemes: _cache ?? [] } as const;
  }

  const requestGeneration = _sessionGeneration;
  if (!force && _inFlight?.generation === requestGeneration) {
    return _inFlight.promise;
  }

  const requestSequence = _requestSequence + 1;
  _requestSequence = requestSequence;
  const promise = api<TableScheme[]>("/v1/memory/table-schemes")
    .then((data) => {
      if (
        requestGeneration !== _sessionGeneration ||
        requestSequence !== _requestSequence
      ) {
        return { status: "superseded" } as const;
      }
      _cache = data;
      _cacheTime = Date.now();
      _schemeListeners.forEach((listener) => listener(data));
      return { status: "applied", schemes: data } as const;
    })
    .finally(() => {
      if (_inFlight?.promise === promise) {
        _inFlight = null;
      }
    });
  _inFlight = { generation: requestGeneration, promise };

  return promise;
}

export function invalidateTableSchemeCache() {
  supersedeTableSchemeReads();
  _cache = null;
  _cacheTime = 0;
}

export function resetTableSchemeSession() {
  _sessionGeneration += 1;
  _inFlight = null;
  invalidateTableSchemeCache();
  const hasSession = Boolean(getAccessToken());
  _listeners.forEach((listener) => listener(hasSession));
}

registerSessionReset(resetTableSchemeSession);

export type TableSchemeColumnUIType =
  | "text"
  | "textarea"
  | "date"
  | "time"
  | "datetime"
  | "select"
  | "number"
  | "boolean";

export interface TableSchemeColumnDef {
  key: string;
  name: string;
  description: string;
  examples: string[];
  typed_field?: string;
  ui_type?: TableSchemeColumnUIType;
  ui_options?: string[];
  ui_placeholder?: string;
}

export interface TableSchemeRuleDef {
  init: string;
  insert: string;
  update: string;
  delete: string;
}

export interface TableSchemeTableDef {
  display_name: string;
  description: string;
  single_row: boolean;
  columns: TableSchemeColumnDef[];
  rules: TableSchemeRuleDef;
  checks: string;
}

export interface TableScheme {
  id: string;
  user_id: string;
  name: string;
  description: string | null;
  is_system: boolean;
  tables: Record<string, TableSchemeTableDef>;
  created_at: string;
  updated_at: string;
}

function resolveTableSchemeErrorMessage(error: unknown, fallback: string) {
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

interface UseTableSchemesOptions {
  readonly enabled?: boolean;
}

export function useTableSchemes(options: UseTableSchemesOptions = {}) {
  const enabled = options.enabled ?? true;
  const [schemes, setSchemes] = useState<TableScheme[]>(() =>
    hasFreshCache() ? (_cache ?? []) : []
  );
  const [loading, setLoading] = useState(() => enabled && !hasFreshCache());
  const [error, setError] = useState<string | null>(null);
  const refreshRunRef = useRef(0);

  const refresh = useCallback(async (options?: { force?: boolean }) => {
    const force = options?.force ?? true;
    const requestGeneration = _sessionGeneration;
    const refreshRun = refreshRunRef.current + 1;
    refreshRunRef.current = refreshRun;

    setLoading(true);
    try {
      const result = await fetchTableSchemes(force);
      if (result.status === "superseded") return "superseded";
      if (refreshRun !== refreshRunRef.current) return "superseded";
      setSchemes(result.schemes);
      setError(null);
      return "applied";
    } catch (error) {
      if (
        requestGeneration !== _sessionGeneration ||
        refreshRun !== refreshRunRef.current
      ) return "superseded";
      setError(resolveTableSchemeErrorMessage(error, "Failed to load table schemes"));
    } finally {
      if (
        requestGeneration === _sessionGeneration &&
        refreshRun === refreshRunRef.current
      ) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const applySchemes = (nextSchemes: TableScheme[]) => {
      setSchemes(nextSchemes);
      setError(null);
    };
    const resetSchemes = (hasSession: boolean) => {
      refreshRunRef.current += 1;
      setSchemes([]);
      setError(null);
      if (hasSession && enabled) {
        void refresh({ force: false });
      } else {
        setLoading(false);
      }
    };
    _listeners.add(resetSchemes);

    if (!enabled) {
      refreshRunRef.current += 1;
      setLoading(false);
      return () => {
        _listeners.delete(resetSchemes);
      };
    }

    _schemeListeners.add(applySchemes);
    const removeListeners = () => {
      _listeners.delete(resetSchemes);
      _schemeListeners.delete(applySchemes);
    };

    if (hasFreshCache()) {
      setSchemes(_cache ?? []);
      setLoading(false);
      setError(null);
      return removeListeners;
    }

    void refresh({ force: false });

    return removeListeners;
  }, [enabled, refresh]);

  return { schemes, loading, error, refresh };
}

// --- API functions ---

export async function createTableScheme(body: {
  name: string;
  description?: string;
  tables?: Record<string, TableSchemeTableDef>;
}) {
  const requestGeneration = _sessionGeneration;
  supersedeTableSchemeReads();
  const createdScheme = await api<TableScheme>("/v1/memory/table-schemes", {
    method: "POST",
    body: JSON.stringify(body),
  });
  if (requestGeneration === _sessionGeneration) {
    upsertCachedTableScheme(createdScheme);
  }
  return createdScheme;
}

export async function updateTableScheme(
  id: string,
  body: Partial<{
    name: string;
    description: string;
    tables: Record<string, TableSchemeTableDef>;
  }>
) {
  const requestGeneration = _sessionGeneration;
  supersedeTableSchemeReads();
  const updatedScheme = await api<TableScheme>(`/v1/memory/table-schemes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  if (requestGeneration === _sessionGeneration) {
    upsertCachedTableScheme(updatedScheme);
  }
  return updatedScheme;
}

export async function deleteTableScheme(id: string) {
  const requestGeneration = _sessionGeneration;
  supersedeTableSchemeReads();
  const result = await api(`/v1/memory/table-schemes/${id}`, { method: "DELETE" });
  if (requestGeneration === _sessionGeneration) {
    updateCachedTableSchemes((schemes) =>
      schemes.filter((scheme) => scheme.id !== id)
    );
  }
  return result;
}

export async function duplicateTableScheme(id: string) {
  const requestGeneration = _sessionGeneration;
  supersedeTableSchemeReads();
  const duplicatedScheme = await api<TableScheme>(`/v1/memory/table-schemes/${id}/duplicate`, {
    method: "POST",
  });
  if (requestGeneration === _sessionGeneration) {
    upsertCachedTableScheme(duplicatedScheme);
  }
  return duplicatedScheme;
}
