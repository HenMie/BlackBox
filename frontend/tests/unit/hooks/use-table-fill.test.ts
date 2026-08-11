import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";
import {
  useTableFillSchemes,
  type TableFillScheme,
} from "@/hooks/use-table-fill";
import { runSessionResets } from "@/lib/session-reset";
import { server } from "../../mocks/server";

const accountAScheme: TableFillScheme = {
  id: "account-a-scheme",
  user_id: "account-a",
  name: "Account A",
  prompt_text: "",
  temperature: 0.7,
  is_default: true,
  blocks: [],
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

describe("useTableFillSchemes", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("clears old schemes and reloads them for the current session", async () => {
    let requestCount = 0;
    let releaseCurrentRequest!: () => void;
    const currentRequest = new Promise<void>((resolve) => {
      releaseCurrentRequest = resolve;
    });
    server.use(
      http.get("/api/v1/memory/table-fill/schemes", async () => {
        requestCount += 1;
        if (requestCount === 1) {
          return HttpResponse.json([accountAScheme]);
        }
        await currentRequest;
        return HttpResponse.json([{
          ...accountAScheme,
          id: "account-b-scheme",
          user_id: "account-b",
          name: "Account B",
        }]);
      }),
    );

    const { result } = renderHook(() => useTableFillSchemes("zh-CN"));
    await waitFor(() => {
      expect(result.current.schemes[0]?.id).toBe("account-a-scheme");
    });

    act(() => runSessionResets());
    expect(result.current.schemes).toEqual([]);
    expect(result.current.loading).toBe(true);

    await act(async () => {
      releaseCurrentRequest();
      await currentRequest;
    });
    await waitFor(() => {
      expect(result.current.schemes[0]?.id).toBe("account-b-scheme");
      expect(result.current.loading).toBe(false);
    });
    expect(requestCount).toBe(2);
  });

  it("clears schemes without reloading after logout", async () => {
    let requestCount = 0;
    server.use(
      http.get("/api/v1/memory/table-fill/schemes", () => {
        requestCount += 1;
        return HttpResponse.json([accountAScheme]);
      }),
    );
    const { result } = renderHook(() => useTableFillSchemes("zh-CN"));
    await waitFor(() => expect(result.current.schemes).toHaveLength(1));

    localStorage.removeItem("blackbox_access_token");
    act(() => runSessionResets());

    expect(result.current.schemes).toEqual([]);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBe("");
    expect(requestCount).toBe(1);
  });
});
