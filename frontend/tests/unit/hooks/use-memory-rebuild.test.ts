import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "../../mocks/server";
import { useMemoryRebuild } from "@/hooks/use-memory-rebuild";

const CHARACTER_ID = "00000000-0000-0000-0000-000000000002";
const JOB_ID = "00000000-0000-0000-0000-000000000099";

describe("useMemoryRebuild", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("cancelRebuild without discard sends request without ?discard=true", async () => {
    let capturedUrl = "";

    // Set up estimate endpoint so the hook initializes
    server.use(
      http.get("/api/v1/memory/rebuild/:characterId/estimate", () => {
        return HttpResponse.json({
          conversation_count: 5,
          message_count: 100,
          context_depth: 3,
          update_frequency: 1,
          table_fill_batches: 48,
        });
      }),
      http.post("/api/v1/memory/rebuild/:characterId", () => {
        return HttpResponse.json(
          { job_id: JOB_ID, status: "pending", mode: "vectors" },
          { status: 201 },
        );
      }),
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", () => {
        return HttpResponse.json({
          job_id: JOB_ID,
          status: "running",
          mode: "vectors",
          progress: { stage: "vectorizing", processed: 1, total: 5 },
          result: null,
          error: null,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
        });
      }),
      http.post("/api/v1/memory/rebuild/:characterId/cancel/:jobId", ({ request }) => {
        capturedUrl = request.url;
        return HttpResponse.json({ ok: true, discard: false });
      }),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));

    // Wait for estimate to load
    await waitFor(() => {
      expect(result.current.estimate).not.toBeNull();
    });

    // Start a rebuild to set up jobIdRef
    await act(async () => {
      await result.current.startRebuild("vectors");
    });

    // Cancel without discard
    await act(async () => {
      await result.current.cancelRebuild(false);
    });

    expect(capturedUrl).not.toContain("discard=true");
  });

  it("cancelRebuild with discard sends request with ?discard=true", async () => {
    let capturedUrl = "";

    server.use(
      http.get("/api/v1/memory/rebuild/:characterId/estimate", () => {
        return HttpResponse.json({
          conversation_count: 5,
          message_count: 100,
          context_depth: 3,
          update_frequency: 1,
          table_fill_batches: 48,
        });
      }),
      http.post("/api/v1/memory/rebuild/:characterId", () => {
        return HttpResponse.json(
          { job_id: JOB_ID, status: "pending", mode: "all" },
          { status: 201 },
        );
      }),
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", () => {
        return HttpResponse.json({
          job_id: JOB_ID,
          status: "running",
          mode: "all",
          progress: { stage: "table_filling", processed: 2, total: 10 },
          result: null,
          error: null,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
        });
      }),
      http.post("/api/v1/memory/rebuild/:characterId/cancel/:jobId", ({ request }) => {
        capturedUrl = request.url;
        return HttpResponse.json({ ok: true, discard: true });
      }),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.estimate).not.toBeNull();
    });

    await act(async () => {
      await result.current.startRebuild("all");
    });

    // Cancel with discard
    await act(async () => {
      await result.current.cancelRebuild(true);
    });

    expect(capturedUrl).toContain("discard=true");
  });

  it("estimate includes new fields: context_depth, update_frequency, table_fill_batches", async () => {
    server.use(
      http.get("/api/v1/memory/rebuild/:characterId/estimate", () => {
        return HttpResponse.json({
          conversation_count: 10,
          message_count: 200,
          context_depth: 5,
          update_frequency: 2,
          table_fill_batches: 24,
        });
      }),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.estimate).not.toBeNull();
    });

    expect(result.current.estimate!.context_depth).toBe(5);
    expect(result.current.estimate!.update_frequency).toBe(2);
    expect(result.current.estimate!.table_fill_batches).toBe(24);
    expect(result.current.estimate!.conversation_count).toBe(10);
    expect(result.current.estimate!.message_count).toBe(200);
  });

  it("preserves the concrete estimate fetch failure", async () => {
    server.use(
      http.get("/api/v1/memory/rebuild/:characterId/estimate", () =>
        HttpResponse.json(
          { detail: "estimate index unavailable" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.error).toBe("estimate index unavailable");
    });
    expect(result.current.estimate).toBeNull();
  });

  it("preserves the concrete active job fetch failure", async () => {
    server.use(
      http.get("/api/v1/memory/rebuild/:characterId/estimate", () =>
        HttpResponse.json({
          conversation_count: 5,
          message_count: 100,
          context_depth: 3,
          update_frequency: 1,
          table_fill_batches: 48,
        }),
      ),
      http.get("/api/v1/memory/rebuild/:characterId/active", () =>
        HttpResponse.json(
          { detail: "active job lookup failed" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.error).toBe("active job lookup failed");
    });
    expect(result.current.estimate).not.toBeNull();
  });

  it("preserves the concrete start rebuild failure", async () => {
    server.use(
      http.get("/api/v1/memory/rebuild/:characterId/estimate", () =>
        HttpResponse.json({
          conversation_count: 5,
          message_count: 100,
          context_depth: 3,
          update_frequency: 1,
          table_fill_batches: 48,
        }),
      ),
      http.post("/api/v1/memory/rebuild/:characterId", () =>
        HttpResponse.json(
          { detail: "rebuild quota exceeded" },
          { status: 429 },
        ),
      ),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.estimate).not.toBeNull();
    });

    await act(async () => {
      await result.current.startRebuild("vectors");
    });

    expect(result.current.error).toBe("rebuild quota exceeded");
    expect(result.current.isRebuilding).toBe(false);
  });

  it("preserves the concrete status polling failure", async () => {
    server.use(
      http.get("/api/v1/memory/rebuild/:characterId/estimate", () =>
        HttpResponse.json({
          conversation_count: 5,
          message_count: 100,
          context_depth: 3,
          update_frequency: 1,
          table_fill_batches: 48,
        }),
      ),
      http.post("/api/v1/memory/rebuild/:characterId", () =>
        HttpResponse.json(
          { job_id: JOB_ID, status: "pending", mode: "vectors" },
          { status: 201 },
        ),
      ),
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", () =>
        HttpResponse.json(
          { detail: "status route unavailable" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.estimate).not.toBeNull();
    });

    await act(async () => {
      await result.current.startRebuild("vectors");
    });

    await waitFor(() => {
      expect(result.current.error).toBe("status route unavailable");
    });
    expect(result.current.isRebuilding).toBe(false);
  });

  it("preserves the concrete cancel failure", async () => {
    server.use(
      http.get("/api/v1/memory/rebuild/:characterId/estimate", () =>
        HttpResponse.json({
          conversation_count: 5,
          message_count: 100,
          context_depth: 3,
          update_frequency: 1,
          table_fill_batches: 48,
        }),
      ),
      http.post("/api/v1/memory/rebuild/:characterId", () =>
        HttpResponse.json(
          { job_id: JOB_ID, status: "pending", mode: "vectors" },
          { status: 201 },
        ),
      ),
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", () =>
        HttpResponse.json({
          job_id: JOB_ID,
          status: "running",
          mode: "vectors",
          progress: { stage: "vectorizing", processed: 1, total: 5 },
          result: null,
          error: null,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
        }),
      ),
      http.post("/api/v1/memory/rebuild/:characterId/cancel/:jobId", () =>
        HttpResponse.json(
          { detail: "cancel lock refused" },
          { status: 409 },
        ),
      ),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));

    await waitFor(() => {
      expect(result.current.estimate).not.toBeNull();
    });

    await act(async () => {
      await result.current.startRebuild("vectors");
    });
    await act(async () => {
      await result.current.cancelRebuild(false);
    });

    expect(result.current.error).toBe("cancel lock refused");
  });
});
