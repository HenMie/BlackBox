"use client";

import { useState, useEffect, useCallback } from "react";
import { ApiError, api } from "@/lib/api";
import { registerSessionReset } from "@/lib/session-reset";

export interface UserProfile {
  id: string;
  created_at: string;
  updated_at: string;
  username: string;
  avatar_url: string | null;
  persona: string | null;
  signature: string | null;
  birthday: string | null;
  is_default: boolean;
}

let _cache: UserProfile[] | null = null;
let _cacheTime = 0;
let _sessionGeneration = 0;
type UserProfileFetchResult =
  | { status: "applied"; profiles: UserProfile[] }
  | { status: "superseded" };
let _inFlight: { generation: number; promise: Promise<UserProfileFetchResult> } | null = null;
const _listeners = new Set<(profiles: UserProfile[]) => void>();
const STALE_MS = process.env.NODE_ENV === "development" ? 5_000 : 30_000;

function notifyListeners(profiles: UserProfile[]) {
  _listeners.forEach((listener) => listener(profiles));
}

function hasFreshCache() {
  return _cache !== null && Date.now() - _cacheTime < STALE_MS;
}

function resolveUserProfileErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

async function fetchUserProfiles(force = false) {
  if (!force && hasFreshCache()) {
    return { status: "applied", profiles: _cache ?? [] } as const;
  }

  const requestGeneration = _sessionGeneration;
  if (_inFlight?.generation === requestGeneration) {
    return _inFlight.promise;
  }

  const promise = api<UserProfile[]>("/v1/user-profiles")
    .then((data) => {
      if (requestGeneration !== _sessionGeneration) {
        return { status: "superseded" } as const;
      }
      _cache = data;
      _cacheTime = Date.now();
      return { status: "applied", profiles: data } as const;
    })
    .finally(() => {
      if (_inFlight?.promise === promise) {
        _inFlight = null;
      }
    });
  _inFlight = { generation: requestGeneration, promise };

  return promise;
}

export function invalidateUserProfileCache() {
  _cache = null;
  _cacheTime = 0;
}

export function resetUserProfileSession() {
  _sessionGeneration += 1;
  _inFlight = null;
  invalidateUserProfileCache();
  notifyListeners([]);
}

registerSessionReset(resetUserProfileSession);

export function useUserProfiles() {
  const [profiles, setProfiles] = useState<UserProfile[]>(() =>
    hasFreshCache() ? (_cache ?? []) : []
  );
  const [loading, setLoading] = useState(() => !hasFreshCache());
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (options?: { force?: boolean }) => {
    const force = options?.force ?? true;
    const requestGeneration = _sessionGeneration;

    try {
      setLoading(true);
      const result = await fetchUserProfiles(force);
      if (result.status === "superseded") return "superseded";
      setProfiles(result.profiles);
      notifyListeners(result.profiles);
      setError(null);
      return "applied";
    } catch (error) {
      if (requestGeneration !== _sessionGeneration) return "superseded";
      setError(resolveUserProfileErrorMessage(error, "Failed to load user profiles"));
    } finally {
      if (requestGeneration === _sessionGeneration) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const syncProfiles = (nextProfiles: UserProfile[]) => {
      setProfiles(nextProfiles);
      setLoading(false);
      setError(null);
    };

    _listeners.add(syncProfiles);

    if (hasFreshCache()) {
      setProfiles(_cache ?? []);
      setLoading(false);
      return () => {
        _listeners.delete(syncProfiles);
      };
    }

    void refresh({ force: false });

    return () => {
      _listeners.delete(syncProfiles);
    };
  }, [refresh]);

  const create = useCallback(
    async (data: Partial<UserProfile>) => {
      await api("/v1/user-profiles", { method: "POST", body: JSON.stringify(data) });
      invalidateUserProfileCache();
      await refresh();
    },
    [refresh]
  );

  const update = useCallback(
    async (id: string, data: Partial<UserProfile>) => {
      await api(`/v1/user-profiles/${id}`, { method: "PATCH", body: JSON.stringify(data) });
      invalidateUserProfileCache();
      await refresh();
    },
    [refresh]
  );

  const remove = useCallback(
    async (id: string) => {
      await api(`/v1/user-profiles/${id}`, { method: "DELETE" });
      invalidateUserProfileCache();
      await refresh();
    },
    [refresh]
  );

  const setDefault = useCallback(
    async (id: string) => {
      await api(`/v1/user-profiles/${id}/set-default`, { method: "POST" });
      invalidateUserProfileCache();
      await refresh();
    },
    [refresh]
  );

  return { profiles, loading, error, refresh, create, update, remove, setDefault };
}
