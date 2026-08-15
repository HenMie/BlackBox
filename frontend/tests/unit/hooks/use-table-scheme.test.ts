import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import {
  createTableScheme,
  deleteTableScheme,
  duplicateTableScheme,
  invalidateTableSchemeCache,
  updateTableScheme,
  useTableSchemes,
} from "@/hooks/use-table-scheme";
import { runSessionResets } from "@/lib/session-reset";
import { server } from "../../mocks/server";

describe("useTableSchemes", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidateTableSchemeCache();
  });

  afterEach(() => {
    invalidateTableSchemeCache();
  });

  it("fetches schemes on mount", async () => {
    const { result } = renderHook(() => useTableSchemes());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.error).toBeNull();
    expect(result.current.schemes).toHaveLength(1);
    expect(result.current.schemes[0].id).toBe("table-scheme-1");
  });

  it("deduplicates concurrent initial table scheme requests", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");

    const first = renderHook(() => useTableSchemes());
    const second = renderHook(() => useTableSchemes());

    await waitFor(() => expect(first.result.current.loading).toBe(false));
    await waitFor(() => expect(second.result.current.loading).toBe(false));

    const schemeCalls = fetchSpy.mock.calls.filter(([url]) =>
      typeof url === "string" && url.includes("/v1/memory/table-schemes")
    );
    expect(schemeCalls).toHaveLength(1);
  });

  it("publishes refreshed table schemes to mounted peer consumers", async () => {
    const first = renderHook(() => useTableSchemes());
    const peer = renderHook(() => useTableSchemes());

    await waitFor(() => expect(first.result.current.loading).toBe(false));
    await waitFor(() => expect(peer.result.current.loading).toBe(false));

    server.use(
      http.get("/api/v1/memory/table-schemes", () =>
        HttpResponse.json([tableScheme("updated-for-all-consumers")]),
      ),
    );

    await act(async () => {
      await first.result.current.refresh({ force: true });
    });

    expect(first.result.current.schemes[0]?.id).toBe("updated-for-all-consumers");
    expect(peer.result.current.schemes[0]?.id).toBe("updated-for-all-consumers");
  });

  it("publishes successful table scheme mutations without refetching the catalog", async () => {
    const first = renderHook(() => useTableSchemes());
    const peer = renderHook(() => useTableSchemes());
    await waitFor(() => expect(first.result.current.loading).toBe(false));
    await waitFor(() => expect(peer.result.current.loading).toBe(false));

    const createdScheme = {
      ...tableScheme("created-scheme"),
      name: "Created Scheme",
    };
    const updatedScheme = {
      ...createdScheme,
      name: "Updated Scheme",
    };
    const duplicatedScheme = {
      ...tableScheme("duplicated-scheme"),
      name: "Duplicated Scheme",
    };
    server.use(
      http.post("/api/v1/memory/table-schemes", () =>
        HttpResponse.json(createdScheme, { status: 201 }),
      ),
      http.patch("/api/v1/memory/table-schemes/:schemeId", () =>
        HttpResponse.json(updatedScheme),
      ),
      http.post("/api/v1/memory/table-schemes/:schemeId/duplicate", () =>
        HttpResponse.json(duplicatedScheme, { status: 201 }),
      ),
      http.delete("/api/v1/memory/table-schemes/:schemeId", () =>
        new HttpResponse(null, { status: 204 }),
      ),
    );
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    fetchSpy.mockClear();

    await act(async () => {
      await createTableScheme({ name: createdScheme.name });
    });
    expect(first.result.current.schemes.some((scheme) => scheme.id === createdScheme.id)).toBe(true);
    expect(peer.result.current.schemes.some((scheme) => scheme.id === createdScheme.id)).toBe(true);

    await act(async () => {
      await updateTableScheme(createdScheme.id, { name: updatedScheme.name });
    });
    expect(first.result.current.schemes.find((scheme) => scheme.id === createdScheme.id)?.name)
      .toBe(updatedScheme.name);
    expect(peer.result.current.schemes.find((scheme) => scheme.id === createdScheme.id)?.name)
      .toBe(updatedScheme.name);

    await act(async () => {
      await duplicateTableScheme("table-scheme-1");
    });
    expect(first.result.current.schemes.some((scheme) => scheme.id === duplicatedScheme.id)).toBe(true);
    expect(peer.result.current.schemes.some((scheme) => scheme.id === duplicatedScheme.id)).toBe(true);

    await act(async () => {
      await deleteTableScheme(createdScheme.id);
    });
    expect(first.result.current.schemes.some((scheme) => scheme.id === createdScheme.id)).toBe(false);
    expect(peer.result.current.schemes.some((scheme) => scheme.id === createdScheme.id)).toBe(false);

    const catalogReads = fetchSpy.mock.calls.filter(([url, init]) =>
      typeof url === "string" &&
      url.includes("/v1/memory/table-schemes") &&
      (!init?.method || init.method === "GET")
    );
    expect(catalogReads).toHaveLength(0);
  });

  it("keeps the loaded table scheme cache when a mutation fails", async () => {
    const view = renderHook(() => useTableSchemes());
    await waitFor(() => expect(view.result.current.loading).toBe(false));
    server.use(
      http.post("/api/v1/memory/table-schemes", () =>
        HttpResponse.json({ detail: "table scheme create denied" }, { status: 409 }),
      ),
    );
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    fetchSpy.mockClear();

    await expect(createTableScheme({ name: "Rejected" })).rejects.toThrow(
      "table scheme create denied",
    );

    const peer = renderHook(() => useTableSchemes());
    await waitFor(() => expect(peer.result.current.loading).toBe(false));
    expect(peer.result.current.schemes[0]?.id).toBe("table-scheme-1");
    const catalogReads = fetchSpy.mock.calls.filter(([url, init]) =>
      typeof url === "string" &&
      url.includes("/v1/memory/table-schemes") &&
      (!init?.method || init.method === "GET")
    );
    expect(catalogReads).toHaveLength(0);
  });

  it("waits to fetch table schemes until the consumer is enabled", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    fetchSpy.mockClear();
    const view = renderHook(
      ({ enabled }: { enabled: boolean }) => useTableSchemes({ enabled }),
      { initialProps: { enabled: false } },
    );

    expect(view.result.current.loading).toBe(false);
    expect(
      fetchSpy.mock.calls.filter(([url]) =>
        typeof url === "string" && url.includes("/v1/memory/table-schemes")
      ),
    ).toHaveLength(0);

    view.rerender({ enabled: true });

    await waitFor(() => expect(view.result.current.loading).toBe(false));
    expect(view.result.current.schemes).toHaveLength(1);
    expect(
      fetchSpy.mock.calls.filter(([url]) =>
        typeof url === "string" && url.includes("/v1/memory/table-schemes")
      ),
    ).toHaveLength(1);
  });

  it("isolates in-flight table scheme requests across sessions", async () => {
    const previousSession = renderHook(() => useTableSchemes());
    await waitFor(() => expect(previousSession.result.current.loading).toBe(false));

    let releasePreviousRequest!: () => void;
    let releaseCurrentRequest!: () => void;
    const previousRequestGate = new Promise<void>((resolve) => {
      releasePreviousRequest = resolve;
    });
    const currentRequestGate = new Promise<void>((resolve) => {
      releaseCurrentRequest = resolve;
    });
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/table-schemes", async () => {
        requestCount += 1;
        const isPreviousRequest = requestCount === 1;
        await (isPreviousRequest ? previousRequestGate : currentRequestGate);
        return HttpResponse.json([
          tableScheme(isPreviousRequest ? "previous-account" : "current-account"),
        ]);
      }),
    );

    let previousRefresh!: Promise<unknown>;
    act(() => {
      previousRefresh = previousSession.result.current.refresh({ force: true });
    });
    await waitFor(() => expect(requestCount).toBe(1));

    act(() => runSessionResets());
    expect(previousSession.result.current.schemes).toEqual([]);
    expect(previousSession.result.current.loading).toBe(true);
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      releasePreviousRequest();
      await previousRefresh;
    });
    expect(previousSession.result.current.schemes).toEqual([]);

    const currentSessionPeer = renderHook(() => useTableSchemes());
    await act(async () => {
      await Promise.resolve();
    });
    expect(requestCount).toBe(2);

    await act(async () => {
      releaseCurrentRequest();
      await currentRequestGate;
    });

    await waitFor(() => {
      expect(previousSession.result.current.schemes[0]?.id).toBe("current-account");
      expect(currentSessionPeer.result.current.schemes[0]?.id).toBe("current-account");
      expect(previousSession.result.current.loading).toBe(false);
      expect(currentSessionPeer.result.current.loading).toBe(false);
    });
  });

  it("does not publish a completed mutation into a newer session", async () => {
    const previousSession = renderHook(() => useTableSchemes());
    await waitFor(() => expect(previousSession.result.current.loading).toBe(false));

    const previousMutation = createDeferred<void>();
    let mutationStarted = false;
    server.use(
      http.post("/api/v1/memory/table-schemes", async () => {
        mutationStarted = true;
        await previousMutation.promise;
        return HttpResponse.json(tableScheme("previous-account-write"), { status: 201 });
      }),
      http.get("/api/v1/memory/table-schemes", () =>
        HttpResponse.json([tableScheme("current-account")]),
      ),
    );

    let createPromise!: ReturnType<typeof createTableScheme>;
    act(() => {
      createPromise = createTableScheme({ name: "Previous account write" });
    });
    await waitFor(() => expect(mutationStarted).toBe(true));

    act(() => runSessionResets());
    await waitFor(() => {
      expect(previousSession.result.current.schemes[0]?.id).toBe("current-account");
    });

    let completedMutation!: Awaited<ReturnType<typeof createTableScheme>>;
    await act(async () => {
      previousMutation.resolve();
      completedMutation = await createPromise;
    });

    expect(completedMutation.id).toBe("previous-account-write");
    expect(previousSession.result.current.schemes[0]?.id).toBe("current-account");
    expect(
      previousSession.result.current.schemes.some(
        (scheme) => scheme.id === "previous-account-write",
      ),
    ).toBe(false);

    const currentSessionPeer = renderHook(() => useTableSchemes());
    await waitFor(() => {
      expect(currentSessionPeer.result.current.schemes[0]?.id).toBe("current-account");
    });
  });

  it("clears mounted table schemes without reloading after logout", async () => {
    const view = renderHook(() => useTableSchemes());
    await waitFor(() => expect(view.result.current.schemes).toHaveLength(1));

    localStorage.removeItem("blackbox_access_token");
    act(() => runSessionResets());

    expect(view.result.current.schemes).toEqual([]);
    expect(view.result.current.loading).toBe(false);
    expect(view.result.current.error).toBeNull();
  });

  it("lets a forced refresh supersede an older request in the same session", async () => {
    const view = renderHook(() => useTableSchemes());
    await waitFor(() => expect(view.result.current.loading).toBe(false));

    const previousResponse = createDeferred<void>();
    const currentResponse = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/table-schemes", async () => {
        requestCount += 1;
        const isPreviousRequest = requestCount === 1;
        await (isPreviousRequest ? previousResponse.promise : currentResponse.promise);
        return HttpResponse.json([
          tableScheme(isPreviousRequest ? "before-write" : "after-write"),
        ]);
      }),
    );

    let previousRefresh!: Promise<unknown>;
    act(() => {
      previousRefresh = view.result.current.refresh({ force: true });
    });
    await waitFor(() => expect(requestCount).toBe(1));

    let currentRefresh!: Promise<unknown>;
    act(() => {
      currentRefresh = view.result.current.refresh({ force: true });
    });
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      currentResponse.resolve();
      await currentRefresh;
    });
    expect(view.result.current.schemes[0]?.id).toBe("after-write");

    await act(async () => {
      previousResponse.resolve();
      await previousRefresh;
    });
    expect(view.result.current.schemes[0]?.id).toBe("after-write");

    const cachePeer = renderHook(() => useTableSchemes());
    await waitFor(() => {
      expect(cachePeer.result.current.schemes[0]?.id).toBe("after-write");
    });
    expect(requestCount).toBe(2);
  });

  it("keeps the concrete API error when table scheme loading fails", async () => {
    server.use(
      http.get("/api/v1/memory/table-schemes", () =>
        HttpResponse.json(
          { detail: "table scheme store offline" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useTableSchemes());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.schemes).toEqual([]);
    expect(result.current.error).toBe("table scheme store offline");
  });

  it("keeps existing table schemes visible when refresh fails", async () => {
    const { result } = renderHook(() => useTableSchemes());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    server.use(
      http.get("/api/v1/memory/table-schemes", () =>
        HttpResponse.json(
          { detail: "table schemes temporarily unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.schemes[0]?.id).toBe("table-scheme-1");
    expect(result.current.error).toBe("table schemes temporarily unavailable");
  });

  it("keeps a refresh error visible while retrying and clears it after success", async () => {
    const { result } = renderHook(() => useTableSchemes());
    await waitFor(() => expect(result.current.loading).toBe(false));

    server.use(
      http.get("/api/v1/memory/table-schemes", () =>
        HttpResponse.json(
          { detail: "table schemes temporarily unavailable" },
          { status: 503 },
        ),
      ),
    );
    await act(async () => {
      await result.current.refresh({ force: true });
    });
    expect(result.current.error).toBe("table schemes temporarily unavailable");

    const retryResponse = createDeferred<void>();
    server.use(
      http.get("/api/v1/memory/table-schemes", async () => {
        await retryResponse.promise;
        return HttpResponse.json([tableScheme("recovered")]);
      }),
    );
    let retryPromise!: Promise<unknown>;
    act(() => {
      retryPromise = result.current.refresh({ force: true });
    });

    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBe("table schemes temporarily unavailable");

    await act(async () => {
      retryResponse.resolve();
      await retryPromise;
    });

    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
    expect(result.current.schemes[0]?.id).toBe("recovered");
  });
});

function tableScheme(id: string) {
  return {
    id,
    user_id: id,
    name: id,
    description: null,
    is_system: false,
    tables: {},
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((next) => {
    resolve = next;
  });
  return { promise, resolve };
}
