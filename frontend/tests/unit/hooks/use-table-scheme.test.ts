import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { invalidateTableSchemeCache, useTableSchemes } from "@/hooks/use-table-scheme";

describe("useTableSchemes", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidateTableSchemeCache();
  });

  afterEach(() => {
    invalidateTableSchemeCache();
  });

  it("fetches schemes on mount", async () => {
    const { result } = renderHook(() => useTableSchemes());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.error).toBeNull();
    expect(result.current.schemes).toHaveLength(1);
    expect(result.current.schemes[0].id).toBe("table-scheme-1");
  });

  it("deduplicates concurrent initial table scheme requests", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");

    const first = renderHook(() => useTableSchemes());
    const second = renderHook(() => useTableSchemes());

    await waitFor(() => expect(first.result.current.loading).toBe(false));
    await waitFor(() => expect(second.result.current.loading).toBe(false));

    const schemeCalls = fetchSpy.mock.calls.filter(([url]) =>
      typeof url === "string" && url.includes("/v1/memory/table-schemes")
    );
    expect(schemeCalls).toHaveLength(1);
  });
});
