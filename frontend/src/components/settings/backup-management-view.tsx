"use client";

import { useId, type ChangeEvent, type ReactNode, type RefObject } from "react";
import { useTranslations } from "next-intl";
import {
  Archive,
  ArrowDownToLine,
  Clock3,
  FileUp,
  History,
  PackageCheck,
  RefreshCw,
  ShieldAlert,
  Upload,
} from "lucide-react";
import type { BackupInfo, ExportHistoryItem } from "@/hooks/use-backup";
import type {
  BackupActionMessage,
  BackupConfirmAction,
  BackupOperationViewModel,
} from "@/components/settings/backup-management-controller";
import { SettingsPanelCard, SettingsPanelIntro } from "@/components/settings/settings-panel-layout";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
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

function BackupInlineAlert({
  title,
  detail,
  action,
  className,
}: {
  title: string;
  detail: string;
  action?: ReactNode;
  className?: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={cn(
        "rounded-lg border border-destructive/20 bg-destructive/10 px-4 py-3 text-sm leading-6 text-destructive",
        className,
      )}
    >
      <div className="flex items-start gap-2.5">
        <ShieldAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p id={titleId} className="font-medium">{title}</p>
          <p id={detailId}>{detail}</p>
        </div>
        {action}
      </div>
    </div>
  );
}

function BackupActionFeedback({
  message,
  onRetry,
}: {
  message: BackupActionMessage | null;
  onRetry?: () => void;
}) {
  const tc = useTranslations("common");

  if (!message) return null;

  if (message.type === "error") {
    return (
      <BackupInlineAlert
        title={message.title ?? tc("error")}
        detail={message.text}
        action={onRetry ? (
          <Button
            variant="outline"
            size="sm"
            onClick={onRetry}
            aria-label={tc("retry")}
            title={tc("retry")}
          >
            <RefreshCw className="size-4" aria-hidden="true" />
            {tc("retry")}
          </Button>
        ) : undefined}
      />
    );
  }

  return (
    <div
      role="status"
      aria-live="polite"
      className="rounded-lg border border-border/60 bg-background/92 px-4 py-3 text-sm leading-6 text-muted-foreground"
    >
      {message.text}
    </div>
  );
}

export interface BackupManagementViewProps {
  exportActionMsg: BackupActionMessage | null;
  backupActionMsg: BackupActionMessage | null;
  operation: BackupOperationViewModel | null;
  backups: BackupInfo[];
  backupsError: { message: string } | null;
  backupsLoading: boolean;
  confirmAction: BackupConfirmAction | null;
  exports: ExportHistoryItem[];
  exportsError: { message: string } | null;
  exportsLoading: boolean;
  fileInputRef: RefObject<HTMLInputElement | null>;
  handleConfirm: () => void;
  handleDownload: (item: ExportHistoryItem) => void;
  handleExport: () => void;
  handleImport: (event: ChangeEvent<HTMLInputElement>) => void;
  handleRetryJobStatus: () => void;
  handleRefreshBackups: () => Promise<void>;
  handleRefreshExports: () => Promise<void>;
  handleRestore: (filename: string) => void;
  setConfirmAction: (value: BackupConfirmAction | null) => void;
  title: string;
  description: string;
}

