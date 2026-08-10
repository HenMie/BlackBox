import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { useUserProfiles, invalidateUserProfileCache } from "@/hooks/use-user-profiles";
import { clearTokens } from "@/lib/auth";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { server } from "../../mocks/server";

function createDeferred<T = void>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((resolvePromise) => {
    resolve = resolvePromise;
  });
  return { promise, resolve };
}

function buildProfile(username: string) {
  return {
    id: "00000000-0000-0000-0000-000000000020",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-03-24T16:00:00Z",
    username,
    avatar_url: null,
    persona: null,
    signature: null,
    birthday: null,
    is_default: true,
  };
}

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

  it("does not let an older revalidation overwrite a later concurrent mutation", async () => {
    const staleRefreshStarted = createDeferred();
    const releaseStaleRefresh = createDeferred();
    let username = "Initial";
    let getCount = 0;

    server.use(
      http.get("/api/v1/user-profiles", async () => {
        getCount += 1;
        const snapshot = [buildProfile(username)];
        if (getCount === 2) {
          staleRefreshStarted.resolve();
          await releaseStaleRefresh.promise;
        }
        return HttpResponse.json(snapshot);
      }),
      http.patch("/api/v1/user-profiles/:id", async ({ request }) => {
        const body = await request.json() as { username: string };
        username = body.username;
        return HttpResponse.json(buildProfile(username));
      }),
    );

    const first = renderHook(() => useUserProfiles());
    const second = renderHook(() => useUserProfiles());
    await waitFor(() => expect(first.result.current.loading).toBe(false));
    await waitFor(() => expect(second.result.current.loading).toBe(false));

    let firstMutation!: ReturnType<typeof first.result.current.update>;
    await act(async () => {
      firstMutation = first.result.current.update(
        "00000000-0000-0000-0000-000000000020",
        { username: "First mutation" },
      );
      await staleRefreshStarted.promise;
    });

    let secondMutation!: ReturnType<typeof second.result.current.update>;
    act(() => {
      secondMutation = second.result.current.update(
        "00000000-0000-0000-0000-000000000020",
        { username: "Second mutation" },
      );
    });

    await waitFor(() => expect(getCount).toBe(3));
    releaseStaleRefresh.resolve();
    await act(async () => {
      await Promise.all([firstMutation, secondMutation]);
    });

    expect(first.result.current.profiles[0]?.username).toBe("Second mutation");
    expect(second.result.current.profiles[0]?.username).toBe("Second mutation");
    expect(first.result.current.loading).toBe(false);
    expect(second.result.current.loading).toBe(false);
  });

  it("does not surface an error from an invalidated revalidation", async () => {
    const staleRefreshStarted = createDeferred();
    const releaseStaleRefresh = createDeferred();
    let getCount = 0;

    server.use(
      http.get("/api/v1/user-profiles", async () => {
        getCount += 1;
        if (getCount === 2) {
          staleRefreshStarted.resolve();
          await releaseStaleRefresh.promise;
          return HttpResponse.json(
            { detail: "invalidated refresh failed" },
            { status: 503 },
          );
        }
        return HttpResponse.json([
          buildProfile(getCount === 1 ? "Initial" : "Latest profile"),
        ]);
      }),
    );

    const first = renderHook(() => useUserProfiles());
    const second = renderHook(() => useUserProfiles());
    await waitFor(() => expect(first.result.current.loading).toBe(false));
    await waitFor(() => expect(second.result.current.loading).toBe(false));

    let staleRefresh!: ReturnType<typeof first.result.current.refresh>;
    await act(async () => {
      staleRefresh = first.result.current.refresh({ force: true });
      await staleRefreshStarted.promise;
    });

    invalidateUserProfileCache();
    await act(async () => {
      await second.result.current.refresh({ force: true });
    });
    expect(getCount).toBe(3);
    expect(first.result.current.profiles[0]?.username).toBe("Latest profile");

    releaseStaleRefresh.resolve();
    await act(async () => {
      await staleRefresh;
    });

    expect(first.result.current.error).toBeNull();
    expect(second.result.current.error).toBeNull();
    expect(first.result.current.profiles[0]?.username).toBe("Latest profile");
    expect(second.result.current.profiles[0]?.username).toBe("Latest profile");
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

  it("supersedes a refresh when the hook unmounts before the response arrives", async () => {
    const responseGate = createDeferred<void>();
    const requestStarted = createDeferred<void>();
    server.use(
      http.get("/api/v1/user-profiles", async () => {
        requestStarted.resolve();
        await responseGate.promise;
        return HttpResponse.json([buildProfile("Late profile")]);
      }),
    );

    const { result, unmount } = renderHook(() => useUserProfiles());
    await requestStarted.promise;

    let refreshPromise!: ReturnType<typeof result.current.refresh>;
    act(() => {
      refreshPromise = result.current.refresh({ force: true });
    });
    unmount();

    await act(async () => {
      responseGate.resolve();
      await refreshPromise;
    });

    await expect(refreshPromise).resolves.toBe("superseded");
  });

});
