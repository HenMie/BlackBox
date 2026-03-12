import { describe, it, expect, beforeEach, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useBackups } from "@/hooks/use-backup";

describe("useBackups", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches backups list on mount", async () => {
    const { result } = renderHook(() => useBackups());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // MSW handler returns { backups: [] }
    expect(result.current.backups).toEqual([]);
    expect(result.current.exports).toEqual([]);
  });

  it("starts with loading true", () => {
    const { result } = renderHook(() => useBackups());

    expect(result.current.loading).toBe(true);
    expect(result.current.backups).toEqual([]);
    expect(result.current.exports).toEqual([]);
  });

  it("refresh reloads backups", async () => {
    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.backups).toEqual([]);
  });


  it("preserves previous data and exposes refreshError when refresh fails", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: vi.fn().mockResolvedValue({ backups: [{ filename: "b1", date: "2026-03-12", size_bytes: 1, size_human: "1 B" }] }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: vi.fn().mockResolvedValue({ exports: [] }),
      })
      .mockRejectedValueOnce(new Error("network down"))
      .mockRejectedValueOnce(new Error("network down"));

    vi.stubGlobal("fetch", fetchMock);

    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.backups).toHaveLength(1);
    expect(result.current.refreshError).toBeNull();

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
      expect(result.current.refreshError?.message).toBe("network down");
    });

    expect(result.current.backups).toHaveLength(1);
  });

  it("exposes restore, startExport, getJobStatus, importData callbacks", async () => {
    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(typeof result.current.restore).toBe("function");
    expect(typeof result.current.startExport).toBe("function");
    expect(typeof result.current.getJobStatus).toBe("function");
    expect(typeof result.current.downloadExport).toBe("function");
    expect(typeof result.current.importData).toBe("function");
  });

  it("downloadExport requests blob with auth header", async () => {
    const blob = new Blob(["hello"], { type: "application/gzip" });
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/v1/data/backups")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: vi.fn().mockResolvedValue({ backups: [] }),
        });
      }
      if (url.endsWith("/v1/data/exports")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: vi.fn().mockResolvedValue({ exports: [] }),
        });
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        blob: vi.fn().mockResolvedValue(blob),
      });
    });
    const createObjectURL = vi.fn().mockReturnValue("blob:mock");
    const revokeObjectURL = vi.fn();
    const anchor = document.createElement("a");
    const click = vi.spyOn(anchor, "click").mockImplementation(() => {});

    vi.stubGlobal("fetch", fetchMock);
    vi.spyOn(document, "createElement").mockReturnValue(anchor);
    vi.stubGlobal("URL", {
      createObjectURL,
      revokeObjectURL,
    });

    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.downloadExport("job-1", "job-1.tar.gz");
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/data/export/job-1/download",
      expect.objectContaining({
        headers: expect.any(Headers),
      }),
    );
    const downloadCall = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/v1/data/export/job-1/download")
    );
    const downloadHeaders = downloadCall?.[1]?.headers as Headers;
    expect(downloadHeaders.get("Authorization")).toBe("Bearer test-token");
    expect(click).toHaveBeenCalledTimes(1);
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    expect(revokeObjectURL).toHaveBeenCalledTimes(1);
  });
});
