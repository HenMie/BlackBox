import { createElement, type ReactNode } from "react";
import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import {
  useBackups,
  type BackupInfo,
  type ExportHistoryItem,
} from "@/hooks/use-backup";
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

const accountABackup: BackupInfo = {
  filename: "account-a.tar.gz",
  date: "2026-07-30",
  size_bytes: 1,
  size_human: "1 B",
};

const accountBBackup: BackupInfo = {
  filename: "account-b.tar.gz",
  date: "2026-07-30",
  size_bytes: 2,
  size_human: "2 B",
};

const accountAExport: ExportHistoryItem = {
  job_id: "account-a-job",
  status: "completed",
  filename: "account-a-export.tar.gz",
  size_bytes: 1,
  created_at: "2026-07-30T00:00:00Z",
  updated_at: "2026-07-30T00:00:01Z",
  error_message: null,
  download_ready: true,
};

describe("useBackups session isolation", () => {
  beforeEach(() => {
    localStorage.clear();
    setTokens("account-a-access", "account-a-refresh");
  });

  it("clears account A data, reloads for B, and rejects delayed A refreshes", async () => {
    const delayedABackups = createDeferred<{ backups: BackupInfo[] }>();
    const delayedAExports = createDeferred<{ exports: ExportHistoryItem[] }>();
    const delayedBBackups = createDeferred<{ backups: BackupInfo[] }>();
    const delayedBExports = createDeferred<{ exports: ExportHistoryItem[] }>();
    let accountABackupRequests = 0;
    let accountAExportRequests = 0;
    let accountBBackupRequests = 0;
    let accountBExportRequests = 0;

    server.use(
      http.get("/api/v1/data/backups", ({ request }) => {
        if (request.headers.get("authorization") === "Bearer account-b-access") {
          accountBBackupRequests += 1;
          return delayedBBackups.promise.then((body) => HttpResponse.json(body));
        }
        accountABackupRequests += 1;
        if (accountABackupRequests === 1) {
          return HttpResponse.json({ backups: [accountABackup] });
        }
        return delayedABackups.promise.then((body) => HttpResponse.json(body));
      }),
      http.get("/api/v1/data/exports", ({ request }) => {
        if (request.headers.get("authorization") === "Bearer account-b-access") {
          accountBExportRequests += 1;
          return delayedBExports.promise.then((body) => HttpResponse.json(body));
        }
        accountAExportRequests += 1;
        if (accountAExportRequests === 1) {
          return HttpResponse.json({ exports: [accountAExport] });
        }
        return delayedAExports.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useBackups(), { wrapper });
    await waitFor(() => expect(result.current.backups).toEqual([accountABackup]));
    expect(result.current.exports).toEqual([accountAExport]);

    act(() => {
      void result.current.refresh();
    });
    await waitFor(() => {
      expect(accountABackupRequests).toBe(2);
      expect(accountAExportRequests).toBe(2);
    });

    act(() => setTokens("account-b-access", "account-b-refresh"));

    expect(result.current.backups).toEqual([]);
    expect(result.current.exports).toEqual([]);
    expect(result.current.backupsLoading).toBe(true);
    expect(result.current.exportsLoading).toBe(true);
    expect(result.current.backupsError).toBeNull();
    expect(result.current.exportsError).toBeNull();
    await waitFor(() => {
      expect(accountBBackupRequests).toBe(1);
      expect(accountBExportRequests).toBe(1);
    });

    delayedABackups.resolve({ backups: [accountABackup] });
    delayedAExports.resolve({ exports: [accountAExport] });
    await act(async () => {
      await Promise.all([delayedABackups.promise, delayedAExports.promise]);
      await Promise.resolve();
    });
    expect(result.current.backups).toEqual([]);
    expect(result.current.exports).toEqual([]);
    expect(result.current.backupsLoading).toBe(true);
    expect(result.current.exportsLoading).toBe(true);
    expect(result.current.backupsError).toBeNull();
    expect(result.current.exportsError).toBeNull();

    delayedBBackups.resolve({ backups: [accountBBackup] });
    delayedBExports.resolve({ exports: [] });
    await waitFor(() => expect(result.current.backups).toEqual([accountBBackup]));
    expect(result.current.exports).toEqual([]);
    expect(result.current.backupsLoading).toBe(false);
    expect(result.current.exportsLoading).toBe(false);
  });

  it("clears account A data on logout without reloading or accepting delayed responses", async () => {
    const delayedBackups = createDeferred<{ backups: BackupInfo[] }>();
    const delayedExports = createDeferred<{ exports: ExportHistoryItem[] }>();
    let backupRequests = 0;
    let exportRequests = 0;

    server.use(
      http.get("/api/v1/data/backups", () => {
        backupRequests += 1;
        if (backupRequests === 1) {
          return HttpResponse.json({ backups: [accountABackup] });
        }
        return delayedBackups.promise.then((body) => HttpResponse.json(body));
      }),
      http.get("/api/v1/data/exports", () => {
        exportRequests += 1;
        if (exportRequests === 1) {
          return HttpResponse.json({ exports: [accountAExport] });
        }
        return delayedExports.promise.then((body) => HttpResponse.json(body));
      }),
    );

    const { result } = renderHook(() => useBackups(), { wrapper });
    await waitFor(() => expect(result.current.backups).toEqual([accountABackup]));

    act(() => {
      void result.current.refresh();
    });
    await waitFor(() => {
      expect(backupRequests).toBe(2);
      expect(exportRequests).toBe(2);
    });

    act(() => clearTokens());

    expect(result.current.backups).toEqual([]);
    expect(result.current.exports).toEqual([]);
    expect(result.current.backupsLoading).toBe(false);
    expect(result.current.exportsLoading).toBe(false);
    expect(result.current.backupsError).toBeNull();
    expect(result.current.exportsError).toBeNull();
    expect(backupRequests).toBe(2);
    expect(exportRequests).toBe(2);

    delayedBackups.resolve({ backups: [accountABackup] });
    delayedExports.resolve({ exports: [accountAExport] });
    await act(async () => {
      await Promise.all([delayedBackups.promise, delayedExports.promise]);
      await Promise.resolve();
    });

    expect(result.current.backups).toEqual([]);
    expect(result.current.exports).toEqual([]);
    expect(result.current.backupsLoading).toBe(false);
    expect(result.current.exportsLoading).toBe(false);
    expect(result.current.backupsError).toBeNull();
    expect(result.current.exportsError).toBeNull();
  });
});
