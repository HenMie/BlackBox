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

  return { records, loading, refresh };
}
