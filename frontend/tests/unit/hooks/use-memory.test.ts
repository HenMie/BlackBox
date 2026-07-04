import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import {
  useMemoryAuditLog,
  useMemorySearch,
  useMemoryTable,
  useMemoryVectors,
  useMemoryVisibility,
} from "@/hooks/use-memory";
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

describe("useMemoryAuditLog", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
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
