"use client";

import { useState, useEffect, useCallback, useRef } from "react";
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
let _cacheEpoch = 0;
let _sessionGeneration = 0;
type UserProfileFetchResult =
  | { status: "applied"; profiles: UserProfile[]; cacheEpoch: number }
  | { status: "superseded" };
let _inFlight: {
  sessionGeneration: number;
  cacheEpoch: number;
  promise: Promise<UserProfileFetchResult>;
} | null = null;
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
    return { status: "applied", profiles: _cache ?? [], cacheEpoch: _cacheEpoch } as const;
  }

  const requestSessionGeneration = _sessionGeneration;
  const requestCacheEpoch = _cacheEpoch;
  if (
    _inFlight?.sessionGeneration === requestSessionGeneration
    && _inFlight.cacheEpoch === requestCacheEpoch
  ) {
    return _inFlight.promise;
  }

  const promise = api<UserProfile[]>("/v1/user-profiles")
    .then((data) => {
      if (
        requestSessionGeneration !== _sessionGeneration
        || requestCacheEpoch !== _cacheEpoch
      ) {
        return { status: "superseded" } as const;
      }
      _cache = data;
      _cacheTime = Date.now();
      return { status: "applied", profiles: data, cacheEpoch: requestCacheEpoch } as const;
    })
    .finally(() => {
      if (_inFlight?.promise === promise) {
        _inFlight = null;
      }
    });
  _inFlight = {
    sessionGeneration: requestSessionGeneration,
    cacheEpoch: requestCacheEpoch,
    promise,
  };

  return promise;
}

export function invalidateUserProfileCache() {
  _cacheEpoch += 1;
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
  const mountedRef = useRef(false);
  const refreshSequenceRef = useRef(0);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      refreshSequenceRef.current += 1;
    };
  }, []);

  const refresh = useCallback(async (options?: { force?: boolean }) => {
    const force = options?.force ?? true;
    const requestGeneration = _sessionGeneration;
    const requestCacheEpoch = _cacheEpoch;
    const refreshSequence = refreshSequenceRef.current + 1;
    refreshSequenceRef.current = refreshSequence;

    try {
      if (mountedRef.current) {
        setLoading(true);
      }
      const result = await fetchUserProfiles(force);
      if (
        !mountedRef.current
        || result.status === "superseded"
        || requestGeneration !== _sessionGeneration
        || result.cacheEpoch !== _cacheEpoch
        || refreshSequence !== refreshSequenceRef.current
      ) {
        return "superseded";
      }
      setProfiles(result.profiles);
      notifyListeners(result.profiles);
      setError(null);
      return "applied";
    } catch (error) {
      if (
        !mountedRef.current
        || requestGeneration !== _sessionGeneration
        || requestCacheEpoch !== _cacheEpoch
        || refreshSequence !== refreshSequenceRef.current
      ) {
        return "superseded";
      }
      setError(resolveUserProfileErrorMessage(error, "Failed to load user profiles"));
    } finally {
      if (
        mountedRef.current
        && requestGeneration === _sessionGeneration
        && refreshSequence === refreshSequenceRef.current
      ) {
        setLoading(false);
      }
    }
  }, []);

  const mutate = useCallback(
    async (request: () => Promise<unknown>) => {
      await request();
      invalidateUserProfileCache();
      return refresh();
    },
    [refresh],
  );

  useEffect(() => {
    const syncProfiles = (nextProfiles: UserProfile[]) => {
      if (!mountedRef.current) return;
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
    (data: Partial<UserProfile>) => mutate(() =>
      api("/v1/user-profiles", { method: "POST", body: JSON.stringify(data) })
    ),
    [mutate],
  );

  const update = useCallback(
    (id: string, data: Partial<UserProfile>) => mutate(() =>
      api(`/v1/user-profiles/${id}`, { method: "PATCH", body: JSON.stringify(data) })
    ),
    [mutate],
  );

  const remove = useCallback(
    (id: string) => mutate(() =>
      api(`/v1/user-profiles/${id}`, { method: "DELETE" })
    ),
    [mutate],
  );

  const setDefault = useCallback(
    (id: string) => mutate(() =>
      api(`/v1/user-profiles/${id}/set-default`, { method: "POST" })
    ),
    [mutate],
  );

  return { profiles, loading, error, refresh, create, update, remove, setDefault };
}
