import { api } from "@/lib/api";
import { advanceSessionEpoch, getSessionEpoch } from "@/lib/session-reset";

const TOKEN_KEY = "blackbox_access_token";
const REFRESH_KEY = "blackbox_refresh_token";
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";
export const AUTH_STATE_CHANGED_EVENT = "blackbox:auth-state-changed";

function emitAuthStateChanged() {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event(AUTH_STATE_CHANGED_EVENT));
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(REFRESH_KEY);
}

export function setTokens(access: string, refresh: string) {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
  advanceSessionEpoch();
  emitAuthStateChanged();
}

export function setRefreshedTokens(
  access: string,
  refresh: string,
  expectedEpoch: number,
  expectedRefreshToken: string,
) {
  if (
    typeof window === "undefined" ||
    getSessionEpoch() !== expectedEpoch ||
    getRefreshToken() !== expectedRefreshToken
  ) {
    return false;
  }
  localStorage.setItem(TOKEN_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
  emitAuthStateChanged();
  return true;
}

export function clearTokens() {
  if (typeof window === "undefined") return;
  const hadSession = Boolean(localStorage.getItem(TOKEN_KEY) || localStorage.getItem(REFRESH_KEY));
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  if (hadSession) {
    advanceSessionEpoch();
  }
  emitAuthStateChanged();
}

export function clearTokensForSession(
  expectedEpoch: number,
  expected: { accessToken?: string | null; refreshToken?: string | null } = {},
): boolean {
  if (typeof window === "undefined" || getSessionEpoch() !== expectedEpoch) {
    return false;
  }
  if (
    expected.refreshToken !== undefined &&
    getRefreshToken() !== expected.refreshToken
  ) {
    return false;
  }
  if (
    expected.accessToken !== undefined &&
    getAccessToken() !== expected.accessToken
  ) {
    return false;
  }
  clearTokens();
  return true;
}

export function isAuthenticated(): boolean {
  return !!getAccessToken();
}

function decodeTokenPayload(token: string): Record<string, unknown> {
  const encodedPayload = token.split(".")[1];
  const normalizedPayload = encodedPayload.replace(/-/g, "+").replace(/_/g, "/");
  const paddedPayload = normalizedPayload.padEnd(
    normalizedPayload.length + ((4 - (normalizedPayload.length % 4)) % 4),
    "=",
  );
  return JSON.parse(atob(paddedPayload)) as Record<string, unknown>;
}

function reportUserRoleParseError(error: unknown) {
  console.error("Failed to parse access token role", error);
}

export function getTokenRole(token: string | null): string | null {
  if (!token) return null;
  try {
    const payload = decodeTokenPayload(token);
    return typeof payload.role === "string" ? payload.role : null;
  } catch (error) {
    reportUserRoleParseError(error);
    return null;
  }
}

export function getUserRole(): string | null {
  return getTokenRole(getAccessToken());
}

export async function revokeRefreshToken(refreshToken: string | null): Promise<void> {
  if (!refreshToken) return;
  try {
    await fetch(`${API_BASE}/v1/auth/logout`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  } catch {
    // Best-effort revocation; local cleanup still proceeds.
  }
}

export async function logoutSession(): Promise<void> {
  const refreshToken = getRefreshToken();
  clearTokens();
  await revokeRefreshToken(refreshToken);
}

export async function logoutAllSessions(): Promise<void> {
  const sessionEpoch = getSessionEpoch();
  const initialAccessToken = getAccessToken();
  const initialRefreshToken = getRefreshToken();

  if (!initialAccessToken && !initialRefreshToken) {
    clearTokensForSession(sessionEpoch);
    return;
  }

  let logoutError: unknown = null;
  try {
    await api<void>("/v1/auth/logout-all", { method: "POST" });
  } catch (error) {
    logoutError = error;
    const fallbackRefreshToken =
      getSessionEpoch() === sessionEpoch
        ? (getRefreshToken() ?? initialRefreshToken)
        : initialRefreshToken;
    await revokeRefreshToken(fallbackRefreshToken);
  } finally {
    clearTokensForSession(sessionEpoch);
  }

  if (logoutError) {
    throw logoutError;
  }
}

export function onAuthStateChanged(listener: () => void): () => void {
  if (typeof window === "undefined") return () => {};

  const handleStorage = (event: StorageEvent) => {
    if (
      event.key === null ||
      event.key === TOKEN_KEY ||
      event.key === REFRESH_KEY
    ) {
      listener();
    }
  };

  window.addEventListener(AUTH_STATE_CHANGED_EVENT, listener);
  window.addEventListener("storage", handleStorage);

  return () => {
    window.removeEventListener(AUTH_STATE_CHANGED_EVENT, listener);
    window.removeEventListener("storage", handleStorage);
  };
}

export function parseJwtSubject(token: string | null): string | null {
  if (!token || token.split(".").length < 2) return null;
  try {
    const subject = decodeTokenPayload(token).sub;
    return typeof subject === "string" ? subject : null;
  } catch {
    return null;
  }
}

function readTokenSubject(token: string | null) {
  if (!token) return null;
  try {
    const subject = decodeTokenPayload(token).sub;
    return typeof subject === "string" ? subject : null;
  } catch (error) {
    console.warn("[auth] Unable to read access token subject", error);
    return null;
  }
}

export function getSessionSubject() {
  return readTokenSubject(getAccessToken());
}

function isCrossTabIdentityChange(event: StorageEvent) {
  if (event.key === null) return true;
  if (event.oldValue === event.newValue) return false;
  if (event.key === REFRESH_KEY) {
    return event.newValue === null && !getAccessToken();
  }
  if (event.key !== TOKEN_KEY) return false;
  const previousSubject = readTokenSubject(event.oldValue);
  const nextSubject = readTokenSubject(event.newValue);
  return !previousSubject || !nextSubject || previousSubject !== nextSubject;
}

if (typeof window !== "undefined") {
  window.addEventListener("storage", (event) => {
    if (isCrossTabIdentityChange(event)) {
      advanceSessionEpoch();
    }
  });
}
