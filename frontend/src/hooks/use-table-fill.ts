"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { api } from "@/lib/api";
import { useSessionScopedCollection } from "@/hooks/use-session-scoped-collection";
import { registerSessionReset } from "@/lib/session-reset";
import { incrementMemoryVersion } from "@/stores/chat-store";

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

export function hasSuccessfulTableFillMutation(
  result: Pick<ApplyResult, "results">,
): boolean {
  return result.results.some((instruction) => instruction.success);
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
  const workflowVersionRef = useRef(0);
  const generationRequestSeqRef = useRef(0);
  const applyRequestSeqRef = useRef(0);

  const invalidateRequests = useCallback(() => {
    workflowVersionRef.current += 1;
    generationRequestSeqRef.current += 1;
    applyRequestSeqRef.current += 1;
  }, []);

  const clearState = useCallback(() => {
    setGenerating(false);
    setApplying(false);
    setResponse(null);
    setApplyResult(null);
    setError(null);
  }, []);

  const reset = useCallback(() => {
    invalidateRequests();
    clearState();
  }, [clearState, invalidateRequests]);

  const generate = useCallback(async (options: TableFillGenerateOptions = {}) => {
    if (!characterId) return;
    const workflowVersion = workflowVersionRef.current + 1;
    workflowVersionRef.current = workflowVersion;
    const requestSeq = generationRequestSeqRef.current + 1;
    generationRequestSeqRef.current = requestSeq;
    applyRequestSeqRef.current += 1;
    setGenerating(true);
    setApplying(false);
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
      if (
        workflowVersionRef.current !== workflowVersion ||
        generationRequestSeqRef.current !== requestSeq
      ) return;
      setResponse(data);
    } catch (error) {
      if (
        workflowVersionRef.current !== workflowVersion ||
        generationRequestSeqRef.current !== requestSeq
      ) return;
      setError(resolveTableFillErrorMessage(error, "Failed to generate table-fill suggestions"));
    } finally {
      if (
        workflowVersionRef.current === workflowVersion &&
        generationRequestSeqRef.current === requestSeq
      ) {
        setGenerating(false);
      }
    }
  }, [characterId]);

  const apply = useCallback(async (instructions: FillInstruction[]) => {
    if (!characterId) return;
    const workflowVersion = workflowVersionRef.current;
    const requestSeq = applyRequestSeqRef.current + 1;
    applyRequestSeqRef.current = requestSeq;
    setApplying(true);
    setError(null);
    setApplyResult(null);
    try {
      const data = await api<ApplyResult>("/v1/memory/table-fill/apply", {
        method: "POST",
        body: JSON.stringify({ character_id: characterId, instructions }),
      });
      if (
        workflowVersionRef.current !== workflowVersion ||
        applyRequestSeqRef.current !== requestSeq
      ) return;
      setApplyResult(data);
      if (hasSuccessfulTableFillMutation(data)) {
        incrementMemoryVersion();
      }
    } catch (error) {
      if (
        workflowVersionRef.current !== workflowVersion ||
        applyRequestSeqRef.current !== requestSeq
      ) return;
      setError(resolveTableFillErrorMessage(error, "Failed to apply table-fill suggestions"));
    } finally {
      if (
        workflowVersionRef.current === workflowVersion &&
        applyRequestSeqRef.current === requestSeq
      ) {
        setApplying(false);
      }
    }
  }, [characterId]);

  useEffect(() => {
    reset();
    return invalidateRequests;
  }, [characterId, invalidateRequests, reset]);

  useEffect(
    () => registerSessionReset(reset),
    [reset],
  );

  return { generating, applying, response, applyResult, error, generate, apply, reset };
}


export function useTableFillSchemes(locale?: string) {
  const loadSchemes = useCallback(() => {
    const query = locale ? `?locale=${encodeURIComponent(locale)}` : "";
    return api<TableFillScheme[]>(`/v1/memory/table-fill/schemes${query}`);
  }, [locale]);
  const { items, loading, error, refresh } = useSessionScopedCollection(
    loadSchemes,
    copyTableFillSchemes,
  );

  return { schemes: items, loading, error, refresh };
}

function copyTableFillSchemes(schemes: readonly TableFillScheme[]) {
  return schemes.map((scheme) => ({
    ...scheme,
    blocks: scheme.blocks.map((block) => ({ ...block })),
  }));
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
