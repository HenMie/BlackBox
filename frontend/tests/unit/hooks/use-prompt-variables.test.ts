import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { usePromptVariables } from "@/hooks/use-prompt-variables";
import { server } from "../../mocks/server";

describe("usePromptVariables", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("starts with loading true and empty namespaces", () => {
    const { result } = renderHook(() => usePromptVariables("chat"));

    expect(result.current.loading).toBe(true);
    expect(result.current.namespaces).toEqual([]);
    expect(result.current.error).toBeNull();
  });

  it("fetches variables on mount", async () => {
    const { result } = renderHook(() => usePromptVariables("chat"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.namespaces.length).toBeGreaterThan(0);
    expect(result.current.error).toBeNull();
  });

  it("returns namespaces with correct structure", async () => {
    const { result } = renderHook(() => usePromptVariables("chat"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    const ns = result.current.namespaces[0];
    expect(ns).toHaveProperty("namespace");
    expect(ns).toHaveProperty("description_key");
    expect(ns).toHaveProperty("variables");
    expect(Array.isArray(ns.variables)).toBe(true);
  });

  it("returns variables with correct structure", async () => {
    const { result } = renderHook(() => usePromptVariables("chat"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    const variable = result.current.namespaces[0].variables[0];
    expect(variable).toHaveProperty("key");
    expect(variable).toHaveProperty("full_key");
    expect(variable).toHaveProperty("description_key");
    expect(variable).toHaveProperty("scopes");
  });

  it("fetches without scope parameter", async () => {
    const { result } = renderHook(() => usePromptVariables());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.namespaces.length).toBeGreaterThan(0);
  });

  it("keeps the concrete API error when variable loading fails", async () => {
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json(
          { detail: "variable catalog unavailable" },
          { status: 503 },
        ),
      ),
    );
    const { result } = renderHook(() => usePromptVariables("chat"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.namespaces).toEqual([]);
    expect(result.current.error).toBe("variable catalog unavailable");
  });

  it("keeps existing namespaces visible when refresh fails", async () => {
    const { result } = renderHook(() => usePromptVariables("chat"));

    await waitFor(() => {
      expect(result.current.namespaces.length).toBeGreaterThan(0);
    });

    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json(
          { detail: "variable refresh failed" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.namespaces.length).toBeGreaterThan(0);
    expect(result.current.error).toBe("variable refresh failed");
  });
});