export function BackupManagementView({
  exportActionMsg,
  backupActionMsg,
  operation,
  backups,
  backupsError,
  backupsLoading,
  confirmAction,
  exports,
  exportsError,
  exportsLoading,
  fileInputRef,
  handleConfirm,
  handleDownload,
  handleExport,
  handleImport,
  handleRetryJobStatus,
  handleRefreshBackups,
  handleRefreshExports,
  handleRestore,
  setConfirmAction,
  title,
  description,
}: BackupManagementViewProps) {
  const t = useTranslations("settings");
  const activeExportJobId = operation?.kind === "export" ? operation.jobId : null;

  return (
    <div className="space-y-6" data-module="memory-vault">
      <SettingsPanelIntro
        title={title}
        description={description}
      />

      <section className="grid gap-3 lg:grid-cols-[minmax(0,1.35fr)_minmax(280px,0.85fr)]">
        <div className="rounded-xl border border-border/60 bg-background/96 px-5 py-4">
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                {activeExportJobId ? <Badge>{t("exportPolling")}</Badge> : null}
              </div>
              <p className="text-sm font-medium text-foreground">{t("manualExportTitle")}</p>
            </div>
            <Archive className="mt-1 size-4 shrink-0 text-primary" />
          </div>
          <p className="mt-3 text-sm leading-6 text-muted-foreground">{t("manualExportDesc")}</p>
        </div>

        <div className="rounded-xl border border-border/60 bg-background/96 px-5 py-4">
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="secondary">{backups.length}</Badge>
              </div>
              <p className="text-sm font-medium text-foreground">{t("autoBackupsTitle")}</p>
            </div>
            <History className="mt-1 size-4 shrink-0 text-primary" />
          </div>
          <p className="mt-3 text-sm leading-6 text-muted-foreground">{t("autoBackupsDesc")}</p>
        </div>
      </section>

      <ManualExportSection
        actionMsg={exportActionMsg}
        operation={operation}
        exports={exports}
        exportsError={exportsError}
        exportsLoading={exportsLoading}
        onDownload={handleDownload}
        onExport={handleExport}
        onRefresh={handleRefreshExports}
        onRetryJobStatus={handleRetryJobStatus}
      />

      <AutomaticBackupSection
        actionMsg={backupActionMsg}
        backups={backups}
        backupsError={backupsError}
        backupsLoading={backupsLoading}
        operation={operation}
        fileInputRef={fileInputRef}
        onImport={handleImport}
        onRefresh={handleRefreshBackups}
        onRestore={handleRestore}
        onRetryJobStatus={handleRetryJobStatus}
      />

      <ConfirmDialog
        confirmAction={confirmAction}
        onConfirm={handleConfirm}
        onOpenChange={setConfirmAction}
      />
    </div>
  );
}

