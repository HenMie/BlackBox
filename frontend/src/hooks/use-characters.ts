"use client";

import { useState, useEffect, useCallback } from "react";
import { ApiError, api } from "@/lib/api";
import { registerSessionReset } from "@/lib/session-reset";

export interface MomentFixedTimeConfig {
  time: string;
}

export interface MomentProbabilityConfig {
  interval_minutes: number;
  probability: number;
}

export interface MomentRandomWindowConfig {
  start_time: string;
  end_time: string;
  posts_per_day: number;
}

export interface MomentAutoRule {
  mode: "fixed_time" | "probability" | "random_window";
  daily_max_posts: number;
  fixed_time: MomentFixedTimeConfig;
  probability: MomentProbabilityConfig;
  random_window: MomentRandomWindowConfig;
}

export interface DiaryAutoRule {
  time: string;
}

export interface MemoryRecallConfig {
  vector_max_distance: number;
  characters_recall_k: number;
  events_recall_k: number;
  tasks_recall_k: number;
  characters_keep_k: number;
  events_keep_k: number;
  tasks_keep_k: number;
  chat_recall_k: number;
  chat_keep_k: number;
  chunk_context_enabled: boolean;
  chunk_context_keep_k: number;
  recent_summary_skip_turns: number;
  recent_summary_load_turns: number;
  recent_summary_keep_k: number;
}

export interface Character {
  id: string;
  name: string;
  avatar_url: string | null;
  is_default: boolean;
  embedding_model: string | null;
  embedding_dim: number;
  memory_recall_enabled: boolean;
  memory_write_enabled: boolean;
  memory_recall_visible_in_chat: boolean;
  memory_write_visible_in_chat: boolean;
  prompt_template_id: string | null;
  diary_template_id: string | null;
  moment_template_id: string | null;
  chat_scheme_id: string | null;
  diary_scheme_id: string | null;
  moment_scheme_id: string | null;
  diary_enabled: boolean;
  diary_auto_rule?: DiaryAutoRule | null;
  moment_enabled: boolean;
  moment_auto_rule?: MomentAutoRule | null;
  festivals_enabled: boolean;
  memory_recall_config: MemoryRecallConfig;
  created_at: string;
  updated_at: string;
}

// Request dedup cache
let _cache: Character[] | null = null;
let _cacheTime = 0;
let _sessionGeneration = 0;
const _sessionResetListeners = new Set<() => void>();
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;

export function invalidateCharacterCache() {
  _cache = null;
  _cacheTime = 0;
}

export function resetCharacterSession() {
  _sessionGeneration += 1;
  invalidateCharacterCache();
  _sessionResetListeners.forEach((listener) => listener());
}

registerSessionReset(resetCharacterSession);

function resolveCharacterErrorMessage(error: unknown, fallback: string) {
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

export function useCharacters() {
  const [characters, setCharacters] = useState<Character[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    const requestGeneration = _sessionGeneration;
    try {
      setLoading(true);
      const data = await api<Character[]>("/v1/characters");
      if (requestGeneration !== _sessionGeneration) return "superseded";
      _cache = data;
      _cacheTime = Date.now();
      setCharacters(data);
      setError(null);
      return "applied";
    } catch (error) {
      if (requestGeneration !== _sessionGeneration) return "superseded";
      setError(resolveCharacterErrorMessage(error, "Failed to load characters"));
    } finally {
      if (requestGeneration === _sessionGeneration) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const reset = () => {
      setCharacters([]);
      setLoading(false);
      setError(null);
    };
    _sessionResetListeners.add(reset);
    return () => {
      _sessionResetListeners.delete(reset);
    };
  }, []);

  useEffect(() => {
    if (_cache && Date.now() - _cacheTime < STALE_MS) {
      setCharacters(_cache);
      setLoading(false);
      return;
    }
    refresh();
  }, [refresh]);

  return { characters, loading, error, refresh };
}
