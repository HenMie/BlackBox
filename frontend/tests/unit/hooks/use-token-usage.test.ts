import { describe, it, expect, beforeEach, vi } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { useTokenHistory, useTokenSummary } from "@/hooks/use-token-usage";

const mocks = vi.hoisted(() => ({
  api: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {
    constructor(
      public status: number,
      message: string,
    ) {
      super(message);
      this.name = "ApiError";
    }
  },
  api: (...args: unknown[]) => mocks.api(...args),
}));

function createDeferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("useTokenHistory", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    mocks.api.mockReset().mockResolvedValue([]);
  });

  it("fetches token history entries", async () => {
    const { result } = renderHook(() => useTokenHistory());

    await act(async () => {
      await result.current.fetch();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // MSW handler returns empty array
    expect(result.current.entries).toEqual([]);
    expect(result.current.error).toBeNull();
  });

  it("starts with empty entries and no loading", () => {
    const { result } = renderHook(() => useTokenHistory());

    expect(result.current.entries).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("accepts optional date range parameters", async () => {
    const { result } = renderHook(() => useTokenHistory());

    await act(async () => {
      await result.current.fetch({
        from_date: "2026-01-01",
        to_date: "2026-01-31",
        limit: 50,
      });
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.entries).toEqual([]);
    expect(result.current.error).toBeNull();
  });

  it("sets loading state during fetch", async () => {
    const { result } = renderHook(() => useTokenHistory());
    const deferred = createDeferred<unknown[]>();
    mocks.api.mockReset().mockImplementationOnce(() => deferred.promise);

    act(() => {
      void result.current.fetch();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(true);
    });

    await act(async () => {
      deferred.resolve([]);
      await deferred.promise;
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.entries).toEqual([]);
  });

  it("keeps concrete history errors and preserves existing entries", async () => {
    const entry = {
      id: "usage-1",
      conversation_id: null,
      provider: "openai",
      model: "gpt-5.6-terra",
      task_type: "main_chat",
      prompt_tokens: 10,
      completion_tokens: 5,
      total_tokens: 15,
      estimated_cost: 0.001,
      created_at: "2026-02-12T00:00:00Z",
    };
    mocks.api.mockResolvedValueOnce([entry]).mockRejectedValueOnce(new Error("history store offline"));
    const { result } = renderHook(() => useTokenHistory());

    await act(async () => {
      await result.current.fetch();
    });
    await act(async () => {
      await result.current.fetch();
    });

    expect(result.current.entries).toEqual([entry]);
    expect(result.current.error).toBe("history store offline");
  });
});

describe("useTokenSummary", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    mocks.api.mockReset().mockResolvedValue([]);
  });

  it("fetches token summary", async () => {
    const { result } = renderHook(() => useTokenSummary());

    await act(async () => {
      await result.current.fetch();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.summary).toEqual([]);
    expect(result.current.error).toBeNull();
  });

  it("starts with empty summary and no loading", () => {
    const { result } = renderHook(() => useTokenSummary());

    expect(result.current.summary).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("accepts optional date range parameters", async () => {
    const { result } = renderHook(() => useTokenSummary());

    await act(async () => {
      await result.current.fetch({
        from_date: "2026-01-01",
        to_date: "2026-01-31",
      });
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.summary).toEqual([]);
  });

  it("keeps concrete summary errors and preserves existing summary", async () => {
    const row = {
      date: "2026-02-12",
      task_type: "main_chat",
      prompt_tokens: 10,
      completion_tokens: 5,
      total_tokens: 15,
      estimated_cost: 0.001,
    };
    mocks.api.mockResolvedValueOnce([row]).mockRejectedValueOnce(new Error("summary store offline"));
    const { result } = renderHook(() => useTokenSummary());

    await act(async () => {
      await result.current.fetch();
    });
    await act(async () => {
      await result.current.fetch();
    });

    expect(result.current.summary).toEqual([row]);
    expect(result.current.error).toBe("summary store offline");
  });
});
