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
}

export interface InstructionResult {
  index: number;
  success: boolean;
  error?: string;
  record_id?: string;
}

export interface ApplyResult {
  results: InstructionResult[];
}

export function useTableFill(characterId: string | null) {
  const [generating, setGenerating] = useState(false);
  const [applying, setApplying] = useState(false);
  const [response, setResponse] = useState<FillResponse | null>(null);
  const [applyResult, setApplyResult] = useState<ApplyResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const generate = useCallback(async (conversationId?: string, tableNames?: string[]) => {
    if (!characterId) return;
    setGenerating(true);
    setError(null);
    setResponse(null);
    setApplyResult(null);
    try {
      const payload: Record<string, unknown> = { character_id: characterId };
      if (conversationId) payload.conversation_id = conversationId;
      if (tableNames) payload.table_names = tableNames;
      const data = await api<FillResponse>("/v1/memory/table-fill/generate", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setResponse(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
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
    } catch (err) {
      setError(err instanceof Error ? err.message : "Apply failed");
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
