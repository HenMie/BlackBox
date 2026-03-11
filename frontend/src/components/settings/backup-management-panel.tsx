"use client";

import { useEffect, useRef, useState, type ChangeEvent, type RefObject } from "react";
import { useTranslations } from "next-intl";
import { useBackups, type BackupInfo, type ExportHistoryItem } from "@/hooks/use-backup";
import { SettingsPanelCard, SettingsPanelIntro } from "@/components/settings/settings-panel-layout";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

const EXPORT_POLL_INTERVAL_MS = 1500;

export function BackupManagementPanel() {
  const controller = useBackupManagementController();
  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={controller.t("dataBackups")}
        description={controller.t("dataBackupsDesc")}
      />

      <ManualExportSection {...buildManualExportProps({
        actionMsg: controller.actionMsg,
        activeExportJobId: controller.activeExportJobId,
        busy: controller.busy,
        downloadBusyId: controller.downloadBusyId,
        exports: controller.exports,
        loading: controller.loading,
        onDownload: controller.handleDownload,
        onExport: controller.handleExport,
      })} />

      <AutomaticBackupSection {...buildAutomaticBackupProps({
        backups: controller.backups,
        busy: controller.busy,
        fileInputRef: controller.fileInputRef,
        loading: controller.loading,
        onImport: controller.handleImport,
        onRestore: controller.handleRestore,
      })} />

      <ConfirmDialog
        confirmAction={controller.confirmAction}
        onConfirm={controller.handleConfirm}
        onOpenChange={controller.setConfirmAction}
      />
    </div>
  );
}

