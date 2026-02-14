import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { usePromptVariables } from "@/hooks/use-prompt-variables";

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
});
