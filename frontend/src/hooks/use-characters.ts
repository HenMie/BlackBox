"use client";

import { useState, useEffect, useCallback } from "react";
import { api } from "@/lib/api";

export interface Character {
  id: string;
  name: string;
  avatar_url: string | null;
  persona: string | null;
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
  user_profile_id: string | null;
  diary_enabled: boolean;
  moment_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export function useCharacters() {
  const [characters, setCharacters] = useState<Character[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setLoading(true);
      const data = await api<Character[]>("/v1/characters");
      setCharacters(data);
      setError(null);
    } catch {
      setError("Failed to load characters");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { characters, loading, error, refresh };
}
