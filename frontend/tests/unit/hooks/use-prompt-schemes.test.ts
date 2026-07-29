import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { invalidatePromptSchemeCache, usePromptSchemes } from "@/hooks/use-prompt-schemes";
import { runSessionResets } from "@/lib/session-reset";
import { server } from "../../mocks/server";

const promptScheme = {
  id: "scheme-chat-1",
  user_id: "user-1",
  name: "Default Chat",
  scope: "chat",
  template_id: "tpl-1",
  model_preset_id: null,
  temperature: 0.7,
  top_p: 1,
  max_tokens: 4096,
  reasoning_effort: null,
  enable_thinking: false,
  is_default: true,
  bound_character_count: 1,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("usePromptSchemes", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidatePromptSchemeCache();
  });

  afterEach(() => {
    invalidatePromptSchemeCache();
  });

  it("fetches prompt schemes for a scope", async () => {
    server.use(
      http.get("/api/v1/prompt-schemes", ({ request }) => {
        const url = new URL(request.url);
        expect(url.searchParams.get("scope")).toBe("chat");
        return HttpResponse.json([promptScheme]);
      }),
    );

    const { result } = renderHook(() => usePromptSchemes("chat"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.error).toBeNull();
    expect(result.current.schemes[0]?.name).toBe("Default Chat");
  });

  it("keeps the concrete API error when prompt scheme loading fails", async () => {
    server.use(
      http.get("/api/v1/prompt-schemes", () =>
        HttpResponse.json(
          { detail: "prompt scheme store offline" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => usePromptSchemes("chat"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.schemes).toEqual([]);
    expect(result.current.error).toBe("prompt scheme store offline");
  });

  it("keeps existing prompt schemes visible when refresh fails", async () => {
    server.use(
      http.get("/api/v1/prompt-schemes", () =>
        HttpResponse.json([promptScheme]),
      ),
    );

    const { result } = renderHook(() => usePromptSchemes("chat"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    server.use(
      http.get("/api/v1/prompt-schemes", () =>
        HttpResponse.json(
          { detail: "prompt schemes temporarily unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.schemes[0]?.name).toBe("Default Chat");
    expect(result.current.error).toBe("prompt schemes temporarily unavailable");
  });

  it("ignores delayed responses from a previous scope", async () => {
    const chatResponse = createDeferred<Array<typeof promptScheme>>();
    const diaryResponse = createDeferred<Array<typeof promptScheme>>();
    const requestedScopes: Array<string | null> = [];

    server.use(
      http.get("/api/v1/prompt-schemes", ({ request }) => {
        const url = new URL(request.url);
        const requestedScope = url.searchParams.get("scope");
        requestedScopes.push(requestedScope);
        const response = requestedScope === "chat" ? chatResponse : diaryResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ scope }) => usePromptSchemes(scope),
      { initialProps: { scope: "chat" as const } },
    );

    await waitFor(() => {
      expect(requestedScopes).toContain("chat");
    });

    rerender({ scope: "diary" });

    await waitFor(() => {
      expect(requestedScopes).toContain("diary");
    });

    diaryResponse.resolve([
      {
        ...promptScheme,
        id: "scheme-diary-1",
        name: "Default Diary",
        scope: "diary",
      },
    ]);

    await waitFor(() => {
      expect(result.current.schemes[0]?.name).toBe("Default Diary");
    });

    chatResponse.resolve([promptScheme]);
    await act(async () => {
      await chatResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.schemes[0]?.name).toBe("Default Diary");
    expect(result.current.schemes[0]?.scope).toBe("diary");
  });

  it("reloads prompt schemes for a new session and clears them on logout", async () => {
    let account = "account-a";
    let requestCount = 0;
    server.use(
      http.get("/api/v1/prompt-schemes", () => {
        requestCount += 1;
        return HttpResponse.json([{
          ...promptScheme,
          id: `${account}-scheme`,
          user_id: account,
        }]);
      }),
    );

    const view = renderHook(() => usePromptSchemes("chat"));
    await waitFor(() => {
      expect(view.result.current.schemes[0]?.id).toBe("account-a-scheme");
    });

    account = "account-b";
    act(() => runSessionResets());
    expect(view.result.current.schemes).toEqual([]);
    await waitFor(() => {
      expect(view.result.current.schemes[0]?.id).toBe("account-b-scheme");
    });
    expect(requestCount).toBe(2);

    localStorage.removeItem("blackbox_access_token");
    act(() => runSessionResets());
    expect(view.result.current.schemes).toEqual([]);
    expect(view.result.current.loading).toBe(false);
    await act(async () => {
      await Promise.resolve();
    });
    expect(requestCount).toBe(2);
  });
});