function useBackupManagementController() {
  const {
    backups,
    exports,
    loading,
    refresh,
    restore,
    startExport,
    getJobStatus,
    downloadExport,
    importData,
  } = useBackups();
  const [actionMsg, setActionMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [downloadBusyId, setDownloadBusyId] = useState<string | null>(null);
  const [activeExportJobId, setActiveExportJobId] = useState<string | null>(null);
  const [confirmAction, setConfirmAction] = useState<{
    type: "restore" | "import";
    filename?: string;
  } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pendingImportRef = useRef<File | null>(null);
  const t = useTranslations("settings");
  const controller = createBackupController({
    downloadExport,
    importData,
    pendingImportRef,
    refresh,
    restore,
    setActionMsg,
    setBusy,
    setConfirmAction,
    setDownloadBusyId,
    setActiveExportJobId,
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
    setConfirmAction,
    t,
  };
}

function createBackupController({
  downloadExport,
  importData,
  pendingImportRef,
  refresh,
  restore,
  setActionMsg,
  setBusy,
  setConfirmAction,
  setDownloadBusyId,
  setActiveExportJobId,
  startExport,
  t,
}: {
  downloadExport: (jobId: string, filename?: string | null) => Promise<void>;
  importData: (file: File) => Promise<{ message: string }>;
  pendingImportRef: RefObject<File | null>;
  refresh: () => Promise<void>;
  restore: (filename: string) => Promise<{ message: string }>;
  setActionMsg: (message: string) => void;
  setBusy: (value: boolean) => void;
  setConfirmAction: (value: { type: "restore" | "import"; filename?: string } | null) => void;
  setDownloadBusyId: (value: string | null) => void;
  setActiveExportJobId: (value: string | null) => void;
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
    pendingImportRef,
    refresh,
    restore,
    setActionMsg,
    setBusy,
    setConfirmAction,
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
  setActionMsg: (message: string) => void;
  setBusy: (value: boolean) => void;
  setDownloadBusyId: (value: string | null) => void;
  setActiveExportJobId: (value: string | null) => void;
  startExport: () => Promise<{ job_id: string }>;
  t: ReturnType<typeof useTranslations>;
}) {
  return {
    async handleExport() {
      setBusy(true);
      setActionMsg("");
      try {
        const result = await startExport();
        setActionMsg(t("exportStarted", { jobId: result.job_id }));
        setActiveExportJobId(result.job_id);
        await refresh();
      } catch {
        setActionMsg(t("exportFailed"));
      } finally {
        setBusy(false);
      }
    },
    async handleDownload(item: ExportHistoryItem) {
      setDownloadBusyId(item.job_id);
      setActionMsg("");
      try {
        await downloadExport(item.job_id, item.filename);
        setActionMsg(t("downloadStarted"));
      } catch (error) {
        setActionMsg(error instanceof Error ? error.message : t("downloadFailed"));
      } finally {
        setDownloadBusyId(null);
      }
    },
    async handleExportCompleted() {
      setActionMsg(t("exportReady"));
      setActiveExportJobId(null);
      await refresh();
    },
    async handleExportFailed(message: string | null) {
      setActionMsg(message || t("exportFailed"));
      setActiveExportJobId(null);
      await refresh();
    },
  };
}

function createImportRestoreActions({
  importData,
  pendingImportRef,
  refresh,
  restore,
  setActionMsg,
  setBusy,
  setConfirmAction,
  t,
}: {
  importData: (file: File) => Promise<{ message: string; warnings?: string[] }>;
  pendingImportRef: RefObject<File | null>;
  refresh: () => Promise<void>;
  restore: (filename: string) => Promise<{ message: string }>;
  setActionMsg: (message: string) => void;
  setBusy: (value: boolean) => void;
  setConfirmAction: (value: { type: "restore" | "import"; filename?: string } | null) => void;
  t: ReturnType<typeof useTranslations>;
}) {
  return {
    handleRestore(filename: string) {
      setConfirmAction({ type: "restore", filename });
    },
    handleImport(event: ChangeEvent<HTMLInputElement>) {
      const file = event.target.files?.[0];
      if (!file) return;
      pendingImportRef.current = file;
      setConfirmAction({ type: "import" });
      event.target.value = "";
    },
    async handleConfirm(confirmAction: { type: "restore" | "import"; filename?: string } | null) {
      if (!confirmAction) return;
      setBusy(true);
      setActionMsg("");
      setConfirmAction(null);
      try {
        if (confirmAction.type === "restore" && confirmAction.filename) {
          const result = await restore(confirmAction.filename);
          setActionMsg(result.message);
          await refresh();
        } else if (pendingImportRef.current) {
          const result = await importData(pendingImportRef.current);
          setActionMsg(formatImportMessage(result.message, result.warnings));
          pendingImportRef.current = null;
          await refresh();
        }
      } catch {
        setActionMsg(
          confirmAction.type === "restore" ? t("restoreFailed") : t("importFailed"),
        );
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
      } catch {
        if (!cancelled) {
          await onFailed(null);
        }
      }
    }, EXPORT_POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [activeExportJobId, getJobStatus, onCompleted, onFailed]);
}

function buildManualExportProps(props: {
  actionMsg: string;
  activeExportJobId: string | null;
  busy: boolean;
  downloadBusyId: string | null;
  exports: ExportHistoryItem[];
  loading: boolean;
  onDownload: (item: ExportHistoryItem) => void;
  onExport: () => void;
}) {
  return props;
}

function buildAutomaticBackupProps(props: {
  backups: BackupInfo[];
  busy: boolean;
  fileInputRef: RefObject<HTMLInputElement | null>;
  loading: boolean;
  onImport: (event: ChangeEvent<HTMLInputElement>) => void;
  onRestore: (filename: string) => void;
}) {
  return props;
}

function ConfirmDialog({
  confirmAction,
  onConfirm,
  onOpenChange,
}: {
  confirmAction: { type: "restore" | "import"; filename?: string } | null;
  onConfirm: () => void;
  onOpenChange: (value: { type: "restore" | "import"; filename?: string } | null) => void;
}) {
  const t = useTranslations("settings");
  const tc = useTranslations("common");

  return (
    <AlertDialog
      open={!!confirmAction}
      onOpenChange={(open) => {
        if (!open) {
          onOpenChange(null);
        }
      }}
    >
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
          <AlertDialogDescription>
            {confirmAction?.type === "restore"
              ? t("restoreConfirm", { filename: confirmAction.filename ?? "" })
              : t("importConfirm")}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>{tc("cancel")}</AlertDialogCancel>
          <AlertDialogAction onClick={onConfirm}>
            {tc("confirm")}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

function ManualExportSection({
  actionMsg,
  activeExportJobId,
  busy,
  downloadBusyId,
  exports,
  loading,
  onDownload,
  onExport,
}: {
  actionMsg: string;
  activeExportJobId: string | null;
  busy: boolean;
  downloadBusyId: string | null;
  exports: ExportHistoryItem[];
  loading: boolean;
  onDownload: (item: ExportHistoryItem) => void;
  onExport: () => void;
}) {
  const t = useTranslations("settings");

  return (
    <SettingsPanelCard
      title={t("manualExportTitle")}
      description={t("manualExportDesc")}
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={onExport} disabled={busy}>
            {busy ? "..." : activeExportJobId ? t("exporting") : t("exportData")}
          </Button>
          {activeExportJobId ? (
            <Badge variant="secondary">{t("exportPolling")}</Badge>
          ) : null}
        </div>

        {actionMsg ? (
          <p className="text-sm text-muted-foreground">{actionMsg}</p>
        ) : null}

        {loading ? (
          <ExportHistorySkeleton />
        ) : exports.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("noExports")}</p>
        ) : (
          <div className="space-y-2">
            {exports.map((item) => (
              <ExportRow
                key={item.job_id}
                item={item}
                downloading={downloadBusyId === item.job_id}
                onDownload={() => onDownload(item)}
              />
            ))}
          </div>
        )}
      </div>
    </SettingsPanelCard>
  );
}

function AutomaticBackupSection({
  backups,
  busy,
  fileInputRef,
  loading,
  onImport,
  onRestore,
}: {
  backups: BackupInfo[];
  busy: boolean;
  fileInputRef: RefObject<HTMLInputElement | null>;
  loading: boolean;
  onImport: (event: ChangeEvent<HTMLInputElement>) => void;
  onRestore: (filename: string) => void;
}) {
  const t = useTranslations("settings");

  return (
    <SettingsPanelCard
      title={t("autoBackupsTitle")}
      description={t("autoBackupsDesc")}
    >
      <div className="space-y-4">
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            disabled={busy}
          >
            {t("importData")}
          </Button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".tar.gz,.tgz"
            className="hidden"
            onChange={onImport}
          />
        </div>

        {loading ? (
          <BackupHistorySkeleton />
        ) : backups.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("noBackups")}</p>
        ) : (
          <div className="space-y-2">
            {backups.map((backup) => (
              <BackupRow
                key={backup.filename}
                backup={backup}
                disabled={busy}
                onRestore={() => onRestore(backup.filename)}
              />
            ))}
          </div>
        )}
      </div>
    </SettingsPanelCard>
  );
}

