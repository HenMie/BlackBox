"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { NormalizedModelPreset } from "@/hooks/use-model-presets";
import type { GenerationConfig } from "@/hooks/use-providers";
import { normalizeGenerationConfigForPreset } from "@/lib/generation-config";

export type GenerationConfigSaveStatus = "idle" | "saving" | "saved" | "error";

type UpdateConversation = (
  conversationId: string,
  data: { generation_config: GenerationConfig },
) => Promise<unknown>;

interface SaveJob {
  conversationId: string;
  config: GenerationConfig;
}

export function useConversationGenerationConfigAutosave({
  conversationId,
  preset,
  updateConversation,
}: {
  conversationId: string | null | undefined;
  preset: NormalizedModelPreset | undefined;
  updateConversation: UpdateConversation;
}) {
  const [status, setStatus] = useState<GenerationConfigSaveStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const activeConversationIdRef = useRef(conversationId);
  const runningRef = useRef(false);
  const pendingRef = useRef<SaveJob | null>(null);
  const failedRef = useRef<SaveJob | null>(null);

  useEffect(() => {
    activeConversationIdRef.current = conversationId;
    pendingRef.current = null;
    failedRef.current = null;
  }, [conversationId]);

  const processQueue = useCallback(async () => {
    if (runningRef.current) return;
    runningRef.current = true;

    while (pendingRef.current) {
      const job = pendingRef.current;
      pendingRef.current = null;
      if (activeConversationIdRef.current === job.conversationId) {
        setStatus("saving");
        setError(null);
      }

      try {
        await updateConversation(job.conversationId, {
          generation_config: job.config,
        });
      } catch (saveError) {
        const latestJob = pendingRef.current ?? job;
        pendingRef.current = null;
        failedRef.current = latestJob;
        if (activeConversationIdRef.current === latestJob.conversationId) {
          setStatus("error");
          setError(
            saveError instanceof Error
              ? saveError.message
              : "Failed to update conversation",
          );
        }
        break;
      }

      if (
        pendingRef.current === null
        && activeConversationIdRef.current === job.conversationId
      ) {
        failedRef.current = null;
        setStatus("saved");
      }
    }

    runningRef.current = false;
  }, [updateConversation]);

  const save = useCallback((config: GenerationConfig) => {
    if (!conversationId || !preset) return;
    pendingRef.current = {
      conversationId,
      config: normalizeGenerationConfigForPreset(config, preset),
    };
    failedRef.current = null;
    setStatus("saving");
    setError(null);
    void processQueue();
  }, [conversationId, preset, processQueue]);

  const retry = useCallback(() => {
    if (!failedRef.current) return;
    pendingRef.current = failedRef.current;
    failedRef.current = null;
    setStatus("saving");
    setError(null);
    void processQueue();
  }, [processQueue]);

  return { status, error, save, retry } as const;
}
