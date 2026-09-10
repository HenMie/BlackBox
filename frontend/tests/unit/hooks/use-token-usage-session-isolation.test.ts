import { createElement, type ReactNode } from "react";
import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import {
  useTokenHistory,
  useTokenSummary,
  type TokenUsageEntry,
  type TokenUsageSummary,
} from "@/hooks/use-token-usage";
import { clearTokens, setTokens } from "@/lib/auth";
import { server } from "../../mocks/server";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((next, fail) => {
    resolve = next;
    reject = fail;
  });
  return { promise, resolve, reject };
}

function wrapper({ children }: Readonly<{ children: ReactNode }>) {
  return createElement(SessionResetBoundary, null, children);
}

function buildEntry(id: string): TokenUsageEntry {
  return {
    id,
    conversation_id: null,
    provider: "openai",
    model: "gpt-5.6-terra",
    task_type: "main_chat",
    prompt_tokens: 10,
    completion_tokens: 5,
    total_tokens: 15,
    estimated_cost: 0.001,
    created_at: "2026-07-30T00:00:00Z",
  };
}

function buildSummary(date: string): TokenUsageSummary {
  return {
    date,
    task_type: "main_chat",
    prompt_tokens: 10,
    completion_tokens: 5,
    total_tokens: 15,
    estimated_cost: 0.001,
  };
}

function bearerToken(request: Request) {
  return request.headers.get("authorization");
}

