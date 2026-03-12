"use client";

import type { ChangeEvent, RefObject } from "react";
import { useTranslations } from "next-intl";
import type { BackupInfo, ExportHistoryItem } from "@/hooks/use-backup";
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

export interface BackupManagementViewProps {
  actionMsg: string;
  activeExportJobId: string | null;
  backups: BackupInfo[];
  busy: boolean;
  confirmAction: { type: "restore" | "import"; filename?: string } | null;
  downloadBusyId: string | null;
  exports: ExportHistoryItem[];
  fileInputRef: RefObject<HTMLInputElement | null>;
  handleConfirm: () => void;
  handleDownload: (item: ExportHistoryItem) => void;
  handleExport: () => void;
  handleImport: (event: ChangeEvent<HTMLInputElement>) => void;
  handleRestore: (filename: string) => void;
  loading: boolean;
  refreshError: { message: string } | null;
  setConfirmAction: (value: { type: "restore" | "import"; filename?: string } | null) => void;
  title: string;
  description: string;
}

export function BackupManagementView({
  actionMsg,
  activeExportJobId,
  backups,
  busy,
  confirmAction,
  downloadBusyId,
  exports,
  fileInputRef,
  handleConfirm,
  handleDownload,
  handleExport,
  handleImport,
  handleRestore,
  loading,
  refreshError,
  setConfirmAction,
  title,
  description,
}: BackupManagementViewProps) {
  return (
    <div className="space-y-6">
      <SettingsPanelIntro title={title} description={description} />

      <ManualExportSection
        actionMsg={actionMsg}
        activeExportJobId={activeExportJobId}
        busy={busy}
        downloadBusyId={downloadBusyId}
        exports={exports}
        loading={loading}
        onDownload={handleDownload}
        onExport={handleExport}
        refreshError={refreshError}
      />

      <AutomaticBackupSection
        backups={backups}
        busy={busy}
        fileInputRef={fileInputRef}
        loading={loading}
        onImport={handleImport}
        onRestore={handleRestore}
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
          <AlertDialogAction onClick={onConfirm}>{tc("confirm")}</AlertDialogAction>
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
  refreshError,
}: {
  actionMsg: string;
  activeExportJobId: string | null;
  busy: boolean;
  downloadBusyId: string | null;
  exports: ExportHistoryItem[];
  loading: boolean;
  onDownload: (item: ExportHistoryItem) => void;
  onExport: () => void;
  refreshError: { message: string } | null;
}) {
  const t = useTranslations("settings");
  const tc = useTranslations("common");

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
          {activeExportJobId ? <Badge variant="secondary">{t("exportPolling")}</Badge> : null}
        </div>

        {actionMsg ? <p className="text-sm text-muted-foreground">{actionMsg}</p> : null}

        {refreshError ? (
          <p role="alert" className="text-sm text-destructive">
            {tc("error")}
          </p>
        ) : null}

        {loading ? (
          <ExportHistorySkeleton />
        ) : !refreshError && exports.length === 0 ? (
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
            <p className="text-xs text-destructive">{t("exportFailed")}</p>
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

