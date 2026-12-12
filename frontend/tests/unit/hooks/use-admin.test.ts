import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import {
  useAdminAuditLogs,
  useAdminUsers,
  type AdminAuditLog,
  type AdminUser,
} from "@/hooks/use-admin";
import { server } from "../../mocks/server";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function buildAdminUser(id: string, role: string): AdminUser {
  return {
    id,
    email: `${id}@example.test`,
    username: id,
    role,
    status: "active",
    timezone: "Asia/Shanghai",
    last_online_at: null,
    created_at: "2026-03-18T01:02:03Z",
    updated_at: "2026-03-18T01:02:03Z",
  };
}

function buildAuditLog(id: string, action: string): AdminAuditLog {
  return {
    id,
    admin_id: "admin-1",
    action,
    target_type: "user",
    target_id: "user-1",
    detail: null,
    ip_address: "127.0.0.1",
    created_at: "2026-03-18T01:02:03Z",
  };
}

describe("admin list hooks", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("useAdminUsers ignores delayed responses from previous filters", async () => {
    const adminResponse = createDeferred<{
      items: AdminUser[];
      total: number;
      page: number;
      per_page: number;
    }>();
    const userResponse = createDeferred<{
      items: AdminUser[];
      total: number;
      page: number;
      per_page: number;
    }>();
    const requestedRoles: Array<string | null> = [];

    server.use(
      http.get("/api/v1/admin/users", ({ request }) => {
        const role = new URL(request.url).searchParams.get("role");
        requestedRoles.push(role);
        const response = role === "admin" ? adminResponse : userResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ role }) => useAdminUsers({ page: 1, per_page: 20, role }),
      { initialProps: { role: "admin" } },
    );

    await waitFor(() => {
      expect(requestedRoles).toContain("admin");
    });

    rerender({ role: "user" });

    await waitFor(() => {
      expect(requestedRoles).toContain("user");
    });

    userResponse.resolve({
      items: [buildAdminUser("user-row", "user")],
      total: 1,
      page: 1,
      per_page: 20,
    });

    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("user-row");
    });

    adminResponse.resolve({
      items: [buildAdminUser("admin-row", "admin")],
      total: 1,
      page: 1,
      per_page: 20,
    });

    await act(async () => {
      await adminResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.data?.items[0]?.id).toBe("user-row");
  });

  it("useAdminAuditLogs ignores delayed responses from previous filters", async () => {
    const createResponse = createDeferred<{
      items: AdminAuditLog[];
      total: number;
      page: number;
      per_page: number;
    }>();
    const deleteResponse = createDeferred<{
      items: AdminAuditLog[];
      total: number;
      page: number;
      per_page: number;
    }>();
    const requestedActions: Array<string | null> = [];

    server.use(
      http.get("/api/v1/admin/audit-logs", ({ request }) => {
        const action = new URL(request.url).searchParams.get("action");
        requestedActions.push(action);
        const response = action === "user.create" ? createResponse : deleteResponse;
        return response.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result, rerender } = renderHook(
      ({ action }) => useAdminAuditLogs({ page: 1, per_page: 20, action }),
      { initialProps: { action: "user.create" } },
    );

    await waitFor(() => {
      expect(requestedActions).toContain("user.create");
    });

    rerender({ action: "user.delete" });

    await waitFor(() => {
      expect(requestedActions).toContain("user.delete");
    });

    deleteResponse.resolve({
      items: [buildAuditLog("delete-row", "user.delete")],
      total: 1,
      page: 1,
      per_page: 20,
    });

    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("delete-row");
    });

    createResponse.resolve({
      items: [buildAuditLog("create-row", "user.create")],
      total: 1,
      page: 1,
      per_page: 20,
    });

    await act(async () => {
      await createResponse.promise;
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.data?.items[0]?.id).toBe("delete-row");
  });

  it("useAdminAuditLogs skips requests for non-UUID admin_id and queries valid UUIDs", async () => {
    const requestedAdminIds: Array<string | null> = [];
    const validUuid = "550e8400-e29b-41d4-a716-446655440000";

    server.use(
      http.get("/api/v1/admin/audit-logs", ({ request }) => {
        requestedAdminIds.push(new URL(request.url).searchParams.get("admin_id"));
        return HttpResponse.json({
          items: [buildAuditLog("audit-1", "model_preset.decrypt")],
          total: 1,
          page: 1,
          per_page: 20,
        });
      }),
    );

    const { result, rerender } = renderHook(
      ({ adminId }) => useAdminAuditLogs({ page: 1, per_page: 20, admin_id: adminId }),
      { initialProps: { adminId: "not-a-uuid" } },
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });
    expect(requestedAdminIds).toEqual([]);
    expect(result.current.error).toBeNull();

    rerender({ adminId: validUuid });

    await waitFor(() => {
      expect(result.current.data?.items[0]?.id).toBe("audit-1");
    });
    expect(requestedAdminIds).toEqual([validUuid]);
  });
});
