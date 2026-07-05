"use client";

import { useEffect, useRef, useState, type ChangeEvent, type RefObject } from "react";
import { useTranslations } from "next-intl";
import { useBackups, type ExportHistoryItem } from "@/hooks/use-backup";

export const EXPORT_POLL_INTERVAL_MS = 1500;

export type BackupActionMessage = Readonly<{
  type: "success" | "error";
  title?: string;
  text: string;
}>;

export function useBackupManagementController() {
  const {
    backups,
    exports,
    loading,
    refreshError,
    refresh,
    restore,
    startExport,
    getJobStatus,
    downloadExport,
    importData,
  } = useBackups();
  const [actionMsg, setActionMsg] = useState<BackupActionMessage | null>(null);
  const [busy, setBusy] = useState(false);
  const [downloadBusyId, setDownloadBusyId] = useState<string | null>(null);
  const [activeExportJobId, setActiveExportJobId] = useState<string | null>(null);
  const [confirmAction, setConfirmAction] = useState<{
    type: "restore" | "import";
    filename?: string;
  } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [pendingImport, setPendingImport] = useState<File | null>(null);
  const t = useTranslations("settings");
  const controller = createBackupController({
    downloadExport,
    importData,
    pendingImport,
    refresh,
    restore,
    setActionMsg,
    setBusy,
    setConfirmAction,
    setDownloadBusyId,
    setActiveExportJobId,
    setPendingImport,
    startExport,
    t,
  });

  useExportPolling({
    activeExportJobId,
    getJobStatus,
    onCompleted: controller.handleExportCompleted,
    onFailed: controller.handleExportFailed,
  });

  return {
    actionMsg,
    activeExportJobId,
    backups,
    busy,
    confirmAction,
    downloadBusyId,
    exports,
    fileInputRef,
    handleConfirm: () => controller.handleConfirm(confirmAction),
    handleDownload: controller.handleDownload,
    handleExport: controller.handleExport,
    handleImport: controller.handleImport,
    handleRestore: controller.handleRestore,
    loading,
    refreshError,
    setConfirmAction,
    t,
  };
}

function createBackupController({
  downloadExport,
  importData,
  pendingImport,
  refresh,
  restore,
  setActionMsg,
  setBusy,
  setConfirmAction,
  setDownloadBusyId,
  setActiveExportJobId,
  setPendingImport,
  startExport,
  t,
}: {
  downloadExport: (jobId: string, filename?: string | null) => Promise<void>;
  importData: (file: File) => Promise<{ message: string }>;
  pendingImport: File | null;
  refresh: () => Promise<void>;
  restore: (filename: string) => Promise<{ message: string }>;
  setActionMsg: (message: BackupActionMessage | null) => void;
  setBusy: (value: boolean) => void;
  setConfirmAction: (value: { type: "restore" | "import"; filename?: string } | null) => void;
  setDownloadBusyId: (value: string | null) => void;
  setActiveExportJobId: (value: string | null) => void;
  setPendingImport: (file: File | null) => void;
  startExport: () => Promise<{ job_id: string }>;
  t: ReturnType<typeof useTranslations>;
}) {
  const exportActions = createExportActions({
    downloadExport,
    refresh,
    setActionMsg,
    setBusy,
    setDownloadBusyId,
    setActiveExportJobId,
    startExport,
    t,
  });
  const importActions = createImportRestoreActions({
    importData,
    pendingImport,
    refresh,
    restore,
    setActionMsg,
    setBusy,
    setConfirmAction,
    setPendingImport,
    t,
  });

  return {
    ...exportActions,
    ...importActions,
  };
}

function createExportActions({
  downloadExport,
  refresh,
  setActionMsg,
  setBusy,
  setDownloadBusyId,
  setActiveExportJobId,
  startExport,
  t,
}: {
  downloadExport: (jobId: string, filename?: string | null) => Promise<void>;
  refresh: () => Promise<void>;
  setActionMsg: (message: BackupActionMessage | null) => void;
  setBusy: (value: boolean) => void;
  setDownloadBusyId: (value: string | null) => void;
  setActiveExportJobId: (value: string | null) => void;
  startExport: () => Promise<{ job_id: string }>;
  t: ReturnType<typeof useTranslations>;
}) {
  return {
    async handleExport() {
      setBusy(true);
      setActionMsg(null);
      try {
        const result = await startExport();
        setActionMsg({
          type: "success",
          text: t("exportStarted", { jobId: result.job_id }),
        });
        setActiveExportJobId(result.job_id);
        await refresh();
      } catch (error) {
        setActionMsg({
          type: "error",
          title: t("exportFailed"),
          text: resolveBackupActionError(error, t("exportFailed")),
        });
      } finally {
        setBusy(false);
      }
    },
    async handleDownload(item: ExportHistoryItem) {
      setDownloadBusyId(item.job_id);
      setActionMsg(null);
      try {
        await downloadExport(item.job_id, item.filename);
        setActionMsg({ type: "success", text: t("downloadStarted") });
      } catch (error) {
        setActionMsg({
          type: "error",
          title: t("downloadFailed"),
          text: resolveBackupActionError(error, t("downloadFailed")),
        });
      } finally {
        setDownloadBusyId(null);
      }
    },
    async handleExportCompleted() {
      setActionMsg({ type: "success", text: t("exportReady") });
      setActiveExportJobId(null);
      await refresh();
    },
    async handleExportFailed(message: string | null) {
      setActionMsg({
        type: "error",
        title: t("exportFailed"),
        text: message || t("exportFailed"),
      });
      setActiveExportJobId(null);
      await refresh();
    },
  };
}

