"use client";

import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";
import { useTranslations } from "next-intl";
import {
  useBackups,
  type ExportHistoryItem,
  type JobStatus,
} from "@/hooks/use-backup";
import { getSessionEpoch, registerSessionReset } from "@/lib/session-reset";

export const JOB_POLL_INTERVAL_MS = 1500;
export const EXPORT_POLL_INTERVAL_MS = JOB_POLL_INTERVAL_MS;
const SUPPORTED_BACKUP_ARCHIVE_SUFFIXES = [".tar.gz", ".tgz"] as const;

export type BackupActionMessage = Readonly<{
  type: "status" | "success" | "error";
  title?: string;
  text: string;
}>;

export type BackupConfirmAction = Readonly<{
  type: "restore" | "import";
  filename?: string;
  sessionEpoch: number;
}>;

export type BackupOperationViewModel = Readonly<{
  kind: "export" | "restore" | "import" | "download";
  phase: "submitting" | "polling" | "poll_error" | "finalizing";
  jobId: string | null;
  itemId: string | null;
}>;

type BackupOperationKind = BackupOperationViewModel["kind"];
type BackupOperationPhase = BackupOperationViewModel["phase"];

type BackupOperation = Readonly<{
  sequence: number;
  sessionEpoch: number;
  kind: BackupOperationKind;
  phase: BackupOperationPhase;
  jobId: string | null;
  itemId: string | null;
}>;

type BackupOperationPatch = Readonly<
  Partial<Pick<BackupOperation, "phase" | "jobId" | "itemId">>
