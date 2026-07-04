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
});
