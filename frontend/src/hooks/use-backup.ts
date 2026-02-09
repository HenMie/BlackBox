import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

export interface BackupInfo {
  filename: string;
  date: string;
  size_bytes: number;
  size_human: string;
}

interface BackupListResponse {
  backups: BackupInfo[];
}

interface JobResponse {
  job_id: string;
  status: string;
  message: string;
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

export function useBackups() {
  const [backups, setBackups] = useState<BackupInfo[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api<BackupListResponse>("/v1/data/backups");
      setBackups(data.backups);
    } catch {
      setBackups([]);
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

  const importData = useCallback(async (file: File): Promise<JobResponse> => {
    const formData = new FormData();
    formData.append("file", file);
    return api<JobResponse>("/v1/data/import?mode=replace", {
      method: "POST",
      body: formData,
    });
  }, []);

  return { backups, loading, refresh, restore, startExport, getJobStatus, importData };
}
