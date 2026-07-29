import { createElement, type ReactNode } from "react";
import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import {
  useAdminAuditLogs,
  useAdminStats,
  useAdminSystemSettings,
  useAdminUsers,
  type AdminAuditLog,
  type AdminStats,
  type AdminSystemSettings,
  type AdminUser,
} from "@/hooks/use-admin";
import {
  useAdminErrorLogDetail,
  useAdminErrorLogs,
  useAdminErrorStats,
  type ErrorLog,
  type ErrorLogStats,
} from "@/hooks/use-admin-error-logs";
import { clearTokens, setTokens } from "@/lib/auth";
import { server } from "../../mocks/server";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((next) => {
    resolve = next;
  });
  return { promise, resolve };
}

function wrapper({ children }: Readonly<{ children: ReactNode }>) {
  return createElement(SessionResetBoundary, null, children);
}

function buildAdminUser(id: string): AdminUser {
  return {
    id,
    email: `${id}@example.test`,
    username: id,
    role: "user",
    status: "active",
    timezone: "Asia/Shanghai",
    last_online_at: null,
    created_at: "2026-07-29T12:00:00Z",
    updated_at: "2026-07-29T12:00:00Z",
  };
}

function buildAuditLog(id: string): AdminAuditLog {
  return {
    id,
    admin_id: id,
    action: "user.list",
    target_type: "user",
    target_id: null,
    detail: null,
    ip_address: "127.0.0.1",
    created_at: "2026-07-29T12:00:00Z",
  };
}

function buildStats(totalUsers: number): AdminStats {
  return {
    total_users: totalUsers,
    active_users: totalUsers,
    disabled_users: 0,
    admin_users: 1,
    total_conversations: totalUsers,
    total_messages: totalUsers,
  };
}

function buildSystemSettings(allowPublicRegistration: boolean): AdminSystemSettings {
  return {
    allow_public_registration: allowPublicRegistration,
    created_at: "2026-07-29T12:00:00Z",
    updated_at: "2026-07-29T12:00:00Z",
  };
}

function buildErrorLog(id: string): ErrorLog {
  return {
    id,
    level: "error",
    source: "backend",
    message: `${id} failed`,
    stack_trace: null,
    request_id: id,
    path: "/api/v1/admin",
    method: "GET",
    status_code: 500,
    user_id: null,
    ip_address: "127.0.0.1",
    user_agent: "Vitest",
    context: null,
    created_at: "2026-07-29T12:00:00Z",
  };
}

function buildErrorStats(total: number): ErrorLogStats {
  return {
    total,
    by_level: { error: total },
    last_24h: total,
  };
}

function bearerToken(request: Request) {
  return request.headers.get("authorization");
}

