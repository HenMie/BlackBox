const TOKEN_KEY = "blackbox_access_token";
const REFRESH_KEY = "blackbox_refresh_token";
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
  emitAuthStateChanged();
}

export function clearTokens() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  emitAuthStateChanged();
}

export function isAuthenticated(): boolean {
  return !!getAccessToken();
}

function reportUserRoleParseError(error: unknown) {
  console.error("Failed to parse access token role", error);
}

export function getUserRole(): string | null {
  const token = getAccessToken();
  if (!token) return null;
  try {
    const payload = JSON.parse(atob(token.split(".")[1]));
    return payload.role || null;
  } catch (error) {
    reportUserRoleParseError(error);
    return null;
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
