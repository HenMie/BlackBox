import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { useCharacters, invalidateCharacterCache } from "@/hooks/use-characters";
import { clearTokens, setTokens } from "@/lib/auth";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { server } from "../../mocks/server";

function createDeferred() {
  let resolve!: () => void;
  const promise = new Promise<void>((promiseResolve) => {
    resolve = promiseResolve;
  });
  return { promise, resolve };
}

describe("useCharacters", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidateCharacterCache();
  });

  afterEach(() => {
    invalidateCharacterCache();
  });

  it("fetches characters on mount", async () => {
    const { result } = renderHook(() => useCharacters());

    // Initially loading
    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.characters).toHaveLength(1);
    expect(result.current.characters[0].name).toBe("Test Character");
    expect(result.current.error).toBeNull();
  });

  it("starts with loading true and transitions to false", async () => {
    const { result } = renderHook(() => useCharacters());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });
  });

  it("returns character data matching mock shape", async () => {
    const { result } = renderHook(() => useCharacters());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    const char = result.current.characters[0];
    expect(char.id).toBe("00000000-0000-0000-0000-000000000002");
    expect(char.is_default).toBe(false);
    expect(char.memory_recall_enabled).toBe(true);
    expect(char.memory_recall_visible_in_chat).toBe(true);
    expect(char.memory_write_visible_in_chat).toBe(true);
  });

  it("refresh reloads characters", async () => {
    const { result } = renderHook(() => useCharacters());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // Call refresh
    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.characters).toHaveLength(1);
  });

  it("keeps the concrete API error when initial load fails", async () => {
    server.use(
      http.get("/api/v1/characters", () =>
        HttpResponse.json(
          { detail: "character index offline" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useCharacters());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.characters).toEqual([]);
    expect(result.current.error).toBe("character index offline");
  });

  it("keeps existing characters visible when refresh fails", async () => {
    const { result } = renderHook(() => useCharacters());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    server.use(
      http.get("/api/v1/characters", () =>
        HttpResponse.json(
          { detail: "character refresh unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.characters[0]?.name).toBe("Test Character");
    expect(result.current.error).toBe("character refresh unavailable");
  });

  it("does not let an older refresh overwrite a newer result", async () => {
    const { result } = renderHook(() => useCharacters());
    await waitFor(() => expect(result.current.loading).toBe(false));

    const olderResponse = createDeferred();
    const newerResponse = createDeferred();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/characters", async () => {
        requestCount += 1;
        const isOlderRequest = requestCount === 1;
        await (isOlderRequest ? olderResponse.promise : newerResponse.promise);
        return HttpResponse.json([
          {
            id: isOlderRequest ? "older-character" : "newer-character",
            name: isOlderRequest ? "Older" : "Newer",
          },
        ]);
      }),
    );

    let olderRefresh!: ReturnType<typeof result.current.refresh>;
    let newerRefresh!: ReturnType<typeof result.current.refresh>;
    act(() => {
      olderRefresh = result.current.refresh();
      newerRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      newerResponse.resolve();
      await newerRefresh;
    });
    expect(result.current.characters[0]?.id).toBe("newer-character");

    await act(async () => {
      olderResponse.resolve();
      await olderRefresh;
    });
    expect(result.current.characters[0]?.id).toBe("newer-character");
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("ignores an older failure while a newer refresh is pending", async () => {
    const { result } = renderHook(() => useCharacters());
    await waitFor(() => expect(result.current.loading).toBe(false));

    const olderResponse = createDeferred();
    const newerResponse = createDeferred();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/characters", async () => {
        requestCount += 1;
        const isOlderRequest = requestCount === 1;
        await (isOlderRequest ? olderResponse.promise : newerResponse.promise);
        if (isOlderRequest) {
          return HttpResponse.json(
            { detail: "older refresh failed" },
            { status: 503 },
          );
        }
        return HttpResponse.json([
          {
            id: "newer-character",
            name: "Newer",
          },
        ]);
      }),
    );

    let olderRefresh!: ReturnType<typeof result.current.refresh>;
    let newerRefresh!: ReturnType<typeof result.current.refresh>;
    act(() => {
      olderRefresh = result.current.refresh();
      newerRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      olderResponse.resolve();
      await olderRefresh;
    });
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBeNull();

    await act(async () => {
      newerResponse.resolve();
      await newerRefresh;
    });
    expect(result.current.characters[0]?.id).toBe("newer-character");
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("clears characters on logout and ignores the previous account response", async () => {
    let releaseResponse!: () => void;
    const responseGate = new Promise<void>((resolve) => {
      releaseResponse = resolve;
    });
    const requestStarted = vi.fn();
    server.use(
      http.get("/api/v1/characters", async () => {
        requestStarted();
        await responseGate;
        return HttpResponse.json([
          {
            id: "previous-account-character",
            name: "Previous account",
          },
        ]);
      }),
    );

    const { result } = renderHook(() => useCharacters(), {
      wrapper: SessionResetBoundary,
    });
    await waitFor(() => expect(requestStarted).toHaveBeenCalledTimes(1));

    act(() => clearTokens());

    expect(result.current.characters).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();

    await act(async () => {
      releaseResponse();
      await responseGate;
    });

    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.characters).toEqual([]);
    expect(result.current.error).toBeNull();
  });

  it("clears old characters and reloads them when the account changes", async () => {
    let account = "account-a";
    const requestCount = vi.fn();
    server.use(
      http.get("/api/v1/characters", () => {
        requestCount();
        return HttpResponse.json([
          {
            id: `${account}-character`,
            name: account,
          },
        ]);
      }),
    );

    const { result } = renderHook(() => ({
      primary: useCharacters(),
      peer: useCharacters(),
    }), {
      wrapper: SessionResetBoundary,
    });
    await waitFor(() => {
      expect(result.current.primary.characters[0]?.id).toBe("account-a-character");
      expect(result.current.peer.characters[0]?.id).toBe("account-a-character");
    });

    account = "account-b";
    act(() => setTokens("account-b-access", "account-b-refresh"));

    expect(result.current.primary.characters).toEqual([]);
    expect(result.current.peer.characters).toEqual([]);
    expect(result.current.primary.loading).toBe(true);
    expect(result.current.peer.loading).toBe(true);
    await waitFor(() => {
      expect(result.current.primary.characters[0]?.id).toBe("account-b-character");
      expect(result.current.peer.characters[0]?.id).toBe("account-b-character");
    });
    expect(requestCount).toHaveBeenCalledTimes(2);
    expect(result.current.primary.loading).toBe(false);
    expect(result.current.peer.loading).toBe(false);
    expect(result.current.primary.error).toBeNull();
    expect(result.current.peer.error).toBeNull();
  });
});
