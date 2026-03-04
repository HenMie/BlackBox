"use client";

import { useState, useCallback, useEffect } from "react";
import { api } from "@/lib/api";

// Request dedup cache – not a data source. Call invalidateTableSchemeCache() after writes.
let _cache: TableScheme[] | null = null;
let _cacheTime = 0;
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;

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

export function useTableSchemes() {
  const [schemes, setSchemes] = useState<TableScheme[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      invalidateTableSchemeCache();
      const data = await api<TableScheme[]>("/v1/memory/table-schemes");
      if (data.length > 0) {
        _cache = data;
        _cacheTime = Date.now();
      }
      setSchemes(data);
    } catch {
      setError("Failed to load table schemes");
      setSchemes([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (_cache && Date.now() - _cacheTime < STALE_MS) {
      setSchemes(_cache);
      setLoading(false);
      return;
    }
    refresh();
  }, [refresh]);

  return { schemes, loading, error, refresh };
}

// --- API functions ---

export async function createTableScheme(body: {
  name: string;
  description?: string;
  tables?: Record<string, TableSchemeTableDef>;
}) {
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
  return api<TableScheme>(`/v1/memory/table-schemes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteTableScheme(id: string) {
  return api(`/v1/memory/table-schemes/${id}`, { method: "DELETE" });
}

export async function duplicateTableScheme(id: string) {
  return api<TableScheme>(`/v1/memory/table-schemes/${id}/duplicate`, {
    method: "POST",
  });
}
