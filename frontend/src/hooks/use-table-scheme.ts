"use client";

import { useState, useCallback } from "react";
import { api } from "@/lib/api";

export interface TableSchemeColumnDef {
  key: string;
  name: string;
  description: string;
  examples: string[];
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
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api<TableScheme[]>("/v1/memory/table-schemes");
      setSchemes(data);
    } catch {
      setError("Failed to load table schemes");
      setSchemes([]);
    } finally {
      setLoading(false);
    }
  }, []);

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
