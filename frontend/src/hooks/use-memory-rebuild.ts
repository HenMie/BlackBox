import { useState, useEffect, useCallback, useRef } from "react";
import { api } from "@/lib/api";
import { incrementMemoryVersion } from "@/stores/chat-store";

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
  const [isCancelling, setIsCancelling] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pollingRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const jobIdRef = useRef<string | null>(null);
  const pollingGenerationRef = useRef(0);
  const pollingRequestRef = useRef<{ session: number; generation: number } | null>(null);
  const activeLookupGenerationRef = useRef(0);
  const startRequestRef = useRef<object | null>(null);
  const cancelRequestRef = useRef<object | null>(null);
  const sessionRef = useRef(0);
  const publishedTerminalJobsRef = useRef<ReadonlySet<string>>(new Set());

  const getCurrentSession = useCallback(() => sessionRef.current, []);
  const isStaleSession = useCallback((session: number) => session !== sessionRef.current, []);

  const publishTerminalJob = useCallback((job: Pick<RebuildJob, "job_id" | "status">) => {
    if (!TERMINAL_STATUSES.includes(job.status)) return;
    const publicationKey = `${characterId}:${job.job_id}`;
    if (publishedTerminalJobsRef.current.has(publicationKey)) return;

    publishedTerminalJobsRef.current = new Set([
      ...publishedTerminalJobsRef.current,
      publicationKey,
    ]);
    incrementMemoryVersion();
  }, [characterId]);

  const stopPolling = useCallback(() => {
    if (pollingRef.current) {
      clearTimeout(pollingRef.current);
      pollingRef.current = null;
    }
  }, []);

  const invalidatePolling = useCallback(() => {
    pollingGenerationRef.current += 1;
    stopPolling();
  }, [stopPolling]);

  const invalidateActiveLookup = useCallback(() => {
    activeLookupGenerationRef.current += 1;
  }, []);

  const scheduleNextPoll = useCallback((task: () => void) => {
    stopPolling();
    pollingRef.current = setTimeout(task, POLL_INTERVAL);
  }, [stopPolling]);

  const pollStatus = useCallback(async () => {
    if (!characterId || !jobIdRef.current) return;
    const session = getCurrentSession();
    const generation = pollingGenerationRef.current;
    const inFlight = pollingRequestRef.current;
    if (inFlight?.session === session && inFlight.generation === generation) return;

    const request = { session, generation };
    pollingRequestRef.current = request;
    try {
      const data = await api<RebuildJob>(
        `/v1/memory/rebuild/${characterId}/status/${jobIdRef.current}`
      );
      if (isStaleSession(session) || generation !== pollingGenerationRef.current) return;
      setActiveJob(data);
      if (TERMINAL_STATUSES.includes(data.status)) {
        stopPolling();
        setIsRebuilding(false);
        publishTerminalJob(data);
        if (data.status === "failed" && data.error) {
          setError(data.error);
        }
      } else {
        scheduleNextPoll(() => {
          void pollStatus();
        });
      }
    } catch (error) {
      if (isStaleSession(session) || generation !== pollingGenerationRef.current) return;
      stopPolling();
      setIsRebuilding(false);
      setError(resolveMemoryRebuildErrorMessage(error, ERROR_FETCH_STATUS));
    } finally {
      if (pollingRequestRef.current === request) {
        pollingRequestRef.current = null;
      }
    }
  }, [characterId, getCurrentSession, isStaleSession, publishTerminalJob, scheduleNextPoll, stopPolling]);

  const startPolling = useCallback(() => {
    invalidatePolling();
    void pollStatus();
  }, [invalidatePolling, pollStatus]);

  const retryStatus = useCallback(() => {
    if (!characterId || !jobIdRef.current) return;
    setError(null);
    setIsRebuilding(true);
    startPolling();
  }, [characterId, startPolling]);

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
    const generation = activeLookupGenerationRef.current;
    try {
      const data = await api<RebuildJob | null>(
        `/v1/memory/rebuild/${characterId}/active`
      );
      if (
        isStaleSession(session) ||
        generation !== activeLookupGenerationRef.current
      ) return;
      if (data && data.job_id) {
        setActiveJob(data);
        jobIdRef.current = data.job_id;
        if (!TERMINAL_STATUSES.includes(data.status)) {
          setIsRebuilding(true);
          startPolling();
        } else {
          publishTerminalJob(data);
        }
      }
    } catch (error) {
      if (
        isStaleSession(session) ||
        generation !== activeLookupGenerationRef.current
      ) return;
      setError(resolveMemoryRebuildErrorMessage(error, ERROR_FETCH_STATUS));
    }
  }, [characterId, getCurrentSession, isStaleSession, publishTerminalJob, startPolling]);

  const startRebuild = useCallback(async (mode: "vectors" | "table_fill" | "all", startFrom?: number) => {
    if (!characterId || startRequestRef.current) return;
    const session = getCurrentSession();
    const request = {};
    startRequestRef.current = request;
    invalidateActiveLookup();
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
    } finally {
      if (startRequestRef.current === request) {
        startRequestRef.current = null;
      }
    }
  }, [characterId, getCurrentSession, invalidateActiveLookup, isStaleSession, startPolling]);

  const cancelRebuild = useCallback(async (discard: boolean = false) => {
    const jobId = jobIdRef.current;
    if (!characterId || !jobId || cancelRequestRef.current) return;
    const session = getCurrentSession();
    const request = {};
    cancelRequestRef.current = request;
    setIsCancelling(true);
    setError(null);
    try {
      const url = `/v1/memory/rebuild/${characterId}/cancel/${jobId}${discard ? '?discard=true' : ''}`;
      const data = await api<{ ok: boolean; discard: boolean }>(url, { method: "POST" });
      if (isStaleSession(session)) return;
      invalidatePolling();
      setIsRebuilding(false);
      publishTerminalJob({ job_id: jobId, status: "cancelled" });
      setActiveJob((prev) => prev
        ? {
          ...prev,
          status: "cancelled",
          result: data.discard
            ? { ...(prev.result ?? {}), discarded: true }
            : prev.result,
          }
        : null
      );
    } catch (error) {
      if (isStaleSession(session)) return;
      setError(resolveMemoryRebuildErrorMessage(error, ERROR_CANCEL_REBUILD));
    } finally {
      if (cancelRequestRef.current === request) {
        cancelRequestRef.current = null;
        if (!isStaleSession(session)) {
          setIsCancelling(false);
        }
      }
    }
  }, [characterId, getCurrentSession, invalidatePolling, isStaleSession, publishTerminalJob]);

  // Fetch estimate and check for active job when characterId changes
  useEffect(() => {
    sessionRef.current += 1;
    setEstimate(null);
    setActiveJob(null);
    setIsRebuilding(false);
    setIsCancelling(false);
    setError(null);
    jobIdRef.current = null;
    startRequestRef.current = null;
    cancelRequestRef.current = null;
    invalidateActiveLookup();
    invalidatePolling();
    fetchEstimate();
    fetchActiveJob();
  }, [characterId, fetchEstimate, fetchActiveJob, invalidateActiveLookup, invalidatePolling]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      sessionRef.current += 1;
      startRequestRef.current = null;
      cancelRequestRef.current = null;
      invalidateActiveLookup();
      invalidatePolling();
    };
  }, [invalidateActiveLookup, invalidatePolling]);

  return {
    estimate,
    fetchEstimate,
    startRebuild,
    cancelRebuild,
    retryStatus,
    activeJob,
    setActiveJob,
    isRebuilding,
    isCancelling,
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
