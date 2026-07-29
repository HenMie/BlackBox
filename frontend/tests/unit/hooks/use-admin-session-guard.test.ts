import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useAdminGuard } from "@/hooks/use-admin-guard";
import { clearTokens, setRefreshedTokens, setTokens } from "@/lib/auth";
import { getSessionEpoch } from "@/lib/session-reset";

const replace = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
}));

function accessToken(subject: string, role: "admin" | "user") {
  return `header.${btoa(JSON.stringify({ sub: subject, role }))}.signature`;
}

describe("useAdminGuard session changes", () => {
  beforeEach(() => {
    localStorage.clear();
    replace.mockReset();
  });

  it("revokes admin access when a new session has a non-admin role", async () => {
    setTokens(accessToken("admin-a", "admin"), "admin-a-refresh");
    const { result } = renderHook(() => useAdminGuard());
    await waitFor(() => expect(result.current).toBe(true));

    act(() => {
      setTokens(accessToken("user-b", "user"), "user-b-refresh");
    });

    await waitFor(() => expect(result.current).toBe(false));
    expect(replace).toHaveBeenCalledWith("/forbidden");
  });

  it("recognizes admin access when the authenticated session changes", async () => {
    setTokens(accessToken("user-a", "user"), "user-a-refresh");
    const { result } = renderHook(() => useAdminGuard());
    await waitFor(() => expect(result.current).toBe(false));

    act(() => {
      setTokens(accessToken("admin-b", "admin"), "admin-b-refresh");
    });

    await waitFor(() => expect(result.current).toBe(true));
  });

  it("rechecks role claims when a same-account token refresh keeps the epoch", async () => {
    setTokens(accessToken("account-a", "admin"), "account-a-refresh");
    const sessionEpoch = getSessionEpoch();
    const { result } = renderHook(() => useAdminGuard());
    await waitFor(() => expect(result.current).toBe(true));

    act(() => {
      expect(setRefreshedTokens(
        accessToken("account-a", "user"),
        "account-a-next-refresh",
        sessionEpoch,
        "account-a-refresh",
      )).toBe(true);
    });

    await waitFor(() => expect(result.current).toBe(false));
    expect(replace).toHaveBeenCalledWith("/forbidden");
  });

  it("rechecks role claims after a cross-tab identity change", async () => {
    const previousToken = accessToken("admin-a", "admin");
    const currentToken = accessToken("user-b", "user");
    setTokens(previousToken, "admin-a-refresh");
    const { result } = renderHook(() => useAdminGuard());
    await waitFor(() => expect(result.current).toBe(true));

    act(() => {
      localStorage.setItem("blackbox_access_token", currentToken);
      window.dispatchEvent(new StorageEvent("storage", {
        key: "blackbox_access_token",
        oldValue: previousToken,
        newValue: currentToken,
      }));
    });

    await waitFor(() => expect(result.current).toBe(false));
    expect(replace).toHaveBeenCalledWith("/forbidden");
  });

  it("routes logout to login without reporting a role failure", async () => {
    setTokens(accessToken("admin-a", "admin"), "admin-a-refresh");
    const { result } = renderHook(() => useAdminGuard());
    await waitFor(() => expect(result.current).toBe(true));

    act(() => clearTokens());

    await waitFor(() => expect(result.current).toBe(false));
    expect(replace).toHaveBeenCalledWith("/auth/login");
    expect(replace).not.toHaveBeenCalledWith("/forbidden");
  });
});