function ConfirmDialog({
  confirmAction,
  onConfirm,
  onOpenChange,
}: {
  confirmAction: BackupConfirmAction | null;
  onConfirm: () => void;
  onOpenChange: (value: BackupConfirmAction | null) => void;
}) {
  const t = useTranslations("settings");
  const tc = useTranslations("common");
  const cancelLabel = tc("cancel");
  const isRestore = confirmAction?.type === "restore";
  const confirmLabel = isRestore
    ? t("restoreConfirmAction")
    : t("importConfirmAction");
  const confirmTitle = isRestore
    ? t("restoreConfirmTitle")
    : t("importConfirmTitle");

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
          <AlertDialogTitle>{confirmTitle}</AlertDialogTitle>
          <AlertDialogDescription>
            {isRestore
              ? t("restoreConfirm", { filename: confirmAction.filename ?? "" })
              : t("importConfirm")}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel aria-label={cancelLabel} title={cancelLabel}>
            {cancelLabel}
          </AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            onClick={onConfirm}
            aria-label={confirmLabel}
            title={confirmLabel}
          >
            {confirmLabel}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

function ManualExportSection({
  actionMsg,
  operation,
  exports,
  exportsError,
  exportsLoading,
  onDownload,
  onExport,
  onRefresh,
  onRetryJobStatus,
}: {
  actionMsg: BackupActionMessage | null;
  operation: BackupOperationViewModel | null;
  exports: ExportHistoryItem[];
  exportsError: { message: string } | null;
  exportsLoading: boolean;
  onDownload: (item: ExportHistoryItem) => void;
  onExport: () => void;
  onRefresh: () => Promise<void>;
  onRetryJobStatus: () => void;
}) {
  const t = useTranslations("settings");
  const tc = useTranslations("common");
  const busy = operation !== null;
  const exportInProgress = operation?.kind === "export";
  const activeExportJobId = exportInProgress ? operation.jobId : null;
  const downloadBusyId = operation?.kind === "download" ? operation.itemId : null;
  const retryJobStatus = exportInProgress && operation.phase === "poll_error"
    ? onRetryJobStatus
    : undefined;
  const exportLabel = exportInProgress ? t("exporting") : t("exportData");

  return (
    <SettingsPanelCard
      title={t("manualExportTitle")}
      description={t("manualExportDesc")}
      className="rounded-xl"
      contentClassName="space-y-4"
      action={
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={onExport}
            disabled={busy}
            aria-busy={exportInProgress}
            aria-label={exportLabel}
            title={exportLabel}
          >
            <ArrowDownToLine className="size-4" aria-hidden="true" />
            {exportLabel}
          </Button>
          {activeExportJobId ? <Badge>{t("exportPolling")}</Badge> : null}
        </div>
      }
    >
      <BackupActionFeedback message={actionMsg} onRetry={retryJobStatus} />

      {activeExportJobId ? (
        <div
          role="status"
          aria-live="polite"
          className="rounded-lg border border-border/60 bg-background/92 px-4 py-3"
        >
          <div className="flex items-start gap-3">
            <Clock3 className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge>{t("exportPolling")}</Badge>
              </div>
              <p className="text-sm font-medium text-foreground">{t("exportStarted", { jobId: activeExportJobId })}</p>
            </div>
          </div>
        </div>
      ) : null}

      {exportsError ? (
        <BackupInlineAlert
          title={tc("error")}
          detail={exportsError.message}
          action={(
            <Button
              variant="outline"
              size="sm"
              onClick={() => void onRefresh()}
              disabled={exportsLoading}
              aria-label={tc("retry")}
              title={tc("retry")}
            >
              <RefreshCw className="size-4" aria-hidden="true" />
              {tc("retry")}
            </Button>
          )}
        />
      ) : null}

      {exportsLoading ? (
        <ExportHistorySkeleton />
      ) : !exportsError && exports.length === 0 ? (
        <div className="rounded-lg border border-border/60 bg-background/92 px-4 py-4 text-sm text-muted-foreground">{t("noExports")}</div>
      ) : exports.length > 0 ? (
        <div className="space-y-3">
          <div className="grid gap-2 text-[11px] font-medium uppercase tracking-[0.18em] text-muted-foreground sm:grid-cols-[minmax(0,1.4fr)_minmax(0,0.7fr)_auto] sm:px-2">
            <span>归档记录</span>
            <span>状态 / 大小</span>
            <span className="text-right">操作</span>
          </div>
          {exports.map((item) => (
            <ExportRow
              key={item.job_id}
              item={item}
              downloading={downloadBusyId === item.job_id}
              disabled={busy}
              onDownload={() => onDownload(item)}
            />
          ))}
        </div>
      ) : null}
    </SettingsPanelCard>
  );
}

function AutomaticBackupSection({
  actionMsg,
  backups,
  backupsError,
  backupsLoading,
  operation,
  fileInputRef,
  onImport,
  onRefresh,
  onRestore,
  onRetryJobStatus,
}: {
  actionMsg: BackupActionMessage | null;
  backups: BackupInfo[];
  backupsError: { message: string } | null;
  backupsLoading: boolean;
  operation: BackupOperationViewModel | null;
  fileInputRef: RefObject<HTMLInputElement | null>;
  onImport: (event: ChangeEvent<HTMLInputElement>) => void;
  onRefresh: () => Promise<void>;
  onRestore: (filename: string) => void;
  onRetryJobStatus: () => void;
}) {
  const t = useTranslations("settings");
  const tc = useTranslations("common");
  const busy = operation !== null;
  const restoreInProgress = operation?.kind === "restore";
  const retryJobStatus = restoreInProgress && operation.phase === "poll_error"
    ? onRetryJobStatus
    : undefined;
  const importLabel = t("importData");

  return (
    <SettingsPanelCard
      title={t("autoBackupsTitle")}
      description={t("autoBackupsDesc")}
      className="rounded-xl"
      contentClassName="space-y-4"
      action={restoreInProgress ? <Badge>{t("restorePolling")}</Badge> : undefined}
    >
      <BackupActionFeedback message={actionMsg} onRetry={retryJobStatus} />

      <div className="rounded-xl border border-border/60 bg-background px-4 py-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1.5">
            <p className="text-sm font-medium text-foreground">{importLabel}</p>
            <p className="text-xs leading-5 text-muted-foreground">
              {t("importArchiveFormatHint")}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => fileInputRef.current?.click()}
              disabled={busy}
              aria-label={importLabel}
              title={importLabel}
            >
              <Upload className="size-4" />
              {importLabel}
            </Button>
          </div>
        </div>
        <input
          ref={fileInputRef}
          type="file"
          accept=".tar.gz,.tgz"
          aria-label={importLabel}
          title={importLabel}
          className="hidden"
          disabled={busy}
          onChange={onImport}
        />
      </div>

      {backupsError ? (
        <BackupInlineAlert
          title={tc("error")}
          detail={backupsError.message}
          action={(
            <Button
              variant="outline"
              size="sm"
              onClick={() => void onRefresh()}
              disabled={backupsLoading}
              aria-label={tc("retry")}
              title={tc("retry")}
            >
              <RefreshCw className="size-4" aria-hidden="true" />
              {tc("retry")}
            </Button>
          )}
        />
      ) : null}

      {backupsLoading ? (
        <BackupHistorySkeleton />
      ) : !backupsError && backups.length === 0 ? (
        <div className="rounded-lg border border-border/60 bg-background/92 px-4 py-4 text-sm text-muted-foreground">{t("noBackups")}</div>
      ) : backups.length > 0 ? (
        <div className="space-y-3">
          {backups.map((backup) => (
            <BackupRow
              key={backup.filename}
              backup={backup}
              disabled={busy}
              onRestore={() => onRestore(backup.filename)}
            />
          ))}
        </div>
      ) : null}
    </SettingsPanelCard>
  );
}

