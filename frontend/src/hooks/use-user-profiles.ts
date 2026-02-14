"use client";

import { useState, useEffect, useCallback } from "react";
import { api } from "@/lib/api";

export interface UserProfile {
  id: string;
  created_at: string;
  updated_at: string;
  name: string;
  username: string;
  avatar_url: string | null;
  persona: string | null;
  signature: string | null;
  birthday: string | null;
  is_default: boolean;
}

export function useUserProfiles() {
  const [profiles, setProfiles] = useState<UserProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setLoading(true);
      const data = await api<UserProfile[]>("/v1/user-profiles");
      setProfiles(data);
      setError(null);
    } catch {
      setError("Failed to load user profiles");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const create = useCallback(
    async (data: Partial<UserProfile>) => {
      await api("/v1/user-profiles", { method: "POST", body: JSON.stringify(data) });
      await refresh();
    },
    [refresh]
  );

  const update = useCallback(
    async (id: string, data: Partial<UserProfile>) => {
      await api(`/v1/user-profiles/${id}`, { method: "PATCH", body: JSON.stringify(data) });
      await refresh();
    },
    [refresh]
  );

  const remove = useCallback(
    async (id: string) => {
      await api(`/v1/user-profiles/${id}`, { method: "DELETE" });
      await refresh();
    },
    [refresh]
  );

  const setDefault = useCallback(
    async (id: string) => {
      await api(`/v1/user-profiles/${id}/set-default`, { method: "POST" });
      await refresh();
    },
    [refresh]
  );

  return { profiles, loading, error, refresh, create, update, remove, setDefault };
}
