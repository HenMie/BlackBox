import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import {
  AUTH_STATE_CHANGED_EVENT,
  getAccessToken,
  getSessionSubject,
  getRefreshToken,
  getUserRole,
  setTokens,
  clearTokens,
  clearTokensForSession,
  isAuthenticated,
  logoutAllSessions,
  onAuthStateChanged,
} from "@/lib/auth";
import { getSessionEpoch } from "@/lib/session-reset";

describe("auth utilities", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it("setTokens stores both tokens in localStorage", () => {
    setTokens("access-123", "refresh-456");

    expect(localStorage.getItem("blackbox_access_token")).toBe("access-123");
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("refresh-456");
  });

  it("getAccessToken returns the stored access token", () => {
    localStorage.setItem("blackbox_access_token", "my-access");

    expect(getAccessToken()).toBe("my-access");
  });

  it("getAccessToken returns null when no token is stored", () => {
    expect(getAccessToken()).toBeNull();
  });

  it("getSessionSubject returns the authenticated account subject", () => {
    localStorage.setItem(
      "blackbox_access_token",
      `header.${btoa(JSON.stringify({ sub: "account-a" }))}.signature`,
    );

    expect(getSessionSubject()).toBe("account-a");
  });

  it("getSessionSubject reports malformed token payloads", () => {
    const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => {});

    try {
      localStorage.setItem("blackbox_access_token", "not-a-jwt");

      expect(getSessionSubject()).toBeNull();
      expect(consoleWarn).toHaveBeenCalledWith(
        "[auth] Unable to read access token subject",
        expect.anything(),
      );
    } finally {
      consoleWarn.mockRestore();
    }
  });

  it("getRefreshToken returns the stored refresh token", () => {
    localStorage.setItem("blackbox_refresh_token", "my-refresh");

    expect(getRefreshToken()).toBe("my-refresh");
  });

  it("clearTokens removes both tokens from localStorage", () => {
    setTokens("access", "refresh");
    clearTokens();

    expect(localStorage.getItem("blackbox_access_token")).toBeNull();
    expect(localStorage.getItem("blackbox_refresh_token")).toBeNull();
  });

  it("isAuthenticated returns true when access token exists", () => {
    localStorage.setItem("blackbox_access_token", "token");

    expect(isAuthenticated()).toBe(true);
  });

  it("isAuthenticated returns false when access token does not exist", () => {
    expect(isAuthenticated()).toBe(false);
  });

  it("getUserRole returns the role from a valid token payload", () => {
    localStorage.setItem(
      "blackbox_access_token",
      `header.${btoa(JSON.stringify({ role: "admin" }))}.signature`,
    );

    expect(getUserRole()).toBe("admin");
  });

  it("getUserRole logs invalid token payloads instead of failing silently", () => {
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});

    try {
      localStorage.setItem("blackbox_access_token", "not-a-jwt");

      expect(getUserRole()).toBeNull();
      expect(consoleError).toHaveBeenCalledWith(
        "Failed to parse access token role",
        expect.anything(),
      );
    } finally {
      consoleError.mockRestore();
    }
  });

  it("setTokens dispatches auth state change event", () => {
    const listener = vi.fn();
    window.addEventListener(AUTH_STATE_CHANGED_EVENT, listener);

    setTokens("access", "refresh");

    expect(listener).toHaveBeenCalledTimes(1);
    window.removeEventListener(AUTH_STATE_CHANGED_EVENT, listener);
  });

  it("clearTokens dispatches auth state change event", () => {
    const listener = vi.fn();
    window.addEventListener(AUTH_STATE_CHANGED_EVENT, listener);

    clearTokens();

    expect(listener).toHaveBeenCalledTimes(1);
    window.removeEventListener(AUTH_STATE_CHANGED_EVENT, listener);
  });

  it("onAuthStateChanged can subscribe and unsubscribe", () => {
    const listener = vi.fn();
    const unsubscribe = onAuthStateChanged(listener);

    window.dispatchEvent(new Event(AUTH_STATE_CHANGED_EVENT));
    expect(listener).toHaveBeenCalledTimes(1);

    unsubscribe();
    window.dispatchEvent(new Event(AUTH_STATE_CHANGED_EVENT));
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("clearTokensForSession refuses to clear tokens rotated by another tab", () => {
    setTokens("access-1", "refresh-1");
    const epoch = getSessionEpoch();
    localStorage.setItem("blackbox_access_token", "access-2");
    localStorage.setItem("blackbox_refresh_token", "refresh-2");

    expect(
      clearTokensForSession(epoch, { refreshToken: "refresh-1" }),
    ).toBe(false);
    expect(getAccessToken()).toBe("access-2");
    expect(getRefreshToken()).toBe("refresh-2");

    expect(
      clearTokensForSession(epoch, { refreshToken: "refresh-2" }),
    ).toBe(true);
    expect(getAccessToken()).toBeNull();
    expect(getRefreshToken()).toBeNull();
  });

  it("logoutAllSessions refreshes an expired access token on 401 and retries", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Token expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "fresh-access",
            refresh_token: "fresh-refresh",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    globalThis.fetch = fetchMock;

    setTokens("expired-access", "valid-refresh");

    await expect(logoutAllSessions()).resolves.toBeUndefined();

    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/auth/logout-all");
    expect(fetchMock.mock.calls[1]?.[0]).toBe("/api/v1/auth/refresh");
    expect(fetchMock.mock.calls[2]?.[0]).toBe("/api/v1/auth/logout-all");
    const retryHeaders = fetchMock.mock.calls[2]?.[1]?.headers as Headers;
    expect(retryHeaders.get("Authorization")).toBe("Bearer fresh-access");
    expect(getAccessToken()).toBeNull();
    expect(getRefreshToken()).toBeNull();
  });

  it("logoutAllSessions falls back to revoking the rotated refresh token and surfaces errors", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Token expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "fresh-access",
            refresh_token: "rotated-refresh",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "logout-all unavailable" }), {
          status: 500,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    globalThis.fetch = fetchMock;

    setTokens("expired-access", "initial-refresh");

    await expect(logoutAllSessions()).rejects.toMatchObject({
      status: 500,
      message: "logout-all unavailable",
    });

    const fallbackCall = fetchMock.mock.calls.find(
      (call) => call[0] === "/api/v1/auth/logout",
    );
    expect(fallbackCall).toBeDefined();
    expect(fallbackCall?.[1]?.body).toBe(
      JSON.stringify({ refresh_token: "rotated-refresh" }),
    );
    expect(getAccessToken()).toBeNull();
    expect(getRefreshToken()).toBeNull();
  });

  it("logoutAllSessions clears local state and throws when refresh fails with 401", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Token expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Session revoked" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    globalThis.fetch = fetchMock;

    setTokens("expired-access", "revoked-refresh");

    await expect(logoutAllSessions()).rejects.toMatchObject({
      status: 401,
      message: "Token expired",
    });

    const fallbackCall = fetchMock.mock.calls.find(
      (call) => call[0] === "/api/v1/auth/logout",
    );
    expect(fallbackCall?.[1]?.body).toBe(
      JSON.stringify({ refresh_token: "revoked-refresh" }),
    );
    expect(getAccessToken()).toBeNull();
    expect(getRefreshToken()).toBeNull();
  });

  it("logoutAllSessions does not revoke or wipe a newer admin session established mid-flight", async () => {
    let resolveLogoutAll!: (response: Response) => void;
    const pendingLogoutAll = new Promise<Response>((resolve) => {
      resolveLogoutAll = resolve;
    });
    const fetchMock = vi
      .fn()
      .mockReturnValueOnce(pendingLogoutAll)
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    globalThis.fetch = fetchMock;

    setTokens("admin-a-access", "admin-a-refresh");

    const logoutPromise = logoutAllSessions();
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));

    // Another admin signs in while Admin A's logout-all request is still in flight.
    setTokens("admin-b-access", "admin-b-refresh");

    resolveLogoutAll(new Response(null, { status: 204 }));

    await expect(logoutPromise).rejects.toThrow("Authenticated session changed");

    const fallbackCall = fetchMock.mock.calls.find(
      (call) => call[0] === "/api/v1/auth/logout",
    );
    expect(fallbackCall?.[1]?.body).toBe(
      JSON.stringify({ refresh_token: "admin-a-refresh" }),
    );
    expect(getAccessToken()).toBe("admin-b-access");
    expect(getRefreshToken()).toBe("admin-b-refresh");
  });
});
