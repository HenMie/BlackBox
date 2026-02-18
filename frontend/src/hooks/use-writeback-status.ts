"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { api } from "@/lib/api";

interface WritebackStep {
  step: string;
  status: string;
  detail: Record<string, unknown>;
}

interface UseWritebackStatusOptions {
  messageId: string | null;
  enabled: boolean;
}

export function useWritebackStatus({ messageId, enabled }: UseWritebackStatusOptions) {
  const [currentStep, setCurrentStep] = useState<WritebackStep | null>(null);
  const [isDone, setIsDone] = useState(false);
  const [pollCount, setPollCount] = useState(0);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const previousMessageIdRef = useRef<string | null>(null);
  const maxPolls = 30;

  const resetState = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    setCurrentStep(null);
    setIsDone(false);
    setPollCount(0);
  }, []);

  const poll = useCallback(async () => {
    if (!messageId) return;
    try {
      const data = await api<WritebackStep>("/v1/memory/writeback-status/" + messageId);
      setCurrentStep(data);
      if (data.step === "done") {
        setIsDone(true);
      }
    } catch {
      // 404 or transport failure: writeback may still be queued or Redis unavailable
    }
  }, [messageId]);

  useEffect(() => {
    if (previousMessageIdRef.current !== messageId) {
      previousMessageIdRef.current = messageId;
      resetState();
    }
  }, [messageId, resetState]);

  useEffect(() => {
    if (!enabled) {
      resetState();
      return;
    }

    if (!messageId || isDone || pollCount >= maxPolls) {
      return;
    }

    const interval = pollCount < 10 ? 2000 : 5000;
    timerRef.current = setTimeout(async () => {
      await poll();
      setPollCount((count) => count + 1);
    }, interval);

    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
    };
  }, [enabled, messageId, isDone, pollCount, poll, resetState]);

  useEffect(() => {
    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
    };
  }, []);

  return {
    currentStep,
    isDone,
    isTimeout: enabled && pollCount >= maxPolls && !isDone,
    pollCount,
  };
}
