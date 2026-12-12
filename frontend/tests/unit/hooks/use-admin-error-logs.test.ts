import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import {
  formatErrorLogDateParam,
  useAdminErrorLogDetail,
  useAdminErrorLogs,
  type ErrorLog,
} from "@/hooks/use-admin-error-logs";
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

describe("useAdminErrorLogs", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("ignores delayed list responses from previous filters", async () => {
    const backendResponse = createDeferred<{
      items: ErrorLog[];
      total: number;
      page: number;
      per_page: number;
    }>();
    const frontendResponse = createDeferred<{
      items: ErrorLog[];
      total: number;
      page: number;
      per_page: number;
    }>();
    const requestedSources: Array<string | null> = [];

    server.use(
      http.get("/api/v1/admin/error-logs", ({ request }) => {
        const source = new URL(request.url).searchParams.get("source");
        requestedSources.push(source);
        const response = source === "backend" ? backendResponse : frontendResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ source }) => useAdminErrorLogs({ page: 1, per_page: 20, source }),
      { initialProps: { source: "backend" } },
    );

    await waitFor(() => {
      expect(requestedSources).toContain("backend");
    });

    rerender({ source: "frontend" });

    await waitFor(() => {
      expect(requestedSources).toContain("frontend");
    });

    frontendResponse.resolve({
      items: [buildErrorLog("frontend-row")],
      total: 1,
      page: 1,
      per_page: 20,
    });

    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("frontend-row");
    });

    backendResponse.resolve({
      items: [buildErrorLog("backend-row")],
      total: 1,
      page: 1,
      per_page: 20,
    });

    await act(async () => {
      await backendResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.data?.items[0]?.id).toBe("frontend-row");
  });

  it("serializes YYYY-MM-DD start_date and end_date into RFC3339 UTC bounds", async () => {
    const capturedUrls: URL[] = [];

    server.use(
      http.get("/api/v1/admin/error-logs", ({ request }) => {
        capturedUrls.push(new URL(request.url));
        return HttpResponse.json({
          items: [buildErrorLog("range-row")],
          total: 1,
          page: 1,
          per_page: 20,
        });
      }),
    );

    const { result } = renderHook(() =>
      useAdminErrorLogs({
        page: 1,
        per_page: 20,
        start_date: "2026-03-18",
        end_date: "2026-03-19",
      }),
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(capturedUrls).toHaveLength(1);
    const startParam = capturedUrls[0].searchParams.get("start_date");
    const endParam = capturedUrls[0].searchParams.get("end_date");
    expect(startParam).toBe(new Date("2026-03-18T00:00:00.000").toISOString());
    expect(endParam).toBe(new Date("2026-03-19T23:59:59.999").toISOString());
    expect(startParam).not.toBe("2026-03-18");
    expect(endParam).not.toBe("2026-03-19");
  });

  it("preserves already-RFC3339 timestamps without double-appending T00:00:00", async () => {
    const capturedUrls: URL[] = [];

    server.use(
      http.get("/api/v1/admin/error-logs", ({ request }) => {
        capturedUrls.push(new URL(request.url));
        return HttpResponse.json({
          items: [],
          total: 0,
          page: 1,
          per_page: 20,
        });
      }),
    );

    const { result } = renderHook(() =>
      useAdminErrorLogs({
        page: 1,
        per_page: 20,
        start_date: "2026-03-18T08:30:00Z",
        end_date: "2026-03-18T18:45:00+08:00",
      }),
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(capturedUrls).toHaveLength(1);
    expect(capturedUrls[0].searchParams.get("start_date")).toBe("2026-03-18T08:30:00Z");
    expect(capturedUrls[0].searchParams.get("end_date")).toBe("2026-03-18T18:45:00+08:00");
  });

  it("does not fire a request when start_date is after end_date", async () => {
    let requestCount = 0;

    server.use(
      http.get("/api/v1/admin/error-logs", () => {
        requestCount += 1;
        return HttpResponse.json({
          items: [],
          total: 0,
          page: 1,
          per_page: 20,
        });
      }),
    );

    const { result } = renderHook(() =>
      useAdminErrorLogs({
        page: 1,
        per_page: 20,
        start_date: "2026-03-20",
        end_date: "2026-03-18",
      }),
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(requestCount).toBe(0);
    expect(result.current.error).toBeNull();
  });
});

describe("formatErrorLogDateParam", () => {
  it("converts date-only strings, preserves RFC3339, and rejects invalid dates", () => {
    expect(formatErrorLogDateParam("2026-03-18", "start")).toBe(
      new Date("2026-03-18T00:00:00.000").toISOString(),
    );
    expect(formatErrorLogDateParam("2026-03-18", "end")).toBe(
      new Date("2026-03-18T23:59:59.999").toISOString(),
    );
    expect(formatErrorLogDateParam("2026-03-18T12:00:00Z", "start")).toBe(
      "2026-03-18T12:00:00Z",
    );
    expect(formatErrorLogDateParam("2026-02-31", "start")).toBeNull();
    expect(formatErrorLogDateParam("not-a-date", "end")).toBeNull();
    expect(formatErrorLogDateParam("", "start")).toBeNull();
  });
});