function ExportHistorySkeleton() {
  return (
    <div className="space-y-2">
      {Array.from({ length: 3 }).map((_, index) => (
        <div
          key={index}
          className="flex items-center justify-between rounded-2xl border px-4 py-3"
        >
          <div className="space-y-2">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="h-4 w-36" />
          </div>
          <Skeleton className="h-8 w-20" />
        </div>
      ))}
    </div>
  );
}

function BackupHistorySkeleton() {
  return (
    <div className="space-y-2">
      {Array.from({ length: 3 }).map((_, index) => (
        <div
          key={index}
          className="flex items-center justify-between rounded-2xl border px-4 py-3"
        >
          <div className="flex items-center gap-3">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-5 w-16 rounded-full" />
          </div>
          <Skeleton className="h-8 w-16" />
        </div>
      ))}
    </div>
  );
}

function ExportRow({
  item,
  downloading,
  onDownload,
}: {
  item: ExportHistoryItem;
  downloading: boolean;
  onDownload: () => void;
}) {
  const t = useTranslations("settings");
  const statusLabel = t(`exportStatus.${item.status}`);

  return (
    <Card className="rounded-2xl border-border/60 shadow-none">
      <CardContent className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium">{item.filename ?? item.job_id}</span>
            <Badge variant="secondary" className="text-xs">
              {statusLabel}
            </Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            {item.size_bytes ? `${item.size_bytes} B` : t("exportSizePending")}
          </p>
          {item.error_message ? (
            <p className="text-xs text-destructive">{item.error_message}</p>
          ) : null}
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={onDownload}
          disabled={!item.download_ready || downloading}
        >
          {downloading ? "..." : t("downloadExport")}
        </Button>
      </CardContent>
    </Card>
  );
}

function BackupRow({
  backup,
  disabled,
  onRestore,
}: {
  backup: BackupInfo;
  disabled: boolean;
  onRestore: () => void;
}) {
  const t = useTranslations("settings");

  return (
    <Card className="rounded-2xl border-border/60 shadow-none">
      <CardContent className="flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-3">
          <span className="text-sm font-medium">{backup.date}</span>
          <Badge variant="secondary" className="text-xs">
            {backup.size_human}
          </Badge>
        </div>
        <Button variant="outline" size="sm" onClick={onRestore} disabled={disabled}>
          {t("restore")}
        </Button>
      </CardContent>
    </Card>
  );
}

export { EXPORT_POLL_INTERVAL_MS };
