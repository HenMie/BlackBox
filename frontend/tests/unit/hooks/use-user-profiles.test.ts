import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { useUserProfiles, invalidateUserProfileCache } from "@/hooks/use-user-profiles";
import { clearTokens } from "@/lib/auth";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { server } from "../../mocks/server";

describe("useUserProfiles", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidateUserProfileCache();
  });

  afterEach(() => {
    invalidateUserProfileCache();
  });

  it("fetches profiles on mount", async () => {
    const { result } = renderHook(() => useUserProfiles());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.profiles).toHaveLength(1);
    expect(result.current.profiles[0].username).toBe("TestUser");
    expect(result.current.error).toBeNull();
  });

  it("starts with loading true and transitions to false", async () => {
    const { result } = renderHook(() => useUserProfiles());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });
  });

  it("returns profile data matching mock shape", async () => {
    const { result } = renderHook(() => useUserProfiles());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    const profile = result.current.profiles[0];
    expect(profile.id).toBe("00000000-0000-0000-0000-000000000020");
    expect(profile.username).toBe("TestUser");
    expect(profile.is_default).toBe(true);
  });

  it("refresh reloads profiles", async () => {
    const { result } = renderHook(() => useUserProfiles());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.profiles).toHaveLength(1);
  });

  it("create adds a profile", async () => {
    const { result } = renderHook(() => useUserProfiles());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.create({ username: "新用户" });
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.error).toBeNull();
    expect(result.current.profiles).toHaveLength(1);
  });

  it("deduplicates concurrent initial profile requests", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");

    const first = renderHook(() => useUserProfiles());
    const second = renderHook(() => useUserProfiles());

    await waitFor(() => expect(first.result.current.loading).toBe(false));
    await waitFor(() => expect(second.result.current.loading).toBe(false));

    const profileCalls = fetchSpy.mock.calls.filter(([url]) =>
      typeof url === "string" && url.includes("/v1/user-profiles")
    );
    expect(profileCalls).toHaveLength(1);
  });

  it("syncs refreshed profiles across multiple hook instances", async () => {
    const first = renderHook(() => useUserProfiles());
    const second = renderHook(() => useUserProfiles());

    await waitFor(() => expect(first.result.current.loading).toBe(false));
    await waitFor(() => expect(second.result.current.loading).toBe(false));

    const fetchMock = vi.spyOn(globalThis, "fetch");
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify([
          {
            id: "00000000-0000-0000-0000-000000000020",
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-03-24T16:00:00Z",
            username: "UpdatedUser",
            avatar_url: null,
            persona: null,
            signature: null,
            birthday: null,
            is_default: true,
          },
        ]),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    await act(async () => {
      await first.result.current.refresh({ force: true });
    });

    await waitFor(() => {
      expect(second.result.current.profiles[0]?.username).toBe("UpdatedUser");
    });
  });

  it("keeps the concrete API error when initial load fails", async () => {
    server.use(
      http.get("/api/v1/user-profiles", () =>
        HttpResponse.json(
          { detail: "profile store offline" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useUserProfiles());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.profiles).toEqual([]);
    expect(result.current.error).toBe("profile store offline");
  });

  it("keeps existing profiles visible when refresh fails", async () => {
    const { result } = renderHook(() => useUserProfiles());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    server.use(
      http.get("/api/v1/user-profiles", () =>
        HttpResponse.json(
          { detail: "refresh unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh({ force: true });
    });

    expect(result.current.profiles[0]?.username).toBe("TestUser");
    expect(result.current.error).toBe("refresh unavailable");
  });

  it("clears profiles on logout and ignores an in-flight previous account response", async () => {
    let releaseResponse!: () => void;
    const responseGate = new Promise<void>((resolve) => {
      releaseResponse = resolve;
    });
    const requestStarted = vi.fn();
    server.use(
      http.get("/api/v1/user-profiles", async () => {
        requestStarted();
        await responseGate;
        return HttpResponse.json([
          {
            id: "previous-account-profile",
            username: "Previous account",
          },
        ]);
      }),
    );

    const { result } = renderHook(() => [useUserProfiles(), useUserProfiles()] as const, {
      wrapper: SessionResetBoundary,
    });
    await waitFor(() => expect(requestStarted).toHaveBeenCalledTimes(1));

    act(() => clearTokens());

    expect(result.current[0].profiles).toEqual([]);
    expect(result.current[1].profiles).toEqual([]);
    expect(result.current[0].loading).toBe(false);
    expect(result.current[1].loading).toBe(false);

    await act(async () => {
      releaseResponse();
      await responseGate;
    });

    await waitFor(() => expect(result.current[0].loading).toBe(false));
    expect(result.current[0].profiles).toEqual([]);
    expect(result.current[1].profiles).toEqual([]);
    expect(result.current[0].error).toBeNull();
    expect(result.current[1].error).toBeNull();
  });
});
