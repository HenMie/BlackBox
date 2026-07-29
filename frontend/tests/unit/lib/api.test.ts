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
});
