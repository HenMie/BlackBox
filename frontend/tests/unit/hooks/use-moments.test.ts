import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { useMomentsFeed } from "@/hooks/use-moments";
import { server } from "../../mocks/server";

describe("useMomentsFeed", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("starts with empty moments and no loading", () => {
    const { result } = renderHook(() => useMomentsFeed());

    expect(result.current.moments).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("fetches moments feed via loadMore", async () => {
    const { result } = renderHook(() => useMomentsFeed());

    await act(async () => {
      await result.current.loadMore();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.moments).toHaveLength(1);
    expect(result.current.moments[0].content).toBe(
      "Just had an interesting conversation!"
    );
    expect(result.current.moments[0].like_count).toBe(3);
  });

  it("keeps the concrete API error message when feed loading fails", async () => {
    server.use(
      http.get("/api/v1/moments/feed", () =>
        HttpResponse.json(
          { detail: "Moment storage is temporarily unavailable" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useMomentsFeed());

    await act(async () => {
      await result.current.loadMore();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.error).toBe("Moment storage is temporarily unavailable");
    expect(result.current.moments).toEqual([]);
  });

  it("sets hasMore to false when next_cursor is null", async () => {
    const { result } = renderHook(() => useMomentsFeed());

    await act(async () => {
      await result.current.loadMore();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // MSW returns next_cursor: null
    expect(result.current.hasMore).toBe(false);
  });

  it("refresh resets and reloads moments", async () => {
    const { result } = renderHook(() => useMomentsFeed());

    // First load
    await act(async () => {
      await result.current.loadMore();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.moments).toHaveLength(1);

    // Refresh
    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // After refresh, moments are re-fetched (still 1 from MSW)
    expect(result.current.moments).toHaveLength(1);
    expect(result.current.error).toBeNull();
  });

  it("does not load more when already loading", async () => {
    const { result } = renderHook(() => useMomentsFeed());

    // Load once to set hasMore = false
    await act(async () => {
      await result.current.loadMore();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // loadMore again should not add duplicates because hasMore is false
    await act(async () => {
      await result.current.loadMore();
    });

    expect(result.current.moments).toHaveLength(1);
  });

  it("accepts characterId filter", async () => {
    const { result } = renderHook(() =>
      useMomentsFeed("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.loadMore();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.moments).toHaveLength(1);
  });
});
