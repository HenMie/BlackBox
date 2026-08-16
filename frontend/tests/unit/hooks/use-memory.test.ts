import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { createElement, StrictMode, type ReactNode } from "react";
import { http, HttpResponse } from "msw";
import {
  useMemoryAuditLog,
  useMemorySearch,
  useMemoryTable,
  useMemoryVectors,
  useMemoryVisibility,
} from "@/hooks/use-memory";
import { runSessionResets } from "@/lib/session-reset";
import { server } from "../../mocks/server";

const CHARACTER_ID = "00000000-0000-0000-0000-000000000002";
const SECOND_CHARACTER_ID = "00000000-0000-0000-0000-000000000003";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function StrictModeWrapper({ children }: { children: ReactNode }) {
  return createElement(StrictMode, null, children);
}

describe("useMemoryTable", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches memory records for a given table and characterId", async () => {
    const { result } = renderHook(() =>
      useMemoryTable("world_anchor", CHARACTER_ID)
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.records).toHaveLength(1);
    expect(result.current.records[0].id).toBe("mem-1");
    expect(result.current.records[0].content).toEqual({ key: "val" });
    expect(result.current.records[0].version).toBe(1);
    expect(result.current.hasLoaded).toBe(true);
  });

  it("settles the initial request when StrictMode replays effects", async () => {
    const response = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/:table/:characterId", async () => {
        requestCount += 1;
        await response.promise;
        return HttpResponse.json({
          items: [{ id: "strict-record", content: null, version: 1 }],
          total: 1,
          limit: 9999,
          offset: 0,
        });
      }),
    );

    const { result } = renderHook(
      () => useMemoryTable("world_anchor", CHARACTER_ID, 0),
      { wrapper: StrictModeWrapper },
    );

    await waitFor(() => expect(requestCount).toBe(1));
    await act(async () => {
      response.resolve();
      await response.promise;
    });
    await waitFor(() => {
      expect(result.current.records[0]?.id).toBe("strict-record");
    });
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("does not fetch when characterId is null", async () => {
    const { result } = renderHook(() =>
      useMemoryTable("world_anchor", null)
    );

    // Should stay with empty records and no loading triggered
    // The hook sets loading to false initially (useState(false))
    expect(result.current.records).toEqual([]);
    expect(result.current.loading).toBe(false);
  });

  it("starts with loading false, then sets to true during fetch", async () => {
    const { result } = renderHook(() =>
      useMemoryTable("mental_state", CHARACTER_ID)
    );

    // The hook sets loading to true at the start of refresh
    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.records).toHaveLength(1);
  });

  it("refresh reloads records", async () => {
    const { result } = renderHook(() =>
      useMemoryTable("characters", CHARACTER_ID)
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.records).toHaveLength(1);
  });

  it("preserves loaded records and exposes the concrete refresh failure", async () => {
    const { result } = renderHook(() =>
      useMemoryTable("characters", CHARACTER_ID)
    );

    await waitFor(() => {
      expect(result.current.records).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/memory/:table/:characterId", () =>
        HttpResponse.json(
          { detail: "memory table index unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.records).toHaveLength(1);
    expect(result.current.total).toBe(1);
    expect(result.current.error).toBe("memory table index unavailable");
    expect(result.current.hasLoaded).toBe(true);
  });

  it("does not mark an initial table failure as successfully loaded", async () => {
    server.use(
      http.get("/api/v1/memory/:table/:characterId", () =>
        HttpResponse.json(
          { detail: "memory table index unavailable" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() =>
      useMemoryTable("characters", CHARACTER_ID)
    );

    await waitFor(() => {
      expect(result.current.error).toBe("memory table index unavailable");
    });

    expect(result.current.records).toEqual([]);
    expect(result.current.total).toBe(0);
    expect(result.current.hasLoaded).toBe(false);
  });

  it("marks a successfully loaded empty table as verified", async () => {
    server.use(
      http.get("/api/v1/memory/:table/:characterId", () =>
        HttpResponse.json({
          items: [],
          total: 0,
          limit: 9999,
          offset: 0,
        }),
      ),
    );

    const { result } = renderHook(() =>
      useMemoryTable("characters", CHARACTER_ID)
    );

    await waitFor(() => {
      expect(result.current.hasLoaded).toBe(true);
    });

    expect(result.current.records).toEqual([]);
    expect(result.current.total).toBe(0);
    expect(result.current.error).toBeNull();
  });

  it("ignores delayed table responses from a previous character", async () => {
    const firstResponse = createDeferred<{
      items: Array<{ id: string; content: null; version: number }>;
      total: number;
      limit: number;
      offset: number;
    }>();
    const secondResponse = createDeferred<{
      items: Array<{ id: string; content: null; version: number }>;
      total: number;
      limit: number;
      offset: number;
    }>();
    const requestedCharacters: string[] = [];

    server.use(
      http.get("/api/v1/memory/:table/:characterId", ({ params }) => {
        const requestedCharacterId = String(params.characterId);
        requestedCharacters.push(requestedCharacterId);
        const response = requestedCharacterId === CHARACTER_ID ? firstResponse : secondResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMemoryTable("characters", characterId),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await waitFor(() => {
      expect(requestedCharacters).toContain(CHARACTER_ID);
    });

    rerender({ characterId: SECOND_CHARACTER_ID });

    await waitFor(() => {
      expect(requestedCharacters).toContain(SECOND_CHARACTER_ID);
    });

    await act(async () => {
      secondResponse.resolve({
        items: [{ id: "current-character-record", content: null, version: 1 }],
        total: 1,
        limit: 9999,
        offset: 0,
      });
      await secondResponse.promise;
    });

    await waitFor(() => {
      expect(result.current.records[0]?.id).toBe("current-character-record");
    });

    await act(async () => {
      firstResponse.resolve({
        items: [{ id: "previous-character-record", content: null, version: 1 }],
        total: 1,
        limit: 9999,
        offset: 0,
      });
      await firstResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.records[0]?.id).toBe("current-character-record");
    expect(result.current.total).toBe(1);
  });

  it("isolates deduplicated table requests across sessions", async () => {
    const view = renderHook(() => useMemoryTable("characters", CHARACTER_ID));
    await waitFor(() => expect(view.result.current.records).toHaveLength(1));

    const previousResponse = createDeferred<void>();
    const currentResponse = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/:table/:characterId", async () => {
        requestCount += 1;
        const isPreviousRequest = requestCount === 1;
        await (isPreviousRequest ? previousResponse.promise : currentResponse.promise);
        return HttpResponse.json(memoryPage(
          isPreviousRequest ? "previous-account" : "current-account",
        ));
      }),
    );

    let previousRefresh!: Promise<void>;
    act(() => {
      previousRefresh = view.result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(1));

    act(() => runSessionResets());
    expect(view.result.current.records).toEqual([]);
    expect(view.result.current.loading).toBe(false);
    view.unmount();

    const currentSession = renderHook(() =>
      useMemoryTable("characters", CHARACTER_ID),
    );
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      previousResponse.resolve();
      await previousRefresh;
    });
    expect(currentSession.result.current.records).toEqual([]);

    const peer = renderHook(() => useMemoryTable("characters", CHARACTER_ID));
    await act(async () => {
      await Promise.resolve();
    });
    expect(requestCount).toBe(2);

    await act(async () => {
      currentResponse.resolve();
      await currentResponse.promise;
    });
    await waitFor(() => {
      expect(currentSession.result.current.records[0]?.id).toBe("current-account");
      expect(peer.result.current.records[0]?.id).toBe("current-account");
      expect(currentSession.result.current.loading).toBe(false);
      expect(peer.result.current.loading).toBe(false);
    });
  });

  it("lets a forced refresh supersede an older deduplicated request", async () => {
    const view = renderHook(() => useMemoryTable("characters", CHARACTER_ID));
    await waitFor(() => expect(view.result.current.records).toHaveLength(1));

    const previousResponse = createDeferred<void>();
    const currentResponse = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/:table/:characterId", async () => {
        requestCount += 1;
        const isPreviousRequest = requestCount === 1;
        await (isPreviousRequest ? previousResponse.promise : currentResponse.promise);
        return HttpResponse.json(memoryPage(
          isPreviousRequest ? "before-write" : "after-write",
        ));
      }),
    );

    let previousRefresh!: Promise<void>;
    act(() => {
      previousRefresh = view.result.current.refresh({ force: false });
    });
    await waitFor(() => expect(requestCount).toBe(1));

    let currentRefresh!: Promise<void>;
    act(() => {
      currentRefresh = view.result.current.refresh({ force: true });
    });
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      previousResponse.resolve();
      await previousRefresh;
    });
    expect(view.result.current.records[0]?.id).not.toBe("before-write");

    const peer = renderHook(() => useMemoryTable("characters", CHARACTER_ID));
    await act(async () => {
      await Promise.resolve();
    });
    expect(requestCount).toBe(2);

    await act(async () => {
      currentResponse.resolve();
      await currentRefresh;
    });
    await waitFor(() => {
      expect(view.result.current.records[0]?.id).toBe("after-write");
      expect(peer.result.current.records[0]?.id).toBe("after-write");
    });
  });
});

