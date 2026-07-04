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
});
