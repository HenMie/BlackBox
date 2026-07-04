import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { useAdminErrorLogDetail, type ErrorLog } from "@/hooks/use-admin-error-logs";
import { server } from "../../mocks/server";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function buildErrorLog(id: string): ErrorLog {
  return {
    id,
    level: "error",
    source: "backend",
    message: `${id} failed`,
    stack_trace: "Traceback",
    request_id: "req-1",
    path: "/api/v1/jobs",
    method: "POST",
    status_code: 500,
    user_id: "user-1",
    ip_address: "127.0.0.1",
    user_agent: "Vitest",
    context: { phase: "write" },
    created_at: "2026-03-18T01:02:03Z",
  };
}

describe("useAdminErrorLogDetail", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("ignores delayed detail responses from a previous selected id", async () => {
    const firstResponse = createDeferred<ErrorLog>();
    const secondResponse = createDeferred<ErrorLog>();
    const requestedIds: string[] = [];

    server.use(
      http.get("/api/v1/admin/error-logs/:id", ({ params }) => {
        const id = String(params.id);
        requestedIds.push(id);
        const response = id === "err-first" ? firstResponse : secondResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ id }) => useAdminErrorLogDetail(id),
      { initialProps: { id: "err-first" } },
    );

    await waitFor(() => {
      expect(requestedIds).toContain("err-first");
    });

    rerender({ id: "err-second" });

    await waitFor(() => {
      expect(requestedIds).toContain("err-second");
    });

    secondResponse.resolve(buildErrorLog("err-second"));

    await waitFor(() => {
      expect(result.current.data?.id).toBe("err-second");
    });

    firstResponse.resolve(buildErrorLog("err-first"));

    await act(async () => {
      await firstResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.data?.id).toBe("err-second");
    expect(result.current.error).toBeNull();
  });

  it("exposes the concrete detail load error", async () => {
    server.use(
      http.get("/api/v1/admin/error-logs/:id", () =>
        HttpResponse.json(
          { detail: "error detail store offline" },
          { status: 503 },
        ),
      ),
    );

    const { result } = renderHook(() => useAdminErrorLogDetail("err-1"));

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.data).toBeNull();
    expect(result.current.error).toBe("error detail store offline");
  });
});
