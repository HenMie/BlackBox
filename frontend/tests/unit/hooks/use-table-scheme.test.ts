import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { invalidateTableSchemeCache, useTableSchemes } from "@/hooks/use-table-scheme";
import { server } from "../../mocks/server";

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

  it("keeps the concrete API error when table scheme loading fails", async () => {
    server.use(
      http.get("/api/v1/memory/table-schemes", () =>
        HttpResponse.json(
          { detail: "table scheme store offline" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useTableSchemes());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.schemes).toEqual([]);
    expect(result.current.error).toBe("table scheme store offline");
  });

  it("keeps existing table schemes visible when refresh fails", async () => {
    const { result } = renderHook(() => useTableSchemes());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    server.use(
      http.get("/api/v1/memory/table-schemes", () =>
        HttpResponse.json(
          { detail: "table schemes temporarily unavailable" },
          { status: 503 },
        ),
      ),
    );

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.schemes[0]?.id).toBe("table-scheme-1");
    expect(result.current.error).toBe("table schemes temporarily unavailable");
  });
});
