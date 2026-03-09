"use client";

import { useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { useBackups, type BackupInfo } from "@/hooks/use-backup";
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

export function BackupManagementPanel() {
  const { backups, loading, refresh, restore, startExport, importData } = useBackups();
  const [actionMsg, setActionMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmAction, setConfirmAction] = useState<{
    type: "restore" | "import";
    filename?: string;
  } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pendingImportRef = useRef<File | null>(null);
  const t = useTranslations("settings");
  const tc = useTranslations("common");

  async function handleExport() {
    setBusy(true);
    setActionMsg("");
    try {
      const result = await startExport();
      setActionMsg(t("exportStarted", { jobId: result.job_id }));
    } catch {
      setActionMsg(t("exportFailed"));
    } finally {
      setBusy(false);
    }
  }

  function handleRestore(filename: string) {
    setConfirmAction({ type: "restore", filename });
  }

  function handleImport(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    pendingImportRef.current = file;
    setConfirmAction({ type: "import" });
    event.target.value = "";
  }

  async function handleConfirm() {
    if (!confirmAction) return;
    setBusy(true);
    setActionMsg("");
    setConfirmAction(null);
    try {
      if (confirmAction.type === "restore" && confirmAction.filename) {
        const result = await restore(confirmAction.filename);
        setActionMsg(result.message);
        refresh();
      }
      if (confirmAction.type === "import" && pendingImportRef.current) {
        const result = await importData(pendingImportRef.current);
        setActionMsg(result.message);
        pendingImportRef.current = null;
        refresh();
      }
    } catch {
      setActionMsg(
        confirmAction.type === "restore" ? t("restoreFailed") : t("importFailed"),
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("dataBackups")}
        description={t("dataBackupsDesc")}
      />
      <SettingsPanelCard>
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={handleExport} disabled={busy}>
              {busy ? "..." : t("exportData")}
            </Button>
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
              onChange={handleImport}
            />
          </div>

          {actionMsg ? (
            <p className="text-sm text-muted-foreground">{actionMsg}</p>
          ) : null}

          {loading ? (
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
          ) : backups.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("noBackups")}</p>
          ) : (
            <div className="space-y-2">
              {backups.map((backup) => (
                <BackupRow
                  key={backup.filename}
                  backup={backup}
                  disabled={busy}
                  onRestore={() => handleRestore(backup.filename)}
                />
              ))}
            </div>
          )}
        </div>
      </SettingsPanelCard>

      <AlertDialog
        open={!!confirmAction}
        onOpenChange={(open) => {
          if (!open) {
            setConfirmAction(null);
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
            <AlertDialogAction onClick={handleConfirm}>
              {tc("confirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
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