>;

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
  const [confirmAction, setConfirmAction] = useState<BackupConfirmAction | null>(null);
  const [pendingImport, setPendingImport] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [lifetime] = useState(createOperationLifetime);
  const {
    activeOperation,
    beginOperation,
    finishOperation,
    getActiveOperation,
    isOperationIdle,
    isOperationOwner,
    resetOperation,
    updateOperation,
  } = useBackupOperationCoordinator(lifetime);
  const isSessionCurrent = useCallback(
    (sessionEpoch: number) => (
      lifetime.isActive() && getSessionEpoch() === sessionEpoch
    ),
    [lifetime],
  );
  const t = useTranslations("settings");

  useEffect(() => {
    lifetime.activate();
    const unregister = registerSessionReset(() => {
      resetOperation();
      setExportActionMsg(null);
      setBackupActionMsg(null);
      setConfirmAction(null);
      setPendingImport(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    });

    return () => {
      lifetime.deactivate();
      resetOperation();
      unregister();
    };
  }, [lifetime, resetOperation]);

  const controller = createBackupController({
    beginOperation,
    downloadExport,
    finishOperation,
    getActiveOperation,
    importData,
    isOperationIdle,
    isOperationOwner,
    isSessionCurrent,
    pendingImport,
    refresh,
    refreshExports,
    restore,
    setBackupActionMsg,
    setConfirmAction,
    setExportActionMsg,
    setPendingImport,
    startExport,
    t,
    updateOperation,
  });

  useJobPolling({
    operation: activeOperation,
    getJobStatus,
    onCompleted: controller.handleJobCompleted,
    onFailed: controller.handleJobFailed,
    onPollError: controller.handleJobPollError,
    isOperationOwner,
    statusReadFailedMessage: t("jobStatusReadFailed"),
  });

  const operation: BackupOperationViewModel | null = activeOperation
    ? Object.freeze({
      kind: activeOperation.kind,
      phase: activeOperation.phase,
      jobId: activeOperation.jobId,
      itemId: activeOperation.itemId,
    })
    : null;

  return {
    exportActionMsg,
    backupActionMsg,
    operation,
    backups,
    confirmAction,
    exports,
    fileInputRef,
    handleConfirm: () => controller.handleConfirm(confirmAction),
    handleDownload: controller.handleDownload,
    handleExport: controller.handleExport,
    handleImport: controller.handleImport,
    handleRestore: controller.handleRestore,
    handleRetryJobStatus: controller.handleRetryJobStatus,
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

function useBackupOperationCoordinator(lifetime: ReturnType<typeof createOperationLifetime>) {
  const operationSequenceRef = useRef(0);
  const activeOperationRef = useRef<BackupOperation | null>(null);
  const [activeOperation, setActiveOperation] = useState<BackupOperation | null>(null);

  const publishOperation = useCallback((operation: BackupOperation | null) => {
    activeOperationRef.current = operation;
    setActiveOperation(operation);
  }, []);

  const isOperationOwner = useCallback((operation: BackupOperation) => (
    lifetime.isActive()
      && getSessionEpoch() === operation.sessionEpoch
      && activeOperationRef.current?.sequence === operation.sequence
  ), [lifetime]);

  const beginOperation = useCallback((kind: BackupOperationKind, itemId: string | null = null) => {
    if (activeOperationRef.current) return null;

    const operation = Object.freeze({
      sequence: operationSequenceRef.current + 1,
      sessionEpoch: getSessionEpoch(),
      kind,
      phase: "submitting" as const,
      jobId: null,
      itemId,
    });
    operationSequenceRef.current = operation.sequence;
    publishOperation(operation);
    return operation;
  }, [publishOperation]);

  const updateOperation = useCallback((
    owner: BackupOperation,
    patch: BackupOperationPatch,
  ) => {
    if (!isOperationOwner(owner)) return null;

    const current = activeOperationRef.current;
    if (!current) return null;
    const next = Object.freeze({ ...current, ...patch });
    publishOperation(next);
    return next;
  }, [isOperationOwner, publishOperation]);

  const finishOperation = useCallback((owner: BackupOperation) => {
    if (!isOperationOwner(owner)) return false;
    publishOperation(null);
    return true;
  }, [isOperationOwner, publishOperation]);

  const resetOperation = useCallback(() => {
    operationSequenceRef.current += 1;
    publishOperation(null);
  }, [publishOperation]);

  const getActiveOperation = useCallback(() => activeOperationRef.current, []);
  const isOperationIdle = useCallback(() => activeOperationRef.current === null, []);

  return {
    activeOperation,
    beginOperation,
    finishOperation,
    getActiveOperation,
    isOperationIdle,
    isOperationOwner,
    resetOperation,
    updateOperation,
  };
}

function createBackupController({
  beginOperation,
  downloadExport,
  finishOperation,
  getActiveOperation,
  importData,
  isOperationIdle,
  isOperationOwner,
  isSessionCurrent,
  pendingImport,
  refresh,
  refreshExports,
  restore,
  setBackupActionMsg,
  setConfirmAction,
  setExportActionMsg,
  setPendingImport,
  startExport,
  t,
  updateOperation,
}: {
  beginOperation: (kind: BackupOperationKind, itemId?: string | null) => BackupOperation | null;
  downloadExport: (jobId: string, filename?: string | null) => Promise<void>;
  finishOperation: (owner: BackupOperation) => boolean;
  getActiveOperation: () => BackupOperation | null;
  importData: (file: File) => Promise<{ message: string; warnings?: string[] }>;
  isOperationIdle: () => boolean;
  isOperationOwner: (owner: BackupOperation) => boolean;
  isSessionCurrent: (sessionEpoch: number) => boolean;
  pendingImport: File | null;
  refresh: () => Promise<void>;
  refreshExports: () => Promise<void>;
  restore: (filename: string) => Promise<{ job_id: string; status: string; message: string }>;
  setBackupActionMsg: (message: BackupActionMessage | null) => void;
  setConfirmAction: (value: BackupConfirmAction | null) => void;
  setExportActionMsg: (message: BackupActionMessage | null) => void;
  setPendingImport: (file: File | null) => void;
  startExport: () => Promise<{ job_id: string; status?: string }>;
  t: ReturnType<typeof useTranslations>;
  updateOperation: (owner: BackupOperation, patch: BackupOperationPatch) => BackupOperation | null;
}) {
  const exportActions = createExportActions({
    beginOperation,
    downloadExport,
    finishOperation,
    isOperationOwner,
    refreshExports,
    setExportActionMsg,
    startExport,
    t,
    updateOperation,
  });
  const importRestoreActions = createImportRestoreActions({
    beginOperation,
    finishOperation,
    importData,
    isOperationIdle,
    isOperationOwner,
    isSessionCurrent,
    pendingImport,
    refresh,
    restore,
    setBackupActionMsg,
    setConfirmAction,
    setPendingImport,
    t,
    updateOperation,
  });
  const jobActions = createJobActions({
    finishOperation,
    getActiveOperation,
    isOperationOwner,
    refresh,
    refreshExports,
    setBackupActionMsg,
    setExportActionMsg,
    t,
    updateOperation,
  });

  return {
    ...exportActions,
    ...importRestoreActions,
    ...jobActions,
  };
}

function createExportActions({
  beginOperation,
  downloadExport,
  finishOperation,
  isOperationOwner,
  refreshExports,
  setExportActionMsg,
  startExport,
  t,
  updateOperation,
}: {
  beginOperation: (kind: BackupOperationKind, itemId?: string | null) => BackupOperation | null;
  downloadExport: (jobId: string, filename?: string | null) => Promise<void>;
  finishOperation: (owner: BackupOperation) => boolean;
  isOperationOwner: (owner: BackupOperation) => boolean;
  refreshExports: () => Promise<void>;
  setExportActionMsg: (message: BackupActionMessage | null) => void;
  startExport: () => Promise<{ job_id: string; status?: string }>;
  t: ReturnType<typeof useTranslations>;
  updateOperation: (owner: BackupOperation, patch: BackupOperationPatch) => BackupOperation | null;
}) {
  return {
    async handleExport() {
      const operation = beginOperation("export");
      if (!operation) return;

      let queued = false;
      setExportActionMsg(null);
      try {
        const result = await startExport();
        if (!isOperationOwner(operation)) return;

        assertQueuedJobResponse(result, "export");
        queued = updateOperation(operation, {
          phase: "polling",
          jobId: result.job_id,
        }) !== null;
        if (!queued) return;

        setExportActionMsg({
          type: "status",
          text: t("exportStarted", { jobId: result.job_id }),
        });
        void refreshExports();
      } catch (error) {
        if (!isOperationOwner(operation)) return;
        setExportActionMsg({
          type: "error",
          title: t("exportFailed"),
          text: resolveBackupActionError(error, t("exportFailed")),
        });
      } finally {
        if (!queued) {
          finishOperation(operation);
        }
      }
    },
    async handleDownload(item: ExportHistoryItem) {
      const operation = beginOperation("download", item.job_id);
      if (!operation) return;

      setExportActionMsg(null);
      try {
        await downloadExport(item.job_id, item.filename);
        if (!isOperationOwner(operation)) return;
        setExportActionMsg({ type: "success", text: t("downloadStarted") });
      } catch (error) {
        if (!isOperationOwner(operation)) return;
        setExportActionMsg({
          type: "error",
          title: t("downloadFailed"),
          text: resolveBackupActionError(error, t("downloadFailed")),
        });
      } finally {
        finishOperation(operation);
      }
    },
  };
}

function createImportRestoreActions({
  beginOperation,
  finishOperation,
  importData,
  isOperationIdle,
  isOperationOwner,
  isSessionCurrent,
  pendingImport,
  refresh,
  restore,
  setBackupActionMsg,
  setConfirmAction,
  setPendingImport,
  t,
  updateOperation,
}: {
  beginOperation: (kind: BackupOperationKind, itemId?: string | null) => BackupOperation | null;
  finishOperation: (owner: BackupOperation) => boolean;
  importData: (file: File) => Promise<{ message: string; warnings?: string[] }>;
  isOperationIdle: () => boolean;
  isOperationOwner: (owner: BackupOperation) => boolean;
  isSessionCurrent: (sessionEpoch: number) => boolean;
  pendingImport: File | null;
  refresh: () => Promise<void>;
  restore: (filename: string) => Promise<{ job_id: string; status: string; message: string }>;
  setBackupActionMsg: (message: BackupActionMessage | null) => void;
  setConfirmAction: (value: BackupConfirmAction | null) => void;
  setPendingImport: (file: File | null) => void;
  t: ReturnType<typeof useTranslations>;
  updateOperation: (owner: BackupOperation, patch: BackupOperationPatch) => BackupOperation | null;
}) {
  return {
    handleRestore(filename: string) {
      if (!isOperationIdle()) return;
      setConfirmAction({
        type: "restore",
        filename,
        sessionEpoch: getSessionEpoch(),
      });
    },
    handleImport(event: ChangeEvent<HTMLInputElement>) {
      if (!isOperationIdle()) return;
      const file = event.target.files?.[0];
      if (!file) return;
      event.target.value = "";

      const isSupportedArchive = SUPPORTED_BACKUP_ARCHIVE_SUFFIXES.some(
        (suffix) => file.name.endsWith(suffix),
      );
      if (!isSupportedArchive) {
        setPendingImport(null);
        setConfirmAction(null);
        setBackupActionMsg({
          type: "error",
          title: t("importArchiveInvalidTitle"),
          text: t("importArchiveFormatHint"),
        });
        return;
      }

      setBackupActionMsg(null);
      setPendingImport(file);
      setConfirmAction({ type: "import", sessionEpoch: getSessionEpoch() });
    },
    async handleConfirm(confirmAction: BackupConfirmAction | null) {
      if (!confirmAction) return;
      if (!isSessionCurrent(confirmAction.sessionEpoch)) {
        setConfirmAction(null);
        setPendingImport(null);
        return;
      }

      if (confirmAction.type === "restore" && confirmAction.filename) {
        const operation = beginOperation("restore");
        if (!operation) return;

        let queued = false;
        setBackupActionMsg({ type: "status", text: t("restoreStarting") });
        setConfirmAction(null);
        try {
          const result = await restore(confirmAction.filename);
          if (!isOperationOwner(operation)) return;

          assertQueuedJobResponse(result, "restore");
          queued = updateOperation(operation, {
            phase: "polling",
            jobId: result.job_id,
          }) !== null;
          if (!queued) return;

          setBackupActionMsg({
            type: "status",
            text: t("restoreStarted", { jobId: result.job_id }),
          });
        } catch (error) {
          if (!isOperationOwner(operation)) return;
          setBackupActionMsg({
            type: "error",
            title: t("restoreFailed"),
            text: resolveBackupActionError(error, t("restoreFailed")),
          });
        } finally {
          if (!queued) {
            finishOperation(operation);
          }
        }
        return;
      }

      if (!pendingImport) return;
      const operation = beginOperation("import");
      if (!operation) return;

      setBackupActionMsg(null);
      setConfirmAction(null);
      try {
        const result = await importData(pendingImport);
        if (!isOperationOwner(operation)) return;
        setBackupActionMsg({
          type: "success",
          text: formatMessageWithWarnings(result.message, result.warnings),
        });
        setPendingImport(null);
        await refresh();
      } catch (error) {
        if (!isOperationOwner(operation)) return;
        setBackupActionMsg({
          type: "error",
          title: t("importFailed"),
          text: resolveBackupActionError(error, t("importFailed")),
        });
      } finally {
        finishOperation(operation);
      }
    },
  };
}

function createJobActions({
  finishOperation,
  getActiveOperation,
  isOperationOwner,
  refresh,
  refreshExports,
  setBackupActionMsg,
  setExportActionMsg,
  t,
  updateOperation,
}: {
  finishOperation: (owner: BackupOperation) => boolean;
  getActiveOperation: () => BackupOperation | null;
  isOperationOwner: (owner: BackupOperation) => boolean;
  refresh: () => Promise<void>;
  refreshExports: () => Promise<void>;
  setBackupActionMsg: (message: BackupActionMessage | null) => void;
  setExportActionMsg: (message: BackupActionMessage | null) => void;
  t: ReturnType<typeof useTranslations>;
  updateOperation: (owner: BackupOperation, patch: BackupOperationPatch) => BackupOperation | null;
}) {
  return {
    async handleJobCompleted(operation: BackupOperation, job: JobStatus) {
      if (!isOperationOwner(operation)) return;
      if (!updateOperation(operation, { phase: "finalizing" })) return;

      try {
        if (operation.kind === "export") {
          setExportActionMsg({ type: "success", text: t("exportReady") });
          await refreshExports();
        } else {
          setBackupActionMsg({
            type: "success",
            text: formatMessageWithWarnings(t("restoreReady"), restoreWarnings(job.result)),
          });
          await refresh();
        }
      } finally {
        finishOperation(operation);
      }
    },
    async handleJobFailed(operation: BackupOperation, message: string | null) {
      if (!isOperationOwner(operation)) return;
      if (!updateOperation(operation, { phase: "finalizing" })) return;

      try {
        if (operation.kind === "export") {
          setExportActionMsg({
            type: "error",
            title: t("exportFailed"),
            text: message || t("exportFailed"),
          });
          await refreshExports();
        } else {
          setBackupActionMsg({
            type: "error",
            title: t("restoreFailed"),
            text: message || t("restoreFailed"),
          });
        }
      } finally {
        finishOperation(operation);
      }
    },
    handleJobPollError(operation: BackupOperation, message: string) {
      if (!isOperationOwner(operation)) return;
      if (!updateOperation(operation, { phase: "poll_error" })) return;
      const detail = operation.jobId
        ? `${message} ${t("jobStatusRetryHint", { jobId: operation.jobId })}`
        : message;

      if (operation.kind === "export") {
        setExportActionMsg({
          type: "error",
          title: t("exportStatusReadFailed"),
          text: detail,
        });
      } else {
        setBackupActionMsg({
          type: "error",
          title: t("restoreStatusReadFailed"),
          text: detail,
        });
      }
    },
    handleRetryJobStatus() {
      const operation = getActiveOperation();
      if (!operation || operation.phase !== "poll_error") return;
      if (operation.kind !== "export" && operation.kind !== "restore") return;
      if (!updateOperation(operation, { phase: "polling" })) return;

      if (operation.kind === "export") {
        setExportActionMsg(null);
      } else {
        setBackupActionMsg(null);
      }
    },
  };
}

function useJobPolling({
  operation,
  getJobStatus,
  onCompleted,
  onFailed,
  onPollError,
  isOperationOwner,
  statusReadFailedMessage,
}: {
  operation: BackupOperation | null;
  getJobStatus: (jobId: string) => Promise<JobStatus>;
  onCompleted: (operation: BackupOperation, job: JobStatus) => Promise<void>;
  onFailed: (operation: BackupOperation, message: string | null) => Promise<void>;
  onPollError: (operation: BackupOperation, message: string) => void;
  isOperationOwner: (operation: BackupOperation) => boolean;
  statusReadFailedMessage: string;
}) {
  const pollingInFlightRef = useRef<string | null>(null);

  useEffect(() => {
    if (
      !operation
      || operation.phase !== "polling"
      || !operation.jobId
      || (operation.kind !== "export" && operation.kind !== "restore")
    ) return;

    let cancelled = false;
    const owner = operation;
    const jobId = operation.jobId;
    const requestKey = `${operation.sessionEpoch}:${operation.sequence}:${jobId}`;
    const timer = window.setInterval(async () => {
      if (pollingInFlightRef.current === requestKey) return;
      pollingInFlightRef.current = requestKey;
      try {
        const job = await getJobStatus(jobId);
        if (cancelled || !isOperationOwner(owner)) return;
        if (job.id !== jobId || job.job_type !== owner.kind) {
          onPollError(owner, statusReadFailedMessage);
          return;
        }
        if (job.status === "completed") {
          await onCompleted(owner, job);
        } else if (job.status === "failed" || job.status === "cancelled") {
          await onFailed(owner, job.error_message);
        } else if (!isPendingJobStatus(job.status)) {
          onPollError(owner, `${statusReadFailedMessage}: ${job.status}`);
        }
      } catch (error) {
        if (!cancelled && isOperationOwner(owner)) {
          onPollError(owner, resolveUnknownErrorMessage(error) ?? statusReadFailedMessage);
        }
      } finally {
        if (pollingInFlightRef.current === requestKey) {
          pollingInFlightRef.current = null;
        }
      }
    }, JOB_POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [
    getJobStatus,
    isOperationOwner,
    onCompleted,
    onFailed,
    onPollError,
    operation,
    statusReadFailedMessage,
  ]);
}

function assertQueuedJobResponse(
  response: { job_id: string; status?: string },
  kind: "export" | "restore",
) {
  if (!response.job_id.trim()) {
    throw new Error(`${kind} start response did not include a job id`);
  }
  if (response.status && response.status !== "pending") {
    throw new Error(`${kind} start returned unexpected status: ${response.status}`);
  }
}

function isPendingJobStatus(status: string) {
  return status === "pending" || status === "running";
}

function restoreWarnings(result: Record<string, unknown> | null) {
  if (!result || !Array.isArray(result.warnings)) return undefined;
  const warnings = result.warnings.filter(
    (warning): warning is string => typeof warning === "string" && warning.trim().length > 0,
  );
  return warnings.length > 0 ? warnings : undefined;
}

function formatMessageWithWarnings(message: string, warnings?: string[]) {
  if (!warnings || warnings.length === 0) {
    return message;
  }
  return `${message} ${warnings.join(" ")}`;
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
