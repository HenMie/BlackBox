"use client";

import { useMemo } from "react";
import { api } from "@/lib/api";
import { useSessionScopedCollection } from "@/hooks/use-session-scoped-collection";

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

function loadAdminModelTaskDefaults() {
  return api<AdminModelTaskDefault[]>(ADMIN_MODEL_TASK_DEFAULTS_PATH);
}

function copyAdminModelTaskDefaults(defaults: readonly AdminModelTaskDefault[]) {
  return defaults.map((item) => ({ ...item }));
}

export function useAdminModelTaskDefaults() {
  const { items, loading, error, refresh } = useSessionScopedCollection(
    loadAdminModelTaskDefaults,
    copyAdminModelTaskDefaults,
  );

  return useMemo(
    () => ({ defaults: items, loading, error, refresh }),
    [items, loading, error, refresh],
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

export async function clearAdminModelTaskDefault(taskType: string): Promise<void> {
  await api(`${ADMIN_MODEL_TASK_DEFAULTS_PATH}/${taskType}`, {
    method: "DELETE",
  });
}
