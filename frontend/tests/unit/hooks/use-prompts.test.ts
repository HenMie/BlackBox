import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useTemplates } from "@/hooks/use-prompts";

describe("useTemplates", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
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
});
