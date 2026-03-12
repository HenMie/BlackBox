import { useCallback, useEffect, useState } from "react";
import { api, apiBlob } from "@/lib/api";

export interface BackupInfo {
  filename: string;
  date: string;
  size_bytes: number;
  size_human: string;
}

export interface ExportHistoryItem {
  job_id: string;
  status: string;
  filename: string | null;
  size_bytes: number | null;
  created_at: string;
  updated_at: string;
  error_message: string | null;
  download_ready: boolean;
}

interface BackupListResponse {
  backups: BackupInfo[];
}

interface ExportHistoryResponse {
  exports: ExportHistoryItem[];
}

interface JobResponse {
  job_id: string;
  status: string;
  message: string;
  warnings?: string[];
}

export interface JobStatus {
  id: string;
  job_type: string;
  status: string;
  result: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface BackupRefreshError {
  message: string;
}

export function useBackups() {
  const [backups, setBackups] = useState<BackupInfo[]>([]);
  const [exports, setExports] = useState<ExportHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshError, setRefreshError] = useState<BackupRefreshError | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [backupData, exportData] = await Promise.all([
        api<BackupListResponse>("/v1/data/backups"),
        api<ExportHistoryResponse>("/v1/data/exports"),
      ]);
      setBackups(backupData.backups);
      setExports(exportData.exports);
      setRefreshError(null);
    } catch (error) {
      setRefreshError({
        message: error instanceof Error ? error.message : "Failed to load backups",
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const restore = useCallback(async (filename: string): Promise<JobResponse> => {
    return api<JobResponse>("/v1/data/restore", {
      method: "POST",
      body: JSON.stringify({ filename }),
    });
  }, []);

  const startExport = useCallback(async (): Promise<JobResponse> => {
    return api<JobResponse>("/v1/data/export", { method: "POST" });
  }, []);

  const getJobStatus = useCallback(async (jobId: string): Promise<JobStatus> => {
    return api<JobStatus>(`/v1/data/jobs/${jobId}`);
  }, []);

  const downloadExport = useCallback(async (jobId: string, filename?: string | null) => {
    const blob = await apiBlob(`/v1/data/export/${jobId}/download`);
    const objectUrl = window.URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = objectUrl;
    anchor.download = filename || `${jobId}.tar.gz`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.URL.revokeObjectURL(objectUrl);
  }, []);

  const importData = useCallback(async (file: File): Promise<JobResponse> => {
    const formData = new FormData();
    formData.append("file", file);
    return api<JobResponse>("/v1/data/import?mode=replace", {
      method: "POST",
      body: formData,
    });
  }, []);

  return {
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
  };
}
