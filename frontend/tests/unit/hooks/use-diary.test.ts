import { createElement, type ReactNode } from "react";
import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import {
  useDiaryEntries,
  useDiaryEntry,
  useDiaryDates,
  type DiaryEntry,
} from "@/hooks/use-diary";
import { setTokens } from "@/lib/auth";
import { server } from "../../mocks/server";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((next) => {
    resolve = next;
  });
  return { promise, resolve };
}

function sessionWrapper({ children }: Readonly<{ children: ReactNode }>) {
  return createElement(SessionResetBoundary, null, children);
}

function diaryEntry(
  id: string,
  characterId: string,
  entryDate: string,
  createdAt: string,
): DiaryEntry {
  return {
    id,
    user_id: "user-1",
    character_id: characterId,
    entry_date: entryDate,
    content: id,
    scope: "private",
    created_at: createdAt,
  };
}

describe("useDiaryEntries", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("loads characters in parallel without mutating inputs, then deduplicates and sorts entries", async () => {
    const characterIds = Object.freeze(["character-a", "character-b"]);
    const requestsStarted: string[] = [];
    const responses = new Map([
      [
        "character-a",
        createDeferred<{ entries: DiaryEntry[]; total: number }>(),
      ],
      [
        "character-b",
        createDeferred<{ entries: DiaryEntry[]; total: number }>(),
      ],
    ]);

    server.use(
      http.get("/api/v1/diary/list", ({ request }) => {
        const url = new URL(request.url);
        const characterId = url.searchParams.get("character_id")!;
        requestsStarted.push(characterId);
        expect(url.searchParams.get("from")).toBe("2026-02-01");
        expect(url.searchParams.get("to")).toBe("2026-02-28");
        return responses.get(characterId)!.promise.then((body) =>
          HttpResponse.json(body),
        );
      }),
    );

    const { result } = renderHook(() => useDiaryEntries(characterIds, 2026, 2));

    await waitFor(() => {
      expect(requestsStarted).toEqual(["character-a", "character-b"]);
    });
    expect(result.current.loading).toBe(true);
    expect(characterIds).toEqual(["character-a", "character-b"]);

    const duplicate = diaryEntry(
      "entry-duplicate",
      "character-a",
      "2026-02-20",
      "2026-02-20T08:00:00Z",
    );
    responses.get("character-a")!.resolve({
      entries: [
        diaryEntry(
          "entry-old",
          "character-a",
          "2026-02-10",
          "2026-02-10T12:00:00Z",
        ),
        duplicate,
      ],
      total: 2,
    });
    responses.get("character-b")!.resolve({
      entries: [
        diaryEntry(
          "entry-newer-created",
          "character-b",
          "2026-02-20",
          "2026-02-20T09:00:00Z",
        ),
        { ...duplicate, character_id: "character-b" },
      ],
      total: 2,
    });

    await waitFor(() => expect(result.current.loading).toBe(false));

    expect(result.current.entries.map(({ id }) => id)).toEqual([
      "entry-newer-created",
      "entry-duplicate",
      "entry-old",
    ]);
    expect(result.current.entries[1]?.character_id).toBe("character-a");
    expect(result.current.error).toBeNull();
    expect(characterIds).toEqual(["character-a", "character-b"]);
  });

  it("surfaces a partial failure while keeping entries from successful characters", async () => {
    server.use(
      http.get("/api/v1/diary/list", ({ request }) => {
        const characterId = new URL(request.url).searchParams.get("character_id")!;
        if (characterId === "character-b") {
          return HttpResponse.json(
            { detail: "character B diary unavailable" },
            { status: 503 },
          );
        }
        return HttpResponse.json({
          entries: [
            diaryEntry(
              "entry-a",
              characterId,
              "2026-03-15",
              "2026-03-15T10:00:00Z",
            ),
          ],
          total: 1,
        });
      }),
    );

    const { result } = renderHook(() =>
      useDiaryEntries(["character-a", "character-b"], 2026, 3),
    );

    await waitFor(() => {
      expect(result.current.error).toBe("character B diary unavailable");
    });

    expect(result.current.entries.map(({ id }) => id)).toEqual(["entry-a"]);
    expect(result.current.loading).toBe(false);
  });

  it("refreshes the current character month", async () => {
    let requestCount = 0;
    server.use(
      http.get("/api/v1/diary/list", () => {
        requestCount += 1;
        return HttpResponse.json({
          entries: [
            diaryEntry(
              `entry-${requestCount}`,
              "character-a",
              "2026-04-10",
              `2026-04-10T0${requestCount}:00:00Z`,
            ),
          ],
          total: 1,
        });
      }),
    );

    const { result } = renderHook(() =>
      useDiaryEntries(["character-a"], 2026, 4),
    );
    await waitFor(() => expect(result.current.entries[0]?.id).toBe("entry-1"));

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.entries[0]?.id).toBe("entry-2");
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("ignores late responses after the character set or month changes", async () => {
    const previousResponse = createDeferred<{ entries: DiaryEntry[]; total: number }>();
    server.use(
      http.get("/api/v1/diary/list", ({ request }) => {
        const url = new URL(request.url);
        if (url.searchParams.get("character_id") === "character-a") {
          return previousResponse.promise.then((body) => HttpResponse.json(body));
        }
        return HttpResponse.json({
          entries: [
            diaryEntry(
              "current-entry",
              "character-b",
              "2026-06-20",
              "2026-06-20T10:00:00Z",
            ),
          ],
          total: 1,
        });
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterIds, year, month }: {
        characterIds: readonly string[];
        year: number;
        month: number;
      }) => useDiaryEntries(characterIds, year, month),
      {
        initialProps: {
          characterIds: ["character-a"],
          year: 2026,
          month: 5,
        },
      },
    );
    await waitFor(() => expect(result.current.loading).toBe(true));

    rerender({ characterIds: ["character-b"], year: 2026, month: 6 });
    await waitFor(() => {
      expect(result.current.entries[0]?.id).toBe("current-entry");
    });

    previousResponse.resolve({
      entries: [
        diaryEntry(
          "stale-entry",
          "character-a",
          "2026-05-20",
          "2026-05-20T10:00:00Z",
        ),
      ],
      total: 1,
    });
    await act(async () => {
      await previousResponse.promise;
      await Promise.resolve();
    });

    expect(result.current.entries.map(({ id }) => id)).toEqual(["current-entry"]);
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("clears old-session entries and rejects a late response after account change", async () => {
    localStorage.clear();
    setTokens("account-a-access", "account-a-refresh");
    const accountAResponse = createDeferred<{ entries: DiaryEntry[]; total: number }>();
    const accountBResponse = createDeferred<{ entries: DiaryEntry[]; total: number }>();
    let accountBRequests = 0;
    server.use(
      http.get("/api/v1/diary/list", ({ request }) => {
        if (request.headers.get("authorization") === "Bearer account-b-access") {
          accountBRequests += 1;
          return accountBResponse.promise.then((body) => HttpResponse.json(body));
        }
        return accountAResponse.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(
      () => useDiaryEntries(["character-a"], 2026, 7),
      { wrapper: sessionWrapper },
    );
    await waitFor(() => expect(result.current.loading).toBe(true));

    act(() => setTokens("account-b-access", "account-b-refresh"));

    expect(result.current.entries).toEqual([]);
    expect(result.current.error).toBeNull();
    await waitFor(() => expect(accountBRequests).toBe(1));

    accountBResponse.resolve({
      entries: [
        diaryEntry(
          "account-b-entry",
          "character-a",
          "2026-07-20",
          "2026-07-20T10:00:00Z",
        ),
      ],
      total: 1,
    });
    await waitFor(() => {
      expect(result.current.entries[0]?.id).toBe("account-b-entry");
    });

    accountAResponse.resolve({
      entries: [
        diaryEntry(
          "account-a-entry",
          "character-a",
          "2026-07-10",
          "2026-07-10T10:00:00Z",
        ),
      ],
      total: 1,
    });
    await act(async () => {
      await accountAResponse.promise;
      await Promise.resolve();
    });

    expect(result.current.entries.map(({ id }) => id)).toEqual([
      "account-b-entry",
    ]);
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });
});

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
