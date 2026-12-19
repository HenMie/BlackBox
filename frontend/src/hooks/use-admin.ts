"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

// ── Types ────────────────────────────────────────────────────────

export interface AdminUser {
  id: string;
  email: string;
  username: string;
  role: string;
  status: string;
  timezone: string;
  last_online_at: string | null;
  created_at: string;
  updated_at: string;
}

interface AdminUserListResponse {
  items: AdminUser[];
  total: number;
  page: number;
  per_page: number;
}

export interface AdminAuditLog {
  id: string;
  admin_id: string | null;
  admin_email?: string | null;
  admin_username?: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  detail: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

interface AdminAuditLogListResponse {
  items: AdminAuditLog[];
  total: number;
  page: number;
  per_page: number;
}

export interface AdminStats {
  total_users: number;
  active_users: number;
  disabled_users: number;
  admin_users: number;
  total_conversations: number;
  total_messages: number;
}

export interface AdminUsageWindowSummary {
  request_count: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost: number;
}

export interface AdminPipelineQueueCounts {
  pending: number;
  running: number;
  failed: number;
}

export interface AdminPipelineHealth {
  async_jobs: AdminPipelineQueueCounts;
  social_generation_tasks: AdminPipelineQueueCounts;
  bark_notification_deliveries: AdminPipelineQueueCounts;
  social_memory_jobs: AdminPipelineQueueCounts;
}

export interface AdminUsageSummary {
  today: AdminUsageWindowSummary;
  last_7_days: AdminUsageWindowSummary;
  last_30_days: AdminUsageWindowSummary;
  pipeline_health: AdminPipelineHealth;
}

export interface AdminSystemSettings {
  allow_public_registration: boolean;
  model_catalog_sync_interval_hours: number;
  created_at: string;
  updated_at: string;
}

const ADMIN_ID_UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function resolveHookError(err: unknown, fallback = "Request failed"): string {
  if (err instanceof ApiError && err.message.trim()) return err.message;
  if (err instanceof Error && err.message.trim()) return err.message;
  return fallback;
}

// ── Hooks ────────────────────────────────────────────────────────

export function useAdminUsers(params: {
  page?: number;
  per_page?: number;
  search?: string;
  role?: string;
  status?: string;
}) {
  const [data, setData] = useState<AdminUserListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const paramsKey = JSON.stringify([
    params.page ?? null,
    params.per_page ?? null,
    params.search ?? null,
    params.role ?? null,
    params.status ?? null,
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
      if (params.search) qs.set("search", params.search);
      if (params.role) qs.set("role", params.role);
      if (params.status) qs.set("status", params.status);
      const res = await api<AdminUserListResponse>(`/v1/admin/users?${qs}`);
      if (latestParamsKeyRef.current !== requestParamsKey || requestSeqRef.current !== requestSeq) return;

      if (res) setData(res);
    } catch (err) {
      if (latestParamsKeyRef.current !== requestParamsKey || requestSeqRef.current !== requestSeq) return;
      setError(resolveHookError(err, "Failed to load users"));
    } finally {
      if (latestParamsKeyRef.current !== requestParamsKey || requestSeqRef.current !== requestSeq) return;

      setLoading(false);
    }
  }, [params.page, params.per_page, params.search, params.role, params.status, paramsKey]);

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

export function useAdminAuditLogs(params: {
  page?: number;
  per_page?: number;
  action?: string;
  admin_id?: string;
  target_type?: string;
  target_id?: string;
  from?: string;
  to?: string;
}) {
  const [data, setData] = useState<AdminAuditLogListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const paramsKey = JSON.stringify([
    params.page ?? null,
    params.per_page ?? null,
    params.action ?? null,
    params.admin_id ?? null,
    params.target_type ?? null,
    params.target_id ?? null,
    params.from ?? null,
    params.to ?? null,
  ]);
  const latestParamsKeyRef = useRef(paramsKey);
  const requestSeqRef = useRef(0);
  latestParamsKeyRef.current = paramsKey;

  const fetch = useCallback(async () => {
    const requestParamsKey = paramsKey;
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    const trimmedAdminId = params.admin_id?.trim() ?? "";
    if (trimmedAdminId && !ADMIN_ID_UUID_PATTERN.test(trimmedAdminId)) {
      setError(null);
      setLoading(false);
      return;
    }
    const trimmedFrom = params.from?.trim() ?? "";
    const trimmedTo = params.to?.trim() ?? "";
    if (trimmedFrom && trimmedTo && Date.parse(trimmedFrom) > Date.parse(trimmedTo)) {
      setError(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (params.page) qs.set("page", String(params.page));
      if (params.per_page) qs.set("per_page", String(params.per_page));
      if (params.action) qs.set("action", params.action);
      if (trimmedAdminId) qs.set("admin_id", trimmedAdminId);
      if (params.target_type?.trim()) qs.set("target_type", params.target_type.trim());
      if (params.target_id?.trim()) qs.set("target_id", params.target_id.trim());
      if (trimmedFrom) qs.set("from", trimmedFrom);
      if (trimmedTo) qs.set("to", trimmedTo);
      const res = await api<AdminAuditLogListResponse>(`/v1/admin/audit-logs?${qs}`);
      if (latestParamsKeyRef.current !== requestParamsKey || requestSeqRef.current !== requestSeq) return;

      if (res) setData(res);
    } catch (err) {
      if (latestParamsKeyRef.current !== requestParamsKey || requestSeqRef.current !== requestSeq) return;
      setError(resolveHookError(err, "Failed to load audit logs"));
    } finally {
      if (latestParamsKeyRef.current !== requestParamsKey || requestSeqRef.current !== requestSeq) return;

      setLoading(false);
    }
  }, [
    params.page,
    params.per_page,
    params.action,
    params.admin_id,
    params.target_type,
    params.target_id,
    params.from,
    params.to,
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

export function useAdminStats() {
  const [data, setData] = useState<AdminStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const fetch = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError(null);
    try {
      const res = await api<AdminStats>("/v1/admin/stats");
      if (requestSeqRef.current !== requestSeq) return;

      if (res) setData(res);
    } catch (err) {
      if (requestSeqRef.current !== requestSeq) return;
      setError(resolveHookError(err, "Failed to load stats"));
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

export function useAdminUsageSummary() {
  const [data, setData] = useState<AdminUsageSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const fetch = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError(null);
    try {
      const res = await api<AdminUsageSummary>("/v1/admin/usage/summary");
      if (requestSeqRef.current !== requestSeq) return;

      if (res) setData(res);
    } catch (err) {
      if (requestSeqRef.current !== requestSeq) return;
      setError(resolveHookError(err, "Failed to load usage summary"));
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

export function useAdminSystemSettings() {
  const [data, setData] = useState<AdminSystemSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const requestSeqRef = useRef(0);

  const fetch = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError("");

    try {
      const res = await api<AdminSystemSettings>("/v1/admin/system-settings");
      if (requestSeqRef.current !== requestSeq) return;

      if (res) {
        setData(res);
      }
    } catch (err) {
      if (requestSeqRef.current !== requestSeq) return;

      setData(null);
      setError(resolveHookError(err));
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
      setError("");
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

export async function adminCreateUser(body: {
  email: string;
  password: string;
  username: string;
  role?: string;
}): Promise<AdminUser> {
  return (await api<AdminUser>("/v1/admin/users", {
    method: "POST",
    body: JSON.stringify(body),
  }))!;
}

export async function adminUpdateUser(
  userId: string,
  body: { role?: string; status?: string; username?: string },
): Promise<AdminUser> {
  return (await api<AdminUser>(`/v1/admin/users/${userId}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  }))!;
}

export async function adminResetUserPassword(
  userId: string,
  password: string,
): Promise<void> {
  await api(`/v1/admin/users/${userId}/reset-password`, {
    method: "POST",
    body: JSON.stringify({ password }),
  });
}

export async function adminDeleteUser(userId: string): Promise<void> {
  await api(`/v1/admin/users/${userId}`, { method: "DELETE" });
}

export async function adminRevokeUserSessions(
  userId: string,
): Promise<{ revoked_count: number }> {
  return (await api<{ revoked_count: number }>(
    `/v1/admin/users/${userId}/revoke-sessions`,
    { method: "POST" },
  ))!;
}

export async function updateAdminSystemSettings(body: {
  allow_public_registration?: boolean;
  model_catalog_sync_interval_hours?: number;
}): Promise<AdminSystemSettings> {
  return (await api<AdminSystemSettings>("/v1/admin/system-settings", {
    method: "PATCH",
    body: JSON.stringify(body),
  }))!;
}
