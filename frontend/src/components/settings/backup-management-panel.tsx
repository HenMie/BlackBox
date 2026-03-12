"use client";

import { useBackupManagementController, EXPORT_POLL_INTERVAL_MS } from "@/components/settings/backup-management-controller";
import { BackupManagementView } from "@/components/settings/backup-management-view";

export function BackupManagementPanel() {
  const controller = useBackupManagementController();

  return (
    <BackupManagementView
      actionMsg={controller.actionMsg}
      activeExportJobId={controller.activeExportJobId}
      backups={controller.backups}
      busy={controller.busy}
      confirmAction={controller.confirmAction}
      downloadBusyId={controller.downloadBusyId}
      exports={controller.exports}
      fileInputRef={controller.fileInputRef}
      handleConfirm={controller.handleConfirm}
      handleDownload={controller.handleDownload}
      handleExport={controller.handleExport}
      handleImport={controller.handleImport}
      handleRestore={controller.handleRestore}
      loading={controller.loading}
      refreshError={controller.refreshError}
      setConfirmAction={controller.setConfirmAction}
      title={controller.t("dataBackups")}
      description={controller.t("dataBackupsDesc")}
    />
  );
}

export { EXPORT_POLL_INTERVAL_MS };
