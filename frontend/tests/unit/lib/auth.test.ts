import { describe, it, expect, beforeEach, vi } from "vitest";
import {
  AUTH_STATE_CHANGED_EVENT,
  getAccessToken,
  getSessionSubject,
  getRefreshToken,
  getUserRole,
  setTokens,
  clearTokens,
  isAuthenticated,
  onAuthStateChanged,
} from "@/lib/auth";

describe("auth utilities", () => {
  beforeEach(() => {
    localStorage.clear();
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
});
