import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import {
  useMomentActions,
  useMomentsFeed,
  type Moment,
  type MomentInteraction,
} from "@/hooks/use-moments";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { clearTokens, setTokens } from "@/lib/auth";
import { AuthSessionChangedError } from "@/lib/session-reset";
import { server } from "../../mocks/server";

const createMoment = (id: string, characterId: string, content: string): Moment => ({
  id,
  user_id: "00000000-0000-0000-0000-000000000001",
  character_id: characterId,
  content,
  trigger_type: "random",
  published_at: "2026-01-15T10:00:00Z",
  created_at: "2026-01-15T10:00:00Z",
  media: [],
  interactions: [],
  like_count: 0,
  comment_count: 0,
  user_liked: false,
});

function createDeferred() {
  let resolve!: () => void;
  const promise = new Promise<void>((promiseResolve) => {
    resolve = promiseResolve;
  });
  return { promise, resolve };
}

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

  it("passes an opaque composite cursor unchanged to the next page", async () => {
    const cursor = JSON.stringify({
      published_at: "2026-01-15T10:00:00Z",
      id: "00000000-0000-0000-0000-000000000201",
    });
    const receivedCursors: Array<string | null> = [];
    server.use(
      http.get("/api/v1/moments/feed", ({ request }) => {
        const requestCursor = new URL(request.url).searchParams.get("cursor");
        receivedCursors.push(requestCursor);
        return HttpResponse.json({
          moments: [
            createMoment(
              requestCursor ? "second-page" : "first-page",
              "character-1",
              requestCursor ? "Second page" : "First page",
            ),
          ],
          next_cursor: requestCursor ? null : cursor,
        });
      }),
    );
    const { result } = renderHook(() => useMomentsFeed());

    await act(async () => {
      await result.current.loadMore();
    });
    await act(async () => {
      await result.current.loadMore();
    });

    expect(receivedCursors).toEqual([null, cursor]);
    expect(result.current.moments.map((moment) => moment.id)).toEqual([
      "first-page",
      "second-page",
    ]);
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

  it("does not issue duplicate requests when loadMore reenters before render commit", async () => {
    let requestCount = 0;
    server.use(
      http.get("/api/v1/moments/feed", () => {
        requestCount += 1;
        return HttpResponse.json({
          moments: [createMoment("moment-1", "character-1", "First page")],
          next_cursor: null,
        });
      }),
    );
    const { result } = renderHook(() => useMomentsFeed());

    let firstRequest!: Promise<void>;
    let secondRequest!: Promise<void>;
    act(() => {
      firstRequest = result.current.loadMore();
      secondRequest = result.current.loadMore();
    });

    await act(async () => {
      await Promise.all([firstRequest, secondRequest]);
    });

    expect(requestCount).toBe(1);
    expect(result.current.moments).toHaveLength(1);
    expect(result.current.loading).toBe(false);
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

  it("clears feed state when the selected character changes", async () => {
    const firstCharacterId = "00000000-0000-0000-0000-000000000101";
    const secondCharacterId = "00000000-0000-0000-0000-000000000102";

    server.use(
      http.get("/api/v1/moments/feed", ({ request }) => {
        const url = new URL(request.url);
        const characterId = url.searchParams.get("character_id") ?? firstCharacterId;

        return HttpResponse.json({
          moments: [
            createMoment(
              `${characterId}-moment`,
              characterId,
              `${characterId} moment`,
            ),
          ],
          next_cursor: null,
        });
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMomentsFeed(characterId),
      { initialProps: { characterId: firstCharacterId } },
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.moments).toHaveLength(1);
    expect(result.current.moments[0].character_id).toBe(firstCharacterId);

    rerender({ characterId: secondCharacterId });

    await waitFor(() => {
      expect(result.current.moments).toEqual([]);
    });

    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("ignores delayed feed responses from the previous character", async () => {
    const firstCharacterId = "00000000-0000-0000-0000-000000000201";
    const secondCharacterId = "00000000-0000-0000-0000-000000000202";
    let releaseResponse!: () => void;
    let markRequestStarted!: () => void;
    const requestStarted = new Promise<void>((resolve) => {
      markRequestStarted = resolve;
    });

    server.use(
      http.get("/api/v1/moments/feed", async ({ request }) => {
        const url = new URL(request.url);
        const characterId = url.searchParams.get("character_id");
        if (characterId === firstCharacterId) {
          markRequestStarted();
          await new Promise<void>((resolve) => {
            releaseResponse = resolve;
          });
        }

        return HttpResponse.json({
          moments: [
            createMoment(
              `${characterId ?? "all"}-moment`,
              characterId ?? firstCharacterId,
              `${characterId ?? "all"} moment`,
            ),
          ],
          next_cursor: null,
        });
      }),
    );

    const { result, rerender } = renderHook(
      ({ characterId }) => useMomentsFeed(characterId),
      { initialProps: { characterId: firstCharacterId } },
    );

    let refreshPromise!: Promise<void>;
    act(() => {
      refreshPromise = result.current.refresh();
    });

    await requestStarted;
    rerender({ characterId: secondCharacterId });

    await waitFor(() => {
      expect(result.current.moments).toEqual([]);
    });

    await act(async () => {
      releaseResponse();
      await refreshPromise;
    });

    expect(result.current.moments).toEqual([]);
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("clears the default feed and reloads it when the account changes", async () => {
    let account = "account-a";
    const currentResponse = createDeferred();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/moments/feed", async () => {
        requestCount += 1;
        if (account === "account-b") await currentResponse.promise;
        return HttpResponse.json({
          moments: [createMoment(`${account}-moment`, `${account}-character`, account)],
          next_cursor: null,
        });
      }),
    );

    const { result } = renderHook(() => useMomentsFeed(), {
      wrapper: SessionResetBoundary,
    });
    await act(async () => {
      await result.current.refresh();
    });
    expect(result.current.moments[0]?.id).toBe("account-a-moment");

    account = "account-b";
    act(() => setTokens("account-b-access", "account-b-refresh"));

    expect(result.current.moments).toEqual([]);
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBeNull();
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      currentResponse.resolve();
      await currentResponse.promise;
    });
    await waitFor(() => {
      expect(result.current.moments[0]?.id).toBe("account-b-moment");
      expect(result.current.loading).toBe(false);
    });
  });

  it("ignores a delayed default-feed response from the previous account", async () => {
    const previousResponse = createDeferred();
    const currentResponse = createDeferred();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/moments/feed", async () => {
        requestCount += 1;
        const isPreviousRequest = requestCount === 1;
        await (isPreviousRequest ? previousResponse.promise : currentResponse.promise);
        const account = isPreviousRequest ? "account-a" : "account-b";
        return HttpResponse.json({
          moments: [createMoment(`${account}-moment`, `${account}-character`, account)],
          next_cursor: null,
        });
      }),
    );

    const { result } = renderHook(() => useMomentsFeed(), {
      wrapper: SessionResetBoundary,
    });
    let previousRefresh!: Promise<void>;
    act(() => {
      previousRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(1));

    act(() => setTokens("account-b-access", "account-b-refresh"));
    await waitFor(() => expect(requestCount).toBe(2));

    currentResponse.resolve();
    await waitFor(() => {
      expect(result.current.moments[0]?.id).toBe("account-b-moment");
    });

    await act(async () => {
      previousResponse.resolve();
      await previousRefresh;
    });
    expect(result.current.moments[0]?.id).toBe("account-b-moment");
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("clears the default feed on logout without reloading", async () => {
    const responseGate = createDeferred();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/moments/feed", async () => {
        requestCount += 1;
        await responseGate.promise;
        return HttpResponse.json({
          moments: [createMoment("account-a-moment", "account-a-character", "account-a")],
          next_cursor: null,
        });
      }),
    );

    const { result } = renderHook(() => useMomentsFeed(), {
      wrapper: SessionResetBoundary,
    });
    let previousRefresh!: Promise<void>;
    act(() => {
      previousRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(1));

    act(() => clearTokens());

    expect(result.current.moments).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
    expect(requestCount).toBe(1);

    await act(async () => {
      responseGate.resolve();
      await previousRefresh;
    });
    expect(result.current.moments).toEqual([]);
    expect(result.current.error).toBeNull();
    expect(requestCount).toBe(1);
  });
});

describe("useMomentActions", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "account-a-token");
  });

  it("replays the supplied original identity and idempotency key without resolving a new profile", async () => {
    const requests: Array<{ key: string | null; body: unknown }> = [];
    server.use(http.post("/api/v1/moments/:momentId/comment", async ({ request }) => {
      requests.push({ key: request.headers.get("Idempotency-Key"), body: await request.json() });
      return HttpResponse.json({ id: "comment" });
    }));
    const view = renderHook(() => useMomentActions());
    const intent = { key: "original", profileId: "original-profile", profileName: "Alice", content: "Original text", revision: "draft" };
    await act(async () => {
      await view.result.current.addComment("moment", intent);
      await view.result.current.addComment("moment", intent);
    });
    expect(requests).toEqual(Array(2).fill({ key: "original", body: { content: "Original text", user_profile_id: "original-profile" } }));
  });

  it("rejects interactions returned after the authenticated session changes", async () => {
    const responseGate = createDeferred();
    let requestCount = 0;
    const interaction: MomentInteraction = {
      id: "account-a-interaction",
      moment_id: "moment-1",
      user_id: "account-a",
      interaction_type: "comment",
      content: "account a comment",
      actor_type: "user",
      created_at: "2026-08-11T00:00:00Z",
    };
    server.use(
      http.get("/api/v1/moments/:momentId/interactions", async () => {
        requestCount += 1;
        await responseGate.promise;
        return HttpResponse.json([interaction]);
      }),
    );

    const view = renderHook(() => useMomentActions(), {
      wrapper: SessionResetBoundary,
    });
    let interactionsRequest!: Promise<MomentInteraction[]>;
    act(() => {
      interactionsRequest = view.result.current.loadInteractions("moment-1");
    });
    await waitFor(() => expect(requestCount).toBe(1));

    act(() => setTokens("account-b-access", "account-b-refresh"));

    const staleRequestRejection = expect(interactionsRequest).rejects.toBeInstanceOf(
      AuthSessionChangedError,
    );
    responseGate.resolve();
    await act(async () => {
      await staleRequestRejection;
    });
  });

  it("resets acting and rejects a comment completed in another session", async () => {
    const previousResponseGate = createDeferred();
    const currentResponseGate = createDeferred();
    let requestCount = 0;
    server.use(
      http.post("/api/v1/moments/:momentId/comment", async ({ params }) => {
        requestCount += 1;
        const isPreviousAccount = requestCount === 1;
        await (isPreviousAccount
          ? previousResponseGate.promise
          : currentResponseGate.promise);
        return HttpResponse.json({
          id: isPreviousAccount ? "account-a-comment" : "account-b-comment",
          moment_id: String(params.momentId),
          user_id: isPreviousAccount ? "account-a" : "account-b",
          interaction_type: "comment",
          content: isPreviousAccount ? "account a comment" : "account b comment",
          actor_type: "user",
          created_at: "2026-08-11T00:00:00Z",
        } satisfies MomentInteraction);
      }),
    );

    const view = renderHook(() => useMomentActions(), {
      wrapper: SessionResetBoundary,
    });
    let commentRequest!: Promise<MomentInteraction>;
    act(() => {
      commentRequest = view.result.current.addComment("moment-1", {
        content: "account a comment", profileId: "profile-a", profileName: "Alice", key: "request-a", revision: "a",
      });
    });
    await waitFor(() => {
      expect(requestCount).toBe(1);
      expect(view.result.current.acting).toBe(true);
    });

    act(() => setTokens("account-b-access", "account-b-refresh"));
    expect(view.result.current.acting).toBe(false);

    let currentCommentRequest!: Promise<MomentInteraction>;
    act(() => {
      currentCommentRequest = view.result.current.addComment("moment-1", {
        content: "account b comment", profileId: "profile-b", profileName: "Bob", key: "request-b", revision: "b",
      });
    });
    await waitFor(() => {
      expect(requestCount).toBe(2);
      expect(view.result.current.acting).toBe(true);
    });

    const staleRequestRejection = expect(commentRequest).rejects.toBeInstanceOf(
      AuthSessionChangedError,
    );
    previousResponseGate.resolve();
    await act(async () => {
      await staleRequestRejection;
    });
    expect(view.result.current.acting).toBe(true);

    currentResponseGate.resolve();
    let currentComment!: MomentInteraction;
    await act(async () => {
      currentComment = await currentCommentRequest;
    });
    expect(currentComment.user_id).toBe("account-b");
    expect(view.result.current.acting).toBe(false);
  });

  it("sends an explicit target when replaying likes and unlikes", async () => {
    const targets: boolean[] = [];
    server.use(http.put("/api/v1/moments/:momentId/like", async ({ request }) => {
      const body = await request.json() as { liked: boolean };
      targets.push(body.liked);
      return HttpResponse.json(body);
    }));
    const view = renderHook(() => useMomentActions());
    await act(async () => {
      expect(await view.result.current.setLike("moment-1", true)).toBe(true);
      expect(await view.result.current.setLike("moment-1", true)).toBe(true);
      expect(await view.result.current.setLike("moment-1", false)).toBe(false);
      expect(await view.result.current.setLike("moment-1", false)).toBe(false);
    });
    expect(targets).toEqual([true, true, false, false]);
  });

  it("keeps acting true until all same-session actions finish", async () => {
    const firstResponseGate = createDeferred();
    const secondResponseGate = createDeferred();
    let requestCount = 0;
    server.use(
      http.put("/api/v1/moments/:momentId/like", async () => {
        requestCount += 1;
        await (requestCount === 1
          ? firstResponseGate.promise
          : secondResponseGate.promise);
        return HttpResponse.json({ liked: true });
      }),
    );

    const view = renderHook(() => useMomentActions());
    let firstAction!: Promise<boolean>;
    let secondAction!: Promise<boolean>;
    act(() => {
      firstAction = view.result.current.setLike("moment-1", true);
      secondAction = view.result.current.setLike("moment-2", true);
    });
    await waitFor(() => {
      expect(requestCount).toBe(2);
      expect(view.result.current.acting).toBe(true);
    });

    firstResponseGate.resolve();
    await act(async () => {
      await firstAction;
    });
    expect(view.result.current.acting).toBe(true);

    secondResponseGate.resolve();
    await act(async () => {
      await secondAction;
    });
    expect(view.result.current.acting).toBe(false);
  });
});