describe("admin hook session isolation", () => {
  beforeEach(() => {
    localStorage.clear();
    setTokens("admin-a-access", "admin-a-refresh");
  });

  it("clears users and rejects a delayed response from the previous admin", async () => {
    const oldResponse = createDeferred<{
      items: AdminUser[];
      total: number;
      page: number;
      per_page: number;
    }>();
    const nextResponse = createDeferred<{
      items: AdminUser[];
      total: number;
      page: number;
      per_page: number;
    }>();
    let adminARequests = 0;
    let adminBRequests = 0;

    server.use(
      http.get("/api/v1/admin/users", ({ request }) => {
        if (bearerToken(request) === "Bearer admin-b-access") {
          adminBRequests += 1;
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        adminARequests += 1;
        if (adminARequests === 1) {
          return HttpResponse.json({
            items: [buildAdminUser("admin-a-user")],
            total: 1,
            page: 1,
            per_page: 20,
          });
        }
        return oldResponse.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(
      () => useAdminUsers({ page: 1, per_page: 20 }),
      { wrapper },
    );

    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("admin-a-user");
    });

    act(() => {
      void result.current.refetch();
    });
    await waitFor(() => expect(adminARequests).toBe(2));

    act(() => setTokens("admin-b-access", "admin-b-refresh"));

    expect(result.current.data).toBeNull();
    expect(result.current.loading).toBe(true);
    await waitFor(() => expect(adminBRequests).toBe(1));

    oldResponse.resolve({
      items: [buildAdminUser("stale-admin-a-user")],
      total: 1,
      page: 1,
      per_page: 20,
    });
    await act(async () => {
      await oldResponse.promise;
      await Promise.resolve();
    });
    expect(result.current.data).toBeNull();

    nextResponse.resolve({
      items: [buildAdminUser("admin-b-user")],
      total: 1,
      page: 1,
      per_page: 20,
    });
    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("admin-b-user");
    });
  });

  it("clears and reloads audit logs for the next admin", async () => {
    const nextResponse = createDeferred<{
      items: AdminAuditLog[];
      total: number;
      page: number;
      per_page: number;
    }>();
    let adminBRequests = 0;

    server.use(
      http.get("/api/v1/admin/audit-logs", ({ request }) => {
        if (bearerToken(request) === "Bearer admin-b-access") {
          adminBRequests += 1;
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        return HttpResponse.json({
          items: [buildAuditLog("admin-a-log")],
          total: 1,
          page: 1,
          per_page: 20,
        });
      }),
    );

    const { result } = renderHook(
      () => useAdminAuditLogs({ page: 1, per_page: 20 }),
      { wrapper },
    );
    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("admin-a-log");
    });

    act(() => setTokens("admin-b-access", "admin-b-refresh"));

    expect(result.current.data).toBeNull();
    expect(result.current.loading).toBe(true);
    await waitFor(() => expect(adminBRequests).toBe(1));

    nextResponse.resolve({
      items: [buildAuditLog("admin-b-log")],
      total: 1,
      page: 1,
      per_page: 20,
    });
    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("admin-b-log");
    });
  });

  it("clears and reloads dashboard stats for the next admin", async () => {
    const nextResponse = createDeferred<AdminStats>();

    server.use(
      http.get("/api/v1/admin/stats", ({ request }) => {
        if (bearerToken(request) === "Bearer admin-b-access") {
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        return HttpResponse.json(buildStats(10));
      }),
    );

    const { result } = renderHook(() => useAdminStats(), { wrapper });
    await waitFor(() => expect(result.current.data?.total_users).toBe(10));

    act(() => setTokens("admin-b-access", "admin-b-refresh"));

    expect(result.current.data).toBeNull();
    expect(result.current.loading).toBe(true);

    nextResponse.resolve(buildStats(20));
    await waitFor(() => expect(result.current.data?.total_users).toBe(20));
  });

  it("clears system settings on logout without reloading", async () => {
    const oldResponse = createDeferred<AdminSystemSettings>();
    let requestCount = 0;

    server.use(
      http.get("/api/v1/admin/system-settings", () => {
        requestCount += 1;
        if (requestCount === 1) {
          return HttpResponse.json(buildSystemSettings(true));
        }
        return oldResponse.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useAdminSystemSettings(), { wrapper });
    await waitFor(() => {
      expect(result.current.data?.allow_public_registration).toBe(true);
    });

    act(() => {
      void result.current.refetch();
    });
    await waitFor(() => expect(requestCount).toBe(2));
    act(() => clearTokens());

    expect(result.current.data).toBeNull();
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBe("");
    expect(requestCount).toBe(2);

    oldResponse.resolve(buildSystemSettings(false));
    await act(async () => {
      await oldResponse.promise;
      await Promise.resolve();
    });
    expect(result.current.data).toBeNull();
    expect(result.current.error).toBe("");
  });

  it("clears and reloads error logs for the next admin", async () => {
    const nextResponse = createDeferred<{
      items: ErrorLog[];
      total: number;
      page: number;
      per_page: number;
    }>();

    server.use(
      http.get("/api/v1/admin/error-logs", ({ request }) => {
        if (bearerToken(request) === "Bearer admin-b-access") {
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        return HttpResponse.json({
          items: [buildErrorLog("admin-a-error")],
          total: 1,
          page: 1,
          per_page: 20,
        });
      }),
    );

    const { result } = renderHook(
      () => useAdminErrorLogs({ page: 1, per_page: 20 }),
      { wrapper },
    );
    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("admin-a-error");
    });

    act(() => setTokens("admin-b-access", "admin-b-refresh"));

    expect(result.current.data).toBeNull();
    expect(result.current.loading).toBe(true);

    nextResponse.resolve({
      items: [buildErrorLog("admin-b-error")],
      total: 1,
      page: 1,
      per_page: 20,
    });
    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("admin-b-error");
    });
  });

  it("clears error detail and rejects a delayed response from the previous admin", async () => {
    const oldResponse = createDeferred<ErrorLog>();
    const nextResponse = createDeferred<ErrorLog>();
    let adminARequests = 0;

    server.use(
      http.get("/api/v1/admin/error-logs/:id", ({ request }) => {
        if (bearerToken(request) === "Bearer admin-b-access") {
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        adminARequests += 1;
        if (adminARequests === 1) {
          return HttpResponse.json(buildErrorLog("admin-a-detail"));
        }
        return oldResponse.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ id }) => useAdminErrorLogDetail(id),
      { initialProps: { id: "admin-a-detail" }, wrapper },
    );
    await waitFor(() => expect(result.current.data?.id).toBe("admin-a-detail"));

    rerender({ id: "shared-detail" });
    await waitFor(() => expect(adminARequests).toBe(2));
    act(() => setTokens("admin-b-access", "admin-b-refresh"));

    expect(result.current.data).toBeNull();
    expect(result.current.loading).toBe(true);
    expect(result.current.error).toBeNull();

    oldResponse.resolve(buildErrorLog("stale-admin-a-detail"));
    await act(async () => {
      await oldResponse.promise;
      await Promise.resolve();
    });
    expect(result.current.data).toBeNull();

    nextResponse.resolve(buildErrorLog("admin-b-detail"));
    await waitFor(() => expect(result.current.data?.id).toBe("admin-b-detail"));
  });

  it("clears and reloads error stats for the next admin", async () => {
    const nextResponse = createDeferred<ErrorLogStats>();

    server.use(
      http.get("/api/v1/admin/error-logs/stats", ({ request }) => {
        if (bearerToken(request) === "Bearer admin-b-access") {
          return nextResponse.promise.then((body) => HttpResponse.json(body));
        }
        return HttpResponse.json(buildErrorStats(3));
      }),
    );

    const { result } = renderHook(() => useAdminErrorStats(), { wrapper });
    await waitFor(() => expect(result.current.data?.total).toBe(3));

    act(() => setTokens("admin-b-access", "admin-b-refresh"));

    expect(result.current.data).toBeNull();
    expect(result.current.loading).toBe(true);

    nextResponse.resolve(buildErrorStats(7));
    await waitFor(() => expect(result.current.data?.total).toBe(7));
  });
});
