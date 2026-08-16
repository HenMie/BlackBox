import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";
import {
  useTableFill,
  useTableFillSchemes,
  type ApplyResult,
  type FillInstruction,
  type FillResponse,
  type TableFillScheme,
} from "@/hooks/use-table-fill";
import { runSessionResets } from "@/lib/session-reset";
import { useChatStore } from "@/stores/chat-store";
import { server } from "../../mocks/server";

const accountAScheme: TableFillScheme = {
  id: "account-a-scheme",
  user_id: "account-a",
  name: "Account A",
  prompt_text: "",
  temperature: 0.7,
  is_default: true,
  blocks: [],
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const taskInstruction: FillInstruction = {
  op: "insert",
  table: "tasks",
  data: { title: "Follow up" },
};

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((promiseResolve) => {
    resolve = promiseResolve;
  });
  return { promise, resolve };
}

function createGenerationResponse(title: string): FillResponse {
  return {
    instructions: [{ ...taskInstruction, data: { title } }],
    token_usage_recorded: true,
    warnings: [],
  };
}

function createApplyResult(recordId: string): ApplyResult {
  return {
    status: "ok",
    results: [{ index: 0, success: true, record_id: recordId }],
    embedding_results: [],
  };
}

describe("useTableFill lifecycle", () => {
  beforeEach(() => {
    runSessionResets();
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("keeps a reset workflow empty when an old generation succeeds late", async () => {
    const releaseResponse = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.post("/api/v1/memory/table-fill/generate", async () => {
        requestCount += 1;
        await releaseResponse.promise;
        return HttpResponse.json(createGenerationResponse("Stale task"));
      }),
    );
    const { result } = renderHook(() => useTableFill("char-a"));
    let generationPromise!: Promise<void>;

    act(() => {
      generationPromise = result.current.generate();
    });
    await waitFor(() => expect(requestCount).toBe(1));
    expect(result.current.generating).toBe(true);

    act(() => result.current.reset());
    expect(result.current.generating).toBe(false);
    expect(result.current.response).toBeNull();

    await act(async () => {
      releaseResponse.resolve();
      await generationPromise;
    });

    expect(result.current.generating).toBe(false);
    expect(result.current.response).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("lets the newest generation exclusively own loading and response state", async () => {
    const releaseFirst = createDeferred<void>();
    const releaseSecond = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.post("/api/v1/memory/table-fill/generate", async ({ request }) => {
        requestCount += 1;
        const body = (await request.json()) as { context_depth: number };
        if (body.context_depth === 1) {
          await releaseFirst.promise;
          return HttpResponse.json(createGenerationResponse("First task"));
        }
        await releaseSecond.promise;
        return HttpResponse.json(createGenerationResponse("Second task"));
      }),
    );
    const { result } = renderHook(() => useTableFill("char-a"));
    let firstPromise!: Promise<void>;
    let secondPromise!: Promise<void>;

    act(() => {
      firstPromise = result.current.generate({ contextDepth: 1 });
    });
    await waitFor(() => expect(requestCount).toBe(1));

    act(() => {
      secondPromise = result.current.generate({ contextDepth: 2 });
    });
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      releaseFirst.resolve();
      await firstPromise;
    });
    expect(result.current.generating).toBe(true);
    expect(result.current.response).toBeNull();

    await act(async () => {
      releaseSecond.resolve();
      await secondPromise;
    });
    expect(result.current.generating).toBe(false);
    expect(result.current.response).toEqual(createGenerationResponse("Second task"));
    expect(result.current.error).toBeNull();
  });

  it("does not expose a previous character generation after switching characters", async () => {
    const releaseResponse = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.post("/api/v1/memory/table-fill/generate", async () => {
        requestCount += 1;
        await releaseResponse.promise;
        return HttpResponse.json(createGenerationResponse("Character A task"));
      }),
    );
    const { result, rerender } = renderHook(
      ({ characterId }) => useTableFill(characterId),
      { initialProps: { characterId: "char-a" } },
    );
    let generationPromise!: Promise<void>;

    act(() => {
      generationPromise = result.current.generate();
    });
    await waitFor(() => expect(requestCount).toBe(1));

    rerender({ characterId: "char-b" });
    expect(result.current.generating).toBe(false);
    expect(result.current.response).toBeNull();

    await act(async () => {
      releaseResponse.resolve();
      await generationPromise;
    });

    expect(result.current.response).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("ignores a late apply failure after the session resets", async () => {
    const releaseResponse = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.post("/api/v1/memory/table-fill/apply", async () => {
        requestCount += 1;
        await releaseResponse.promise;
        return HttpResponse.json(
          { detail: "old session apply failed" },
          { status: 500 },
        );
      }),
    );
    const { result } = renderHook(() => useTableFill("char-a"));
    let applyPromise!: Promise<void>;

    act(() => {
      applyPromise = result.current.apply([taskInstruction]);
    });
    await waitFor(() => expect(requestCount).toBe(1));
    expect(result.current.applying).toBe(true);

    act(() => runSessionResets());
    expect(result.current.applying).toBe(false);
    expect(result.current.applyResult).toBeNull();

    await act(async () => {
      releaseResponse.resolve();
      await applyPromise;
    });

    expect(result.current.applying).toBe(false);
    expect(result.current.applyResult).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("lets the newest apply exclusively own loading, error, and result state", async () => {
    const releaseFirst = createDeferred<void>();
    const releaseSecond = createDeferred<void>();
    let requestCount = 0;
    server.use(
      http.post("/api/v1/memory/table-fill/apply", async ({ request }) => {
        requestCount += 1;
        const body = (await request.json()) as { instructions: FillInstruction[] };
        const title = body.instructions[0]?.data?.title;
        if (title === "First task") {
          await releaseFirst.promise;
          return HttpResponse.json(
            { detail: "first apply failed" },
            { status: 500 },
          );
        }
        await releaseSecond.promise;
        return HttpResponse.json(createApplyResult("second-record"));
      }),
    );
    const { result } = renderHook(() => useTableFill("char-a"));
    let firstPromise!: Promise<void>;
    let secondPromise!: Promise<void>;

    act(() => {
      firstPromise = result.current.apply([
        { ...taskInstruction, data: { title: "First task" } },
      ]);
    });
    await waitFor(() => expect(requestCount).toBe(1));

    act(() => {
      secondPromise = result.current.apply([
        { ...taskInstruction, data: { title: "Second task" } },
      ]);
    });
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      releaseFirst.resolve();
      await firstPromise;
    });
    expect(result.current.applying).toBe(true);
    expect(result.current.applyResult).toBeNull();
    expect(result.current.error).toBeNull();

    await act(async () => {
      releaseSecond.resolve();
      await secondPromise;
    });
    expect(result.current.applying).toBe(false);
    expect(result.current.applyResult).toEqual(createApplyResult("second-record"));
    expect(result.current.error).toBeNull();
  });

  it("refreshes memory subscribers after at least one instruction writes successfully", async () => {
    server.use(
      http.post("/api/v1/memory/table-fill/apply", () => HttpResponse.json({
        status: "partial_error",
        results: [
          { index: 0, success: false, error: "row locked" },
          { index: 1, success: true, record_id: "second-record" },
        ],
        embedding_results: [],
      })),
    );
    const { result } = renderHook(() => useTableFill("char-a"));
    const initialVersion = useChatStore.getState().memoryVersion;

    await act(async () => {
      await result.current.apply([
        { ...taskInstruction, data: { title: "First task" } },
        { ...taskInstruction, data: { title: "Second task" } },
      ]);
    });

    expect(useChatStore.getState().memoryVersion).toBe(initialVersion + 1);
    expect(useChatStore.getState().memoryStatus.write).toBeUndefined();
  });

  it("does not publish a memory refresh when every instruction fails", async () => {
    server.use(
      http.post("/api/v1/memory/table-fill/apply", () => HttpResponse.json({
        status: "partial_error",
        results: [{ index: 0, success: false, error: "row locked" }],
        embedding_results: [],
      })),
    );
    const { result } = renderHook(() => useTableFill("char-a"));
    const initialVersion = useChatStore.getState().memoryVersion;

    await act(async () => {
      await result.current.apply([taskInstruction]);
    });

    expect(useChatStore.getState().memoryVersion).toBe(initialVersion);
    expect(useChatStore.getState().memoryStatus.write).toBeUndefined();
  });
});

