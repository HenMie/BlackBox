"use client";

import { useState, useCallback } from "react";
import { api } from "@/lib/api";

export interface FillInstruction {
  op: "insert" | "update" | "delete";
  table: string;
  record_id?: string;
  data?: Record<string, unknown>;
}

export interface FillResponse {
  thought?: string;
  instructions: FillInstruction[];
  token_usage_recorded: boolean;
  warnings: string[];
}

export interface InstructionResult {
  index: number;
  success: boolean;
  error?: string;
  record_id?: string;
}

export interface EmbeddingInstructionResult {
  index: number;
  table: string;
  record_id?: string;
  status: "embedded" | "skipped" | "embedding_error";
  embedding_dim: number | null;
  token_usage_recorded: boolean;
  embedding_written: boolean;
  error?: string;
  warnings: string[];
}

export interface ApplyResult {
  status: "ok" | "partial_error";
  results: InstructionResult[];
  embedding_results: EmbeddingInstructionResult[];
}

export interface TableFillGenerateOptions {
  conversationId?: string;
  tableNames?: string[];
  schemeId?: string | null;
  tableSchemeId?: string | null;
  promptText?: string | null;
  contextDepth?: number;
}

export interface TableFillSchemeBlock {
  id: string;
  scheme_id: string;
  role: string;
  title: string;
  content: string;
  enabled: boolean;
  order_no: number;
  created_at: string;
  updated_at: string;
}

export interface TableFillScheme {
  id: string;
  user_id: string;
  name: string;
  prompt_text: string;
  temperature: number;
  is_default: boolean;
  blocks: TableFillSchemeBlock[];
  created_at: string;
  updated_at: string;
}

export function useTableFill(characterId: string | null) {
  const [generating, setGenerating] = useState(false);
  const [applying, setApplying] = useState(false);
  const [response, setResponse] = useState<FillResponse | null>(null);
  const [applyResult, setApplyResult] = useState<ApplyResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const generate = useCallback(async (options: TableFillGenerateOptions = {}) => {
    if (!characterId) return;
    setGenerating(true);
    setError(null);
    setResponse(null);
    setApplyResult(null);
    try {
      const payload: Record<string, unknown> = { character_id: characterId };
      if (options.conversationId) payload.conversation_id = options.conversationId;
      if (options.tableNames) payload.table_names = options.tableNames;
      if (options.schemeId) payload.scheme_id = options.schemeId;
      if (options.tableSchemeId) payload.table_scheme_id = options.tableSchemeId;
      const trimmedPrompt = options.promptText?.trim();
      if (trimmedPrompt) payload.prompt_text = trimmedPrompt;
      if (options.contextDepth !== undefined) payload.context_depth = options.contextDepth;
      const data = await api<FillResponse>("/v1/memory/table-fill/generate", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setResponse(data);
    } catch (error) {
      setError(resolveTableFillErrorMessage(error, "Failed to generate table-fill suggestions"));
    } finally {
      setGenerating(false);
    }
  }, [characterId]);

  const apply = useCallback(async (instructions: FillInstruction[]) => {
    if (!characterId) return;
    setApplying(true);
    setError(null);
    try {
      const data = await api<ApplyResult>("/v1/memory/table-fill/apply", {
        method: "POST",
        body: JSON.stringify({ character_id: characterId, instructions }),
      });
      setApplyResult(data);
    } catch (error) {
      setError(resolveTableFillErrorMessage(error, "Failed to apply table-fill suggestions"));
    } finally {
      setApplying(false);
    }
  }, [characterId]);

  const reset = useCallback(() => {
    setResponse(null);
    setApplyResult(null);
    setError(null);
  }, []);

  return { generating, applying, response, applyResult, error, generate, apply, reset };
}


export function useTableFillSchemes(locale?: string) {
  const [schemes, setSchemes] = useState<TableFillScheme[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const query = locale ? `?locale=${encodeURIComponent(locale)}` : "";
      const data = await api<TableFillScheme[]>(`/v1/memory/table-fill/schemes${query}`);
      setSchemes(data);
    } catch (error) {
      setError(resolveTableFillErrorMessage(error, "Failed to load table-fill schemes"));
    } finally {
      setLoading(false);
    }
  }, [locale]);

  return { schemes, loading, error, refresh };
}

function resolveTableFillErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

// --- Scheme API ---

export async function createTableFillScheme(body: {
  name: string;
  prompt_text?: string;
  temperature?: number;
  blocks?: Omit<TableFillSchemeBlock, "id" | "scheme_id" | "created_at" | "updated_at">[];
}) {
  return api<TableFillScheme>("/v1/memory/table-fill/schemes", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateTableFillScheme(
  id: string,
  body: Partial<{ name: string; prompt_text: string; temperature: number }>
) {
  return api<TableFillScheme>(`/v1/memory/table-fill/schemes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteTableFillScheme(id: string) {
  return api(`/v1/memory/table-fill/schemes/${id}`, { method: "DELETE" });
}

export async function duplicateTableFillScheme(id: string) {
  return api<TableFillScheme>(`/v1/memory/table-fill/schemes/${id}/duplicate`, {
    method: "POST",
  });
}

// --- Block API ---

export async function createSchemeBlock(
  schemeId: string,
  body: { role: string; title: string; content: string; enabled?: boolean; order_no?: number }
) {
  return api<TableFillSchemeBlock>(`/v1/memory/table-fill/schemes/${schemeId}/blocks`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateSchemeBlock(
  blockId: string,
  body: Partial<{ role: string; title: string; content: string; enabled: boolean; order_no: number }>
) {
  return api<TableFillSchemeBlock>(`/v1/memory/table-fill/schemes/blocks/${blockId}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteSchemeBlock(blockId: string) {
  return api(`/v1/memory/table-fill/schemes/blocks/${blockId}`, { method: "DELETE" });
}

export async function reorderSchemeBlocks(schemeId: string, blockIds: string[]) {
  return api(`/v1/memory/table-fill/schemes/${schemeId}/blocks/reorder`, {
    method: "POST",
    body: JSON.stringify({ block_ids: blockIds }),
  });
}
