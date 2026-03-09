"use client";

import { useState, useEffect, useRef } from "react";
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

interface WritebackState {
  messageId: string | null;
  steps: WritebackStep[];
  isDone: boolean;
  hasError: boolean;
}

function createInitialState(messageId: string | null): WritebackState {
  return {
    messageId,
    steps: [],
    isDone: false,
    hasError: false,
  };
}

export function useWritebackStatus({ messageId, enabled }: UseWritebackStatusOptions) {
  const [state, setState] = useState<WritebackState>(() => createInitialState(messageId));
  const abortRef = useRef<AbortController | null>(null);
  const currentState = state.messageId === messageId ? state : createInitialState(messageId);

  // SSE subscription
  useEffect(() => {
    if (!enabled || !messageId || currentState.isDone) return;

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
                setState((prev) => {
                  const nextState =
                    prev.messageId === messageId ? prev : createInitialState(messageId);

                  // Deduplicate: replace existing step or append
                  const idx = nextState.steps.findIndex((s) => s.step === data.step);
                  if (idx >= 0) {
                    const nextSteps = [...nextState.steps];
                    nextSteps[idx] = data;
                    return {
                      ...nextState,
                      steps: nextSteps,
                      isDone: nextState.isDone || data.step === "done",
                      hasError: nextState.hasError || data.status === "error",
                    };
                  }
                  return {
                    ...nextState,
                    steps: [...nextState.steps, data],
                    isDone: nextState.isDone || data.step === "done",
                    hasError: nextState.hasError || data.status === "error",
                  };
                });
              }
            },
            onError: () => {
              // SSE connection failed — non-fatal, UI just won't show live progress
              if (!cancelled) {
                setState((prev) => {
                  const nextState =
                    prev.messageId === messageId ? prev : createInitialState(messageId);
                  if (nextState.hasError) {
                    return nextState;
                  }
                  return { ...nextState, hasError: true };
                });
              }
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
  }, [enabled, messageId, currentState.isDone]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const currentStep =
    currentState.steps.length > 0
      ? currentState.steps[currentState.steps.length - 1]
      : null;

  return {
    steps: currentState.steps,
    currentStep,
    isDone: currentState.isDone,
    hasError: currentState.hasError,
  };
}