describe("token usage session isolation", () => {
  beforeEach(() => {
    localStorage.clear();
    setTokens("account-a-access", "account-a-refresh");
  });

  it("clears history, reloads the last query, and rejects a delayed previous-account response", async () => {
    const oldResponse = createDeferred<TokenUsageEntry[]>();
    const nextResponse = createDeferred<TokenUsageEntry[]>();
    const nextQueries: string[] = [];
    let accountARequests = 0;

    server.use(
      http.get("/api/v1/usage/tokens/history", ({ request }) => {
        if (bearerToken(request) === "Bearer account-b-access") {
          nextQueries.push(new URL(request.url).search);
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        accountARequests += 1;
        if (accountARequests === 1) {
          return HttpResponse.json([buildEntry("account-a-entry")]);
        }
        return oldResponse.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useTokenHistory(), { wrapper });
    const query = {
      from_date: "2026-06-01",
      to_date: "2026-06-30",
      limit: 50,
      offset: 50,
    };

    await act(async () => {
      await result.current.fetch(query);
    });
    expect(result.current.entries[0]?.id).toBe("account-a-entry");

    act(() => {
      void result.current.fetch(query);
    });
    await waitFor(() => expect(accountARequests).toBe(2));

    act(() => setTokens("account-b-access", "account-b-refresh"));

    expect(result.current.entries).toEqual([]);
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBeNull();
    await waitFor(() => expect(nextQueries).toHaveLength(1));
    expect(nextQueries[0]).toContain("from_date=2026-06-01");
    expect(nextQueries[0]).toContain("to_date=2026-06-30");
    expect(nextQueries[0]).toContain("limit=50");
    expect(nextQueries[0]).toContain("offset=50");

    oldResponse.resolve([buildEntry("stale-account-a-entry")]);
    await act(async () => {
      await oldResponse.promise;
      await Promise.resolve();
    });
    expect(result.current.entries).toEqual([]);
    expect(result.current.error).toBeNull();

    nextResponse.resolve([buildEntry("account-b-entry")]);
    await waitFor(() => {
      expect(result.current.entries[0]?.id).toBe("account-b-entry");
    });
    expect(result.current.loading).toBe(false);
  });

  it("clears history on logout without reloading or accepting the delayed response", async () => {
    const oldResponse = createDeferred<TokenUsageEntry[]>();
    let requestCount = 0;

    server.use(
      http.get("/api/v1/usage/tokens/history", () => {
        requestCount += 1;
        if (requestCount === 1) {
          return HttpResponse.json([buildEntry("account-a-entry")]);
        }
        return oldResponse.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useTokenHistory(), { wrapper });
    await act(async () => {
      await result.current.fetch({ limit: 50 });
    });

    act(() => {
      void result.current.fetch({ limit: 50 });
    });
    await waitFor(() => expect(requestCount).toBe(2));
    act(() => clearTokens());

    expect(result.current.entries).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
    expect(requestCount).toBe(2);

    oldResponse.resolve([buildEntry("stale-account-a-entry")]);
    await act(async () => {
      await oldResponse.promise;
      await Promise.resolve();
    });
    expect(result.current.entries).toEqual([]);
    expect(result.current.error).toBeNull();
  });

  it("keeps the latest history result when an older fetch resolves later", async () => {
    const olderResponse = createDeferred<TokenUsageEntry[]>();
    const newerResponse = createDeferred<TokenUsageEntry[]>();

    server.use(
      http.get("/api/v1/usage/tokens/history", ({ request }) => {
        const offset = new URL(request.url).searchParams.get("offset");
        const response = offset === "50" ? newerResponse : olderResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useTokenHistory());
    act(() => {
      void result.current.fetch({ offset: 0 });
      void result.current.fetch({ offset: 50 });
    });

    newerResponse.resolve([buildEntry("newer-entry")]);
    await waitFor(() => expect(result.current.entries[0]?.id).toBe("newer-entry"));

    olderResponse.resolve([buildEntry("older-entry")]);
    await act(async () => {
      await olderResponse.promise;
      await Promise.resolve();
    });
    expect(result.current.entries[0]?.id).toBe("newer-entry");
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("clears history immediately when the query changes", async () => {
    const nextResponse = createDeferred<TokenUsageEntry[]>();

    server.use(
      http.get("/api/v1/usage/tokens/history", ({ request }) => {
        const offset = new URL(request.url).searchParams.get("offset");
        if (offset === "50") {
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        return HttpResponse.json([buildEntry("first-page-entry")]);
      }),
    );

    const { result } = renderHook(() => useTokenHistory());
    await act(async () => {
      await result.current.fetch({ offset: 0 });
    });
    expect(result.current.entries[0]?.id).toBe("first-page-entry");

    act(() => {
      void result.current.fetch({ offset: 50 });
    });

    expect(result.current.entries).toEqual([]);
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBeNull();

    nextResponse.resolve([buildEntry("second-page-entry")]);
    await waitFor(() => expect(result.current.entries[0]?.id).toBe("second-page-entry"));
  });

  it("keeps loading ownership with a newer fetch when an older fetch fails", async () => {
    const olderResponse = createDeferred<TokenUsageEntry[]>();
    const newerResponse = createDeferred<TokenUsageEntry[]>();

    server.use(
      http.get("/api/v1/usage/tokens/history", ({ request }) => {
        const offset = new URL(request.url).searchParams.get("offset");
        const response = offset === "50" ? newerResponse : olderResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useTokenHistory());
    act(() => {
      void result.current.fetch({ offset: 0 });
      void result.current.fetch({ offset: 50 });
    });

    olderResponse.reject(new Error("older request failed"));
    await act(async () => {
      await olderResponse.promise.catch(() => undefined);
      await Promise.resolve();
    });
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBeNull();

    newerResponse.resolve([buildEntry("newer-entry")]);
    await waitFor(() => expect(result.current.entries[0]?.id).toBe("newer-entry"));
    expect(result.current.loading).toBe(false);
  });

  it("clears summary, reloads the last query, and rejects a delayed previous-account response", async () => {
    const oldResponse = createDeferred<TokenUsageSummary[]>();
    const nextResponse = createDeferred<TokenUsageSummary[]>();
    let accountARequests = 0;
    let accountBRequests = 0;

    server.use(
      http.get("/api/v1/usage/tokens/summary", ({ request }) => {
        if (bearerToken(request) === "Bearer account-b-access") {
          accountBRequests += 1;
          expect(new URL(request.url).searchParams.get("from_date")).toBe("2026-06-01");
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        accountARequests += 1;
        if (accountARequests === 1) {
          return HttpResponse.json([buildSummary("2026-06-01")]);
        }
        return oldResponse.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useTokenSummary(), { wrapper });
    const query = { from_date: "2026-06-01", to_date: "2026-06-30" };
    await act(async () => {
      await result.current.fetch(query);
    });

    act(() => {
      void result.current.fetch(query);
    });
    await waitFor(() => expect(accountARequests).toBe(2));
    act(() => setTokens("account-b-access", "account-b-refresh"));

    expect(result.current.summary).toEqual([]);
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBeNull();
    await waitFor(() => expect(accountBRequests).toBe(1));

    oldResponse.resolve([buildSummary("stale-account-a")]);
    await act(async () => {
      await oldResponse.promise;
      await Promise.resolve();
    });
    expect(result.current.summary).toEqual([]);

    nextResponse.resolve([buildSummary("2026-06-02")]);
    await waitFor(() => expect(result.current.summary[0]?.date).toBe("2026-06-02"));
    expect(result.current.loading).toBe(false);
  });

  it("clears summary on logout without reloading or accepting the delayed response", async () => {
    const oldResponse = createDeferred<TokenUsageSummary[]>();
    let requestCount = 0;

    server.use(
      http.get("/api/v1/usage/tokens/summary", () => {
        requestCount += 1;
        if (requestCount === 1) {
          return HttpResponse.json([buildSummary("2026-06-01")]);
        }
        return oldResponse.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useTokenSummary(), { wrapper });
    const query = { from_date: "2026-06-01", to_date: "2026-06-30" };
    await act(async () => {
      await result.current.fetch(query);
    });
    act(() => {
      void result.current.fetch(query);
    });
    await waitFor(() => expect(requestCount).toBe(2));

    act(() => clearTokens());

    expect(result.current.summary).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
    expect(result.current.isCurrentQuery(query)).toBe(false);
    expect(requestCount).toBe(2);

    oldResponse.resolve([buildSummary("stale-account-a")]);
    await act(async () => {
      await oldResponse.promise;
      await Promise.resolve();
    });
    expect(result.current.summary).toEqual([]);
  });

  it("keeps the latest summary result when an older fetch resolves later", async () => {
    const olderResponse = createDeferred<TokenUsageSummary[]>();
    const newerResponse = createDeferred<TokenUsageSummary[]>();

    server.use(
      http.get("/api/v1/usage/tokens/summary", ({ request }) => {
        const fromDate = new URL(request.url).searchParams.get("from_date");
        const response = fromDate === "2026-07-01" ? newerResponse : olderResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useTokenSummary());
    act(() => {
      void result.current.fetch({ from_date: "2026-06-01" });
      void result.current.fetch({ from_date: "2026-07-01" });
    });

    newerResponse.resolve([buildSummary("newer-summary")]);
    await waitFor(() => expect(result.current.summary[0]?.date).toBe("newer-summary"));

    olderResponse.resolve([buildSummary("older-summary")]);
    await act(async () => {
      await olderResponse.promise;
      await Promise.resolve();
    });
    expect(result.current.summary[0]?.date).toBe("newer-summary");
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("identifies and clears a changed summary query before its response arrives", async () => {
    const nextResponse = createDeferred<TokenUsageSummary[]>();
    const firstQuery = { from_date: "2026-06-01", to_date: "2026-06-30" };
    const nextQuery = { from_date: "2026-07-01", to_date: "2026-07-31" };

    server.use(
      http.get("/api/v1/usage/tokens/summary", ({ request }) => {
        const fromDate = new URL(request.url).searchParams.get("from_date");
        if (fromDate === "2026-07-01") {
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        return HttpResponse.json([buildSummary("first-summary")]);
      }),
    );

    const { result } = renderHook(() => useTokenSummary());
    await act(async () => {
      await result.current.fetch(firstQuery);
    });
    expect(result.current.isCurrentQuery(firstQuery)).toBe(true);
    expect(result.current.isCurrentQuery(nextQuery)).toBe(false);

    act(() => {
      void result.current.fetch(nextQuery);
    });

    expect(result.current.isCurrentQuery(nextQuery)).toBe(true);
    expect(result.current.summary).toEqual([]);
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBeNull();

    nextResponse.resolve([buildSummary("next-summary")]);
    await waitFor(() => expect(result.current.summary[0]?.date).toBe("next-summary"));
  });

  it("keeps summary loading ownership with a newer fetch when an older fetch fails", async () => {
    const olderResponse = createDeferred<TokenUsageSummary[]>();
    const newerResponse = createDeferred<TokenUsageSummary[]>();

    server.use(
      http.get("/api/v1/usage/tokens/summary", ({ request }) => {
        const fromDate = new URL(request.url).searchParams.get("from_date");
        const response = fromDate === "2026-07-01" ? newerResponse : olderResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useTokenSummary());
    act(() => {
      void result.current.fetch({ from_date: "2026-06-01" });
      void result.current.fetch({ from_date: "2026-07-01" });
    });

    olderResponse.reject(new Error("older summary failed"));
    await act(async () => {
      await olderResponse.promise.catch(() => undefined);
      await Promise.resolve();
    });
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBeNull();

    newerResponse.resolve([buildSummary("newer-summary")]);
    await waitFor(() => expect(result.current.summary[0]?.date).toBe("newer-summary"));
    expect(result.current.loading).toBe(false);
  });

  it("unregisters session resets and invalidates requests on unmount", async () => {
    const oldResponse = createDeferred<TokenUsageEntry[]>();
    let accountARequests = 0;
    let accountBRequests = 0;

    server.use(
      http.get("/api/v1/usage/tokens/history", ({ request }) => {
        if (bearerToken(request) === "Bearer account-b-access") {
          accountBRequests += 1;
          return HttpResponse.json([buildEntry("account-b-entry")]);
        }
        accountARequests += 1;
        return oldResponse.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, unmount } = renderHook(() => useTokenHistory(), { wrapper });
    act(() => {
      void result.current.fetch({ limit: 50 });
    });
    await waitFor(() => expect(accountARequests).toBe(1));

    unmount();
    act(() => setTokens("account-b-access", "account-b-refresh"));
    expect(accountBRequests).toBe(0);

    oldResponse.resolve([buildEntry("stale-account-a-entry")]);
    await act(async () => {
      await oldResponse.promise;
      await Promise.resolve();
    });
    expect(accountBRequests).toBe(0);
  });
});
