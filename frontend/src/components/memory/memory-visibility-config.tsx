"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { useMemoryVisibility } from "@/hooks/use-memory";
import { useTableSchemes } from "@/hooks/use-table-scheme";
import { useAutoFillConfig } from "@/hooks/use-auto-fill-config";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { MemoryInlineError } from "./memory-inline-error";
import { MemoryLoadingStatus } from "./memory-loading-status";

interface MemoryVisibilityConfigProps {
  characterId: string;
}

interface RowState {
  visible: boolean;
}

interface MemoryActionError {
  title: string;
  detail: string;
}

function resolveMemoryActionError(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function MemoryVisibilityConfig({ characterId }: MemoryVisibilityConfigProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const { configs, loading, error, updateVisibility } = useMemoryVisibility(characterId);
  const { schemes, refresh: refreshSchemes } = useTableSchemes();
  const { config: autoFillConfig } = useAutoFillConfig(characterId);
  const [localState, setLocalState] = useState<Record<string, RowState>>({});
  const [savingTable, setSavingTable] = useState<string | null>(null);
  const [actionError, setActionError] = useState<MemoryActionError | null>(null);
  const characterIdRef = useRef(characterId);
  const saveRequestSeqRef = useRef(0);
  characterIdRef.current = characterId;

  useEffect(() => {
    refreshSchemes();
  }, [refreshSchemes]);

  useEffect(() => {
    saveRequestSeqRef.current += 1;
    setSavingTable(null);
    setActionError(null);
  }, [characterId]);

  const activeScheme = useMemo(() => {
    if (autoFillConfig?.table_scheme_id) {
      return schemes.find((s) => s.id === autoFillConfig.table_scheme_id) ?? schemes[0] ?? null;
    }
    return schemes[0] ?? null;
  }, [autoFillConfig?.table_scheme_id, schemes]);

  const schemeTables = useMemo(() => {
    if (!activeScheme) return [];
    return Object.entries(activeScheme.tables).map(([key, def]) => ({
      key,
      displayName: def.display_name,
    }));
  }, [activeScheme]);

  useEffect(() => {
    const state: Record<string, RowState> = {};
    for (const table of schemeTables) {
      state[table.key] = {
        visible: true,
      };
    }
    for (const cfg of configs) {
      state[cfg.table_name] = {
        visible: cfg.visible,
      };
    }
    setLocalState(state);
  }, [configs, schemeTables]);

  function updateLocal(tableName: string, visible: boolean) {
    setLocalState((prev) => ({
      ...prev,
      [tableName]: { ...prev[tableName], visible },
    }));
  }

  async function handleSave(tableName: string) {
    const row = localState[tableName];
    if (!row) return;
    const requestCharacterId = characterId;
    const requestSeq = saveRequestSeqRef.current + 1;
    saveRequestSeqRef.current = requestSeq;
    const isCurrentSaveRequest = () => (
      saveRequestSeqRef.current === requestSeq &&
      characterIdRef.current === requestCharacterId
    );

    setSavingTable(tableName);
    setActionError(null);
    try {
      await updateVisibility(tableName, {
        visible: row.visible,
      });
    } catch (error) {
      if (!isCurrentSaveRequest()) return;
      setActionError({
        title: t("memorySaveFailed"),
        detail: resolveMemoryActionError(error, t("memorySaveFailed")),
      });
    } finally {
      if (isCurrentSaveRequest()) {
        setSavingTable(null);
      }
    }
  }

  if (loading && schemeTables.length === 0 && configs.length === 0) {
    return <MemoryLoadingStatus>{tc("loading")}</MemoryLoadingStatus>;
  }

  return (
    <div className="space-y-4">
      <div className="space-y-1">
        <p className="text-xs text-muted-foreground leading-relaxed">
          {t("visibilityHint")}
        </p>
        <p className="text-[11px] text-muted-foreground/70 leading-relaxed">
          {t("visibleHint")}
        </p>
      </div>

      {error && (
        <MemoryInlineError title={t("memoryLoadFailed")} detail={error} />
      )}
      {actionError && (
        <MemoryInlineError title={actionError.title} detail={actionError.detail} />
      )}

      <div className="space-y-3">
        {schemeTables.map((table) => {
          const row = localState[table.key];
          if (!row) return null;
          const isSaving = savingTable === table.key;
          return (
            <div
              key={table.key}
              className="flex flex-col sm:flex-row sm:items-center gap-3 rounded-md border p-3"
            >
              <Label className="min-w-[100px] text-sm font-medium">
                {table.displayName}
              </Label>

              <div className="flex items-center gap-2">
                <Label className="text-xs text-muted-foreground">{t("visible")}</Label>
                <Switch
                  size="sm"
                  checked={row.visible}
                  onCheckedChange={(checked: boolean) => updateLocal(table.key, checked)}
                />
              </div>

              <Button
                size="sm"
                variant="outline"
                className="h-8 text-xs sm:ml-auto"
                onClick={() => handleSave(table.key)}
                disabled={isSaving}
              >
                {isSaving ? tc("saving") : tc("save")}
              </Button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
