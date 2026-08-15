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
const ERROR_FETCH_STATUS = "Failed to fetch rebuild status";
const ERROR_FETCH_ESTIMATE = "Failed to fetch rebuild estimate";
const ERROR_START_REBUILD = "Failed to start memory rebuild";
const ERROR_CANCEL_REBUILD = "Failed to cancel rebuild";

export function useMemoryRebuild(characterId: string | null) {
  const [estimate, setEstimate] = useState<RebuildEstimate | null>(null);
  const [activeJob, setActiveJob] = useState<RebuildJob | null>(null);
  const [isRebuilding, setIsRebuilding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pollingRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const jobIdRef = useRef<string | null>(null);
  const pollingSessionRef = useRef<number | null>(null);
  const sessionRef = useRef(0);

  const getCurrentSession = useCallback(() => sessionRef.current, []);
  const isStaleSession = useCallback((session: number) => session !== sessionRef.current, []);

  const stopPolling = useCallback(() => {
    if (pollingRef.current) {
      clearTimeout(pollingRef.current);
      pollingRef.current = null;
    }
  }, []);

  const scheduleNextPoll = useCallback((task: () => void) => {
    stopPolling();
    pollingRef.current = setTimeout(task, POLL_INTERVAL);
  }, [stopPolling]);

  const pollStatus = useCallback(async () => {
    if (!characterId || !jobIdRef.current) return;
    const session = getCurrentSession();
    if (pollingSessionRef.current === session) return;
    pollingSessionRef.current = session;
    try {
      const data = await api<RebuildJob>(
        `/v1/memory/rebuild/${characterId}/status/${jobIdRef.current}`
      );
      if (isStaleSession(session)) return;
      setActiveJob(data);
      if (TERMINAL_STATUSES.includes(data.status)) {
        stopPolling();
        setIsRebuilding(false);
        if (data.status === "failed" && data.error) {
          setError(data.error);
        }
      } else {
        scheduleNextPoll(() => {
          void pollStatus();
        });
      }
    } catch (error) {
      if (isStaleSession(session)) return;
      stopPolling();
      setIsRebuilding(false);
      setError(resolveMemoryRebuildErrorMessage(error, ERROR_FETCH_STATUS));
    } finally {
      if (pollingSessionRef.current === session) {
        pollingSessionRef.current = null;
      }
    }
  }, [characterId, getCurrentSession, isStaleSession, scheduleNextPoll, stopPolling]);

  const startPolling = useCallback(() => {
    stopPolling();
    void pollStatus();
  }, [pollStatus, stopPolling]);

  const fetchEstimate = useCallback(async () => {
    if (!characterId) return;
    const session = getCurrentSession();
    setError(null);
    try {
      const data = await api<RebuildEstimate>(
        `/v1/memory/rebuild/${characterId}/estimate`
      );
      if (isStaleSession(session)) return;
      setEstimate(data);
    } catch (error) {
      if (isStaleSession(session)) return;
      setError(resolveMemoryRebuildErrorMessage(error, ERROR_FETCH_ESTIMATE));
    }
  }, [characterId, getCurrentSession, isStaleSession]);

  const fetchActiveJob = useCallback(async () => {
    if (!characterId) return;
    const session = getCurrentSession();
    try {
      const data = await api<RebuildJob | null>(
        `/v1/memory/rebuild/${characterId}/active`
      );
      if (isStaleSession(session)) return;
      if (data && data.job_id) {
        setActiveJob(data);
        jobIdRef.current = data.job_id;
        if (!TERMINAL_STATUSES.includes(data.status)) {
          setIsRebuilding(true);
          startPolling();
        }
      }
    } catch (error) {
      if (isStaleSession(session)) return;
      setError(resolveMemoryRebuildErrorMessage(error, ERROR_FETCH_STATUS));
    }
  }, [characterId, getCurrentSession, isStaleSession, startPolling]);

  const startRebuild = useCallback(async (mode: "vectors" | "table_fill" | "all", startFrom?: number) => {
    if (!characterId) return;
    const session = getCurrentSession();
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
      if (isStaleSession(session)) return;
      jobIdRef.current = data.job_id;
      setActiveJob({ ...data, result: null, created_at: new Date().toISOString() });
      startPolling();
    } catch (error) {
      if (isStaleSession(session)) return;
      setIsRebuilding(false);
      setError(resolveMemoryRebuildErrorMessage(error, ERROR_START_REBUILD));
    }
  }, [characterId, getCurrentSession, isStaleSession, startPolling]);

  const cancelRebuild = useCallback(async (discard: boolean = false) => {
    const jobId = jobIdRef.current;
    if (!characterId || !jobId) return;
    const session = getCurrentSession();
    try {
      const url = `/v1/memory/rebuild/${characterId}/cancel/${jobId}${discard ? '?discard=true' : ''}`;
      await api(url, { method: "POST" });
      if (isStaleSession(session)) return;
      stopPolling();
      setIsRebuilding(false);
      setActiveJob((prev) => prev
        ? { ...prev, status: "cancelled", result: discard ? { discarded: true } : prev.result }
        : null
      );
    } catch (error) {
      if (isStaleSession(session)) return;
      setError(resolveMemoryRebuildErrorMessage(error, ERROR_CANCEL_REBUILD));
    }
  }, [characterId, getCurrentSession, isStaleSession, stopPolling]);

  // Fetch estimate and check for active job when characterId changes
  useEffect(() => {
    sessionRef.current += 1;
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
      sessionRef.current += 1;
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

function resolveMemoryRebuildErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}
