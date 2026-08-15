"use client";

import { useState, useEffect, useRef, useCallback } from "react";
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
  connectionError: boolean;
  timedOut: boolean;
}

function createInitialState(messageId: string | null): WritebackState {
  return {
    messageId,
    steps: [],
    isDone: false,
    hasError: false,
    connectionError: false,
    timedOut: false,
  };
}

export function useWritebackStatus({ messageId, enabled }: UseWritebackStatusOptions) {
  const [state, setState] = useState<WritebackState>(() => createInitialState(messageId));
  const abortRef = useRef<AbortController | null>(null);
  const currentState = state.messageId === messageId ? state : createInitialState(messageId);

  // SSE subscription
  useEffect(() => {
    if (
      !enabled
      || !messageId
      || currentState.isDone
      || currentState.connectionError
      || currentState.timedOut
    ) return;

    let cancelled = false;
    let sawDone = false;
    let sawTransportError = false;
    const markConnectionError = () => {
      if (cancelled || sawDone) return;
      sawTransportError = true;
      setState((prev) => {
        const nextState =
          prev.messageId === messageId ? prev : createInitialState(messageId);
        if (nextState.isDone || nextState.connectionError) {
          return nextState;
        }
        return {
          ...nextState,
          hasError: true,
          connectionError: true,
          timedOut: false,
        };
      });
    };
    const markTimedOut = () => {
      if (cancelled || sawDone || sawTransportError) return;
      setState((prev) => {
        const nextState =
          prev.messageId === messageId ? prev : createInitialState(messageId);
        if (nextState.isDone || nextState.connectionError || nextState.timedOut) {
          return nextState;
        }
        return { ...nextState, timedOut: true };
      });
    };

    (async () => {
      try {
        const controller = await subscribeSSE(
          `/v1/memory/writeback-progress/${messageId}`,
          {
            onEvent: (event) => {
              if (cancelled) return;
              if (event.event === "writeback_progress") {
                const data = event.data as unknown as WritebackStep;
                if (data.step === "done") {
                  sawDone = true;
                }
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
              markConnectionError();
            },
            onClose: () => {
              markTimedOut();
            },
          },
        );
        if (!cancelled) {
          abortRef.current = controller;
        } else {
          controller.abort();
        }
      } catch {
        markConnectionError();
      }
    })();

    return () => {
      cancelled = true;
      abortRef.current?.abort();
      abortRef.current = null;
    };
  }, [
    enabled,
    messageId,
    currentState.isDone,
    currentState.connectionError,
    currentState.timedOut,
  ]);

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

  const retry = useCallback(() => {
    if (!messageId) return;
    abortRef.current?.abort();
    abortRef.current = null;
    setState((prev) => {
      const nextState =
        prev.messageId === messageId ? prev : createInitialState(messageId);
      if (nextState.isDone) return nextState;
      return {
        ...nextState,
        hasError: nextState.steps.some((step) => step.status === "error"),
        connectionError: false,
        timedOut: false,
      };
    });
  }, [messageId]);

  return {
    steps: currentState.steps,
    currentStep,
    isDone: currentState.isDone,
    hasError: currentState.hasError,
    connectionError: currentState.connectionError,
    timedOut: currentState.timedOut,
    retry,
  };
}
