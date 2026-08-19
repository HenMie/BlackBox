"use client";

import { api } from "@/lib/api";
import { useSessionScopedCollection } from "@/hooks/use-session-scoped-collection";

// --- Types ---

export interface ModelProfile {
  id: string | null;
  task_type: string;
  assignment_mode?: "follow_admin" | "custom";
  provider: string | null;
  model: string | null;
  effective_preset_id?: string | null;
  effective_preset_name?: string | null;
  admin_preset_id?: string | null;
  admin_preset_name?: string | null;
  is_admin_default_configured?: boolean;
  warning?: string | null;
  generation_config?: GenerationConfig;
  created_at: string | null;
  updated_at: string | null;
}

export interface GenerationConfig {
  temperature: number | null;
  top_p: number | null;
  max_tokens: number;
  reasoning_effort: string | null;
  thinking_mode: "auto" | "enabled" | "disabled";
}

// --- Model Profiles ---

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
