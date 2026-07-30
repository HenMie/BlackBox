"use client";

import { useBackupManagementController, EXPORT_POLL_INTERVAL_MS } from "@/components/settings/backup-management-controller";
import { BackupManagementView } from "@/components/settings/backup-management-view";

export function BackupManagementPanel() {
  const controller = useBackupManagementController();

  return (
    <BackupManagementView
      exportActionMsg={controller.exportActionMsg}
      backupActionMsg={controller.backupActionMsg}
      activeExportJobId={controller.activeExportJobId}
      backups={controller.backups}
      backupsError={controller.backupsError}
      backupsLoading={controller.backupsLoading}
      busy={controller.busy}
      confirmAction={controller.confirmAction}
      downloadBusyId={controller.downloadBusyId}
      exports={controller.exports}
      exportsError={controller.exportsError}
      exportsLoading={controller.exportsLoading}
      fileInputRef={controller.fileInputRef}
      handleConfirm={controller.handleConfirm}
      handleDownload={controller.handleDownload}
      handleExport={controller.handleExport}
      handleImport={controller.handleImport}
      handleRefreshBackups={controller.refreshBackups}
      handleRefreshExports={controller.refreshExports}
      handleRestore={controller.handleRestore}
      setConfirmAction={controller.setConfirmAction}
      title={controller.t("dataBackups")}
      description={controller.t("dataBackupsDesc")}
    />
  );
}

export { EXPORT_POLL_INTERVAL_MS };
