import { useCallback, useEffect, useRef, useState } from "react";
import { api, apiBlob } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { getSessionEpoch, registerSessionReset } from "@/lib/session-reset";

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
  const [backupsLoading, setBackupsLoading] = useState(true);
  const [exportsLoading, setExportsLoading] = useState(true);
  const [backupsError, setBackupsError] = useState<BackupRefreshError | null>(null);
  const [exportsError, setExportsError] = useState<BackupRefreshError | null>(null);
  const backupsRequestSeqRef = useRef(0);
  const exportsRequestSeqRef = useRef(0);

  const refreshBackups = useCallback(async () => {
    const requestSeq = backupsRequestSeqRef.current + 1;
    const sessionEpoch = getSessionEpoch();
    backupsRequestSeqRef.current = requestSeq;
    setBackupsLoading(true);
    try {
      const backupData = await api<BackupListResponse>("/v1/data/backups");
      if (
        getSessionEpoch() !== sessionEpoch ||
        backupsRequestSeqRef.current !== requestSeq
      ) return;

      setBackups(backupData.backups);
      setBackupsError(null);
    } catch (error) {
      if (
        getSessionEpoch() !== sessionEpoch ||
        backupsRequestSeqRef.current !== requestSeq
      ) return;

      setBackupsError({
        message: error instanceof Error ? error.message : "Failed to load backups",
      });
    } finally {
      if (
        getSessionEpoch() === sessionEpoch &&
        backupsRequestSeqRef.current === requestSeq
      ) {
        setBackupsLoading(false);
      }
    }
  }, []);

  const refreshExports = useCallback(async () => {
    const requestSeq = exportsRequestSeqRef.current + 1;
    const sessionEpoch = getSessionEpoch();
    exportsRequestSeqRef.current = requestSeq;
    setExportsLoading(true);
    try {
      const exportData = await api<ExportHistoryResponse>("/v1/data/exports");
      if (
        getSessionEpoch() !== sessionEpoch ||
        exportsRequestSeqRef.current !== requestSeq
      ) return;

      setExports(exportData.exports);
      setExportsError(null);
    } catch (error) {
      if (
        getSessionEpoch() !== sessionEpoch ||
        exportsRequestSeqRef.current !== requestSeq
      ) return;

      setExportsError({
        message: error instanceof Error ? error.message : "Failed to load export history",
      });
    } finally {
      if (
        getSessionEpoch() === sessionEpoch &&
        exportsRequestSeqRef.current === requestSeq
      ) {
        setExportsLoading(false);
      }
    }
  }, []);

  const refresh = useCallback(async () => {
    await Promise.all([refreshBackups(), refreshExports()]);
  }, [refreshBackups, refreshExports]);

  useEffect(() => {
    const reset = () => {
      backupsRequestSeqRef.current += 1;
      exportsRequestSeqRef.current += 1;
      setBackups([]);
      setExports([]);
      setBackupsError(null);
      setExportsError(null);
      if (getAccessToken()) {
        void refresh();
      } else {
        setBackupsLoading(false);
        setExportsLoading(false);
      }
    };
    const unregister = registerSessionReset(reset);
    void refresh();

    return () => {
      backupsRequestSeqRef.current += 1;
      exportsRequestSeqRef.current += 1;
      unregister();
    };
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
  };
}