function ExportHistorySkeleton() {
  return (
    <div className="space-y-3">
      {Array.from({ length: 3 }).map((_, index) => (
        <div key={index} className="flex items-center justify-between rounded-lg border border-border/60 bg-background/92 px-4 py-4">
          <div className="space-y-2">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="h-4 w-36" />
          </div>
          <Skeleton className="h-8 w-20 rounded-full" />
        </div>
      ))}
    </div>
  );
}

function BackupHistorySkeleton() {
  return (
    <div className="space-y-3">
      {Array.from({ length: 3 }).map((_, index) => (
        <div key={index} className="flex items-center justify-between rounded-lg border border-border/60 bg-background/92 px-4 py-4">
          <div className="flex items-center gap-3">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-5 w-16 rounded-full" />
          </div>
          <Skeleton className="h-8 w-16 rounded-full" />
        </div>
      ))}
    </div>
  );
}

function ExportRow({
  item,
  downloading,
  disabled,
  onDownload,
}: {
  item: ExportHistoryItem;
  downloading: boolean;
  disabled: boolean;
  onDownload: () => void;
}) {
  const t = useTranslations("settings");
  const tc = useTranslations("common");
  const statusLabel = t(`exportStatus.${item.status}`);
  const statusVariant = exportStatusVariant(item.status);
  const downloadLabel = `${downloading ? tc("downloading") : t("downloadExport")} ${item.filename ?? item.job_id}`;

  return (
    <Card className="rounded-xl border-border/60 bg-background shadow-none">
      <CardContent className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-2 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={statusVariant}>{statusLabel}</Badge>
            {item.download_ready ? (
              <Badge variant="secondary">
                <PackageCheck className="size-3" aria-hidden="true" />
                {t("downloadExport")}
              </Badge>
            ) : null}
          </div>
          <p className="truncate text-sm font-medium text-foreground">{item.filename ?? item.job_id}</p>
          <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs leading-5 text-muted-foreground">
            <span className="inline-flex items-center gap-1">
              <Clock3 className="size-3.5" aria-hidden="true" />
              {item.updated_at}
            </span>
            <span>{item.size_bytes ? `${item.size_bytes} B` : t("exportSizePending")}</span>
          </div>
          {item.error_message ? (
            <BackupInlineAlert
              title={t("exportFailed")}
              detail={item.error_message}
              className="border-0 bg-transparent px-0 py-0 text-xs"
            />
          ) : null}
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={onDownload}
          disabled={!item.download_ready || disabled}
          aria-busy={downloading}
          aria-label={downloadLabel}
          title={downloadLabel}
          className="shrink-0"
        >
          {downloading ? tc("downloading") : t("downloadExport")}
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
  const restoreLabel = `${t("restore")} ${backup.filename}`;

  return (
    <Card className="rounded-xl border-border/60 bg-background shadow-none">
      <CardContent className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="secondary">{backup.size_human}</Badge>
          </div>
          <p className="text-sm font-medium text-foreground">{backup.filename}</p>
          <p className="text-xs leading-5 text-muted-foreground">{backup.date}</p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={onRestore}
          disabled={disabled}
          aria-label={restoreLabel}
          title={restoreLabel}
          className="shrink-0"
        >
          <FileUp className="size-4" aria-hidden="true" />
          {t("restore")}
        </Button>
      </CardContent>
    </Card>
  );
}

function exportStatusVariant(status: string): "default" | "secondary" | "destructive" | "outline" {
  if (status === "completed") return "secondary";
  if (status === "failed") return "destructive";
  if (status === "processing" || status === "running") return "default";
  return "outline";
}
