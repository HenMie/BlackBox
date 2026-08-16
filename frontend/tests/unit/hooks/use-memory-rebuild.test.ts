import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "../../mocks/server";
import { useMemoryRebuild } from "@/hooks/use-memory-rebuild";
import { useChatStore } from "@/stores/chat-store";

const CHARACTER_ID = "00000000-0000-0000-0000-000000000002";
const JOB_ID = "00000000-0000-0000-0000-000000000099";
const SECOND_CHARACTER_ID = "00000000-0000-0000-0000-000000000003";
const SECOND_JOB_ID = "00000000-0000-0000-0000-000000000100";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((promiseResolve) => {
    resolve = promiseResolve;
  });
  return { promise, resolve };
}

function rebuildJob(jobId: string, status: string): RebuildJobResponse {
  return {
    job_id: jobId,
    status,
    mode: "vectors",
    progress: status === "running"
      ? { stage: "vectorizing", processed: 1, total: 5 }
      : undefined,
    result: null,
    error: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

type RebuildJobResponse = {
  job_id: string;
  status: string;
  mode: string;
  progress?: { stage: string; processed: number; total: number };
  result: Record<string, unknown> | null;
  error: string | null;
  created_at: string;
  updated_at: string;
};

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

  it("retries an interrupted status poll without losing the active job", async () => {
    let statusCalls = 0;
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
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", () => {
        statusCalls += 1;
        return statusCalls === 1
          ? HttpResponse.json({ detail: "status route unavailable" }, { status: 503 })
          : HttpResponse.json(rebuildJob(JOB_ID, "completed"));
      }),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));
    await waitFor(() => expect(result.current.estimate).not.toBeNull());

    await act(async () => {
      await result.current.startRebuild("vectors");
    });
    await waitFor(() => expect(result.current.error).toBe("status route unavailable"));

    act(() => {
      result.current.retryStatus();
    });

    await waitFor(() => expect(result.current.activeJob?.status).toBe("completed"));
    expect(result.current.error).toBeNull();
    expect(result.current.isRebuilding).toBe(false);
    expect(statusCalls).toBe(2);
  });

  it.each(["completed", "failed", "cancelled"])(
    "publishes a %s rebuild terminal state to memory consumers exactly once",
    async (terminalStatus) => {
      let statusCalls = 0;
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
        http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", () => {
          statusCalls += 1;
          return HttpResponse.json(rebuildJob(JOB_ID, terminalStatus));
        }),
      );

      const initialVersion = useChatStore.getState().memoryVersion;
      const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));
      await waitFor(() => expect(result.current.estimate).not.toBeNull());

      await act(async () => {
        await result.current.startRebuild("vectors");
      });
      await waitFor(() => expect(result.current.activeJob?.status).toBe(terminalStatus));
      expect(useChatStore.getState().memoryVersion).toBe(initialVersion + 1);

      act(() => {
        result.current.retryStatus();
      });
      await waitFor(() => expect(statusCalls).toBe(2));
      expect(useChatStore.getState().memoryVersion).toBe(initialVersion + 1);
    },
  );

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

  it("deduplicates cancellation requests while one is in flight", async () => {
    const cancellation = createDeferred<{ ok: boolean; discard: boolean }>();
    let cancelCalls = 0;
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
        HttpResponse.json(rebuildJob(JOB_ID, "running")),
      ),
      http.post("/api/v1/memory/rebuild/:characterId/cancel/:jobId", async () => {
        cancelCalls += 1;
        return HttpResponse.json(await cancellation.promise);
      }),
    );

    const initialVersion = useChatStore.getState().memoryVersion;
    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));
    await waitFor(() => expect(result.current.estimate).not.toBeNull());
    await act(async () => {
      await result.current.startRebuild("vectors");
    });

    let firstCancel!: Promise<void>;
    act(() => {
      firstCancel = result.current.cancelRebuild(false);
      void result.current.cancelRebuild(true);
    });
    await waitFor(() => expect(result.current.isCancelling).toBe(true));
    expect(cancelCalls).toBe(1);

    cancellation.resolve({ ok: true, discard: false });
    await act(async () => {
      await firstCancel;
    });
    expect(result.current.isCancelling).toBe(false);
    expect(result.current.activeJob?.status).toBe("cancelled");
    expect(useChatStore.getState().memoryVersion).toBe(initialVersion + 1);
  });

  it("does not let a late status response overwrite a successful cancellation", async () => {
    const status = createDeferred<RebuildJobResponse>();
    let statusCalls = 0;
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
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", async () => {
        statusCalls += 1;
        return HttpResponse.json(await status.promise);
      }),
      http.post("/api/v1/memory/rebuild/:characterId/cancel/:jobId", () =>
        HttpResponse.json({ ok: true, discard: true }),
      ),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));
    await waitFor(() => expect(result.current.estimate).not.toBeNull());
    await act(async () => {
      await result.current.startRebuild("vectors");
    });
    await waitFor(() => expect(statusCalls).toBe(1));

    await act(async () => {
      await result.current.cancelRebuild(true);
    });
    expect(result.current.activeJob?.status).toBe("cancelled");

    status.resolve(rebuildJob(JOB_ID, "running"));
    await act(async () => {
      await status.promise;
    });
    await act(async () => {
      vi.advanceTimersByTime(3000);
    });

    expect(result.current.activeJob?.status).toBe("cancelled");
    expect(result.current.activeJob?.result).toEqual({ discarded: true });
    expect(result.current.isRebuilding).toBe(false);
    expect(statusCalls).toBe(1);
  });

  it("does not let the initial active-job lookup overwrite a rebuild started afterward", async () => {
    const activeLookup = createDeferred<RebuildJobResponse>();
    let activeLookupCalls = 0;
    let activeLookupResponded = false;
    const statusJobIds: string[] = [];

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
      http.get("/api/v1/memory/rebuild/:characterId/active", async () => {
        activeLookupCalls += 1;
        const response = await activeLookup.promise;
        activeLookupResponded = true;
        return HttpResponse.json(response);
      }),
      http.post("/api/v1/memory/rebuild/:characterId", () =>
        HttpResponse.json(
          { job_id: SECOND_JOB_ID, status: "pending", mode: "vectors" },
          { status: 201 },
        ),
      ),
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", ({ params }) => {
        statusJobIds.push(String(params.jobId));
        return HttpResponse.json(rebuildJob(String(params.jobId), "running"));
      }),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));
    await waitFor(() => expect(activeLookupCalls).toBe(1));

    try {
      await act(async () => {
        await result.current.startRebuild("vectors");
      });
      await waitFor(() => expect(result.current.activeJob?.job_id).toBe(SECOND_JOB_ID));

      activeLookup.resolve(rebuildJob(JOB_ID, "running"));
      await act(async () => {
        await activeLookup.promise;
      });
      await waitFor(() => expect(activeLookupResponded).toBe(true));

      expect(result.current.activeJob?.job_id).toBe(SECOND_JOB_ID);
      expect(statusJobIds).toContain(SECOND_JOB_ID);
      expect(statusJobIds).not.toContain(JOB_ID);
    } finally {
      activeLookup.resolve(rebuildJob(JOB_ID, "running"));
    }
  });

  it("deduplicates rebuild starts while the first request is in flight", async () => {
    const startRequest = createDeferred<{
      job_id: string;
      status: string;
      mode: string;
    }>();
    let startCalls = 0;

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
      http.post("/api/v1/memory/rebuild/:characterId", async () => {
        startCalls += 1;
        return HttpResponse.json(await startRequest.promise, { status: 201 });
      }),
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", () =>
        HttpResponse.json(rebuildJob(JOB_ID, "running")),
      ),
    );

    const { result } = renderHook(() => useMemoryRebuild(CHARACTER_ID));
    await waitFor(() => expect(result.current.estimate).not.toBeNull());

    let firstStart!: Promise<void>;
    act(() => {
      firstStart = result.current.startRebuild("vectors");
      void result.current.startRebuild("all");
    });
    await waitFor(() => expect(startCalls).toBe(1));

    startRequest.resolve({ job_id: JOB_ID, status: "pending", mode: "vectors" });
    await act(async () => {
      await firstStart;
    });

    expect(result.current.activeJob?.job_id).toBe(JOB_ID);
    expect(result.current.activeJob?.mode).toBe("vectors");
    expect(startCalls).toBe(1);
  });

  it("starts polling the new character while the previous character poll is still in flight", async () => {
    const firstStatus = createDeferred<RebuildJobResponse>();
    let firstStatusCalls = 0;
    let secondStatusCalls = 0;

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
      http.get("/api/v1/memory/rebuild/:characterId/active", ({ params }) =>
        HttpResponse.json(
          params.characterId === CHARACTER_ID
            ? rebuildJob(JOB_ID, "running")
            : rebuildJob(SECOND_JOB_ID, "running"),
        ),
      ),
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", async ({ params }) => {
        if (params.characterId === CHARACTER_ID) {
          firstStatusCalls += 1;
          return HttpResponse.json(await firstStatus.promise);
        }
        secondStatusCalls += 1;
        return HttpResponse.json(rebuildJob(SECOND_JOB_ID, "running"));
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMemoryRebuild(characterId),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await waitFor(() => expect(firstStatusCalls).toBe(1));
    rerender({ characterId: SECOND_CHARACTER_ID });

    try {
      await waitFor(() => {
        expect(result.current.activeJob?.job_id).toBe(SECOND_JOB_ID);
      });
      expect(secondStatusCalls).toBe(1);
    } finally {
      firstStatus.resolve(rebuildJob(JOB_ID, "running"));
      await act(async () => {
        await firstStatus.promise;
      });
    }
  });

  it("ignores a cancellation response after switching characters", async () => {
    const cancellation = createDeferred<{ ok: boolean; discard: boolean }>();
    let cancelCalls = 0;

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
      http.get("/api/v1/memory/rebuild/:characterId/active", ({ params }) =>
        HttpResponse.json(
          params.characterId === CHARACTER_ID
            ? rebuildJob(JOB_ID, "running")
            : rebuildJob(SECOND_JOB_ID, "completed"),
        ),
      ),
      http.get("/api/v1/memory/rebuild/:characterId/status/:jobId", () =>
        HttpResponse.json(rebuildJob(JOB_ID, "running")),
      ),
      http.post("/api/v1/memory/rebuild/:characterId/cancel/:jobId", async () => {
        cancelCalls += 1;
        return HttpResponse.json(await cancellation.promise);
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMemoryRebuild(characterId),
      { initialProps: { characterId: CHARACTER_ID } },
    );

    await waitFor(() => expect(result.current.activeJob?.job_id).toBe(JOB_ID));

    let cancelPromise!: Promise<void>;
    act(() => {
      cancelPromise = result.current.cancelRebuild(false);
    });
    await waitFor(() => expect(cancelCalls).toBe(1));

    rerender({ characterId: SECOND_CHARACTER_ID });
    await waitFor(() => {
      expect(result.current.activeJob?.job_id).toBe(SECOND_JOB_ID);
      expect(result.current.activeJob?.status).toBe("completed");
    });
    const versionAfterSecondCharacterLoaded = useChatStore.getState().memoryVersion;

    cancellation.resolve({ ok: true, discard: false });
    await act(async () => {
      await cancelPromise;
    });

    expect(result.current.activeJob?.job_id).toBe(SECOND_JOB_ID);
    expect(result.current.activeJob?.status).toBe("completed");
    expect(useChatStore.getState().memoryVersion).toBe(versionAfterSecondCharacterLoaded);
  });
});
