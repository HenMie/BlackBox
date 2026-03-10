"use client";

import { useState, useEffect, useCallback } from "react";
import { api } from "@/lib/api";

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
  memory_rerank_method: string;
  memory_recall_config: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

// Request dedup cache
let _cache: Character[] | null = null;
let _cacheTime = 0;
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;

export function invalidateCharacterCache() {
  _cache = null;
  _cacheTime = 0;
}

export function useCharacters() {
  const [characters, setCharacters] = useState<Character[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setLoading(true);
      invalidateCharacterCache();
      const data = await api<Character[]>("/v1/characters");
      _cache = data;
      _cacheTime = Date.now();
      setCharacters(data);
      setError(null);
    } catch {
      setError("Failed to load characters");
    } finally {
      setLoading(false);
    }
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
