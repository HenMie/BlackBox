"use client";

import { api } from "@/lib/api";
import { useSessionScopedCollection } from "@/hooks/use-session-scoped-collection";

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

// --- Provider Credentials ---

function loadCredentials() {
  return api<Credential[]>("/v1/providers/credentials");
}

function copyCredentials(credentials: readonly Credential[]) {
  return credentials.map((credential) => ({ ...credential }));
}

export function useCredentials() {
  const { items, loading, error, refresh } = useSessionScopedCollection(
    loadCredentials,
    copyCredentials,
  );

  return { credentials: items, loading, error, refresh };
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

function loadModelProfiles() {
  return api<ModelProfile[]>("/v1/settings/models");
}

function copyModelProfiles(profiles: readonly ModelProfile[]) {
  return profiles.map((profile) => ({ ...profile }));
}

export function useModelProfiles() {
  const { items, loading, error, refresh } = useSessionScopedCollection(
    loadModelProfiles,
    copyModelProfiles,
  );

  return { profiles: items, loading, error, refresh };
}
