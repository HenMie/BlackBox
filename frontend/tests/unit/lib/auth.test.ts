import { describe, it, expect, beforeEach } from "vitest";
import {
  getAccessToken,
  getRefreshToken,
  setTokens,
  clearTokens,
  isAuthenticated,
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
});
