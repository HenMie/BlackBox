import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { api, apiBlob, ApiError } from "@/lib/api";
import { clearTokens, setTokens } from "@/lib/auth";

describe("api", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    localStorage.clear();
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  function mockFetchResponse(body: unknown, status = 200) {
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: status >= 200 && status < 300,
      status,
      json: () => Promise.resolve(body),
    });
  }

  it("attaches Authorization header from localStorage", async () => {
    localStorage.setItem("blackbox_access_token", "my-token");
    mockFetchResponse({ result: "ok" });

    await api("/v1/test");

    const call = (globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls[0];
    const headers = call[1].headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer my-token");
  });

  it("skips Authorization header when skipAuth is true", async () => {
    localStorage.setItem("blackbox_access_token", "my-token");
    mockFetchResponse({ result: "ok" });

    await api("/v1/test", { skipAuth: true });

    const call = (globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls[0];
    const headers = call[1].headers as Headers;
    expect(headers.get("Authorization")).toBeNull();
  });

  it("auto-sets Content-Type to application/json for string body", async () => {
    mockFetchResponse({ ok: true });

    await api("/v1/test", {
      method: "POST",
      body: JSON.stringify({ hello: "world" }),
    });

    const call = (globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls[0];
    const headers = call[1].headers as Headers;
    expect(headers.get("Content-Type")).toBe("application/json");
  });

  it("does not auto-set Content-Type for non-string body", async () => {
    const formData = new FormData();
    formData.append("file", "data");
    mockFetchResponse({ ok: true });

    await api("/v1/test", {
      method: "POST",
      body: formData,
    });

    const call = (globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls[0];
    const headers = call[1].headers as Headers;
    expect(headers.get("Content-Type")).toBeNull();
  });

  it("does not auto-set Content-Type for POST without body", async () => {
    mockFetchResponse({ ok: true });

    await api("/v1/test", {
      method: "POST",
    });

    const call = (globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls[0];
    const headers = call[1].headers as Headers;
    expect(headers.get("Content-Type")).toBeNull();
  });

  it("retries on 401 with token refresh", async () => {
    localStorage.setItem("blackbox_access_token", "old-token");
    localStorage.setItem("blackbox_refresh_token", "refresh-token");

    // First call: 401
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: false,
      status: 401,
      json: () => Promise.resolve({ detail: "Unauthorized" }),
    });
    // Refresh call: success
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          access_token: "new-access",
          refresh_token: "new-refresh",
        }),
    });
    // Retry call: success
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ data: "success" }),
    });

    const result = await api<{ data: string }>("/v1/protected");
    expect(result.data).toBe("success");
    expect(globalThis.fetch).toHaveBeenCalledTimes(3);

    // Verify the retry used the new token
    const retryCall = (globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls[2];
    const retryHeaders = retryCall[1].headers as Headers;
    expect(retryHeaders.get("Authorization")).toBe("Bearer new-access");
  });

  it("retries blob downloads on 401 with token refresh", async () => {
    localStorage.setItem("blackbox_access_token", "old-token");
    localStorage.setItem("blackbox_refresh_token", "refresh-token");
    const blob = new Blob(["archive"], { type: "application/gzip" });

    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: false,
      status: 401,
      json: () => Promise.resolve({ detail: "Unauthorized" }),
    });
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          access_token: "new-access",
          refresh_token: "new-refresh",
        }),
    });
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 200,
      blob: () => Promise.resolve(blob),
    });

    const result = await apiBlob("/v1/data/export/job-1/download");

    expect(result).toBe(blob);
    expect(globalThis.fetch).toHaveBeenCalledTimes(3);
    const retryCall = (globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls[2];
    const retryHeaders = retryCall[1].headers as Headers;
    expect(retryHeaders.get("Authorization")).toBe("Bearer new-access");
  });

  it("does not let a previous account refresh overwrite a newly established session", async () => {
    setTokens("account-a-access", "account-a-refresh");
    let resolveRefresh!: (response: Response) => void;
    const pendingRefresh = new Promise<Response>((resolve) => {
      resolveRefresh = resolve;
    });
    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockReturnValueOnce(pendingRefresh)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ owner: "account-a" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );

    const previousAccountRequest = api<{ owner: string }>("/v1/protected");
    await vi.waitFor(() => expect(globalThis.fetch).toHaveBeenCalledTimes(2));

    clearTokens();
    setTokens("account-b-access", "account-b-refresh");
    resolveRefresh(
      new Response(
        JSON.stringify({
          access_token: "late-account-a-access",
          refresh_token: "late-account-a-refresh",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    await expect(previousAccountRequest).rejects.toThrow("Authenticated session changed");
    expect(localStorage.getItem("blackbox_access_token")).toBe("account-b-access");
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("account-b-refresh");
    expect(globalThis.fetch).toHaveBeenCalledTimes(2);
  });

  it("does not deliver a previous account response after the session changes", async () => {
    setTokens("account-a-access", "account-a-refresh");
    let resolveRequest!: (response: Response) => void;
    const pendingRequest = new Promise<Response>((resolve) => {
      resolveRequest = resolve;
    });
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockReturnValueOnce(pendingRequest);

    const previousAccountRequest = api<{ owner: string }>("/v1/account-data");
    await vi.waitFor(() => expect(globalThis.fetch).toHaveBeenCalledTimes(1));

    clearTokens();
    setTokens("account-b-access", "account-b-refresh");
    resolveRequest(
      new Response(JSON.stringify({ owner: "account-a" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await expect(previousAccountRequest).rejects.toThrow("Authenticated session changed");
  });

  it("does not refresh a new session for a previous account 401 response", async () => {
    setTokens("account-a-access", "account-a-refresh");
    let resolveRequest!: (response: Response) => void;
    const pendingRequest = new Promise<Response>((resolve) => {
      resolveRequest = resolve;
    });
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockReturnValueOnce(pendingRequest);

    const previousAccountRequest = api("/v1/account-data");
    await vi.waitFor(() => expect(globalThis.fetch).toHaveBeenCalledTimes(1));

    clearTokens();
    setTokens("account-b-access", "account-b-refresh");
    resolveRequest(new Response(null, { status: 401 }));

    await expect(previousAccountRequest).rejects.toThrow("Authenticated session changed");
    expect(globalThis.fetch).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem("blackbox_access_token")).toBe("account-b-access");
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("account-b-refresh");
  });

  it("keeps the session and exposes a refresh service failure", async () => {
    setTokens("account-access", "account-refresh");
    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "refresh service unavailable" }), {
          status: 503,
          headers: { "Content-Type": "application/json" },
        }),
      );

    await expect(api("/v1/protected")).rejects.toMatchObject({
      status: 503,
      message: "refresh service unavailable",
    });
    expect(localStorage.getItem("blackbox_access_token")).toBe("account-access");
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("account-refresh");
  });

  it("does not clear a new session when an old retry returns 401", async () => {
    setTokens("account-a-access", "account-a-refresh");
    let resolveRetry!: (response: Response) => void;
    const pendingRetry = new Promise<Response>((resolve) => {
      resolveRetry = resolve;
    });
    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "refreshed-account-a-access",
            refresh_token: "refreshed-account-a-refresh",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockReturnValueOnce(pendingRetry);

    const previousAccountRequest = api("/v1/protected");
    await vi.waitFor(() => expect(globalThis.fetch).toHaveBeenCalledTimes(3));

    clearTokens();
    setTokens("account-b-access", "account-b-refresh");
    resolveRetry(new Response(null, { status: 401 }));

    await expect(previousAccountRequest).rejects.toThrow("Authenticated session changed");
    expect(localStorage.getItem("blackbox_access_token")).toBe("account-b-access");
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("account-b-refresh");
  });

  it("throws ApiError on non-ok response", async () => {
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: false,
      status: 422,
      json: () => Promise.resolve({ detail: "Validation Error" }),
    });

    await expect(api("/v1/bad")).rejects.toThrow(ApiError);

    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: false,
      status: 500,
      json: () => Promise.resolve({ detail: "Server Error" }),
    });

    try {
      await api("/v1/bad2");
      expect.unreachable("Should have thrown");
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      expect((err as ApiError).status).toBe(500);
      expect((err as ApiError).message).toBe("Server Error");
    }
  });

  it("preserves plain text error bodies when JSON parsing fails", async () => {
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce(
      new Response("upstream unavailable", { status: 502 }),
    );

    await expect(api("/v1/plain-error")).rejects.toMatchObject({
      status: 502,
      message: "upstream unavailable",
    });
  });

  it("reports diagnostic output when error reporting fails", async () => {
    localStorage.setItem("blackbox_access_token", "report-token");
    const consoleError = vi
      .spyOn(console, "error")
      .mockImplementation(() => undefined);
    const reportFailure = new Error("report endpoint down");

    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "server broken" }), {
          status: 500,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockRejectedValueOnce(reportFailure);

    await expect(api("/v1/server-error")).rejects.toMatchObject({
      status: 500,
      message: "server broken",
    });

    await vi.waitFor(() => {
      expect(consoleError).toHaveBeenCalledWith(
        "[api] Failed to report error:",
        reportFailure,
      );
    });

    consoleError.mockRestore();
  });

  it("does not deliver or report an old account error after its body finishes parsing", async () => {
    setTokens("account-a-access", "account-a-refresh");
    let resolveErrorBody!: (body: { detail: string }) => void;
    const pendingErrorBody = new Promise<{ detail: string }>((resolve) => {
      resolveErrorBody = resolve;
    });
    const json = vi.fn(() => pendingErrorBody);
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: false,
      status: 500,
      clone: () => ({ json }),
      json,
      text: () => Promise.resolve(""),
    });

    const previousAccountRequest = api("/v1/previous-account-error");
    await vi.waitFor(() => expect(json).toHaveBeenCalledTimes(1));

    clearTokens();
    setTokens("account-b-access", "account-b-refresh");
    resolveErrorBody({ detail: "previous account failure" });

    await expect(previousAccountRequest).rejects.toThrow("Authenticated session changed");
    expect(globalThis.fetch).toHaveBeenCalledTimes(1);
  });

  it("returns undefined on 204 response", async () => {
    // Need a 204 that is ok. But wait: 204 is ok status (2xx), so res.ok = true
    // and the function checks res.status === 204 AFTER the ok check.
    (globalThis.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      ok: true,
      status: 204,
      json: () => Promise.resolve(null),
    });

    const result = await api("/v1/delete-something", { method: "DELETE" });
    expect(result).toBeUndefined();
  });

  it("retries with the updated token without logging out when another tab supersedes refresh for the same session", async () => {
    const makeJwt = (sub: string, version: number) =>
      `header.${btoa(JSON.stringify({ sub, version }))}.signature`;
    const initialAccess = makeJwt("admin-a", 1);
    const rotatedAccess = makeJwt("admin-a", 2);

    setTokens(initialAccess, "refresh-1");

    let resolveRefresh!: (response: Response) => void;
    const pendingRefresh = new Promise<Response>((resolve) => {
      resolveRefresh = resolve;
    });

    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Token expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockReturnValueOnce(pendingRefresh)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );

    const request = api<{ ok: boolean }>("/v1/protected");
    await vi.waitFor(() => expect(globalThis.fetch).toHaveBeenCalledTimes(2));

    // Simulate Tab B rotating tokens for the same account while Tab A's refresh is in flight.
    localStorage.setItem("blackbox_access_token", rotatedAccess);
    localStorage.setItem("blackbox_refresh_token", "refresh-2");
    window.dispatchEvent(
      new StorageEvent("storage", {
        key: "blackbox_access_token",
        oldValue: initialAccess,
        newValue: rotatedAccess,
      }),
    );

    // Tab A's stale refresh returns 401 because refresh-1 was already rotated by Tab B.
    resolveRefresh(
      new Response(JSON.stringify({ detail: "Refresh token has been revoked" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await expect(request).resolves.toEqual({ ok: true });
    expect(globalThis.fetch).toHaveBeenCalledTimes(3);
    const retryHeaders = (globalThis.fetch as ReturnType<typeof vi.fn>).mock
      .calls[2][1].headers as Headers;
    expect(retryHeaders.get("Authorization")).toBe(`Bearer ${rotatedAccess}`);
    expect(localStorage.getItem("blackbox_access_token")).toBe(rotatedAccess);
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("refresh-2");
  });

  it("reuses a token already rotated by another tab while the initial request was in flight", async () => {
    const makeJwt = (sub: string, version: number) =>
      `header.${btoa(JSON.stringify({ sub, version }))}.signature`;
    const initialAccess = makeJwt("admin-a", 1);
    const rotatedAccess = makeJwt("admin-a", 2);

    setTokens(initialAccess, "refresh-1");

    let resolveInitial!: (response: Response) => void;
    const pendingInitial = new Promise<Response>((resolve) => {
      resolveInitial = resolve;
    });

    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockReturnValueOnce(pendingInitial)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ reused: true }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );

    const request = api<{ reused: boolean }>("/v1/protected");
    await vi.waitFor(() => expect(globalThis.fetch).toHaveBeenCalledTimes(1));

    localStorage.setItem("blackbox_access_token", rotatedAccess);
    localStorage.setItem("blackbox_refresh_token", "refresh-2");
    window.dispatchEvent(
      new StorageEvent("storage", {
        key: "blackbox_access_token",
        oldValue: initialAccess,
        newValue: rotatedAccess,
      }),
    );

    resolveInitial(new Response(null, { status: 401 }));

    await expect(request).resolves.toEqual({ reused: true });
    // No redundant /v1/auth/refresh call was made.
    expect(globalThis.fetch).toHaveBeenCalledTimes(2);
    expect((globalThis.fetch as ReturnType<typeof vi.fn>).mock.calls[1][0]).toBe(
      "/api/v1/protected",
    );
    const retryHeaders = (globalThis.fetch as ReturnType<typeof vi.fn>).mock
      .calls[1][1].headers as Headers;
    expect(retryHeaders.get("Authorization")).toBe(`Bearer ${rotatedAccess}`);
  });

  it("does not clear tokens when a cross-tab Web Lock observes an already-rotated refresh token", async () => {
    const makeJwt = (sub: string, version: number) =>
      `header.${btoa(JSON.stringify({ sub, version }))}.signature`;
    const initialAccess = makeJwt("admin-a", 1);
    const rotatedAccess = makeJwt("admin-a", 2);

    setTokens(initialAccess, "refresh-1");

    const originalLocks = Object.getOwnPropertyDescriptor(navigator, "locks");
    const lockRequest = vi.fn(
      async (_name: string, callback: () => Promise<unknown>) => {
        // Another tab held the lock and finished rotating tokens before releasing it.
        localStorage.setItem("blackbox_access_token", rotatedAccess);
        localStorage.setItem("blackbox_refresh_token", "refresh-2");
        return callback();
      },
    );
    Object.defineProperty(navigator, "locks", {
      configurable: true,
      value: { request: lockRequest },
    });

    try {
      (globalThis.fetch as ReturnType<typeof vi.fn>)
        .mockResolvedValueOnce(new Response(null, { status: 401 }))
        .mockResolvedValueOnce(
          new Response(JSON.stringify({ unlocked: true }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );

      await expect(api<{ unlocked: boolean }>("/v1/protected")).resolves.toEqual({
        unlocked: true,
      });

      expect(lockRequest).toHaveBeenCalledWith(
        "blackbox_auth_refresh",
        expect.any(Function),
      );
      expect(globalThis.fetch).toHaveBeenCalledTimes(2);
      expect(localStorage.getItem("blackbox_access_token")).toBe(rotatedAccess);
      expect(localStorage.getItem("blackbox_refresh_token")).toBe("refresh-2");
    } finally {
      if (originalLocks) {
        Object.defineProperty(navigator, "locks", originalLocks);
      } else {
        delete (navigator as { locks?: unknown }).locks;
      }
    }
  });

  it("clears tokens and throws ApiError(401) when refresh is genuinely invalid for the current session", async () => {
    setTokens("expired-access", "revoked-refresh");

    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Unauthorized" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Session revoked" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      );

    await expect(api("/v1/protected")).rejects.toMatchObject({
      status: 401,
      message: "Unauthorized",
    });
    expect(localStorage.getItem("blackbox_access_token")).toBeNull();
    expect(localStorage.getItem("blackbox_refresh_token")).toBeNull();
  });

  it("does not clear newer tokens rotated by another tab while a retry request returns 401", async () => {
    const makeJwt = (sub: string, version: number) =>
      `header.${btoa(JSON.stringify({ sub, version }))}.signature`;
    const access1 = makeJwt("admin-a", 1);
    const access2 = makeJwt("admin-a", 2);
    const access3 = makeJwt("admin-a", 3);

    setTokens(access1, "refresh-1");

    let resolveRetry!: (response: Response) => void;
    const pendingRetry = new Promise<Response>((resolve) => {
      resolveRetry = resolve;
    });

    (globalThis.fetch as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({ access_token: access2, refresh_token: "refresh-2" }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockReturnValueOnce(pendingRetry);

    const request = api("/v1/protected");
    await vi.waitFor(() => expect(globalThis.fetch).toHaveBeenCalledTimes(3));

    localStorage.setItem("blackbox_access_token", access3);
    localStorage.setItem("blackbox_refresh_token", "refresh-3");
    window.dispatchEvent(
      new StorageEvent("storage", {
        key: "blackbox_access_token",
        oldValue: access2,
        newValue: access3,
      }),
    );

    resolveRetry(
      new Response(JSON.stringify({ detail: "Stale token" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await expect(request).rejects.toMatchObject({
      status: 401,
      message: "Stale token",
    });
    expect(localStorage.getItem("blackbox_access_token")).toBe(access3);
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("refresh-3");
  });

  it("falls back cleanly when navigator.locks.request rejects with SecurityError before entering the task", async () => {
    setTokens("expired-access", "valid-refresh");

    const originalLocks = Object.getOwnPropertyDescriptor(navigator, "locks");
    const lockRequest = vi.fn().mockRejectedValueOnce(
      new DOMException("Lock request is not allowed in this context", "SecurityError"),
    );
    Object.defineProperty(navigator, "locks", {
      configurable: true,
      value: { request: lockRequest },
    });

    try {
      (globalThis.fetch as ReturnType<typeof vi.fn>)
        .mockResolvedValueOnce(new Response(null, { status: 401 }))
        .mockResolvedValueOnce(
          new Response(
            JSON.stringify({
              access_token: "fallback-access",
              refresh_token: "fallback-refresh",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        )
        .mockResolvedValueOnce(
          new Response(JSON.stringify({ ok: true }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );

      await expect(api<{ ok: boolean }>("/v1/protected")).resolves.toEqual({
        ok: true,
      });
      expect(lockRequest).toHaveBeenCalledTimes(1);
      expect(globalThis.fetch).toHaveBeenCalledTimes(3);
      expect(localStorage.getItem("blackbox_access_token")).toBe("fallback-access");
    } finally {
      if (originalLocks) {
        Object.defineProperty(navigator, "locks", originalLocks);
      } else {
        delete (navigator as { locks?: unknown }).locks;
      }
    }
  });

  it("does not retry refresh twice when the refresh task throws inside navigator.locks", async () => {
    setTokens("expired-access", "valid-refresh");

    const originalLocks = Object.getOwnPropertyDescriptor(navigator, "locks");
    const lockRequest = vi.fn(
      async (_name: string, callback: () => Promise<unknown>) => callback(),
    );
    Object.defineProperty(navigator, "locks", {
      configurable: true,
      value: { request: lockRequest },
    });

    try {
      (globalThis.fetch as ReturnType<typeof vi.fn>)
        .mockResolvedValueOnce(new Response(null, { status: 401 }))
        .mockResolvedValueOnce(
          new Response(JSON.stringify({ detail: "refresh backend down" }), {
            status: 503,
            headers: { "Content-Type": "application/json" },
          }),
        );

      await expect(api("/v1/protected")).rejects.toMatchObject({
        status: 503,
        message: "refresh backend down",
      });
      expect(lockRequest).toHaveBeenCalledTimes(1);
      expect(globalThis.fetch).toHaveBeenCalledTimes(2);
    } finally {
      if (originalLocks) {
        Object.defineProperty(navigator, "locks", originalLocks);
      } else {
        delete (navigator as { locks?: unknown }).locks;
      }
    }
  });

  it("refuses to reuse a newly stored token belonging to a conflicting JWT subject before storage events arrive", async () => {
    const makeJwt = (sub: string) =>
      `header.${btoa(JSON.stringify({ sub }))}.signature`;
    const adminAAccess = makeJwt("admin-a");
    const adminBAccess = makeJwt("admin-b");

    setTokens(adminAAccess, "admin-a-refresh");

    let resolveInitial!: (response: Response) => void;
    const pendingInitial = new Promise<Response>((resolve) => {
      resolveInitial = resolve;
    });

    (globalThis.fetch as ReturnType<typeof vi.fn>).mockReturnValueOnce(pendingInitial);

    const request = api("/v1/protected");
    await vi.waitFor(() => expect(globalThis.fetch).toHaveBeenCalledTimes(1));

    // Overwrite storage directly without dispatching StorageEvent yet.
    localStorage.setItem("blackbox_access_token", adminBAccess);
    localStorage.setItem("blackbox_refresh_token", "admin-b-refresh");

    resolveInitial(new Response(null, { status: 401 }));

    await expect(request).rejects.toThrow("Authenticated session changed");
    expect(globalThis.fetch).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem("blackbox_access_token")).toBe(adminBAccess);
    expect(localStorage.getItem("blackbox_refresh_token")).toBe("admin-b-refresh");
  });
});
