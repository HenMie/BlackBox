import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { useTokenHistory, useTokenSummary } from "@/hooks/use-token-usage";

describe("useTokenHistory", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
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

    let loadingDuringFetch = false;
    const fetchPromise = act(async () => {
      const promise = result.current.fetch();
      // Check loading is set synchronously after the call
      loadingDuringFetch = result.current.loading;
      await promise;
    });

    await fetchPromise;

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(loadingDuringFetch).toBe(true);
  });
});

describe("useTokenSummary", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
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
