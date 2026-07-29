import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import {
  invalidateTemplateCache,
  useTemplate,
  useTemplates,
  type PromptTemplate,
  type TemplateWithBlocks,
} from "@/hooks/use-prompts";
import { runSessionResets } from "@/lib/session-reset";
import { server } from "../../mocks/server";

const promptTemplate: PromptTemplate = {
  id: "tpl-1",
  user_id: "user-1",
  character_id: null,
  name: "Chat Template",
  scope: "chat",
  is_default: false,
  model_preset_id: null,
  temperature: 0.7,
  top_p: 1,
  max_tokens: 4096,
  reasoning_effort: null,
  enable_thinking: false,
  bound_character_count: 0,
  created_at: "2026-02-12T00:00:00Z",
  updated_at: "2026-02-12T00:00:00Z",
};

const templateWithBlocks: TemplateWithBlocks = {
  ...promptTemplate,
  blocks: [],
};

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("useTemplates", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidateTemplateCache();
  });

  it("fetches templates on mount", async () => {
    const { result } = renderHook(() => useTemplates());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // MSW handler returns empty array for templates
    expect(result.current.templates).toEqual([]);
  });

  it("starts with loading true and empty templates", () => {
    const { result } = renderHook(() => useTemplates());

    expect(result.current.loading).toBe(true);
    expect(result.current.templates).toEqual([]);
  });

  it("transitions from loading to loaded", async () => {
    const { result } = renderHook(() => useTemplates());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.loading).toBe(false);
  });

  it("refresh reloads templates", async () => {
    const { result } = renderHook(() => useTemplates());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.templates).toEqual([]);
  });

  it("passes scope as query param", async () => {
    const { result } = renderHook(() =>
      useTemplates("main_chat")
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // The hook should have made the API call without error
    expect(result.current.templates).toEqual([]);
  });

  it("keeps the concrete API error when templates fail to load", async () => {
    server.use(
      http.get("/api/v1/prompts/templates", () =>
        HttpResponse.json(
          { detail: "template registry unavailable" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useTemplates());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.templates).toEqual([]);
    expect(result.current.error).toBe("template registry unavailable");
  });

  it("keeps existing templates visible when refresh fails", async () => {
    server.use(
      http.get("/api/v1/prompts/templates", () =>
        HttpResponse.json([promptTemplate]),
      ),
    );
    const { result } = renderHook(() => useTemplates());

    await waitFor(() => {
      expect(result.current.templates).toHaveLength(1);
    });

    server.use(
      http.get("/api/v1/prompts/templates", () =>
        HttpResponse.json(
          { detail: "template refresh failed" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.templates[0]?.id).toBe("tpl-1");
    expect(result.current.error).toBe("template refresh failed");
  });

  it("ignores delayed template lists from a previous scope", async () => {
    const chatResponse = createDeferred<PromptTemplate[]>();
    const diaryResponse = createDeferred<PromptTemplate[]>();
    const requestedScopes: Array<string | null> = [];

    server.use(
      http.get("/api/v1/prompts/templates", ({ request }) => {
        const scope = new URL(request.url).searchParams.get("scope");
        requestedScopes.push(scope);
        const response = scope === "chat" ? chatResponse : diaryResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(({ scope }) => useTemplates(scope), {
      initialProps: { scope: "chat" },
    });

    await waitFor(() => {
      expect(requestedScopes).toContain("chat");
    });

    rerender({ scope: "diary" });

    await waitFor(() => {
      expect(requestedScopes).toContain("diary");
    });

    diaryResponse.resolve([
      {
        ...promptTemplate,
        id: "tpl-diary",
        name: "Diary Template",
        scope: "diary",
      },
    ]);

    await waitFor(() => {
      expect(result.current.templates[0]?.id).toBe("tpl-diary");
    });

    chatResponse.resolve([
      {
        ...promptTemplate,
        id: "tpl-chat",
        name: "Chat Template",
        scope: "chat",
      },
    ]);

    await act(async () => {
      await chatResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.templates[0]?.id).toBe("tpl-diary");
  });
});

describe("useTemplate", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("keeps the concrete API error when template loading fails", async () => {
    server.use(
      http.get("/api/v1/prompts/templates/:id", () =>
        HttpResponse.json(
          { detail: "template unavailable" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useTemplate("tpl-1"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.template).toBeNull();
    expect(result.current.error).toBe("template unavailable");
  });

  it("keeps the existing template visible when silent refresh fails", async () => {
    server.use(
      http.get("/api/v1/prompts/templates/:id", () =>
        HttpResponse.json(templateWithBlocks),
      ),
    );
    const { result } = renderHook(() => useTemplate("tpl-1"));

    await waitFor(() => {
      expect(result.current.template?.id).toBe("tpl-1");
    });

    server.use(
      http.get("/api/v1/prompts/templates/:id", () =>
        HttpResponse.json(
          { detail: "template refresh failed" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh({ silent: true });
    });

    expect(result.current.template?.id).toBe("tpl-1");
    expect(result.current.error).toBe("template refresh failed");
  });

  it("ignores delayed template detail from a previous template id", async () => {
    const firstResponse = createDeferred<TemplateWithBlocks>();
    const secondResponse = createDeferred<TemplateWithBlocks>();
    const requestedIds: string[] = [];

    server.use(
      http.get("/api/v1/prompts/templates/:id", ({ params }) => {
        const id = String(params.id);
        requestedIds.push(id);
        const response = id === "tpl-1" ? firstResponse : secondResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ templateId }) => useTemplate(templateId),
      {
        initialProps: { templateId: "tpl-1" },
      },
    );

    await waitFor(() => {
      expect(requestedIds).toContain("tpl-1");
    });

    rerender({ templateId: "tpl-2" });

    await waitFor(() => {
      expect(requestedIds).toContain("tpl-2");
    });

    secondResponse.resolve({
      ...templateWithBlocks,
      id: "tpl-2",
      name: "Second Template",
    });

    await waitFor(() => {
      expect(result.current.template?.id).toBe("tpl-2");
    });

    firstResponse.resolve({
      ...templateWithBlocks,
      id: "tpl-1",
      name: "First Template",
    });

    await act(async () => {
      await firstResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.template?.id).toBe("tpl-2");
  });

  it("reloads account-level templates but waits for a new detail id after session reset", async () => {
    let account = "account-a";
    let listRequests = 0;
    let detailRequests = 0;
    server.use(
      http.get("/api/v1/prompts/templates", () => {
        listRequests += 1;
        return HttpResponse.json([{
          ...promptTemplate,
          id: `${account}-list`,
          user_id: account,
        }]);
      }),
      http.get("/api/v1/prompts/templates/:id", ({ params }) => {
        detailRequests += 1;
        return HttpResponse.json({
          ...templateWithBlocks,
          id: String(params.id),
          user_id: account,
        });
      }),
    );

    const views = renderHook(
      ({ templateId }) => ({
        list: useTemplates("chat"),
        detail: useTemplate(templateId),
      }),
      { initialProps: { templateId: "account-a-detail" } },
    );
    await waitFor(() => {
      expect(views.result.current.list.templates[0]?.id).toBe("account-a-list");
      expect(views.result.current.detail.template?.id).toBe("account-a-detail");
    });

    account = "account-b";
    act(() => runSessionResets());
    expect(views.result.current.list.templates).toEqual([]);
    expect(views.result.current.detail.template).toBeNull();
    expect(views.result.current.detail.loading).toBe(false);
    expect(detailRequests).toBe(1);

    await waitFor(() => {
      expect(views.result.current.list.templates[0]?.id).toBe("account-b-list");
    });
    expect(listRequests).toBe(2);
    expect(detailRequests).toBe(1);

    views.rerender({ templateId: "account-b-detail" });
    await waitFor(() => {
      expect(views.result.current.detail.template?.id).toBe("account-b-detail");
    });

    const requestsBeforeLogout = { listRequests, detailRequests };
    localStorage.removeItem("blackbox_access_token");
    act(() => runSessionResets());
    expect(views.result.current.list.templates).toEqual([]);
    expect(views.result.current.list.loading).toBe(false);
    expect(views.result.current.detail.template).toBeNull();
    expect(views.result.current.detail.loading).toBe(false);
    await act(async () => {
      await Promise.resolve();
    });
    expect({ listRequests, detailRequests }).toEqual(requestsBeforeLogout);
  });
});
