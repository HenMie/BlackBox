import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  BackupManagementPanel,
  EXPORT_POLL_INTERVAL_MS,
} from "@/components/settings/backup-management-panel";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
import { setTokens } from "@/lib/auth";

vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => {
    const fn = (key: string) => `${ns}.${key}`;
    return fn;
  },
}));

const mockHook = vi.fn();

vi.mock("@/hooks/use-backup", () => ({
  useBackups: () => mockHook(),
}));

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function expectFeedbackInCard(element: HTMLElement, title: string) {
  const card = element.closest<HTMLElement>('[data-slot="card"]');
  expect(card).not.toBeNull();
  expect(within(card!).getByText(title)).toBeInTheDocument();
}

describe("BackupManagementPanel", () => {
  const refresh = vi.fn();
  const refreshBackups = vi.fn();
  const refreshExports = vi.fn();
  const restore = vi.fn();
  const startExport = vi.fn();
  const getJobStatus = vi.fn();
  const downloadExport = vi.fn();
  const importData = vi.fn();

  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
    mockHook.mockReturnValue({
      backups: [
        {
          filename: "2026-03-11.tar.gz",
          date: "2026-03-11",
          size_bytes: 1024,
          size_human: "1.0 KB",
        },
      ],
      exports: [],
      backupsLoading: false,
      exportsLoading: false,
      backupsError: null,
      exportsError: null,
      refresh,
      refreshBackups,
      refreshExports,
      restore,
      startExport,
      getJobStatus,
      downloadExport,
      importData,
    });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("renders manual export and auto backup sections", () => {
    vi.useRealTimers();
    render(<BackupManagementPanel />);

    expect(screen.getAllByText("settings.manualExportTitle").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("settings.autoBackupsTitle").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("2026-03-11")).toBeInTheDocument();
  });

  it("shows export history item after polling completes", async () => {
    vi.useRealTimers();
    startExport.mockResolvedValue({
      job_id: "job-1",
      status: "pending",
      message: "started",
    });
    getJobStatus.mockResolvedValue({
      id: "job-1",
      job_type: "export",
      status: "completed",
      result: { filename: "job-1.tar.gz", size_bytes: 123, download_ready: true },
      error_message: null,
      created_at: "2026-03-11T00:00:00Z",
      updated_at: "2026-03-11T00:00:01Z",
    });

    const user = userEvent.setup();
    render(<BackupManagementPanel />);

    await user.click(screen.getByRole("button", { name: "settings.exportData" }));

    await waitFor(() => {
      expect(getJobStatus).toHaveBeenCalledWith("job-1");
      expect(refreshExports).toHaveBeenCalledTimes(2);
    }, { timeout: EXPORT_POLL_INTERVAL_MS + 1500 });
    expect(refreshBackups).not.toHaveBeenCalled();
    expect(refresh).not.toHaveBeenCalled();
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("settings.exportReady");
    expectFeedbackInCard(status, "settings.manualExportTitle");
  });

  it("refreshes only export history when export polling fails", async () => {
    startExport.mockResolvedValue({
      job_id: "job-failed",
      status: "pending",
      message: "started",
    });
    getJobStatus.mockResolvedValue({
      id: "job-failed",
      job_type: "export",
      status: "failed",
      result: null,
      error_message: "export worker failed",
      created_at: "2026-03-11T00:00:00Z",
      updated_at: "2026-03-11T00:00:01Z",
    });

    render(<BackupManagementPanel />);
    fireEvent.click(screen.getByRole("button", { name: "settings.exportData" }));
    await act(async () => {
      await Promise.resolve();
    });
    expect(refreshExports).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(EXPORT_POLL_INTERVAL_MS);
    });

    expect(refreshExports).toHaveBeenCalledTimes(2);
    expect(refreshBackups).not.toHaveBeenCalled();
    expect(refresh).not.toHaveBeenCalled();
    const alert = screen.getByRole("alert", { name: "settings.exportFailed" });
    expect(alert).toHaveAccessibleDescription("export worker failed");
    expectFeedbackInCard(alert, "settings.manualExportTitle");
    expect(screen.queryByText("settings.exportPolling")).not.toBeInTheDocument();
  });

  it("does not overlap slow export status requests", async () => {
    startExport.mockResolvedValue({
      job_id: "job-slow",
      status: "pending",
      message: "started",
    });
    const pollRequest = createDeferred<{
      id: string;
      job_type: string;
      status: string;
      result: null;
      error_message: null;
      created_at: string;
      updated_at: string;
    }>();
    getJobStatus.mockReturnValue(pollRequest.promise);
    const { rerender } = render(<BackupManagementPanel />);

    fireEvent.click(screen.getByRole("button", { name: "settings.exportData" }));
    await act(async () => {
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(EXPORT_POLL_INTERVAL_MS);
    });
    expect(getJobStatus).toHaveBeenCalledTimes(1);

    rerender(<BackupManagementPanel />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(EXPORT_POLL_INTERVAL_MS * 2);
    });
    expect(getJobStatus).toHaveBeenCalledTimes(1);

    await act(async () => {
      pollRequest.resolve({
        id: "job-slow",
        job_type: "export",
        status: "processing",
        result: null,
        error_message: null,
        created_at: "2026-03-11T00:00:00Z",
        updated_at: "2026-03-11T00:00:01Z",
      });
      await pollRequest.promise;
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(EXPORT_POLL_INTERVAL_MS);
    });
    expect(getJobStatus).toHaveBeenCalledTimes(2);
  });

  it("does not enable download button for failed export", () => {
    vi.useRealTimers();
    mockHook.mockReturnValue({
      backups: [],
      exports: [
        {
          job_id: "job-failed",
          status: "failed",
          filename: null,
          size_bytes: null,
          created_at: "2026-03-11T00:00:00Z",
          updated_at: "2026-03-11T00:00:01Z",
          error_message: "boom",
          download_ready: false,
        },
      ],
      backupsLoading: false,
      exportsLoading: false,
      backupsError: null,
      exportsError: null,
      refresh,
      refreshBackups,
      refreshExports,
      restore,
      startExport,
      getJobStatus,
      downloadExport,
      importData,
    });

    render(<BackupManagementPanel />);

    expect(screen.getByRole("button", { name: "settings.downloadExport job-failed" })).toBeDisabled();
    expect(screen.getByRole("alert", { name: "settings.exportFailed" })).toHaveAccessibleDescription(
      "boom",
    );
  });

  it("shows the concrete export start failure", async () => {
    vi.useRealTimers();
    const exportRequest = createDeferred<unknown>();
    startExport.mockReturnValueOnce(exportRequest.promise);

    const user = userEvent.setup();
    render(<BackupManagementPanel />);

    const exportButton = screen.getByRole("button", { name: "settings.exportData" });
    expect(exportButton).toHaveAttribute("title", "settings.exportData");
    await user.click(exportButton);

    const exportingButton = await screen.findByRole("button", { name: "settings.exporting" });
    expect(exportingButton).toHaveAttribute("aria-busy", "true");
    expect(exportingButton).toHaveAttribute("title", "settings.exporting");

    exportRequest.reject(new Error("export queue offline"));

    const alert = await screen.findByRole("alert", { name: "settings.exportFailed" });
    expect(alert).toHaveAccessibleDescription("export queue offline");
    expectFeedbackInCard(alert, "settings.manualExportTitle");
    expect(refresh).not.toHaveBeenCalled();
    expect(refreshBackups).not.toHaveBeenCalled();
    expect(refreshExports).not.toHaveBeenCalled();
  });

  it("confirms restore actions before calling restore", async () => {
    vi.useRealTimers();
    restore.mockResolvedValue({ message: "restored ok" });

    const user = userEvent.setup();
    render(<BackupManagementPanel />);

    const restoreButton = screen.getByRole("button", { name: "settings.restore 2026-03-11.tar.gz" });
    expect(restoreButton).toHaveAttribute("title", "settings.restore 2026-03-11.tar.gz");
    await user.click(restoreButton);

    expect(screen.getByText("settings.restoreConfirm")).toBeInTheDocument();
    expect(restore).not.toHaveBeenCalled();

    expect(screen.getByRole("button", { name: "common.cancel" })).toHaveAttribute("title", "common.cancel");
    const confirmButton = screen.getByRole("button", { name: "common.confirm" });
    expect(confirmButton).toHaveAttribute("title", "common.confirm");
    await user.click(confirmButton);

    await waitFor(() => {
      expect(restore).toHaveBeenCalledWith("2026-03-11.tar.gz");
      expect(refresh).toHaveBeenCalled();
    });
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("restored ok");
    expectFeedbackInCard(status, "settings.autoBackupsTitle");
  });

  it("shows the concrete restore failure after confirmation", async () => {
    vi.useRealTimers();
    restore.mockRejectedValue(new Error("restore staging failed"));

    const user = userEvent.setup();
    render(<BackupManagementPanel />);

    await user.click(screen.getByRole("button", { name: "settings.restore 2026-03-11.tar.gz" }));
    await user.click(screen.getByRole("button", { name: "common.confirm" }));

    await waitFor(() => {
      expect(restore).toHaveBeenCalledWith("2026-03-11.tar.gz");
    });
    const alert = await screen.findByRole("alert", { name: "settings.restoreFailed" });
    expect(alert).toHaveAccessibleDescription("restore staging failed");
    expectFeedbackInCard(alert, "settings.autoBackupsTitle");
    expect(refresh).not.toHaveBeenCalled();
    expect(refreshBackups).not.toHaveBeenCalled();
    expect(refreshExports).not.toHaveBeenCalled();
  });

  it("confirms imports before calling importData and shows warning text", async () => {
    vi.useRealTimers();
    importData.mockResolvedValue({
      message: "imported ok",
      warnings: ["warn one", "warn two"],
    });

    const user = userEvent.setup();
    const { container } = render(<BackupManagementPanel />);
    const input = container.querySelector('input[type="file"]');
    expect(input).not.toBeNull();
    expect(screen.getByRole("button", { name: "settings.importData" })).toHaveAttribute(
      "title",
      "settings.importData",
    );
    expect(input).toHaveAttribute("aria-label", "settings.importData");
    expect(input).toHaveAttribute("title", "settings.importData");

    const file = new File(["backup"], "archive.tgz", { type: "application/gzip" });
    fireEvent.change(input!, { target: { files: [file] } });

    expect(screen.getByText("settings.importConfirm")).toBeInTheDocument();
    expect(importData).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "common.confirm" }));

    await waitFor(() => {
      expect(importData).toHaveBeenCalledWith(expect.objectContaining({ name: "archive.tgz" }));
      expect(refresh).toHaveBeenCalled();
    });
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("imported ok warn one warn two");
    expectFeedbackInCard(status, "settings.autoBackupsTitle");
  });

  it("shows the concrete import failure after confirmation", async () => {
    vi.useRealTimers();
    importData.mockRejectedValue(new Error("import archive rejected"));

    const user = userEvent.setup();
    const { container } = render(<BackupManagementPanel />);
    const input = container.querySelector('input[type="file"]');
    expect(input).not.toBeNull();

    const file = new File(["backup"], "archive.tgz", { type: "application/gzip" });
    fireEvent.change(input!, { target: { files: [file] } });
    await user.click(screen.getByRole("button", { name: "common.confirm" }));

    await waitFor(() => {
      expect(importData).toHaveBeenCalledWith(expect.objectContaining({ name: "archive.tgz" }));
    });
    const alert = await screen.findByRole("alert", { name: "settings.importFailed" });
    expect(alert).toHaveAccessibleDescription("import archive rejected");
    expectFeedbackInCard(alert, "settings.autoBackupsTitle");
    expect(refresh).not.toHaveBeenCalled();
  });

  it("calls downloadExport when clicking download", async () => {
    vi.useRealTimers();
    const downloadRequest = createDeferred<void>();
    downloadExport.mockReturnValueOnce(downloadRequest.promise);
    mockHook.mockReturnValue({
      backups: [],
      exports: [
        {
          job_id: "job-ok",
          status: "completed",
          filename: "job-ok.tar.gz",
          size_bytes: 123,
          created_at: "2026-03-11T00:00:00Z",
          updated_at: "2026-03-11T00:00:01Z",
          error_message: null,
          download_ready: true,
        },
      ],
      backupsLoading: false,
      exportsLoading: false,
      backupsError: null,
      exportsError: null,
      refresh,
      refreshBackups,
      refreshExports,
      restore,
      startExport,
      getJobStatus,
      downloadExport,
      importData,
    });

    const user = userEvent.setup();
    render(<BackupManagementPanel />);

    const downloadButton = screen.getByRole("button", { name: "settings.downloadExport job-ok.tar.gz" });
    expect(downloadButton).toHaveAttribute("title", "settings.downloadExport job-ok.tar.gz");
    await user.click(downloadButton);

    const downloadingButton = await screen.findByRole("button", { name: "common.downloading job-ok.tar.gz" });
    expect(downloadingButton).toHaveAttribute("aria-busy", "true");
    expect(downloadingButton).toHaveAttribute("title", "common.downloading job-ok.tar.gz");

    await act(async () => {
      downloadRequest.resolve();
      await downloadRequest.promise;
    });

    expect(downloadExport).toHaveBeenCalledWith("job-ok", "job-ok.tar.gz");
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("settings.downloadStarted");
    expectFeedbackInCard(status, "settings.manualExportTitle");
  });

  it("shows the concrete download failure by action", async () => {
    vi.useRealTimers();
    downloadExport.mockRejectedValueOnce(new Error("download token expired"));
    mockHook.mockReturnValue({
      backups: [],
      exports: [
        {
          job_id: "job-ok",
          status: "completed",
          filename: "job-ok.tar.gz",
          size_bytes: 123,
          created_at: "2026-03-11T00:00:00Z",
          updated_at: "2026-03-11T00:00:01Z",
          error_message: null,
          download_ready: true,
        },
      ],
      backupsLoading: false,
      exportsLoading: false,
      backupsError: null,
      exportsError: null,
      refresh,
      refreshBackups,
      refreshExports,
      restore,
      startExport,
      getJobStatus,
      downloadExport,
      importData,
    });

    const user = userEvent.setup();
    render(<BackupManagementPanel />);

    await user.click(screen.getByRole("button", { name: "settings.downloadExport job-ok.tar.gz" }));

    const alert = await screen.findByRole("alert", { name: "settings.downloadFailed" });
    expect(alert).toHaveAccessibleDescription("download token expired");
    expectFeedbackInCard(alert, "settings.manualExportTitle");
  });

  it("keeps backups visible when export history fails and retries only exports", async () => {
    vi.useRealTimers();
    mockHook.mockReturnValue({
      backups: [
        {
          filename: "healthy-backup.tar.gz",
          date: "2026-03-12",
          size_bytes: 1024,
          size_human: "1.0 KB",
        },
      ],
      exports: [],
      backupsLoading: false,
      exportsLoading: false,
      backupsError: null,
      exportsError: { message: "export history unavailable" },
      refresh,
      refreshBackups,
      refreshExports,
      restore,
      startExport,
      getJobStatus,
      downloadExport,
      importData,
    });

    render(<BackupManagementPanel />);

    expect(screen.getByText("healthy-backup.tar.gz")).toBeInTheDocument();
    expect(screen.getByRole("alert", { name: "common.error" })).toHaveAccessibleDescription(
      "export history unavailable",
    );
    expect(screen.queryByText("settings.noExports")).not.toBeInTheDocument();
    expect(screen.queryByText("settings.noBackups")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "common.retry" }));
    expect(refreshExports).toHaveBeenCalledTimes(1);
    expect(refreshBackups).not.toHaveBeenCalled();
  });

  it("keeps export history visible when backups fail and retries only backups", async () => {
    vi.useRealTimers();
    mockHook.mockReturnValue({
      backups: [],
      exports: [
        {
          job_id: "healthy-export",
          status: "completed",
          filename: "healthy-export.tar.gz",
          size_bytes: 123,
          created_at: "2026-03-12T00:00:00Z",
          updated_at: "2026-03-12T00:00:01Z",
          error_message: null,
          download_ready: true,
        },
      ],
      backupsLoading: false,
      exportsLoading: false,
      backupsError: { message: "backup list unavailable" },
      exportsError: null,
      refresh,
      refreshBackups,
      refreshExports,
      restore,
      startExport,
      getJobStatus,
      downloadExport,
      importData,
    });

    render(<BackupManagementPanel />);

    expect(screen.getByText("healthy-export.tar.gz")).toBeInTheDocument();
    expect(screen.getByRole("alert", { name: "common.error" })).toHaveAccessibleDescription(
      "backup list unavailable",
    );
    expect(screen.queryByText("settings.noExports")).not.toBeInTheDocument();
    expect(screen.queryByText("settings.noBackups")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "common.retry" }));
    expect(refreshBackups).toHaveBeenCalledTimes(1);
    expect(refreshExports).not.toHaveBeenCalled();
  });

  it("discards an account A replace-import confirmation when the session changes to B", () => {
    vi.useRealTimers();
    setTokens("account-a-access", "account-a-refresh");
    const { container } = render(
      <SessionResetBoundary>
        <BackupManagementPanel />
      </SessionResetBoundary>,
    );
    const input = container.querySelector('input[type="file"]');
    const file = new File(["account-a"], "account-a.tgz", {
      type: "application/gzip",
    });
    fireEvent.change(input!, { target: { files: [file] } });
    expect(screen.getByText("settings.importConfirm")).toBeInTheDocument();

    act(() => setTokens("account-b-access", "account-b-refresh"));

    expect(screen.queryByText("settings.importConfirm")).not.toBeInTheDocument();
    expect(importData).not.toHaveBeenCalled();
  });

  it("ignores an account A export response that completes after switching to B", async () => {
    vi.useRealTimers();
    setTokens("account-a-access", "account-a-refresh");
    const exportRequest = createDeferred<{
      job_id: string;
      status: string;
      message: string;
    }>();
    startExport.mockReturnValueOnce(exportRequest.promise);
    const user = userEvent.setup();
    render(
      <SessionResetBoundary>
        <BackupManagementPanel />
      </SessionResetBoundary>,
    );

    await user.click(screen.getByRole("button", { name: "settings.exportData" }));
    expect(screen.getByRole("button", { name: "settings.exporting" })).toBeDisabled();

    act(() => setTokens("account-b-access", "account-b-refresh"));
    expect(screen.getByRole("button", { name: "settings.exportData" })).toBeEnabled();

    await act(async () => {
      exportRequest.resolve({ job_id: "account-a-job", status: "pending", message: "started" });
      await exportRequest.promise;
    });

    expect(refresh).not.toHaveBeenCalled();
    expect(refreshBackups).not.toHaveBeenCalled();
    expect(refreshExports).not.toHaveBeenCalled();
    expect(screen.queryByText("settings.exportPolling")).not.toBeInTheDocument();
    expect(screen.queryByText(/account-a-job/)).not.toBeInTheDocument();
  });

});
