"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

// Request dedup cache – not a data source. Call invalidateTemplateCache() after writes.
let _cache: PromptTemplate[] | null = null;
let _cacheTime = 0;
let _cacheScope: string | undefined = undefined;
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;
const promptSessionListeners = new Set<(hasSession: boolean) => void>();

export function invalidateTemplateCache() {
  _cache = null;
  _cacheTime = 0;
  _cacheScope = undefined;
}

export function resetPromptSession() {
  invalidateTemplateCache();
  const hasSession = Boolean(getAccessToken());
  promptSessionListeners.forEach((listener) => listener(hasSession));
}

registerSessionReset(resetPromptSession);

function usePromptSessionReset(listener: (hasSession: boolean) => void) {
  useEffect(() => {
    promptSessionListeners.add(listener);
    return () => {
      promptSessionListeners.delete(listener);
    };
  }, [listener]);
}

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
  segments?: RenderedSegment[] | null;
}

export interface RenderedSegment {
  text: string;
  kind: "text" | "resolved_variable" | "unresolved_variable";
  full_key: string | null;
}

export interface RenderPreviewResult {
  rendered_blocks: RenderedBlock[];
  total_chars: number;
  total_token_estimate: number;
}

function resolvePromptErrorMessage(error: unknown, fallback: string) {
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

// --- Hooks ---

export function useTemplates(scope?: string) {
  const [templates, setTemplates] = useState<PromptTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const scopeKey = scope ?? "all";
  const requestSeqRef = useRef(0);
  const latestScopeKeyRef = useRef(scopeKey);
  const loadedScopeKeyRef = useRef<string | null>(null);

  useEffect(() => {
    latestScopeKeyRef.current = scopeKey;
    requestSeqRef.current += 1;
  }, [scopeKey]);

  const refresh = useCallback(async () => {
    const requestScopeKey = scopeKey;
    if (latestScopeKeyRef.current !== requestScopeKey) return;

    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    if (loadedScopeKeyRef.current !== requestScopeKey) {
      setTemplates([]);
    }

    setLoading(true);
    setError(null);
    try {
      invalidateTemplateCache();
      const params = new URLSearchParams();
      if (scope) params.set("scope", scope);
      const qs = params.toString();
      const data = await api<PromptTemplate[]>(
        `/v1/prompts/templates${qs ? `?${qs}` : ""}`
      );
      if (latestScopeKeyRef.current !== requestScopeKey || requestSeqRef.current !== requestSeq) return;

      if (data.length > 0) {
        _cache = data;
        _cacheTime = Date.now();
        _cacheScope = scope;
      }
      setTemplates(data);
      loadedScopeKeyRef.current = requestScopeKey;
    } catch (error) {
      if (latestScopeKeyRef.current !== requestScopeKey || requestSeqRef.current !== requestSeq) return;

      setError(resolvePromptErrorMessage(error, "Failed to load templates"));
    } finally {
      if (latestScopeKeyRef.current !== requestScopeKey || requestSeqRef.current !== requestSeq) return;

      setLoading(false);
    }
  }, [scope, scopeKey]);

  const resetSession = useCallback((hasSession: boolean) => {
    requestSeqRef.current += 1;
    loadedScopeKeyRef.current = null;
    setTemplates([]);
    setError(null);
    if (hasSession) {
      void refresh();
    } else {
      setLoading(false);
    }
  }, [refresh]);

  usePromptSessionReset(resetSession);

  useEffect(() => {
    if (_cache && Date.now() - _cacheTime < STALE_MS && _cacheScope === scope) {
      setTemplates(_cache);
      loadedScopeKeyRef.current = scopeKey;
      setLoading(false);
      return;
    }
    refresh();
  }, [refresh, scope, scopeKey]);

  return { templates, loading, error, refresh };
}

export function useTemplate(templateId: string | null) {
  const [template, setTemplate] = useState<TemplateWithBlocks | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const templateKey = templateId ?? "none";
  const requestSeqRef = useRef(0);
  const latestTemplateKeyRef = useRef(templateKey);
  const loadedTemplateKeyRef = useRef<string | null>(null);

  useEffect(() => {
    latestTemplateKeyRef.current = templateKey;
    requestSeqRef.current += 1;
  }, [templateKey]);

  const refresh = useCallback(async (opts?: { silent?: boolean }) => {
    const requestTemplateKey = templateKey;
    if (latestTemplateKeyRef.current !== requestTemplateKey) return;

    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    if (!templateId) {
      setTemplate(null);
      setError(null);
      setLoading(false);
      loadedTemplateKeyRef.current = requestTemplateKey;
      return;
    }
    const silent = opts?.silent === true;
    if (!silent) setLoading(true);
    setError(null);
    if (!silent && loadedTemplateKeyRef.current !== requestTemplateKey) {
      setTemplate(null);
    }
    try {
      const data = await api<TemplateWithBlocks>(
        `/v1/prompts/templates/${templateId}`
      );
      if (latestTemplateKeyRef.current !== requestTemplateKey || requestSeqRef.current !== requestSeq) return;

      setTemplate(data);
      loadedTemplateKeyRef.current = requestTemplateKey;
    } catch (error) {
      if (latestTemplateKeyRef.current !== requestTemplateKey || requestSeqRef.current !== requestSeq) return;

      setError(resolvePromptErrorMessage(error, "Failed to load template"));
      if (!silent) {
        setTemplate((current) => (current?.id === templateId ? current : null));
      }
    } finally {
      if (latestTemplateKeyRef.current !== requestTemplateKey || requestSeqRef.current !== requestSeq) return;

      if (!silent) setLoading(false);
    }
  }, [templateId, templateKey]);

  const resetSession = useCallback(() => {
    requestSeqRef.current += 1;
    loadedTemplateKeyRef.current = null;
    setTemplate(null);
    setError(null);
    setLoading(false);
  }, []);

  usePromptSessionReset(resetSession);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { template, loading, error, refresh };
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
  invalidateTemplateCache();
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
  invalidateTemplateCache();
  return api<PromptTemplate>(`/v1/prompts/templates/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteTemplate(id: string) {
  invalidateTemplateCache();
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
  character_id?: string;
  variables?: Record<string, string>;
}) {
  return api<RenderPreviewResult>("/v1/prompts/render-preview", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function duplicateTemplate(id: string) {
  invalidateTemplateCache();
  return api<TemplateWithBlocks>(`/v1/prompts/templates/${id}/duplicate`, {
    method: "POST",
  });
}

export async function fetchBoundCharacters(
  templateId: string
): Promise<Array<{ id: string; name: string; avatar_url: string | null }>> {
  return api(`/v1/prompts/templates/${templateId}/bound-characters`);
}
