"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

// ── Types ────────────────────────────────────────────────────────

export interface AdminUser {
  id: string;
  email: string;
  username: string;
  display_name: string | null;
  role: string;
  status: string;
  timezone: string;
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

  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (params.page) qs.set("page", String(params.page));
      if (params.per_page) qs.set("per_page", String(params.per_page));
      if (params.search) qs.set("search", params.search);
      if (params.role) qs.set("role", params.role);
      if (params.status) qs.set("status", params.status);
      const res = await api<AdminUserListResponse>(`/v1/admin/users?${qs}`);
      if (res) setData(res);
    } finally {
      setLoading(false);
    }
  }, [params.page, params.per_page, params.search, params.role, params.status]);

  useEffect(() => { fetch(); }, [fetch]);

  return { data, loading, refetch: fetch };
}

export function useAdminAuditLogs(params: {
  page?: number;
  per_page?: number;
  action?: string;
}) {
  const [data, setData] = useState<AdminAuditLogListResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (params.page) qs.set("page", String(params.page));
      if (params.per_page) qs.set("per_page", String(params.per_page));
      if (params.action) qs.set("action", params.action);
      const res = await api<AdminAuditLogListResponse>(`/v1/admin/audit-logs?${qs}`);
      if (res) setData(res);
    } finally {
      setLoading(false);
    }
  }, [params.page, params.per_page, params.action]);

  useEffect(() => { fetch(); }, [fetch]);

  return { data, loading, refetch: fetch };
}

export function useAdminStats() {
  const [data, setData] = useState<AdminStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const res = await api<AdminStats>("/v1/admin/stats");
        if (res) setData(res);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return { data, loading };
}

// ── Mutations ────────────────────────────────────────────────────

export async function adminCreateUser(body: {
  email: string;
  password: string;
  username: string;
  display_name?: string;
  role?: string;
}): Promise<AdminUser> {
  return (await api<AdminUser>("/v1/admin/users", {
    method: "POST",
    body: JSON.stringify(body),
  }))!;
}

export async function adminUpdateUser(
  userId: string,
  body: { role?: string; status?: string; username?: string; display_name?: string },
): Promise<AdminUser> {
  return (await api<AdminUser>(`/v1/admin/users/${userId}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  }))!;
}

export async function adminDeleteUser(userId: string): Promise<void> {
  await api(`/v1/admin/users/${userId}`, { method: "DELETE" });
}
