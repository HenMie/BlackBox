"use client";

import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";
import { useTranslations } from "next-intl";
import { useBackups, type ExportHistoryItem } from "@/hooks/use-backup";
import { getSessionEpoch, registerSessionReset } from "@/lib/session-reset";

export const EXPORT_POLL_INTERVAL_MS = 1500;

export type BackupActionMessage = Readonly<{
  type: "success" | "error";
  title?: string;
  text: string;
}>;

export type BackupConfirmAction = Readonly<{
  type: "restore" | "import";
  filename?: string;
  sessionEpoch: number;
}>;

function createOperationLifetime() {
  let active = true;
  return {
    activate: () => {
      active = true;
    },
    deactivate: () => {
      active = false;
    },
    isActive: () => active,
  };
}

export function useBackupManagementController() {
  const {
    backups,
    exports,
    backupsLoading,
    exportsLoading,
    backupsError,
    exportsError,
    refresh,
    refreshBackups,
    refreshExports,
    restore,
    startExport,
    getJobStatus,
    downloadExport,
    importData,
  } = useBackups();
  const [exportActionMsg, setExportActionMsg] = useState<BackupActionMessage | null>(null);
  const [backupActionMsg, setBackupActionMsg] = useState<BackupActionMessage | null>(null);
  const [busy, setBusy] = useState(false);
  const [downloadBusyId, setDownloadBusyId] = useState<string | null>(null);
  const [activeExportJobId, setActiveExportJobId] = useState<string | null>(null);
  const [confirmAction, setConfirmAction] = useState<BackupConfirmAction | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [pendingImport, setPendingImport] = useState<File | null>(null);
  const [lifetime] = useState(createOperationLifetime);
  const isOperationCurrent = useCallback(
    (sessionEpoch: number) => (
      lifetime.isActive() && getSessionEpoch() === sessionEpoch
    ),
    [lifetime],
  );
  const t = useTranslations("settings");

  useEffect(() => {
    lifetime.activate();
    const unregister = registerSessionReset(() => {
      setExportActionMsg(null);
      setBackupActionMsg(null);
      setBusy(false);
      setDownloadBusyId(null);
      setActiveExportJobId(null);
      setConfirmAction(null);
      setPendingImport(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    });

    return () => {
      lifetime.deactivate();
      unregister();
    };
  }, [lifetime]);

  const controller = createBackupController({
    downloadExport,
    importData,
    pendingImport,
    refresh,
    refreshExports,
    restore,
    setExportActionMsg,
    setBackupActionMsg,
    setBusy,
    setConfirmAction,
    setDownloadBusyId,
    setActiveExportJobId,
    setPendingImport,
    startExport,
    t,
    getOperationEpoch: getSessionEpoch,
    isOperationCurrent,
  });

  useExportPolling({
    activeExportJobId,
    getJobStatus,
    onCompleted: controller.handleExportCompleted,
    onFailed: controller.handleExportFailed,
    getOperationEpoch: getSessionEpoch,
    isOperationCurrent,
  });

  return {
    exportActionMsg,
    backupActionMsg,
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
    backupsLoading,
    exportsLoading,
    backupsError,
    exportsError,
    refreshBackups,
    refreshExports,
    setConfirmAction,
    t,
  };
}

function createBackupController({
  downloadExport,
  importData,
  pendingImport,
  refresh,
  refreshExports,
  restore,
  setExportActionMsg,
  setBackupActionMsg,
  setBusy,
  setConfirmAction,
  setDownloadBusyId,
  setActiveExportJobId,
  setPendingImport,
  startExport,
  t,
  getOperationEpoch,
  isOperationCurrent,
}: {
  downloadExport: (jobId: string, filename?: string | null) => Promise<void>;
  importData: (file: File) => Promise<{ message: string }>;
  pendingImport: File | null;
  refresh: () => Promise<void>;
  refreshExports: () => Promise<void>;
  restore: (filename: string) => Promise<{ message: string }>;
  setExportActionMsg: (message: BackupActionMessage | null) => void;
  setBackupActionMsg: (message: BackupActionMessage | null) => void;
  setBusy: (value: boolean) => void;
  setConfirmAction: (value: BackupConfirmAction | null) => void;
  setDownloadBusyId: (value: string | null) => void;
  setActiveExportJobId: (value: string | null) => void;
  setPendingImport: (file: File | null) => void;
  startExport: () => Promise<{ job_id: string }>;
  t: ReturnType<typeof useTranslations>;
  getOperationEpoch: () => number;
  isOperationCurrent: (sessionEpoch: number) => boolean;
}) {
  const exportActions = createExportActions({
    downloadExport,
    refreshExports,
    setExportActionMsg,
    setBusy,
    setDownloadBusyId,
    setActiveExportJobId,
    startExport,
    t,
    getOperationEpoch,
    isOperationCurrent,
  });
  const importActions = createImportRestoreActions({
    importData,
    pendingImport,
    refresh,
    restore,
    setBackupActionMsg,
    setBusy,
    setConfirmAction,
    setPendingImport,
    t,
    getOperationEpoch,
    isOperationCurrent,
  });

  return {
    ...exportActions,
    ...importActions,
  };
}

function createExportActions({
  downloadExport,
  refreshExports,
  setExportActionMsg,
  setBusy,
  setDownloadBusyId,
  setActiveExportJobId,
  startExport,
  t,
  getOperationEpoch,
  isOperationCurrent,
}: {
  downloadExport: (jobId: string, filename?: string | null) => Promise<void>;
  refreshExports: () => Promise<void>;
  setExportActionMsg: (message: BackupActionMessage | null) => void;
  setBusy: (value: boolean) => void;
  setDownloadBusyId: (value: string | null) => void;
  setActiveExportJobId: (value: string | null) => void;
  startExport: () => Promise<{ job_id: string }>;
  t: ReturnType<typeof useTranslations>;
  getOperationEpoch: () => number;
  isOperationCurrent: (sessionEpoch: number) => boolean;
}) {
  return {
    async handleExport() {
      const operationEpoch = getOperationEpoch();
      setBusy(true);
      setExportActionMsg(null);
      try {
        const result = await startExport();
        if (!isOperationCurrent(operationEpoch)) return;

        setExportActionMsg({
          type: "success",
          text: t("exportStarted", { jobId: result.job_id }),
        });
        setActiveExportJobId(result.job_id);
        await refreshExports();
      } catch (error) {
        if (!isOperationCurrent(operationEpoch)) return;

        setExportActionMsg({
          type: "error",
          title: t("exportFailed"),
          text: resolveBackupActionError(error, t("exportFailed")),
        });
      } finally {
        if (isOperationCurrent(operationEpoch)) {
          setBusy(false);
        }
      }
    },
    async handleDownload(item: ExportHistoryItem) {
      const operationEpoch = getOperationEpoch();
      setDownloadBusyId(item.job_id);
      setExportActionMsg(null);
      try {
        await downloadExport(item.job_id, item.filename);
        if (!isOperationCurrent(operationEpoch)) return;

        setExportActionMsg({ type: "success", text: t("downloadStarted") });
      } catch (error) {
        if (!isOperationCurrent(operationEpoch)) return;

        setExportActionMsg({
          type: "error",
          title: t("downloadFailed"),
          text: resolveBackupActionError(error, t("downloadFailed")),
        });
      } finally {
        if (isOperationCurrent(operationEpoch)) {
          setDownloadBusyId(null);
        }
      }
    },
    async handleExportCompleted() {
      setExportActionMsg({ type: "success", text: t("exportReady") });
      setActiveExportJobId(null);
      await refreshExports();
    },
    async handleExportFailed(message: string | null) {
      setExportActionMsg({
        type: "error",
        title: t("exportFailed"),
        text: message || t("exportFailed"),
      });
      setActiveExportJobId(null);
      await refreshExports();
    },
  };
}

function createImportRestoreActions({
  importData,
  pendingImport,
  refresh,
  restore,
  setBackupActionMsg,
  setBusy,
  setConfirmAction,
  setPendingImport,
  t,
  getOperationEpoch,
  isOperationCurrent,
}: {
  importData: (file: File) => Promise<{ message: string; warnings?: string[] }>;
  pendingImport: File | null;
  refresh: () => Promise<void>;
  restore: (filename: string) => Promise<{ message: string }>;
  setBackupActionMsg: (message: BackupActionMessage | null) => void;
  setBusy: (value: boolean) => void;
  setConfirmAction: (value: BackupConfirmAction | null) => void;
  setPendingImport: (file: File | null) => void;
  t: ReturnType<typeof useTranslations>;
  getOperationEpoch: () => number;
  isOperationCurrent: (sessionEpoch: number) => boolean;
}) {
  return {
    handleRestore(filename: string) {
      setConfirmAction({
        type: "restore",
        filename,
        sessionEpoch: getOperationEpoch(),
      });
    },
    handleImport(event: ChangeEvent<HTMLInputElement>) {
      const file = event.target.files?.[0];
      if (!file) return;
      setPendingImport(file);
      setConfirmAction({ type: "import", sessionEpoch: getOperationEpoch() });
      event.target.value = "";
    },
    async handleConfirm(confirmAction: BackupConfirmAction | null) {
      if (!confirmAction) return;
      const operationEpoch = confirmAction.sessionEpoch;
      if (!isOperationCurrent(operationEpoch)) {
        setConfirmAction(null);
        setPendingImport(null);
        return;
      }
      setBusy(true);
      setBackupActionMsg(null);
      setConfirmAction(null);
      try {
        if (confirmAction.type === "restore" && confirmAction.filename) {
          const result = await restore(confirmAction.filename);
          if (!isOperationCurrent(operationEpoch)) return;

          setBackupActionMsg({ type: "success", text: result.message });
          await refresh();
        } else {
          if (!pendingImport) return;
          const result = await importData(pendingImport);
          if (!isOperationCurrent(operationEpoch)) return;

          setBackupActionMsg({
            type: "success",
            text: formatImportMessage(result.message, result.warnings),
          });
          setPendingImport(null);
          await refresh();
        }
      } catch (error) {
        if (!isOperationCurrent(operationEpoch)) return;

        const fallback = confirmAction.type === "restore" ? t("restoreFailed") : t("importFailed");
        setBackupActionMsg({
          type: "error",
          title: fallback,
          text: resolveBackupActionError(error, fallback),
        });
      } finally {
        if (isOperationCurrent(operationEpoch)) {
          setBusy(false);
        }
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
  getOperationEpoch,
  isOperationCurrent,
}: {
  activeExportJobId: string | null;
  getJobStatus: (jobId: string) => Promise<{
    status: string;
    error_message: string | null;
  }>;
  onCompleted: () => Promise<void>;
  onFailed: (message: string | null) => Promise<void>;
  getOperationEpoch: () => number;
  isOperationCurrent: (sessionEpoch: number) => boolean;
}) {
  const pollingInFlightJobRef = useRef<string | null>(null);

  useEffect(() => {
    if (!activeExportJobId) return;

    let cancelled = false;
    const operationEpoch = getOperationEpoch();
    const timer = window.setInterval(async () => {
      if (pollingInFlightJobRef.current === activeExportJobId) return;
      pollingInFlightJobRef.current = activeExportJobId;
      try {
        const job = await getJobStatus(activeExportJobId);
        if (cancelled || !isOperationCurrent(operationEpoch)) return;
        if (job.status === "completed") {
          await onCompleted();
        } else if (job.status === "failed") {
          await onFailed(job.error_message);
        }
      } catch (error) {
        if (!cancelled && isOperationCurrent(operationEpoch)) {
          await onFailed(resolveUnknownErrorMessage(error));
        }
      } finally {
        if (pollingInFlightJobRef.current === activeExportJobId) {
          pollingInFlightJobRef.current = null;
        }
      }
    }, EXPORT_POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [
    activeExportJobId,
    getJobStatus,
    getOperationEpoch,
    isOperationCurrent,
    onCompleted,
    onFailed,
  ]);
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
