import { describe, it, expect, beforeEach, vi } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { useTokenHistory, useTokenSummary } from "@/hooks/use-token-usage";

const mocks = vi.hoisted(() => ({
  api: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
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
});