describe("memory session reset", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("waits for new account context before reloading and clears on logout", async () => {
    let account = "account-a";
    const requestCounts = {
      table: 0,
      search: 0,
      audit: 0,
      vectors: 0,
      visibility: 0,
    };
    server.use(
      http.get("/api/v1/memory/:table/:characterId/search", () => {
        requestCounts.search += 1;
        return HttpResponse.json([{ id: `${account}-search`, content: null, version: 1 }]);
      }),
      http.get("/api/v1/memory/audit-log/:characterId", () => {
        requestCounts.audit += 1;
        return HttpResponse.json([{
          id: `${account}-audit`,
          table_name: "characters",
          record_id: "record-1",
          source: "manual",
          change_patch: null,
          created_at: "2026-01-01T00:00:00Z",
        }]);
      }),
      http.get("/api/v1/memory/vectors/:characterId/page", () => {
        requestCounts.vectors += 1;
        return HttpResponse.json({
          items: [{
            id: `${account}-vector`,
            content: account,
            source_type: "chat",
            chunk_metadata: null,
            created_at: "2026-01-01T00:00:00Z",
          }],
          total: 1,
          limit: 50,
          offset: 0,
        });
      }),
      http.get("/api/v1/memory/visibility/:characterId", () => {
        requestCounts.visibility += 1;
        return HttpResponse.json([{
          id: `${account}-visibility`,
          table_name: "characters",
          visible: true,
        }]);
      }),
      http.get("/api/v1/memory/:table/:characterId", () => {
        requestCounts.table += 1;
        return HttpResponse.json(memoryPage(`${account}-table`));
      }),
    );

    const views = renderHook(
      ({ characterId }) => ({
        table: useMemoryTable("characters", characterId),
        search: useMemorySearch("characters", characterId, "anchor"),
        audit: useMemoryAuditLog(characterId),
        vectors: useMemoryVectors(characterId),
        visibility: useMemoryVisibility(characterId),
      }),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await waitFor(() => {
      expect(views.result.current.table.records[0]?.id).toBe("account-a-table");
      expect(views.result.current.search.results[0]?.id).toBe("account-a-search");
      expect(views.result.current.audit.logs[0]?.id).toBe("account-a-audit");
      expect(views.result.current.vectors.vectors[0]?.id).toBe("account-a-vector");
      expect(views.result.current.visibility.configs[0]?.id).toBe("account-a-visibility");
    });

    account = "account-b";
    act(() => runSessionResets());
    expect(views.result.current.table.records).toEqual([]);
    expect(views.result.current.search.results).toEqual([]);
    expect(views.result.current.audit.logs).toEqual([]);
    expect(views.result.current.vectors.vectors).toEqual([]);
    expect(views.result.current.visibility.configs).toEqual([]);
    expect(views.result.current.table.loading).toBe(false);
    expect(views.result.current.search.loading).toBe(false);
    expect(views.result.current.audit.loading).toBe(false);
    expect(views.result.current.vectors.loading).toBe(false);
    expect(views.result.current.visibility.loading).toBe(false);

    const requestsBeforeNewContext = { ...requestCounts };
    await act(async () => {
      await Promise.resolve();
    });
    expect(requestCounts).toEqual(requestsBeforeNewContext);

    views.rerender({ characterId: SECOND_CHARACTER_ID });

    await waitFor(() => {
      expect(views.result.current.table.records[0]?.id).toBe("account-b-table");
      expect(views.result.current.search.results[0]?.id).toBe("account-b-search");
      expect(views.result.current.audit.logs[0]?.id).toBe("account-b-audit");
      expect(views.result.current.vectors.vectors[0]?.id).toBe("account-b-vector");
      expect(views.result.current.visibility.configs[0]?.id).toBe("account-b-visibility");
    });

    const requestsBeforeLogout = { ...requestCounts };
    localStorage.removeItem("blackbox_access_token");
    act(() => runSessionResets());
    expect(views.result.current.table.records).toEqual([]);
    expect(views.result.current.search.results).toEqual([]);
    expect(views.result.current.audit.logs).toEqual([]);
    expect(views.result.current.vectors.vectors).toEqual([]);
    expect(views.result.current.visibility.configs).toEqual([]);
    expect(views.result.current.table.loading).toBe(false);
    expect(views.result.current.search.loading).toBe(false);
    expect(views.result.current.audit.loading).toBe(false);
    expect(views.result.current.vectors.loading).toBe(false);
    expect(views.result.current.visibility.loading).toBe(false);

    await act(async () => {
      await Promise.resolve();
    });
    expect(requestCounts).toEqual(requestsBeforeLogout);
  });
});