describe("useTableFillSchemes", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("clears old schemes and reloads them for the current session", async () => {
    let requestCount = 0;
    let releaseCurrentRequest!: () => void;
    const currentRequest = new Promise<void>((resolve) => {
      releaseCurrentRequest = resolve;
    });
    server.use(
      http.get("/api/v1/memory/table-fill/schemes", async () => {
        requestCount += 1;
        if (requestCount === 1) {
          return HttpResponse.json([accountAScheme]);
        }
        await currentRequest;
        return HttpResponse.json([{
          ...accountAScheme,
          id: "account-b-scheme",
          user_id: "account-b",
          name: "Account B",
        }]);
      }),
    );

    const { result } = renderHook(() => useTableFillSchemes("zh-CN"));
    await waitFor(() => {
      expect(result.current.schemes[0]?.id).toBe("account-a-scheme");
    });

    act(() => runSessionResets());
    expect(result.current.schemes).toEqual([]);
    expect(result.current.loading).toBe(true);

    await act(async () => {
      releaseCurrentRequest();
      await currentRequest;
    });
    await waitFor(() => {
      expect(result.current.schemes[0]?.id).toBe("account-b-scheme");
      expect(result.current.loading).toBe(false);
    });
    expect(requestCount).toBe(2);
  });

  it("clears schemes without reloading after logout", async () => {
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/table-fill/schemes", () => {
        requestCount += 1;
        return HttpResponse.json([accountAScheme]);
      }),
    );
    const { result } = renderHook(() => useTableFillSchemes("zh-CN"));
    await waitFor(() => expect(result.current.schemes).toHaveLength(1));

    localStorage.removeItem("blackbox_access_token");
    act(() => runSessionResets());

    expect(result.current.schemes).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBe("");
    expect(requestCount).toBe(1);
  });
});
