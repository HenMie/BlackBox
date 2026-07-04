import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { useDiaryEntry, useDiaryDates } from "@/hooks/use-diary";
import { server } from "../../mocks/server";

describe("useDiaryEntry", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches a diary entry by date", async () => {
    const { result } = renderHook(() =>
      useDiaryEntry("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.fetchEntry("2026-01-15");
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.entry).not.toBeNull();
    expect(result.current.entry!.content).toBe("Today was a good day.");
    expect(result.current.entry!.entry_date).toBe("2026-01-15");
    expect(result.current.error).toBeNull();
  });

  it("sets entry to null for non-existent date (404)", async () => {
    const { result } = renderHook(() =>
      useDiaryEntry("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.fetchEntry("2026-12-31");
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.entry).toBeNull();
    // 404 is not treated as an error for diary entries
    expect(result.current.error).toBeNull();
  });

  it("does not fetch when characterId is null", async () => {
    const { result } = renderHook(() => useDiaryEntry(null));

    await act(async () => {
      await result.current.fetchEntry("2026-01-15");
    });

    expect(result.current.entry).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("starts with no entry and no error", () => {
    const { result } = renderHook(() =>
      useDiaryEntry("00000000-0000-0000-0000-000000000002")
    );

    expect(result.current.entry).toBeNull();
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("keeps the concrete API error when diary entry loading fails", async () => {
    server.use(
      http.get("/api/v1/diary", () =>
        HttpResponse.json(
          { detail: "diary entry store offline" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() =>
      useDiaryEntry("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.fetchEntry("2026-01-15");
    });

    expect(result.current.error).toBe("diary entry store offline");
  });

  it("clears entry data and errors when characterId changes", async () => {
    const { result, rerender } = renderHook(
      ({ characterId }: { characterId: string | null }) => useDiaryEntry(characterId),
      { initialProps: { characterId: "00000000-0000-0000-0000-000000000002" } },
    );

    await act(async () => {
      await result.current.fetchEntry("2026-01-15");
    });

    expect(result.current.entry).not.toBeNull();

    server.use(
      http.get("/api/v1/diary", () =>
        HttpResponse.json(
          { detail: "diary entry store offline" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.fetchEntry("2026-01-16");
    });

    expect(result.current.entry).not.toBeNull();
    expect(result.current.error).toBe("diary entry store offline");

    rerender({ characterId: "00000000-0000-0000-0000-000000000003" });

    await waitFor(() => {
      expect(result.current.entry).toBeNull();
    });
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("ignores late diary entry responses from a previous character", async () => {
    let releaseResponse!: () => void;
    let markRequestStarted!: () => void;
    const requestStarted = new Promise<void>((resolve) => {
      markRequestStarted = resolve;
    });

    server.use(
      http.get("/api/v1/diary", async ({ request }) => {
        markRequestStarted();
        await new Promise<void>((resolve) => {
          releaseResponse = resolve;
        });
        const url = new URL(request.url);
        return HttpResponse.json({
          id: "late-entry",
          user_id: "user-1",
          character_id: url.searchParams.get("character_id"),
          entry_date: url.searchParams.get("date"),
          content: "late response",
          scope: "private",
          created_at: "2026-01-15T00:00:00Z",
        });
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }: { characterId: string | null }) => useDiaryEntry(characterId),
      { initialProps: { characterId: "00000000-0000-0000-0000-000000000002" } },
    );

    let fetchPromise!: Promise<void>;
    await act(async () => {
      fetchPromise = result.current.fetchEntry("2026-01-15");
      await requestStarted;
    });

    act(() => {
      rerender({ characterId: "00000000-0000-0000-0000-000000000003" });
    });

    await act(async () => {
      releaseResponse();
      await fetchPromise;
    });

    expect(result.current.entry).toBeNull();
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });
});

describe("useDiaryDates", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches diary dates for a given month", async () => {
    const { result } = renderHook(() =>
      useDiaryDates("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.fetchDates(2026, 1);
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.dates).toEqual(["2026-01-15", "2026-01-20"]);
  });

  it("does not fetch when characterId is null", async () => {
    const { result } = renderHook(() => useDiaryDates(null));

    await act(async () => {
      await result.current.fetchDates(2026, 1);
    });

    expect(result.current.dates).toEqual([]);
    expect(result.current.loading).toBe(false);
  });

  it("starts with empty dates", () => {
    const { result } = renderHook(() =>
      useDiaryDates("00000000-0000-0000-0000-000000000002")
    );

    expect(result.current.dates).toEqual([]);
    expect(result.current.loading).toBe(false);
  });

  it("keeps the concrete API error when diary date loading fails", async () => {
    server.use(
      http.get("/api/v1/diary/dates", () =>
        HttpResponse.json(
          { detail: "diary date index offline" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() =>
      useDiaryDates("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.fetchDates(2026, 1);
    });

    expect(result.current.dates).toEqual([]);
    expect(result.current.error).toBe("diary date index offline");
  });

  it("keeps existing diary dates visible when month refresh fails", async () => {
    const { result } = renderHook(() =>
      useDiaryDates("00000000-0000-0000-0000-000000000002")
    );

    await act(async () => {
      await result.current.fetchDates(2026, 1);
    });

    server.use(
      http.get("/api/v1/diary/dates", () =>
        HttpResponse.json(
          { detail: "diary dates temporarily unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.fetchDates(2026, 2);
    });

    expect(result.current.dates).toEqual(["2026-01-15", "2026-01-20"]);
    expect(result.current.error).toBe("diary dates temporarily unavailable");
  });

  it("clears date index data and errors when characterId changes", async () => {
    const { result, rerender } = renderHook(
      ({ characterId }: { characterId: string | null }) => useDiaryDates(characterId),
      { initialProps: { characterId: "00000000-0000-0000-0000-000000000002" } },
    );

    await act(async () => {
      await result.current.fetchDates(2026, 1);
    });

    server.use(
      http.get("/api/v1/diary/dates", () =>
        HttpResponse.json(
          { detail: "diary dates temporarily unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.fetchDates(2026, 2);
    });

    expect(result.current.dates).toEqual(["2026-01-15", "2026-01-20"]);
    expect(result.current.error).toBe("diary dates temporarily unavailable");

    rerender({ characterId: "00000000-0000-0000-0000-000000000003" });

    await waitFor(() => {
      expect(result.current.dates).toEqual([]);
    });
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("ignores late diary date responses from a previous character", async () => {
    let releaseResponse!: () => void;
    let markRequestStarted!: () => void;
    const requestStarted = new Promise<void>((resolve) => {
      markRequestStarted = resolve;
    });

    server.use(
      http.get("/api/v1/diary/dates", async () => {
        markRequestStarted();
        await new Promise<void>((resolve) => {
          releaseResponse = resolve;
        });
        return HttpResponse.json({ dates: ["2026-01-15"] });
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }: { characterId: string | null }) => useDiaryDates(characterId),
      { initialProps: { characterId: "00000000-0000-0000-0000-000000000002" } },
    );

    let fetchPromise!: Promise<void>;
    await act(async () => {
      fetchPromise = result.current.fetchDates(2026, 1);
      await requestStarted;
    });

    act(() => {
      rerender({ characterId: "00000000-0000-0000-0000-000000000003" });
    });

    await act(async () => {
      releaseResponse();
      await fetchPromise;
    });

    expect(result.current.dates).toEqual([]);
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });
});
