import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";

import {
  useAdminModelTaskDefaults,
  type AdminModelTaskDefault,
} from "@/hooks/use-admin-model-task-defaults";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { setTokens } from "@/lib/auth";
import { server } from "../../mocks/server";

function createDefault(id: string): AdminModelTaskDefault {
  return {
    id,
    task_type: "main_chat",
    model_preset_id: `${id}-preset`,
    preset_name: id,
    provider: "openai",
    model_name: "gpt-5.6-terra",
    preset_type: "text",
    is_configured: true,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

function createDeferred() {
  let resolve!: () => void;
  const promise = new Promise<void>((promiseResolve) => {
    resolve = promiseResolve;
  });
  return { promise, resolve };
}

describe("useAdminModelTaskDefaults", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("keeps existing defaults visible when refresh fails", async () => {
    server.use(
      http.get("/api/v1/admin/model-task-defaults", () =>
        HttpResponse.json([createDefault("configured-default")]),
      ),
    );
    const { result } = renderHook(() => useAdminModelTaskDefaults());
    await waitFor(() => expect(result.current.defaults).toHaveLength(1));

    server.use(
      http.get("/api/v1/admin/model-task-defaults", () =>
        HttpResponse.json(
          { detail: "task defaults temporarily unavailable" },
          { status: 503 },
        ),
      ),
    );
    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.defaults[0]?.id).toBe("configured-default");
    expect(result.current.error).toBe("task defaults temporarily unavailable");
    expect(result.current.loading).toBe(false);
  });

  it("clears old defaults and reloads them when the account changes", async () => {
    server.use(
      http.get("/api/v1/admin/model-task-defaults", () =>
        HttpResponse.json([createDefault("initial-account-default")]),
      ),
    );
    const { result } = renderHook(() => useAdminModelTaskDefaults(), {
      wrapper: SessionResetBoundary,
    });
    await waitFor(() => expect(result.current.defaults).toHaveLength(1));

    const previousResponse = createDeferred();
    const currentResponse = createDeferred();
    let requestCount = 0;
    server.use(
      http.get("/api/v1/admin/model-task-defaults", async () => {
        requestCount += 1;
        const isPreviousRequest = requestCount === 1;
        await (isPreviousRequest ? previousResponse.promise : currentResponse.promise);
        return HttpResponse.json([
          createDefault(
            isPreviousRequest ? "previous-account-default" : "current-account-default",
          ),
        ]);
      }),
    );

    let previousRefresh!: Promise<void>;
    act(() => {
      previousRefresh = result.current.refresh();
    });
    await waitFor(() => expect(requestCount).toBe(1));

    act(() => setTokens("account-b-access", "account-b-refresh"));
    expect(result.current.defaults).toEqual([]);
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBe("");
    await waitFor(() => expect(requestCount).toBe(2));

    await act(async () => {
      previousResponse.resolve();
      await previousRefresh;
    });
    expect(result.current.defaults).toEqual([]);

    currentResponse.resolve();
    await waitFor(() => {
      expect(result.current.defaults[0]?.id).toBe("current-account-default");
      expect(result.current.loading).toBe(false);
    });
  });
});
