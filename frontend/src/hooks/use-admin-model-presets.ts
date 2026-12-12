"use client";

import { useMemo } from "react";
import { api } from "@/lib/api";
import {
  normalizeModelPreset,
  type ModelPreset,
} from "@/lib/admin-models";
import { useSessionScopedCollection } from "@/hooks/use-session-scoped-collection";

const ADMIN_PRESETS_PATH = "/v1/admin/model-presets";

function loadAdminModelPresets() {
  return api<ModelPreset[]>(ADMIN_PRESETS_PATH);
}

function normalizeAdminModelPresets(presets: readonly ModelPreset[]) {
  return presets.map(normalizeModelPreset);
}

export function useAdminModelPresets() {
  const { items, loading, error, refresh } = useSessionScopedCollection(
    loadAdminModelPresets,
    normalizeAdminModelPresets,
  );

  return useMemo(
    () => ({ presets: items, loading, error, refresh }),
    [items, loading, error, refresh],
  );
}
