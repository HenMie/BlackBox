import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { api, apiBlob, ApiError } from "@/lib/api";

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
