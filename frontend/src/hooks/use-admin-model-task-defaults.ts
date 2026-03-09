"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, api } from "@/lib/api";

export interface AdminModelTaskDefault {
  id: string | null;
  task_type: string;
  model_preset_id: string | null;
  preset_name: string | null;
  provider: string | null;
  model_name: string | null;
  preset_type: string | null;
  is_configured: boolean;
  created_at: string | null;
  updated_at: string | null;
}

const ADMIN_MODEL_TASK_DEFAULTS_PATH = "/v1/admin/model-task-defaults";

export function useAdminModelTaskDefaults() {
  const [defaults, setDefaults] = useState<AdminModelTaskDefault[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const data = await api<AdminModelTaskDefault[]>(ADMIN_MODEL_TASK_DEFAULTS_PATH);
      setDefaults(data);
    } catch (err) {
      setDefaults([]);
      if (err instanceof ApiError) {
        setError(err.message || "Request failed");
      } else {
        setError("Request failed");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return useMemo(
    () => ({ defaults, loading, error, refresh }),
    [defaults, loading, error, refresh],
  );
}

export async function saveAdminModelTaskDefault(
  taskType: string,
  modelPresetId: string,
) {
  return api<AdminModelTaskDefault>(
    `${ADMIN_MODEL_TASK_DEFAULTS_PATH}/${taskType}`,
    {
      method: "PATCH",
      body: JSON.stringify({ model_preset_id: modelPresetId }),
    },
  );
}
