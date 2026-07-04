"use client";

import { useState, useCallback, useEffect } from "react";
import { ApiError, api } from "@/lib/api";

let _cache: TableScheme[] | null = null;
let _cacheTime = 0;
let _inFlight: Promise<TableScheme[]> | null = null;
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;

function hasFreshCache() {
  return _cache !== null && Date.now() - _cacheTime < STALE_MS;
}

async function fetchTableSchemes(force = false) {
  if (!force && hasFreshCache()) {
    return _cache ?? [];
  }

  if (_inFlight) {
    return _inFlight;
  }

  _inFlight = api<TableScheme[]>("/v1/memory/table-schemes")
    .then((data) => {
      _cache = data;
      _cacheTime = Date.now();
      return data;
    })
    .finally(() => {
      _inFlight = null;
    });

  return _inFlight;
}

export function invalidateTableSchemeCache() {
  _cache = null;
  _cacheTime = 0;
}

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

export function useTableSchemes() {
  const [schemes, setSchemes] = useState<TableScheme[]>(() =>
    hasFreshCache() ? (_cache ?? []) : []
  );
  const [loading, setLoading] = useState(() => !hasFreshCache());
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (options?: { force?: boolean }) => {
    const force = options?.force ?? true;

    setLoading(true);
    setError(null);
    try {
      const data = await fetchTableSchemes(force);
      setSchemes(data);
    } catch (error) {
      setError(resolveTableSchemeErrorMessage(error, "Failed to load table schemes"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (hasFreshCache()) {
      setSchemes(_cache ?? []);
      setLoading(false);
      setError(null);
      return;
    }

    void refresh({ force: false });
  }, [refresh]);

  return { schemes, loading, error, refresh };
}

// --- API functions ---

export async function createTableScheme(body: {
  name: string;
  description?: string;
  tables?: Record<string, TableSchemeTableDef>;
}) {
  invalidateTableSchemeCache();
  return api<TableScheme>("/v1/memory/table-schemes", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateTableScheme(
  id: string,
  body: Partial<{
    name: string;
    description: string;
    tables: Record<string, TableSchemeTableDef>;
  }>
) {
  invalidateTableSchemeCache();
  return api<TableScheme>(`/v1/memory/table-schemes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteTableScheme(id: string) {
  invalidateTableSchemeCache();
  return api(`/v1/memory/table-schemes/${id}`, { method: "DELETE" });
}

export async function duplicateTableScheme(id: string) {
  invalidateTableSchemeCache();
  return api<TableScheme>(`/v1/memory/table-schemes/${id}/duplicate`, {
    method: "POST",
  });
}
