"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";

// --- Types ---

export interface Credential {
  id: string;
  provider: string;
  key_hint: string | null;
  is_valid: boolean;
  created_at: string;
  updated_at: string;
}

export interface ModelProfile {
  id: string | null;
  task_type: string;
  assignment_mode?: "follow_admin" | "custom";
  provider: string | null;
  model: string | null;
  config: Record<string, unknown> | null;
  effective_preset_id?: string | null;
  effective_preset_name?: string | null;
  admin_preset_id?: string | null;
  admin_preset_name?: string | null;
  is_admin_default_configured?: boolean;
  is_legacy_custom_config?: boolean;
  warning?: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ValidateResult {
  provider: string;
  is_valid: boolean;
  message: string;
}

function resolveProviderErrorMessage(error: unknown) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return "Request failed";
}

// --- Provider Credentials ---

export function useCredentials() {
  const [credentials, setCredentials] = useState<Credential[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api<Credential[]>("/v1/providers/credentials");
      setCredentials(data);
    } catch (err) {
      setError(resolveProviderErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { credentials, loading, error, refresh };
}

// --- Model Profiles ---

export const TASK_TYPES = [
  { key: "main_chat", label: "Main Chat" },
  { key: "embedding", label: "Embedding" },
  { key: "memory_query", label: "Memory Query" },
  { key: "memory_rerank", label: "Memory Rerank" },
  { key: "image_generation", label: "Image Generation" },
  { key: "vision", label: "Vision" },
  { key: "table_fill", label: "Table Fill" },
] as const;

export const PROVIDERS = [
  { key: "openai", label: "OpenAI" },
  { key: "gemini", label: "Gemini" },
  { key: "claude", label: "Claude" },
  { key: "novelai", label: "NovelAI" },
] as const;

export function useModelProfiles() {
  const [profiles, setProfiles] = useState<ModelProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api<ModelProfile[]>("/v1/settings/models");
      setProfiles(data);
    } catch (err) {
      setError(resolveProviderErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { profiles, loading, error, refresh };
}
