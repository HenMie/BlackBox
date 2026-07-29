"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { ApiError, api } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

export const FONT_SCALE_OPTIONS = ["sm", "md", "lg", "xl"] as const;
export const CHAT_TIMESTAMP_FORMAT_OPTIONS = [
  "time_only",
  "time_with_date",
  "relative",
] as const;
export const THEME_PRESET_OPTIONS = [
  "warm_gold",
  "ink_amber",
  "moss_jade",
] as const;

export type FontScale = (typeof FONT_SCALE_OPTIONS)[number];
export type ChatTimestampFormat = (typeof CHAT_TIMESTAMP_FORMAT_OPTIONS)[number];
export type ThemePreset = (typeof THEME_PRESET_OPTIONS)[number];
export type DisplayPreferencesStatus =
  | "bootstrapping"
  | "idle_synced"
  | "dirty_previewing"
  | "saving"
  | "save_error_unsynced";

export interface DisplaySettings {
  font_scale: FontScale;
  chat_timestamp_format: ChatTimestampFormat;
  theme_preset: ThemePreset;
}

interface AuthMeResponse {
  display_settings?: DisplaySettings | null;
}

interface DisplayPreferencesContextValue {
  displaySettings: DisplaySettings;
  status: DisplayPreferencesStatus;
  lastError: string | null;
  isReady: boolean;
  updateDisplaySettings: (settings: DisplaySettings) => void;
  retrySave: () => void;
}

const DEFAULT_DISPLAY_SETTINGS: DisplaySettings = {
  font_scale: "md",
  chat_timestamp_format: "time_only",
  theme_preset: "warm_gold",
};

const FONT_SCALE_VARIABLES: Record<FontScale, Record<string, string>> = {
  sm: {
    "--font-size-body-lg": "13px",
    "--font-size-body": "12px",
    "--font-size-caption": "11px",
    "--font-size-micro": "10px",
    "--font-size-timestamp": "10px",
    "--chat-avatar-size": "2rem",
    "--chat-bubble-px": "0.875rem",
    "--chat-bubble-py": "0.625rem",
  },
  md: {
    "--font-size-body-lg": "15px",
    "--font-size-body": "14px",
    "--font-size-caption": "12px",
    "--font-size-micro": "11px",
    "--font-size-timestamp": "10px",
    "--chat-avatar-size": "2.125rem",
    "--chat-bubble-px": "0.95rem",
    "--chat-bubble-py": "0.7rem",
  },
  lg: {
    "--font-size-body-lg": "17px",
    "--font-size-body": "16px",
    "--font-size-caption": "13px",
    "--font-size-micro": "12px",
    "--font-size-timestamp": "11px",
    "--chat-avatar-size": "2.25rem",
    "--chat-bubble-px": "1rem",
    "--chat-bubble-py": "0.78rem",
  },
  xl: {
    "--font-size-body-lg": "19px",
    "--font-size-body": "18px",
    "--font-size-caption": "14px",
    "--font-size-micro": "13px",
    "--font-size-timestamp": "12px",
    "--chat-avatar-size": "2.5rem",
    "--chat-bubble-px": "1.1rem",
    "--chat-bubble-py": "0.9rem",
  },
};

const SAVE_DEBOUNCE_MS = 800;
const AUTH_ROUTE_PREFIX = "/auth";
const THEME_PRESET_ATTRIBUTE = "data-theme-preset";

const DisplayPreferencesContext =
  createContext<DisplayPreferencesContextValue | null>(null);

function applyFontScale(fontScale: FontScale) {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  for (const [token, value] of Object.entries(FONT_SCALE_VARIABLES[fontScale])) {
    root.style.setProperty(token, value);
  }
}

function applyThemePreset(themePreset: ThemePreset) {
  if (typeof document === "undefined") return;
  document.documentElement.setAttribute(THEME_PRESET_ATTRIBUTE, themePreset);
}

function isDisplaySettings(value: unknown): value is DisplaySettings {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Record<string, unknown>;
  return (
    FONT_SCALE_OPTIONS.includes(candidate.font_scale as FontScale) &&
    CHAT_TIMESTAMP_FORMAT_OPTIONS.includes(
      candidate.chat_timestamp_format as ChatTimestampFormat,
    ) &&
    THEME_PRESET_OPTIONS.includes(candidate.theme_preset as ThemePreset)
  );
}

function shouldBootstrapFromAccount() {
  if (typeof window === "undefined") return false;
  const hasToken = Boolean(getAccessToken());
  const pathname = window.location.pathname;
  return hasToken && !pathname.startsWith(AUTH_ROUTE_PREFIX);
}

