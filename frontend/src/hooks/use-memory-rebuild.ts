import { useState, useEffect, useCallback, useRef } from "react";
import { api } from "@/lib/api";

export interface RebuildEstimate {
  conversation_count: number;
  message_count: number;
  context_depth: number;
  update_frequency: number;
  table_fill_batches: number;
}

export interface RebuildJob {
  job_id: string;
  status: string;
  mode: string;
  progress?: {
    stage: string;
    processed: number;
    total: number;
  };
  error?: string;
  result: Record<string, unknown> | null;
  created_at: string;
  updated_at?: string;
}

interface StartRebuildResponse {
  job_id: string;
  status: string;
  mode: string;
}

const POLL_INTERVAL = 3000;
const TERMINAL_STATUSES = ["completed", "failed", "cancelled"];

export function useMemoryRebuild(characterId: string | null) {
  const [estimate, setEstimate] = useState<RebuildEstimate | null>(null);
  const [activeJob, setActiveJob] = useState<RebuildJob | null>(null);
  const [isRebuilding, setIsRebuilding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const jobIdRef = useRef<string | null>(null);

  const stopPolling = useCallback(() => {
    if (pollingRef.current) {
      clearInterval(pollingRef.current);
      pollingRef.current = null;
    }
  }, []);

  const pollStatus = useCallback(async () => {
    if (!characterId || !jobIdRef.current) return;
    try {
      const data = await api<RebuildJob>(
        `/v1/memory/rebuild/${characterId}/status/${jobIdRef.current}`
      );
      setActiveJob(data);
      if (TERMINAL_STATUSES.includes(data.status)) {
        stopPolling();
        setIsRebuilding(false);
        if (data.status === "failed" && data.error) {
          setError(data.error);
        }
      }
    } catch {
      stopPolling();
      setIsRebuilding(false);
      setError("Failed to fetch rebuild status");
    }
  }, [characterId, stopPolling]);

  const startPolling = useCallback(() => {
    stopPolling();
    pollingRef.current = setInterval(pollStatus, POLL_INTERVAL);
  }, [pollStatus, stopPolling]);

  const fetchEstimate = useCallback(async () => {
    if (!characterId) return;
    setError(null);
    try {
      const data = await api<RebuildEstimate>(
        `/v1/memory/rebuild/${characterId}/estimate`
      );
      setEstimate(data);
    } catch {
      setEstimate(null);
      setError("Failed to fetch rebuild estimate");
    }
  }, [characterId]);

  const fetchActiveJob = useCallback(async () => {
    if (!characterId) return;
    try {
      const data = await api<RebuildJob | null>(
        `/v1/memory/rebuild/${characterId}/active`
      );
      if (data && data.job_id) {
        setActiveJob(data);
        jobIdRef.current = data.job_id;
        if (!TERMINAL_STATUSES.includes(data.status)) {
          setIsRebuilding(true);
          startPolling();
        }
      }
    } catch {
      // No active job or endpoint error — proceed silently
    }
  }, [characterId, startPolling]);

  const startRebuild = useCallback(async (mode: "vectors" | "table_fill" | "all", startFrom?: number) => {
    if (!characterId) return;
    setError(null);
    setIsRebuilding(true);
    setActiveJob(null);
    try {
      const payload: Record<string, unknown> = { mode };
      if (startFrom !== undefined && startFrom > 0) {
        payload.start_from = startFrom;
      }
      const data = await api<StartRebuildResponse>(
        `/v1/memory/rebuild/${characterId}`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        }
      );
      jobIdRef.current = data.job_id;
      setActiveJob({ ...data, result: null, created_at: new Date().toISOString() });
      startPolling();
    } catch {
      setIsRebuilding(false);
      setError("Failed to start memory rebuild");
    }
  }, [characterId, startPolling]);

  const cancelRebuild = useCallback(async (discard: boolean = false) => {
    if (!characterId || !jobIdRef.current) return;
    try {
      const url = `/v1/memory/rebuild/${characterId}/cancel/${jobIdRef.current}${discard ? '?discard=true' : ''}`;
      await api(url, { method: "POST" });
      stopPolling();
      setIsRebuilding(false);
      setActiveJob((prev) => prev
        ? { ...prev, status: "cancelled", result: discard ? { discarded: true } : prev.result }
        : null
      );
    } catch {
      setError("Failed to cancel rebuild");
    }
  }, [characterId, stopPolling]);

  // Fetch estimate and check for active job when characterId changes
  useEffect(() => {
    setEstimate(null);
    setActiveJob(null);
    setIsRebuilding(false);
    setError(null);
    jobIdRef.current = null;
    stopPolling();
    fetchEstimate();
    fetchActiveJob();
  }, [characterId, fetchEstimate, fetchActiveJob, stopPolling]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopPolling();
    };
  }, [stopPolling]);

  return {
    estimate,
    fetchEstimate,
    startRebuild,
    cancelRebuild,
    activeJob,
    setActiveJob,
    isRebuilding,
    error,
  };
}
