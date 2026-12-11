"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

// ── Types ────────────────────────────────────────────────────────

export interface ErrorLog {
  id: string;
  level: string;
  source: string;
  message: string;
  stack_trace: string | null;
  request_id: string | null;
  path: string | null;
  method: string | null;
  status_code: number | null;
  user_id: string | null;
  ip_address: string | null;
  user_agent: string | null;
  context: Record<string, unknown> | null;
  created_at: string;
}

interface ErrorLogListResponse {
  items: ErrorLog[];
  total: number;
  page: number;
  per_page: number;
}

export interface ErrorLogStats {
  total: number;
  by_level: Record<string, number>;
  last_24h: number;
}

function resolveAdminErrorLogError(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

// ── Hooks ────────────────────────────────────────────────────────

export function useAdminErrorLogs(params: {
  page?: number;
  per_page?: number;
  level?: string;
  source?: string;
  path?: string;
  start_date?: string;
  end_date?: string;
}) {
  const [data, setData] = useState<ErrorLogListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const paramsKey = JSON.stringify([
    params.page ?? null,
    params.per_page ?? null,
    params.level ?? null,
    params.source ?? null,
    params.path ?? null,
    params.start_date ?? null,
    params.end_date ?? null,
  ]);
  const latestParamsKeyRef = useRef(paramsKey);
  const requestSeqRef = useRef(0);
  latestParamsKeyRef.current = paramsKey;

  const fetch = useCallback(async () => {
    const requestParamsKey = paramsKey;
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (params.page) qs.set("page", String(params.page));
      if (params.per_page) qs.set("per_page", String(params.per_page));
      if (params.level) qs.set("level", params.level);
      if (params.source) qs.set("source", params.source);
      if (params.path) qs.set("path", params.path);
      if (params.start_date) qs.set("start_date", params.start_date);
      if (params.end_date) qs.set("end_date", params.end_date);
      const res = await api<ErrorLogListResponse>(`/v1/admin/error-logs?${qs}`);
      if (latestParamsKeyRef.current !== requestParamsKey || requestSeqRef.current !== requestSeq) return;

      if (res) setData(res);
    } catch (err) {
      if (latestParamsKeyRef.current !== requestParamsKey || requestSeqRef.current !== requestSeq) return;
      setError(resolveAdminErrorLogError(err, "Failed to load error logs"));
    } finally {
      if (latestParamsKeyRef.current !== requestParamsKey || requestSeqRef.current !== requestSeq) return;

      setLoading(false);
    }
  }, [
    params.page,
    params.per_page,
    params.level,
    params.source,
    params.path,
    params.start_date,
    params.end_date,
    paramsKey,
  ]);

  useEffect(() => {
    const reset = () => {
      requestSeqRef.current += 1;
      setData(null);
      setError(null);
      if (getAccessToken()) {
        void fetch();
      } else {
        setLoading(false);
      }
    };
    const unregister = registerSessionReset(reset);
    void fetch();

    return () => {
      requestSeqRef.current += 1;
      unregister();
    };
  }, [fetch]);

  return { data, loading, error, refetch: fetch };
}

export function useAdminErrorLogDetail(id: string | null) {
  const [data, setData] = useState<ErrorLog | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const fetch = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    if (!id) {
      setData(null);
      setError(null);
      setLoading(false);
      return;
    }

    setData(null);
    setError(null);
    setLoading(true);
    try {
      const res = await api<ErrorLog>(`/v1/admin/error-logs/${id}`);
      if (requestSeqRef.current !== requestSeq) return;

      if (res) setData(res);
    } catch (err) {
      if (requestSeqRef.current !== requestSeq) return;

      setError(resolveAdminErrorLogError(err, "Failed to load error detail"));
    } finally {
      if (requestSeqRef.current !== requestSeq) return;

      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void fetch();

    return () => {
      requestSeqRef.current += 1;
    };
  }, [fetch]);

  useEffect(() => {
    const reset = () => {
      requestSeqRef.current += 1;
      setData(null);
      setError(null);
      if (getAccessToken() && id) {
        void fetch();
      } else {
        setLoading(false);
      }
    };
    return registerSessionReset(reset);
  }, [fetch, id]);

  return { data, loading, error };
}

export function useAdminErrorStats() {
  const [data, setData] = useState<ErrorLogStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const fetch = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError(null);
    try {
      const res = await api<ErrorLogStats>("/v1/admin/error-logs/stats");
      if (requestSeqRef.current !== requestSeq) return;

      if (res) setData(res);
    } catch (err) {
      if (requestSeqRef.current !== requestSeq) return;
      setError(resolveAdminErrorLogError(err, "Failed to load error stats"));
    } finally {
      if (requestSeqRef.current === requestSeq) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const reset = () => {
      requestSeqRef.current += 1;
      setData(null);
      setError(null);
      if (getAccessToken()) {
        void fetch();
      } else {
        setLoading(false);
      }
    };
    const unregister = registerSessionReset(reset);
    void fetch();

    return () => {
      requestSeqRef.current += 1;
      unregister();
    };
  }, [fetch]);

  return { data, loading, error, refetch: fetch };
}

// ── Mutations ────────────────────────────────────────────────────

export async function adminDeleteErrorLogs(body: {
  ids?: string[];
  before_date?: string;
}): Promise<{ deleted: number }> {
  return (await api<{ deleted: number }>("/v1/admin/error-logs", {
    method: "DELETE",
    body: JSON.stringify(body),
  }))!;
}

export async function adminCleanupErrorLogs(
  retentionDays: number,
): Promise<{ status: string }> {
  return (await api<{ status: string }>("/v1/admin/error-logs/cleanup", {
    method: "POST",
    body: JSON.stringify({ retention_days: retentionDays }),
  }))!;
}