function createImportRestoreActions({
  importData,
  pendingImport,
  refresh,
  restore,
  setActionMsg,
  setBusy,
  setConfirmAction,
  setPendingImport,
  t,
}: {
  importData: (file: File) => Promise<{ message: string; warnings?: string[] }>;
  pendingImport: File | null;
  refresh: () => Promise<void>;
  restore: (filename: string) => Promise<{ message: string }>;
  setActionMsg: (message: BackupActionMessage | null) => void;
  setBusy: (value: boolean) => void;
  setConfirmAction: (value: { type: "restore" | "import"; filename?: string } | null) => void;
  setPendingImport: (file: File | null) => void;
  t: ReturnType<typeof useTranslations>;
}) {
  return {
    handleRestore(filename: string) {
      setConfirmAction({ type: "restore", filename });
    },
    handleImport(event: ChangeEvent<HTMLInputElement>) {
      const file = event.target.files?.[0];
      if (!file) return;
      setPendingImport(file);
      setConfirmAction({ type: "import" });
      event.target.value = "";
    },
    async handleConfirm(confirmAction: { type: "restore" | "import"; filename?: string } | null) {
      if (!confirmAction) return;
      setBusy(true);
      setActionMsg(null);
      setConfirmAction(null);
      try {
        if (confirmAction.type === "restore" && confirmAction.filename) {
          const result = await restore(confirmAction.filename);
          setActionMsg({ type: "success", text: result.message });
          await refresh();
        } else {
          if (!pendingImport) return;
          const result = await importData(pendingImport);
          setActionMsg({
            type: "success",
            text: formatImportMessage(result.message, result.warnings),
          });
          setPendingImport(null);
          await refresh();
        }
      } catch (error) {
        const fallback = confirmAction.type === "restore" ? t("restoreFailed") : t("importFailed");
        setActionMsg({
          type: "error",
          title: fallback,
          text: resolveBackupActionError(error, fallback),
        });
      } finally {
        setBusy(false);
      }
    },
  };
}

function formatImportMessage(message: string, warnings?: string[]) {
  if (!warnings || warnings.length === 0) {
    return message;
  }
  return `${message} ${warnings.join(" ")}`;
}

function useExportPolling({
  activeExportJobId,
  getJobStatus,
  onCompleted,
  onFailed,
}: {
  activeExportJobId: string | null;
  getJobStatus: (jobId: string) => Promise<{
    status: string;
    error_message: string | null;
  }>;
  onCompleted: () => Promise<void>;
  onFailed: (message: string | null) => Promise<void>;
}) {
  useEffect(() => {
    if (!activeExportJobId) return;

    let cancelled = false;
    const timer = window.setInterval(async () => {
      try {
        const job = await getJobStatus(activeExportJobId);
        if (cancelled) return;
        if (job.status === "completed") {
          await onCompleted();
        } else if (job.status === "failed") {
          await onFailed(job.error_message);
        }
      } catch (error) {
        if (!cancelled) {
          await onFailed(resolveUnknownErrorMessage(error));
        }
      }
    }, EXPORT_POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [activeExportJobId, getJobStatus, onCompleted, onFailed]);
}

function resolveBackupActionError(error: unknown, fallback: string) {
  return resolveUnknownErrorMessage(error) ?? fallback;
}

function resolveUnknownErrorMessage(error: unknown) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return null;
}

export interface AutomaticBackupProps {
  backups: {
    filename: string;
    date: string;
    size_bytes: number;
    size_human: string;
  }[];
  busy: boolean;
  fileInputRef: RefObject<HTMLInputElement | null>;
  loading: boolean;
  onImport: (event: ChangeEvent<HTMLInputElement>) => void;
  onRestore: (filename: string) => void;
}
