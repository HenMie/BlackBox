"use client";

import {
  useState,
  useCallback,
  useEffect,
  useRef,
  useSyncExternalStore,
} from "react";
import { api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import {
  assertSessionEpoch,
  getSessionEpoch,
  registerSessionReset,
} from "@/lib/session-reset";

export interface TableAutoFillConfig {
  enabled: boolean;
  context_depth: number | null;
  update_frequency: number | null;
}

export interface AutoFillConfig {
  id: string;
  user_id: string;
  character_id: string;
  enabled: boolean;
  scheme_id: string | null;
  table_scheme_id: string | null;
  context_depth: number;
  update_frequency: number;
  table_configs: Record<string, TableAutoFillConfig>;
  created_at: string;
  updated_at: string;
}

export interface AutoFillConfigUpsert {
  enabled: boolean;
  scheme_id?: string | null;
  table_scheme_id?: string | null;
  context_depth: number;
  update_frequency: number;
  table_configs: Record<string, TableAutoFillConfig>;
}

interface AutoFillConfigSnapshot {
  readonly config: AutoFillConfig | null;
  readonly loading: boolean;
  readonly error: string | null;
  readonly loaded: boolean;
}

interface AutoFillConfigEntry {
  snapshot: AutoFillConfigSnapshot;
  readonly listeners: Set<() => void>;
  inFlight: Readonly<{
    generation: number;
    promise: Promise<void>;
  }> | null;
  readSequence: number;
  saveSequence: number;
}

const EMPTY_AUTO_FILL_CONFIG_SNAPSHOT: AutoFillConfigSnapshot = Object.freeze({
  config: null,
  loading: false,
  error: null,
  loaded: false,
});
const autoFillConfigEntries = new Map<string, AutoFillConfigEntry>();
let autoFillConfigSessionGeneration = 0;

function getAutoFillConfigEntry(characterId: string): AutoFillConfigEntry {
  const existingEntry = autoFillConfigEntries.get(characterId);
  if (existingEntry) return existingEntry;

  const entry: AutoFillConfigEntry = {
    snapshot: EMPTY_AUTO_FILL_CONFIG_SNAPSHOT,
    listeners: new Set(),
    inFlight: null,
    readSequence: 0,
    saveSequence: 0,
  };
  autoFillConfigEntries.set(characterId, entry);
  return entry;
}

function updateAutoFillConfigSnapshot(
  entry: AutoFillConfigEntry,
  patch: Partial<AutoFillConfigSnapshot>,
) {
  entry.snapshot = Object.freeze({ ...entry.snapshot, ...patch });
  entry.listeners.forEach((listener) => listener());
}

function subscribeToAutoFillConfig(
  characterId: string | null,
  listener: () => void,
) {
  if (!characterId) return () => undefined;
  const entry = getAutoFillConfigEntry(characterId);
  entry.listeners.add(listener);
  return () => {
    entry.listeners.delete(listener);
  };
}

function getAutoFillConfigSnapshot(characterId: string | null) {
  return characterId
    ? getAutoFillConfigEntry(characterId).snapshot
    : EMPTY_AUTO_FILL_CONFIG_SNAPSHOT;
}

function fetchAutoFillConfig(
  characterId: string,
  reuseLoadedSnapshot: boolean,
): Promise<void> {
  const entry = getAutoFillConfigEntry(characterId);
  const requestGeneration = autoFillConfigSessionGeneration;
  if (entry.inFlight?.generation === requestGeneration) {
    return entry.inFlight.promise;
  }
  if (reuseLoadedSnapshot && entry.snapshot.loaded) {
    return Promise.resolve();
  }

  const readSequence = entry.readSequence + 1;
  entry.readSequence = readSequence;
  updateAutoFillConfigSnapshot(entry, { loading: true, error: null });

  const promise = (async () => {
    const isCurrentRead = () => (
      requestGeneration === autoFillConfigSessionGeneration
      && readSequence === entry.readSequence
    );
    try {
      const data = await api<AutoFillConfig | null>(
        `/v1/memory/table-fill/auto-config/${characterId}`,
      );
      if (!isCurrentRead()) return;
      updateAutoFillConfigSnapshot(entry, {
        config: data,
        error: null,
        loaded: true,
      });
    } catch (error) {
      if (!isCurrentRead()) return;
      updateAutoFillConfigSnapshot(entry, {
        error: resolveAutoFillConfigErrorMessage(
          error,
          "Failed to load auto-fill config",
        ),
      });
    } finally {
      if (isCurrentRead()) {
        updateAutoFillConfigSnapshot(entry, { loading: false });
      }
    }
  })();

  entry.inFlight = { generation: requestGeneration, promise };
  void promise.finally(() => {
    if (entry.inFlight?.promise === promise) {
      entry.inFlight = null;
    }
  });
  return promise;
}

type AutoFillConfigSaveResult =
  | Readonly<{ status: "applied"; config: AutoFillConfig }>
  | Readonly<{ status: "superseded" }>;

async function persistAutoFillConfig(
  characterId: string,
  body: AutoFillConfigUpsert,
  sessionEpoch: number,
): Promise<AutoFillConfigSaveResult> {
  const entry = getAutoFillConfigEntry(characterId);
  const requestGeneration = autoFillConfigSessionGeneration;
  const saveSequence = entry.saveSequence + 1;
  entry.saveSequence = saveSequence;
  updateAutoFillConfigSnapshot(entry, { error: null });

  let data: AutoFillConfig;
  try {
    data = await api<AutoFillConfig>(
      `/v1/memory/table-fill/auto-config/${characterId}`,
      {
        method: "PUT",
        body: JSON.stringify(body),
      },
    );
  } catch (error) {
    assertSessionEpoch(sessionEpoch);
    throw error;
  }
  assertSessionEpoch(sessionEpoch);
  if (
    requestGeneration !== autoFillConfigSessionGeneration
    || saveSequence !== entry.saveSequence
  ) {
    return { status: "superseded" };
  }

  entry.readSequence += 1;
  entry.inFlight = null;
  updateAutoFillConfigSnapshot(entry, {
    config: data,
    loading: false,
    error: null,
    loaded: true,
  });
  return { status: "applied", config: data };
}

export function resetAutoFillConfigSession() {
  autoFillConfigSessionGeneration += 1;
  const hasSession = Boolean(getAccessToken());
  autoFillConfigEntries.forEach((entry, characterId) => {
    entry.readSequence += 1;
    entry.saveSequence += 1;
    entry.inFlight = null;
    entry.snapshot = EMPTY_AUTO_FILL_CONFIG_SNAPSHOT;
    entry.listeners.forEach((listener) => listener());

    if (entry.listeners.size === 0) {
      autoFillConfigEntries.delete(characterId);
    } else if (hasSession) {
      void fetchAutoFillConfig(characterId, true);
    }
  });
}

registerSessionReset(resetAutoFillConfigSession);

export function useAutoFillConfig(characterId: string | null) {
  const [saving, setSaving] = useState(false);
  const saveIdRef = useRef(0);
  const subscribe = useCallback(
    (listener: () => void) => subscribeToAutoFillConfig(characterId, listener),
    [characterId],
  );
  const getSnapshot = useCallback(
    () => getAutoFillConfigSnapshot(characterId),
    [characterId],
  );
  const snapshot = useSyncExternalStore(subscribe, getSnapshot, getSnapshot);

  const refresh = useCallback(async () => {
    if (!characterId) return;
    await fetchAutoFillConfig(characterId, false);
  }, [characterId]);

  useEffect(() => {
    saveIdRef.current += 1;
    setSaving(false);
    if (characterId) {
      void fetchAutoFillConfig(characterId, true);
    }
    return () => {
      saveIdRef.current += 1;
    };
  }, [characterId]);

  useEffect(() => {
    const reset = () => {
      saveIdRef.current += 1;
      setSaving(false);
    };

    return registerSessionReset(reset);
  }, []);

  const save = useCallback(
    async (body: AutoFillConfigUpsert) => {
      if (!characterId) return;
      const saveId = ++saveIdRef.current;
      const sessionEpoch = getSessionEpoch();
      setSaving(true);
      try {
        const result = await persistAutoFillConfig(
          characterId,
          body,
          sessionEpoch,
        );
        if (saveId !== saveIdRef.current) return;
        if (result.status === "superseded") return;
        return result.config;
      } finally {
        if (
          saveId === saveIdRef.current
          && sessionEpoch === getSessionEpoch()
        ) {
          setSaving(false);
        }
      }
    },
    [characterId]
  );

  return {
    config: snapshot.config,
    loading: snapshot.loading,
    saving,
    error: snapshot.error,
    refresh,
    save,
  };
}

function resolveAutoFillConfigErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}
