"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

export interface PromptScheme {
  id: string;
  user_id: string;
  name: string;
  scope: "chat" | "diary" | "moment";
  template_id: string | null;
  model_preset_id: string | null;
  temperature: number;
  top_p: number;
  max_tokens: number;
  reasoning_effort: "low" | "medium" | "high" | null;
  enable_thinking: boolean;
  is_default: boolean;
  bound_character_count: number;
  created_at: string;
  updated_at: string;
}

export interface PromptSchemeCreate {
  name: string;
  scope: "chat" | "diary" | "moment";
  template_id?: string | null;
  model_preset_id?: string | null;
  temperature?: number;
  top_p?: number;
  max_tokens?: number;
  reasoning_effort?: "low" | "medium" | "high" | null;
  enable_thinking?: boolean;
}

export interface PromptSchemeUpdate {
  name?: string;
  scope?: "chat" | "diary" | "moment";
  template_id?: string | null;
  model_preset_id?: string | null;
  temperature?: number;
  top_p?: number;
  max_tokens?: number;
  reasoning_effort?: "low" | "medium" | "high" | null;
  enable_thinking?: boolean;
}

export function usePromptSchemes(scope?: "chat" | "diary" | "moment") {
  const [schemes, setSchemes] = useState<PromptScheme[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (scope) {
        params.set("scope", scope);
      }
      const query = params.toString();
      const data = await api<PromptScheme[]>(
        `/v1/prompt-schemes${query ? `?${query}` : ""}`
      );
      setSchemes(data);
    } catch {
      setSchemes([]);
    } finally {
      setLoading(false);
    }
  }, [scope]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { schemes, loading, refresh };
}

export async function createPromptScheme(body: PromptSchemeCreate) {
  return api<PromptScheme>("/v1/prompt-schemes", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updatePromptScheme(id: string, body: PromptSchemeUpdate) {
  return api<PromptScheme>(`/v1/prompt-schemes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deletePromptScheme(id: string) {
  return api(`/v1/prompt-schemes/${id}`, {
    method: "DELETE",
  });
}

export async function fetchSchemeBoundCharacters(
  schemeId: string
): Promise<Array<{ id: string; name: string; avatar_url: string | null }>> {
  return api(`/v1/prompt-schemes/${schemeId}/bound-characters`);
}

