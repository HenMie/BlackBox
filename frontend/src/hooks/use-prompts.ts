"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

// --- Types ---

export interface PromptTemplate {
  id: string;
  user_id: string;
  character_id: string | null;
  name: string;
  scope: string;
  is_default: boolean;
  model_preset_id: string | null;
  temperature: number;
  top_p: number;
  max_tokens: number;
  reasoning_effort: string | null;
  enable_thinking: boolean;
  bound_character_count: number;
  created_at: string;
  updated_at: string;
}

export interface PromptBlock {
  id: string;
  template_id: string;
  role: string;
  title: string;
  content: string;
  enabled: boolean;
  order_no: number;
  priority: number;
  created_at: string;
  updated_at: string;
}

export interface TemplateWithBlocks extends PromptTemplate {
  blocks: PromptBlock[];
}

export interface RenderedBlock {
  block_id: string;
  role: string;
  title: string;
  content: string;
  priority: number;
  trimmed: boolean;
}

export interface RenderPreviewResult {
  rendered_blocks: RenderedBlock[];
  total_chars: number;
  estimated_tokens: number;
  trimmed: boolean;
}

// --- Hooks ---

export function useTemplates(scope?: string) {
  const [templates, setTemplates] = useState<PromptTemplate[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (scope) params.set("scope", scope);
      const qs = params.toString();
      const data = await api<PromptTemplate[]>(
        `/v1/prompts/templates${qs ? `?${qs}` : ""}`
      );
      setTemplates(data);
    } catch {
      setTemplates([]);
    } finally {
      setLoading(false);
    }
  }, [scope]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { templates, loading, refresh };
}

export function useTemplate(templateId: string | null) {
  const [template, setTemplate] = useState<TemplateWithBlocks | null>(null);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    if (!templateId) {
      setTemplate(null);
      return;
    }
    setLoading(true);
    try {
      const data = await api<TemplateWithBlocks>(
        `/v1/prompts/templates/${templateId}`
      );
      setTemplate(data);
    } catch {
      setTemplate(null);
    } finally {
      setLoading(false);
    }
  }, [templateId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { template, loading, refresh };
}

export async function createTemplate(body: {
  name: string;
  scope: string;
  model_preset_id?: string | null;
  temperature?: number;
  top_p?: number;
  max_tokens?: number;
  reasoning_effort?: string | null;
  enable_thinking?: boolean;
}) {
  return api<PromptTemplate>("/v1/prompts/templates", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateTemplate(
  id: string,
  body: Partial<{
    name: string;
    scope: string;
    model_preset_id: string | null;
    temperature: number;
    top_p: number;
    max_tokens: number;
    reasoning_effort: string | null;
    enable_thinking: boolean;
  }>
) {
  return api<PromptTemplate>(`/v1/prompts/templates/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteTemplate(id: string) {
  return api(`/v1/prompts/templates/${id}`, { method: "DELETE" });
}

export async function createBlock(
  templateId: string,
  body: {
    role?: string;
    title: string;
    content: string;
    enabled?: boolean;
    order_no?: number;
    priority?: number;
  }
) {
  return api<PromptBlock>(`/v1/prompts/templates/${templateId}/blocks`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateBlock(
  blockId: string,
  body: Partial<{
    role: string;
    title: string;
    content: string;
    enabled: boolean;
    order_no: number;
    priority: number;
  }>
) {
  return api<PromptBlock>(`/v1/prompts/blocks/${blockId}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteBlock(blockId: string) {
  return api(`/v1/prompts/blocks/${blockId}`, { method: "DELETE" });
}

export async function reorderBlocks(templateId: string, blockIds: string[]) {
  return api<PromptBlock[]>(
    `/v1/prompts/templates/${templateId}/blocks/reorder`,
    {
      method: "POST",
      body: JSON.stringify({ block_ids: blockIds }),
    }
  );
}

export async function renderPreview(body: {
  template_id: string;
  variables?: Record<string, string>;
  max_tokens?: number | null;
}) {
  return api<RenderPreviewResult>("/v1/prompts/render-preview", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function duplicateTemplate(id: string) {
  return api<TemplateWithBlocks>(`/v1/prompts/templates/${id}/duplicate`, {
    method: "POST",
  });
}

export async function fetchBoundCharacters(
  templateId: string
): Promise<Array<{ id: string; name: string; avatar_url: string | null }>> {
  return api(`/v1/prompts/templates/${templateId}/bound-characters`);
}
