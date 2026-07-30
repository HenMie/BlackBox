import { describe, it, expect, beforeEach, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { useBackups, type BackupInfo } from "@/hooks/use-backup";
import { server } from "../../mocks/server";

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((next) => {
    resolve = next;
  });
  return { promise, resolve };
}

describe("useBackups", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches backups list on mount", async () => {
    const { result } = renderHook(() => useBackups());

    expect(result.current.backupsLoading).toBe(true);
    expect(result.current.exportsLoading).toBe(true);

    await waitFor(() => {
      expect(result.current.backupsLoading).toBe(false);
      expect(result.current.exportsLoading).toBe(false);
    });

    // MSW handler returns { backups: [] }
    expect(result.current.backups).toEqual([]);
    expect(result.current.exports).toEqual([]);
  });

  it("starts with loading true", () => {
    const { result } = renderHook(() => useBackups());

    expect(result.current.backupsLoading).toBe(true);
    expect(result.current.exportsLoading).toBe(true);
    expect(result.current.backups).toEqual([]);
    expect(result.current.exports).toEqual([]);
  });

  it("refresh reloads backups", async () => {
    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.backupsLoading).toBe(false);
      expect(result.current.exportsLoading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.backupsLoading).toBe(false);
      expect(result.current.exportsLoading).toBe(false);
    });

    expect(result.current.backups).toEqual([]);
  });


  it("updates backups when export history refresh fails", async () => {
    let refreshing = false;
    server.use(
      http.get("/api/v1/data/backups", () => HttpResponse.json({
        backups: [{
          filename: refreshing ? "new-backup.tar.gz" : "old-backup.tar.gz",
          date: "2026-03-12",
          size_bytes: 1,
          size_human: "1 B",
        }],
      })),
      http.get("/api/v1/data/exports", () => (
        refreshing
          ? HttpResponse.json({ detail: "export history unavailable" }, { status: 500 })
          : HttpResponse.json({ exports: [{
              job_id: "old-export",
              status: "completed",
              filename: "old-export.tar.gz",
              size_bytes: 1,
              created_at: "2026-03-12T00:00:00Z",
              updated_at: "2026-03-12T00:00:01Z",
              error_message: null,
              download_ready: true,
            }] })
      )),
    );
    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.backupsLoading).toBe(false);
      expect(result.current.exportsLoading).toBe(false);
    });

    refreshing = true;

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.backups[0]?.filename).toBe("new-backup.tar.gz");
    expect(result.current.exports[0]?.job_id).toBe("old-export");
    expect(result.current.backupsError).toBeNull();
    expect(result.current.exportsError?.message).toBe("export history unavailable");
  });

  it("updates export history when backup refresh fails", async () => {
    let refreshing = false;
    server.use(
      http.get("/api/v1/data/backups", () => (
        refreshing
          ? HttpResponse.json({ detail: "backup list unavailable" }, { status: 500 })
          : HttpResponse.json({ backups: [{
              filename: "old-backup.tar.gz",
              date: "2026-03-12",
              size_bytes: 1,
              size_human: "1 B",
            }] })
      )),
      http.get("/api/v1/data/exports", () => HttpResponse.json({
        exports: [{
          job_id: refreshing ? "new-export" : "old-export",
          status: "completed",
          filename: refreshing ? "new-export.tar.gz" : "old-export.tar.gz",
          size_bytes: 1,
          created_at: "2026-03-12T00:00:00Z",
          updated_at: "2026-03-12T00:00:01Z",
          error_message: null,
          download_ready: true,
        }],
      })),
    );
    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.backupsLoading).toBe(false);
      expect(result.current.exportsLoading).toBe(false);
    });

    refreshing = true;

    await act(async () => {
      await result.current.refresh();
    });

    expect(result.current.backups[0]?.filename).toBe("old-backup.tar.gz");
    expect(result.current.exports[0]?.job_id).toBe("new-export");
    expect(result.current.backupsError?.message).toBe("backup list unavailable");
    expect(result.current.exportsError).toBeNull();
  });

  it("does not let an export-only refresh supersede an in-flight backup refresh", async () => {
    let backupRequests = 0;
    let exportRequests = 0;
    const delayedBackup = createDeferred<{ backups: BackupInfo[] }>();

    server.use(
      http.get("/api/v1/data/backups", () => {
        backupRequests += 1;
        return backupRequests === 1
          ? HttpResponse.json({ backups: [] })
          : delayedBackup.promise.then((body) => HttpResponse.json(body));
      }),
      http.get("/api/v1/data/exports", () => {
        exportRequests += 1;
        return HttpResponse.json({
          exports: exportRequests === 1 ? [] : [{
            job_id: "refreshed-export",
            status: "completed",
            filename: "refreshed-export.tar.gz",
            size_bytes: 1,
            created_at: "2026-03-12T00:00:00Z",
            updated_at: "2026-03-12T00:00:01Z",
            error_message: null,
            download_ready: true,
          }],
        });
      }),
    );
    const { result } = renderHook(() => useBackups());
    await waitFor(() => {
      expect(result.current.backupsLoading).toBe(false);
      expect(result.current.exportsLoading).toBe(false);
    });

    act(() => {
      void result.current.refreshBackups();
      void result.current.refreshExports();
    });
    await waitFor(() => expect(result.current.exports[0]?.job_id).toBe("refreshed-export"));
    expect(result.current.backupsLoading).toBe(true);

    delayedBackup.resolve({
      backups: [{
        filename: "refreshed-backup.tar.gz",
        date: "2026-03-12",
        size_bytes: 1,
        size_human: "1 B",
      }],
    });

    await waitFor(() => {
      expect(result.current.backups[0]?.filename).toBe("refreshed-backup.tar.gz");
      expect(result.current.backupsLoading).toBe(false);
    });
    expect(result.current.exports[0]?.job_id).toBe("refreshed-export");
  });

  it("exposes restore, startExport, getJobStatus, importData callbacks", async () => {
    const { result } = renderHook(() => useBackups());

    await waitFor(() => {
      expect(result.current.backupsLoading).toBe(false);
      expect(result.current.exportsLoading).toBe(false);
    });

    expect(typeof result.current.restore).toBe("function");
    expect(typeof result.current.startExport).toBe("function");
    expect(typeof result.current.getJobStatus).toBe("function");
    expect(typeof result.current.downloadExport).toBe("function");
    expect(typeof result.current.importData).toBe("function");
    expect(typeof result.current.refreshBackups).toBe("function");
    expect(typeof result.current.refreshExports).toBe("function");
  });

  it("starts restore through the authenticated async job endpoint", async () => {
    let requestBody: unknown;
    let authorization: string | null = null;
    server.use(
      http.post("/api/v1/data/restore", async ({ request }) => {
        requestBody = await request.json();
        authorization = request.headers.get("authorization");
        return HttpResponse.json({
          job_id: "restore-job-1",
          status: "pending",
          message: "Restore job started",
        });
      }),
    );
    const { result } = renderHook(() => useBackups());
    await waitFor(() => {
      expect(result.current.backupsLoading).toBe(false);
      expect(result.current.exportsLoading).toBe(false);
    });

    let response: Awaited<ReturnType<typeof result.current.restore>> | undefined;
    await act(async () => {
      response = await result.current.restore("2026-03-11.tar.gz");
    });

    expect(requestBody).toEqual({ filename: "2026-03-11.tar.gz" });
    expect(authorization).toBe("Bearer test-token");
    expect(response).toEqual({
      job_id: "restore-job-1",
      status: "pending",
      message: "Restore job started",
    });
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
      expect(result.current.backupsLoading).toBe(false);
      expect(result.current.exportsLoading).toBe(false);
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