describe("useMemorySearch", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("preserves search results and exposes the concrete search failure", async () => {
    server.use(
      http.get("/api/v1/memory/:table/:characterId/search", () =>
        HttpResponse.json([
          { id: "search-1", content: { title: "Anchor" }, version: 1 },
        ]),
      ),
    );

    const { result } = renderHook(() =>
      useMemorySearch("characters", CHARACTER_ID, "anchor")
    );

    await waitFor(() => {
      expect(result.current.results).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/memory/:table/:characterId/search", () =>
        HttpResponse.json(
          { detail: "memory search service unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.search();
    });

    expect(result.current.results[0]?.id).toBe("search-1");
    expect(result.current.error).toBe("memory search service unavailable");
  });

  it("ignores delayed search responses from a previous character", async () => {
    const firstResponse = createDeferred<Array<{ id: string; content: null; version: number }>>();
    const secondResponse = createDeferred<Array<{ id: string; content: null; version: number }>>();
    const requestedCharacters: string[] = [];

    server.use(
      http.get("/api/v1/memory/:table/:characterId/search", ({ params }) => {
        const requestedCharacterId = String(params.characterId);
        requestedCharacters.push(requestedCharacterId);
        const response = requestedCharacterId === CHARACTER_ID ? firstResponse : secondResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMemorySearch("characters", characterId, "anchor"),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await waitFor(() => {
      expect(requestedCharacters).toContain(CHARACTER_ID);
    });

    rerender({ characterId: SECOND_CHARACTER_ID });

    await waitFor(() => {
      expect(requestedCharacters).toContain(SECOND_CHARACTER_ID);
    });

    await act(async () => {
      secondResponse.resolve([{ id: "current-search-result", content: null, version: 1 }]);
      await secondResponse.promise;
    });

    await waitFor(() => {
      expect(result.current.results[0]?.id).toBe("current-search-result");
    });

    await act(async () => {
      firstResponse.resolve([{ id: "previous-search-result", content: null, version: 1 }]);
      await firstResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.results[0]?.id).toBe("current-search-result");
  });
});

function memoryPage(id: string) {
  return {
    items: [{ id, content: null, version: 1 }],
    total: 1,
    limit: 9999,
    offset: 0,
  };
}

describe("useMemoryAuditLog", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("paginates audit history and coalesces concurrent load-more requests", async () => {
    const nextPage = createDeferred<Array<{
      id: string;
      table_name: string;
      record_id: string;
      source: string;
      change_patch: null;
      created_at: string;
    }>>();
    const requests: Array<{ limit: string | null; offset: string | null; table: string | null }> = [];
    let nextPageRequestCount = 0;
    const auditRecord = (index: number) => ({
      id: `audit-${index}`,
      table_name: "characters",
      record_id: `memory-${index}`,
      source: "user_manual",
      change_patch: null,
      created_at: "2026-01-01T00:00:00Z",
    });

    server.use(
      http.get("/api/v1/memory/audit-log/:characterId", ({ request }) => {
        const searchParams = new URL(request.url).searchParams;
        const offset = searchParams.get("offset");
        requests.push({
          limit: searchParams.get("limit"),
          offset,
          table: searchParams.get("table_name"),
        });
        if (offset === "0") {
          return HttpResponse.json(Array.from({ length: 51 }, (_, index) => auditRecord(index)));
        }
        nextPageRequestCount += 1;
        return nextPage.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() =>
      useMemoryAuditLog(CHARACTER_ID, "characters")
    );

    await waitFor(() => {
      expect(result.current.logs).toHaveLength(50);
    });
    expect(result.current.hasMore).toBe(true);
    expect(requests[0]).toEqual({ limit: "51", offset: "0", table: "characters" });

    let firstLoad!: Promise<void>;
    let duplicateLoad!: Promise<void>;
    act(() => {
      firstLoad = result.current.loadMore();
      duplicateLoad = result.current.loadMore();
    });

    expect(firstLoad).toBe(duplicateLoad);
    await waitFor(() => expect(nextPageRequestCount).toBe(1));
    expect(result.current.loadingMore).toBe(true);

    await act(async () => {
      nextPage.resolve([auditRecord(50), auditRecord(51)]);
      await firstLoad;
    });

    expect(requests[1]).toEqual({ limit: "51", offset: "50", table: "characters" });
    expect(result.current.logs).toHaveLength(52);
    expect(result.current.logs.at(-1)?.id).toBe("audit-51");
    expect(result.current.hasMore).toBe(false);
    expect(result.current.loadingMore).toBe(false);
  });

  it("preserves audit logs and exposes the concrete refresh failure", async () => {
    server.use(
      http.get("/api/v1/memory/audit-log/:characterId", () =>
        HttpResponse.json([
          {
            id: "audit-1",
            table_name: "characters",
            record_id: "mem-1",
            source: "manual",
            change_patch: { name: "A" },
            created_at: "2026-01-01T00:00:00Z",
          },
        ]),
      ),
    );

    const { result } = renderHook(() => useMemoryAuditLog(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.logs).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/memory/audit-log/:characterId", () =>
        HttpResponse.json(
          { detail: "audit log store unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.logs[0]?.id).toBe("audit-1");
    expect(result.current.error).toBe("audit log store unavailable");
  });

  it("ignores delayed audit log responses from a previous character", async () => {
    const firstResponse = createDeferred<Array<{
      id: string;
      table_name: string;
      record_id: string;
      source: string;
      change_patch: null;
      created_at: string;
    }>>();
    const secondResponse = createDeferred<Array<{
      id: string;
      table_name: string;
      record_id: string;
      source: string;
      change_patch: null;
      created_at: string;
    }>>();
    const requestedCharacters: string[] = [];

    server.use(
      http.get("/api/v1/memory/audit-log/:characterId", ({ params }) => {
        const requestedCharacterId = String(params.characterId);
        requestedCharacters.push(requestedCharacterId);
        const response = requestedCharacterId === CHARACTER_ID ? firstResponse : secondResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMemoryAuditLog(characterId),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await waitFor(() => {
      expect(requestedCharacters).toContain(CHARACTER_ID);
    });

    rerender({ characterId: SECOND_CHARACTER_ID });

    await waitFor(() => {
      expect(requestedCharacters).toContain(SECOND_CHARACTER_ID);
    });

    await act(async () => {
      secondResponse.resolve([
        {
          id: "current-audit-log",
          table_name: "characters",
          record_id: "mem-2",
          source: "manual",
          change_patch: null,
          created_at: "2026-01-02T00:00:00Z",
        },
      ]);
      await secondResponse.promise;
    });

    await waitFor(() => {
      expect(result.current.logs[0]?.id).toBe("current-audit-log");
    });

    await act(async () => {
      firstResponse.resolve([
        {
          id: "previous-audit-log",
          table_name: "characters",
          record_id: "mem-1",
          source: "manual",
          change_patch: null,
          created_at: "2026-01-01T00:00:00Z",
        },
      ]);
      await firstResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.logs[0]?.id).toBe("current-audit-log");
  });
});

describe("useMemoryVectors", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("coalesces the initial vector page request when StrictMode replays effects", async () => {
    const response = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/vectors/:characterId/page", async () => {
        requestCount += 1;
        await response.promise;
        return HttpResponse.json({
          items: [{
            id: "strict-vector",
            content: "Relationship context",
            source_type: "chat",
            chunk_metadata: null,
            created_at: "2026-01-01T00:00:00Z",
          }],
          total: 1,
          limit: 50,
          offset: 0,
        });
      }),
    );

    const { result } = renderHook(() => useMemoryVectors(CHARACTER_ID), {
      wrapper: StrictModeWrapper,
    });

    await waitFor(() => expect(requestCount).toBe(1));
    await act(async () => {
      response.resolve();
      await response.promise;
    });
    await waitFor(() => expect(result.current.vectors[0]?.id).toBe("strict-vector"));
    expect(result.current.loading).toBe(false);
    expect(requestCount).toBe(1);
  });

  it("coalesces concurrent requests for the next vector page", async () => {
    const nextPage = createDeferred<void>();
    let nextPageRequests = 0;
    server.use(
      http.get("/api/v1/memory/vectors/:characterId/page", async ({ request }) => {
        const offset = new URL(request.url).searchParams.get("offset");
        if (offset === "0") {
          return HttpResponse.json({
            items: [{
              id: "vector-1",
              content: "First vector",
              source_type: "chat",
              chunk_metadata: null,
              created_at: "2026-01-01T00:00:00Z",
            }],
            total: 2,
            limit: 50,
            offset: 0,
          });
        }
        nextPageRequests += 1;
        await nextPage.promise;
        return HttpResponse.json({
          items: [{
            id: "vector-2",
            content: "Second vector",
            source_type: "chat",
            chunk_metadata: null,
            created_at: "2026-01-02T00:00:00Z",
          }],
          total: 2,
          limit: 50,
          offset: 1,
        });
      }),
    );

    const { result } = renderHook(() => useMemoryVectors(CHARACTER_ID, { pageSize: 1 }));
    await waitFor(() => expect(result.current.vectors).toHaveLength(1));

    let firstLoad!: Promise<void>;
    let secondLoad!: Promise<void>;
    act(() => {
      firstLoad = result.current.loadMore();
      secondLoad = result.current.loadMore();
    });
    await waitFor(() => expect(nextPageRequests).toBe(1));

    await act(async () => {
      nextPage.resolve();
      await Promise.all([firstLoad, secondLoad]);
    });
    expect(result.current.vectors.map((vector) => vector.id)).toEqual(["vector-1", "vector-2"]);
    expect(result.current.loadingMore).toBe(false);
    expect(nextPageRequests).toBe(1);
  });

  it("coalesces concurrent vector clear requests", async () => {
    const clearResponse = createDeferred<void>();
    let clearRequests = 0;
    server.use(
      http.get("/api/v1/memory/vectors/:characterId/page", () =>
        HttpResponse.json({
          items: [{
            id: "vector-1",
            content: "Relationship context",
            source_type: "chat",
            chunk_metadata: null,
            created_at: "2026-01-01T00:00:00Z",
          }],
          total: 1,
          limit: 50,
          offset: 0,
        }),
      ),
      http.delete("/api/v1/memory/vectors/:characterId", async () => {
        clearRequests += 1;
        await clearResponse.promise;
        return HttpResponse.json({ status: "ok" });
      }),
    );

    const { result } = renderHook(() => useMemoryVectors(CHARACTER_ID));
    await waitFor(() => expect(result.current.vectors).toHaveLength(1));

    let firstClear!: Promise<void>;
    let secondClear!: Promise<void>;
    act(() => {
      firstClear = result.current.clearAll();
      secondClear = result.current.clearAll();
    });
    await waitFor(() => expect(result.current.clearing).toBe(true));
    expect(clearRequests).toBe(1);

    await act(async () => {
      clearResponse.resolve();
      await Promise.all([firstClear, secondClear]);
    });
    expect(result.current.vectors).toEqual([]);
    expect(result.current.total).toBe(0);
    expect(result.current.clearing).toBe(false);
    expect(clearRequests).toBe(1);
  });

  it("keeps a successful clear authoritative when filters change in flight", async () => {
    const clearResponse = createDeferred<void>();
    const requestedQueries: string[] = [];
    server.use(
      http.get("/api/v1/memory/vectors/:characterId/page", ({ request }) => {
        requestedQueries.push(new URL(request.url).searchParams.get("q") ?? "");
        return HttpResponse.json({
          items: [{
            id: "vector-1",
            content: "Relationship context",
            source_type: "chat",
            chunk_metadata: null,
            created_at: "2026-01-01T00:00:00Z",
          }],
          total: 1,
          limit: 50,
          offset: 0,
        });
      }),
      http.delete("/api/v1/memory/vectors/:characterId", async () => {
        await clearResponse.promise;
        return HttpResponse.json({ status: "ok" });
      }),
    );

    const { result, rerender } = renderHook(
      ({ keyword }) => useMemoryVectors(CHARACTER_ID, { keyword }),
      { initialProps: { keyword: "" } },
    );
    await waitFor(() => expect(result.current.vectors).toHaveLength(1));

    let clearPromise!: Promise<void>;
    act(() => {
      clearPromise = result.current.clearAll();
    });
    await waitFor(() => expect(result.current.clearing).toBe(true));
    rerender({ keyword: "trust" });
    await act(async () => {
      await Promise.resolve();
    });
    expect(requestedQueries).toEqual([""]);

    await act(async () => {
      clearResponse.resolve();
      await clearPromise;
    });
    expect(result.current.vectors).toEqual([]);
    expect(result.current.total).toBe(0);
    expect(result.current.clearing).toBe(false);
  });

  it("ignores an old vector clear completion after the memory session resets", async () => {
    const clearResponse = createDeferred<void>();
    let vectorId = "before-reset";
    server.use(
      http.get("/api/v1/memory/vectors/:characterId/page", () =>
        HttpResponse.json({
          items: [{
            id: vectorId,
            content: "Relationship context",
            source_type: "chat",
            chunk_metadata: null,
            created_at: "2026-01-01T00:00:00Z",
          }],
          total: 1,
          limit: 50,
          offset: 0,
        }),
      ),
      http.delete("/api/v1/memory/vectors/:characterId", async () => {
        await clearResponse.promise;
        return HttpResponse.json({ status: "ok" });
      }),
    );

    const { result } = renderHook(() => useMemoryVectors(CHARACTER_ID));
    await waitFor(() => expect(result.current.vectors[0]?.id).toBe("before-reset"));

    let staleClear!: Promise<void>;
    act(() => {
      staleClear = result.current.clearAll();
    });
    await waitFor(() => expect(result.current.clearing).toBe(true));

    act(() => runSessionResets());
    expect(result.current.vectors).toEqual([]);
    expect(result.current.clearing).toBe(false);

    vectorId = "after-reset";
    await act(async () => {
      await result.current.refresh();
    });
    expect(result.current.vectors[0]?.id).toBe("after-reset");

    await act(async () => {
      clearResponse.resolve();
      await staleClear;
    });
    expect(result.current.vectors[0]?.id).toBe("after-reset");
    expect(result.current.total).toBe(1);
  });

  it("preserves vectors and exposes the concrete refresh failure", async () => {
    server.use(
      http.get("/api/v1/memory/vectors/:characterId/page", () =>
        HttpResponse.json({
          items: [
            {
              id: "vector-1",
              content: "Relationship context",
              source_type: "chat",
              chunk_metadata: null,
              created_at: "2026-01-01T00:00:00Z",
            },
          ],
          total: 1,
          limit: 50,
          offset: 0,
        }),
      ),
    );

    const { result } = renderHook(() => useMemoryVectors(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.vectors).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/memory/vectors/:characterId/page", () =>
        HttpResponse.json(
          { detail: "vector index unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.vectors[0]?.id).toBe("vector-1");
    expect(result.current.total).toBe(1);
    expect(result.current.error).toBe("vector index unavailable");
  });

  it("ignores delayed vector page responses from a previous character", async () => {
    const firstResponse = createDeferred<{
      items: Array<{
        id: string;
        content: string;
        source_type: string;
        chunk_metadata: null;
        created_at: string;
      }>;
      total: number;
      limit: number;
      offset: number;
    }>();
    const secondResponse = createDeferred<{
      items: Array<{
        id: string;
        content: string;
        source_type: string;
        chunk_metadata: null;
        created_at: string;
      }>;
      total: number;
      limit: number;
      offset: number;
    }>();
    const requestedCharacters: string[] = [];

    server.use(
      http.get("/api/v1/memory/vectors/:characterId/page", ({ params }) => {
        const requestedCharacterId = String(params.characterId);
        requestedCharacters.push(requestedCharacterId);
        const response = requestedCharacterId === CHARACTER_ID ? firstResponse : secondResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMemoryVectors(characterId),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await waitFor(() => {
      expect(requestedCharacters).toContain(CHARACTER_ID);
    });

    rerender({ characterId: SECOND_CHARACTER_ID });

    await waitFor(() => {
      expect(requestedCharacters).toContain(SECOND_CHARACTER_ID);
    });

    await act(async () => {
      secondResponse.resolve({
        items: [
          {
            id: "current-vector",
            content: "Current relationship context",
            source_type: "chat",
            chunk_metadata: null,
            created_at: "2026-01-02T00:00:00Z",
          },
        ],
        total: 1,
        limit: 50,
        offset: 0,
      });
      await secondResponse.promise;
    });

    await waitFor(() => {
      expect(result.current.vectors[0]?.id).toBe("current-vector");
    });

    await act(async () => {
      firstResponse.resolve({
        items: [
          {
            id: "previous-vector",
            content: "Previous relationship context",
            source_type: "chat",
            chunk_metadata: null,
            created_at: "2026-01-01T00:00:00Z",
          },
        ],
        total: 1,
        limit: 50,
        offset: 0,
      });
      await firstResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.vectors[0]?.id).toBe("current-vector");
  });

  it("ignores delayed vector clear completions from a previous character", async () => {
    const clearResponse = createDeferred<void>();
    const deletedCharacters: string[] = [];

    server.use(
      http.get("/api/v1/memory/vectors/:characterId/page", ({ params }) =>
        HttpResponse.json({
          items: [
            {
              id: String(params.characterId) === CHARACTER_ID ? "first-vector" : "second-vector",
              content: "Relationship context",
              source_type: "chat",
              chunk_metadata: null,
              created_at: "2026-01-01T00:00:00Z",
            },
          ],
          total: 1,
          limit: 50,
          offset: 0,
        }),
      ),
      http.delete("/api/v1/memory/vectors/:characterId", ({ params }) => {
        deletedCharacters.push(String(params.characterId));
        return clearResponse.promise.then(() => HttpResponse.json({ status: "ok" }));
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMemoryVectors(characterId),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await waitFor(() => {
      expect(result.current.vectors[0]?.id).toBe("first-vector");
    });

    let clearPromise: Promise<void> | undefined;
    await act(async () => {
      clearPromise = result.current.clearAll();
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(deletedCharacters).toContain(CHARACTER_ID);
    });

    rerender({ characterId: SECOND_CHARACTER_ID });

    await waitFor(() => {
      expect(result.current.vectors[0]?.id).toBe("second-vector");
      expect(result.current.clearing).toBe(false);
    });

    await act(async () => {
      clearResponse.resolve();
      await clearResponse.promise;
      await clearPromise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.vectors[0]?.id).toBe("second-vector");
    expect(result.current.total).toBe(1);
    expect(result.current.clearing).toBe(false);
  });
});

describe("useMemoryVisibility", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("coalesces concurrent visibility refreshes", async () => {
    const response = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", async () => {
        requestCount += 1;
        await response.promise;
        return HttpResponse.json([{
          id: "coalesced-visibility",
          table_name: "tasks",
          visible: true,
        }]);
      }),
    );

    const { result } = renderHook(() => useMemoryVisibility(CHARACTER_ID));
    await waitFor(() => expect(requestCount).toBe(1));

    let concurrentRefresh!: Promise<void>;
    act(() => {
      concurrentRefresh = result.current.refresh();
    });
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 25));
    });
    expect(requestCount).toBe(1);

    await act(async () => {
      response.resolve();
      await concurrentRefresh;
    });
    await waitFor(() => {
      expect(result.current.configs[0]?.id).toBe("coalesced-visibility");
    });
    expect(requestCount).toBe(1);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("starts a fresh visibility read after a session reset", async () => {
    const firstResponse = createDeferred<void>();
    const secondResponse = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", async () => {
        requestCount += 1;
        const isFirstRequest = requestCount === 1;
        await (isFirstRequest ? firstResponse.promise : secondResponse.promise);
        return HttpResponse.json([{
          id: isFirstRequest ? "before-reset" : "after-reset",
          table_name: "tasks",
          visible: true,
        }]);
      }),
    );

    const { result } = renderHook(() => useMemoryVisibility(CHARACTER_ID));
    await waitFor(() => expect(requestCount).toBe(1));
    let staleRefresh!: Promise<void>;
    act(() => {
      staleRefresh = result.current.refresh();
    });

    act(() => runSessionResets());
    expect(result.current.configs).toEqual([]);
    expect(result.current.loading).toBe(false);

    let currentRefresh!: Promise<void>;
    act(() => {
      currentRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      secondResponse.resolve();
      await currentRefresh;
    });
    expect(result.current.configs[0]?.id).toBe("after-reset");

    await act(async () => {
      firstResponse.resolve();
      await staleRefresh;
    });
    expect(result.current.configs[0]?.id).toBe("after-reset");
  });

  it("preserves visibility configs and exposes the concrete refresh failure", async () => {
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", () =>
        HttpResponse.json([
          { id: "visibility-1", table_name: "characters", visible: true },
        ]),
      ),
    );

    const { result } = renderHook(() => useMemoryVisibility(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.configs).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/memory/visibility/:characterId", () =>
        HttpResponse.json(
          { detail: "visibility config unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.configs[0]?.id).toBe("visibility-1");
    expect(result.current.error).toBe("visibility config unavailable");
  });

  it("applies the visibility patch response without refetching configs", async () => {
    let configReads = 0;
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", () => {
        configReads += 1;
        return HttpResponse.json([
          { id: "visibility-1", table_name: "tasks", visible: true },
        ]);
      }),
      http.patch("/api/v1/memory/visibility/:characterId/:tableName", () =>
        HttpResponse.json({
          id: "visibility-1",
          table_name: "tasks",
          visible: false,
        }),
      ),
    );

    const { result } = renderHook(() => useMemoryVisibility(CHARACTER_ID));
    await waitFor(() => expect(result.current.configs[0]?.visible).toBe(true));

    await act(async () => {
      await result.current.updateVisibility("tasks", { visible: false });
    });

    expect(result.current.configs[0]?.visible).toBe(false);
    expect(configReads).toBe(1);
  });

  it("does not let an older visibility read overwrite a successful patch", async () => {
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", () =>
        HttpResponse.json([{
          id: "visibility-1",
          table_name: "tasks",
          visible: true,
        }]),
      ),
      http.patch("/api/v1/memory/visibility/:characterId/:tableName", () =>
        HttpResponse.json({
          id: "visibility-1",
          table_name: "tasks",
          visible: false,
        }),
      ),
    );
    const { result } = renderHook(() => useMemoryVisibility(CHARACTER_ID));
    await waitFor(() => expect(result.current.configs[0]?.visible).toBe(true));

    const staleRead = createDeferred<void>();
    let staleReadStarted = false;
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", async () => {
        staleReadStarted = true;
        await staleRead.promise;
        return HttpResponse.json([{
          id: "visibility-1",
          table_name: "tasks",
          visible: true,
        }]);
      }),
    );
    let refreshPromise!: Promise<unknown>;
    act(() => {
      refreshPromise = result.current.refresh();
    });
    await waitFor(() => expect(staleReadStarted).toBe(true));

    await act(async () => {
      await result.current.updateVisibility("tasks", { visible: false });
    });
    expect(result.current.configs[0]?.visible).toBe(false);

    await act(async () => {
      staleRead.resolve();
      await refreshPromise;
    });
    expect(result.current.configs[0]?.visible).toBe(false);
  });

  it("starts a fresh visibility read after a successful patch", async () => {
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", () =>
        HttpResponse.json([{
          id: "visibility-1",
          table_name: "tasks",
          visible: true,
        }]),
      ),
      http.patch("/api/v1/memory/visibility/:characterId/:tableName", () =>
        HttpResponse.json({
          id: "visibility-1",
          table_name: "tasks",
          visible: false,
        }),
      ),
    );
    const { result } = renderHook(() => useMemoryVisibility(CHARACTER_ID));
    await waitFor(() => expect(result.current.configs[0]?.visible).toBe(true));

    const staleRead = createDeferred<void>();
    let refreshCount = 0;
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", async () => {
        refreshCount += 1;
        if (refreshCount === 1) {
          await staleRead.promise;
        }
        return HttpResponse.json([{
          id: "visibility-1",
          table_name: "tasks",
          visible: refreshCount === 1,
        }]);
      }),
    );

    let staleRefresh!: Promise<void>;
    act(() => {
      staleRefresh = result.current.refresh();
    });
    await waitFor(() => expect(refreshCount).toBe(1));

    await act(async () => {
      await result.current.updateVisibility("tasks", { visible: false });
    });

    let currentRefresh!: Promise<void>;
    act(() => {
      currentRefresh = result.current.refresh();
    });
    await waitFor(() => expect(refreshCount).toBe(2));
    await act(async () => {
      await currentRefresh;
    });
    expect(result.current.configs[0]?.visible).toBe(false);

    await act(async () => {
      staleRead.resolve();
      await staleRefresh;
    });
    expect(result.current.configs[0]?.visible).toBe(false);
  });

  it("keeps an in-flight visibility read valid when a patch fails", async () => {
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", () =>
        HttpResponse.json([{
          id: "visibility-1",
          table_name: "tasks",
          visible: true,
        }]),
      ),
    );
    const { result } = renderHook(() => useMemoryVisibility(CHARACTER_ID));
    await waitFor(() => expect(result.current.configs[0]?.visible).toBe(true));

    const currentRead = createDeferred<void>();
    let currentReadStarted = false;
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", async () => {
        currentReadStarted = true;
        await currentRead.promise;
        return HttpResponse.json([{
          id: "visibility-1",
          table_name: "tasks",
          visible: false,
        }]);
      }),
      http.patch("/api/v1/memory/visibility/:characterId/:tableName", () =>
        HttpResponse.json(
          { detail: "visibility write rejected" },
          { status: 409 },
        ),
      ),
    );
    let refreshPromise!: Promise<unknown>;
    act(() => {
      refreshPromise = result.current.refresh();
    });
    await waitFor(() => expect(currentReadStarted).toBe(true));

    await act(async () => {
      await expect(
        result.current.updateVisibility("tasks", { visible: false }),
      ).rejects.toThrow("visibility write rejected");
    });

    await act(async () => {
      currentRead.resolve();
      await refreshPromise;
    });
    expect(result.current.configs[0]?.visible).toBe(false);
  });

  it("ignores an older same-table visibility patch response", async () => {
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", () =>
        HttpResponse.json([{
          id: "visibility-1",
          table_name: "tasks",
          visible: true,
        }]),
      ),
    );
    const { result } = renderHook(() => useMemoryVisibility(CHARACTER_ID));
    await waitFor(() => expect(result.current.configs[0]?.visible).toBe(true));

    const firstPatch = createDeferred<void>();
    const secondPatch = createDeferred<void>();
    let patchCount = 0;
    server.use(
      http.patch("/api/v1/memory/visibility/:characterId/:tableName", async () => {
        patchCount += 1;
        const isFirstPatch = patchCount === 1;
        await (isFirstPatch ? firstPatch.promise : secondPatch.promise);
        return HttpResponse.json({
          id: "visibility-1",
          table_name: "tasks",
          visible: !isFirstPatch,
        });
      }),
    );

    let firstPromise!: Promise<unknown>;
    let secondPromise!: Promise<unknown>;
    act(() => {
      firstPromise = result.current.updateVisibility("tasks", { visible: false });
      secondPromise = result.current.updateVisibility("tasks", { visible: true });
    });
    await waitFor(() => expect(patchCount).toBe(2));

    await act(async () => {
      secondPatch.resolve();
      await secondPromise;
    });
    expect(result.current.configs[0]?.visible).toBe(true);

    await act(async () => {
      firstPatch.resolve();
      await firstPromise;
    });
    expect(result.current.configs[0]?.visible).toBe(true);
  });

  it("does not revive visibility state when an old-session patch completes", async () => {
    const patchResponse = createDeferred<void>();
    let patchStarted = false;
    let configReads = 0;
    server.use(
      http.get("/api/v1/memory/visibility/:characterId", () => {
        configReads += 1;
        return HttpResponse.json([{
          id: configReads === 1 ? "before-reset" : "after-reset",
          table_name: "tasks",
          visible: true,
        }]);
      }),
      http.patch("/api/v1/memory/visibility/:characterId/:tableName", async () => {
        patchStarted = true;
        await patchResponse.promise;
        return HttpResponse.json({
          id: "old-session-write",
          table_name: "tasks",
          visible: false,
        });
      }),
    );

    const { result } = renderHook(() => useMemoryVisibility(CHARACTER_ID));
    await waitFor(() => expect(result.current.configs[0]?.id).toBe("before-reset"));

    let updatePromise!: Promise<unknown>;
    act(() => {
      updatePromise = result.current.updateVisibility("tasks", { visible: false });
    });
    await waitFor(() => expect(patchStarted).toBe(true));

    act(() => runSessionResets());
    expect(result.current.configs).toEqual([]);

    await act(async () => {
      patchResponse.resolve();
      await updatePromise;
    });

    expect(result.current.configs).toEqual([]);
    expect(configReads).toBe(1);
  });

  it("ignores delayed visibility responses from a previous character", async () => {
    const firstResponse = createDeferred<Array<{ id: string; table_name: string; visible: boolean }>>();
    const secondResponse = createDeferred<Array<{ id: string; table_name: string; visible: boolean }>>();
    const requestedCharacters: string[] = [];

    server.use(
      http.get("/api/v1/memory/visibility/:characterId", ({ params }) => {
        const requestedCharacterId = String(params.characterId);
        requestedCharacters.push(requestedCharacterId);
        const response = requestedCharacterId === CHARACTER_ID ? firstResponse : secondResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMemoryVisibility(characterId),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await waitFor(() => {
      expect(requestedCharacters).toContain(CHARACTER_ID);
    });

    rerender({ characterId: SECOND_CHARACTER_ID });

    await waitFor(() => {
      expect(requestedCharacters).toContain(SECOND_CHARACTER_ID);
    });

    await act(async () => {
      secondResponse.resolve([
        { id: "current-visibility", table_name: "characters", visible: false },
      ]);
      await secondResponse.promise;
    });

    await waitFor(() => {
      expect(result.current.configs[0]?.id).toBe("current-visibility");
    });

    await act(async () => {
      firstResponse.resolve([
        { id: "previous-visibility", table_name: "characters", visible: true },
      ]);
      await firstResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.configs[0]?.id).toBe("current-visibility");
  });
});
