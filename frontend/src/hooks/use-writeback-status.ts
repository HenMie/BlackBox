"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { subscribeSSE } from "@/lib/sse";

export interface WritebackStep {
  step: string;
  status: string;
  detail: Record<string, unknown>;
}

interface UseWritebackStatusOptions {
  messageId: string | null;
  enabled: boolean;
}

export function useWritebackStatus({ messageId, enabled }: UseWritebackStatusOptions) {
  const [steps, setSteps] = useState<WritebackStep[]>([]);
  const [isDone, setIsDone] = useState(false);
  const [hasError, setHasError] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const previousMessageIdRef = useRef<string | null>(null);

  const resetState = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setSteps([]);
    setIsDone(false);
    setHasError(false);
  }, []);

  // Reset on messageId change
  useEffect(() => {
    if (previousMessageIdRef.current !== messageId) {
      previousMessageIdRef.current = messageId;
      resetState();
    }
  }, [messageId, resetState]);

  // SSE subscription
  useEffect(() => {
    if (!enabled || !messageId || isDone) return;

    let cancelled = false;

    (async () => {
      try {
        const controller = await subscribeSSE(
          `/v1/memory/writeback-progress/${messageId}`,
          {
            onEvent: (event) => {
              if (cancelled) return;
              if (event.event === "writeback_progress") {
                const data = event.data as unknown as WritebackStep;
                setSteps((prev) => {
                  // Deduplicate: replace existing step or append
                  const idx = prev.findIndex((s) => s.step === data.step);
                  if (idx >= 0) {
                    const next = [...prev];
                    next[idx] = data;
                    return next;
                  }
                  return [...prev, data];
                });
                if (data.step === "done") {
                  setIsDone(true);
                }
                if (data.status === "error") {
                  setHasError(true);
                }
              }
            },
            onError: () => {
              // SSE connection failed — non-fatal, UI just won't show live progress
              if (!cancelled) setHasError(true);
            },
            onClose: () => {
              // Stream closed (server side done or timeout)
            },
          },
        );
        if (!cancelled) {
          abortRef.current = controller;
        } else {
          controller.abort();
        }
      } catch {
        // Connection setup failed
      }
    })();

    return () => {
      cancelled = true;
      abortRef.current?.abort();
      abortRef.current = null;
    };
  }, [enabled, messageId, isDone]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const currentStep = steps.length > 0 ? steps[steps.length - 1] : null;

  return {
    steps,
    currentStep,
    isDone,
    hasError,
  };
}