export function DisplayPreferencesProvider({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const [displaySettings, setDisplaySettings] = useState<DisplaySettings>(
    DEFAULT_DISPLAY_SETTINGS,
  );
  const [status, setStatus] = useState<DisplayPreferencesStatus>(() =>
    shouldBootstrapFromAccount() ? "bootstrapping" : "idle_synced",
  );
  const [lastError, setLastError] = useState<string | null>(null);
  const [isReady, setIsReady] = useState<boolean>(() => !shouldBootstrapFromAccount());
  const latestDraftRef = useRef<DisplaySettings>(DEFAULT_DISPLAY_SETTINGS);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const bootstrappedRef = useRef(false);
  const sessionGenerationRef = useRef(0);
  const bootstrapRunRef = useRef(0);
  const saveRunRef = useRef(0);

  useEffect(() => {
    applyFontScale(displaySettings.font_scale);
  }, [displaySettings.font_scale]);

  useEffect(() => {
    applyThemePreset(displaySettings.theme_preset);
  }, [displaySettings.theme_preset]);

  const saveSnapshot = useCallback(async (
    snapshot: DisplaySettings,
    sessionGeneration: number,
    saveRun: number,
  ) => {
    if (
      sessionGeneration !== sessionGenerationRef.current ||
      saveRun !== saveRunRef.current
    ) return;
    setStatus("saving");
    setLastError(null);

    try {
      await api("/v1/auth/me", {
        method: "PATCH",
        body: JSON.stringify({ display_settings: snapshot }),
      });
      if (
        sessionGeneration !== sessionGenerationRef.current ||
        saveRun !== saveRunRef.current
      ) return;
      setStatus("idle_synced");
    } catch (error) {
      if (
        sessionGeneration !== sessionGenerationRef.current ||
        saveRun !== saveRunRef.current
      ) return;
      setLastError(
        error instanceof ApiError
          ? error.message
          : "Failed to save appearance settings",
      );
      setStatus("save_error_unsynced");
    }
  }, []);

  const scheduleSave = useCallback(
    (snapshot: DisplaySettings) => {
      const sessionGeneration = sessionGenerationRef.current;
      const saveRun = saveRunRef.current + 1;
      saveRunRef.current = saveRun;
      latestDraftRef.current = snapshot;
      setStatus("dirty_previewing");
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
      timerRef.current = setTimeout(() => {
        timerRef.current = null;
        void saveSnapshot(snapshot, sessionGeneration, saveRun);
      }, SAVE_DEBOUNCE_MS);
    },
    [saveSnapshot],
  );

  const updateDisplaySettings = useCallback(
    (settings: DisplaySettings) => {
      setDisplaySettings(settings);
      if (!bootstrappedRef.current) return;
      scheduleSave(settings);
    },
    [scheduleSave],
  );

  const retrySave = useCallback(() => {
    if (!bootstrappedRef.current) return;
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    const saveRun = saveRunRef.current + 1;
    saveRunRef.current = saveRun;
    void saveSnapshot(
      latestDraftRef.current,
      sessionGenerationRef.current,
      saveRun,
    );
  }, [saveSnapshot]);

  const bootstrapSession = useCallback(async (sessionGeneration: number) => {
    const bootstrapRun = bootstrapRunRef.current + 1;
    bootstrapRunRef.current = bootstrapRun;
    try {
      const me = await api<AuthMeResponse>("/v1/auth/me");
      if (
        sessionGeneration !== sessionGenerationRef.current ||
        bootstrapRun !== bootstrapRunRef.current
      ) return;
      if (!isDisplaySettings(me.display_settings)) {
        throw new Error("display_settings missing or invalid in /v1/auth/me response");
      }
      bootstrappedRef.current = true;
      latestDraftRef.current = me.display_settings;
      setDisplaySettings(me.display_settings);
      setStatus("idle_synced");
      setLastError(null);
    } catch (error) {
      if (
        sessionGeneration !== sessionGenerationRef.current ||
        bootstrapRun !== bootstrapRunRef.current
      ) return;
      bootstrappedRef.current = true;
      setLastError(
        error instanceof Error
          ? error.message
          : "Failed to load appearance settings",
      );
      setStatus("save_error_unsynced");
    } finally {
      if (
        sessionGeneration === sessionGenerationRef.current &&
        bootstrapRun === bootstrapRunRef.current
      ) {
        setIsReady(true);
      }
    }
  }, []);

  const resetSession = useCallback(() => {
    const sessionGeneration = sessionGenerationRef.current + 1;
    sessionGenerationRef.current = sessionGeneration;
    bootstrapRunRef.current += 1;
    saveRunRef.current += 1;
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    bootstrappedRef.current = false;
    latestDraftRef.current = DEFAULT_DISPLAY_SETTINGS;
    setDisplaySettings(DEFAULT_DISPLAY_SETTINGS);
    setLastError(null);

    if (getAccessToken()) {
      setStatus("bootstrapping");
      setIsReady(false);
      void bootstrapSession(sessionGeneration);
      return;
    }

    setStatus("idle_synced");
    setIsReady(true);
  }, [bootstrapSession]);

  useEffect(() => {
    const unregisterSessionReset = registerSessionReset(resetSession);
    if (shouldBootstrapFromAccount()) {
      void bootstrapSession(sessionGenerationRef.current);
    }

    return () => {
      unregisterSessionReset();
      sessionGenerationRef.current += 1;
      bootstrapRunRef.current += 1;
      saveRunRef.current += 1;
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
    };
  }, [bootstrapSession, resetSession]);

  const value = useMemo<DisplayPreferencesContextValue>(
    () => ({
      displaySettings,
      status,
      lastError,
      isReady,
      updateDisplaySettings,
      retrySave,
    }),
    [displaySettings, isReady, lastError, retrySave, status, updateDisplaySettings],
  );

  return (
    <DisplayPreferencesContext.Provider value={value}>
      {children}
    </DisplayPreferencesContext.Provider>
  );
}

export function useDisplayPreferences() {
  const context = useContext(DisplayPreferencesContext);
  if (!context) {
    throw new Error(
      "useDisplayPreferences must be used within DisplayPreferencesProvider",
    );
  }
  return context;
}

export function getDefaultDisplaySettings() {
  return DEFAULT_DISPLAY_SETTINGS;
}
