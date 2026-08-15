"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { useMemoryVisibility } from "@/hooks/use-memory";
import { useTableSchemes } from "@/hooks/use-table-scheme";
import { useAutoFillConfig } from "@/hooks/use-auto-fill-config";
import { RefreshCw } from "lucide-react";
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

function resolveMemoryActionError(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

function withoutTable<T>(
  record: Readonly<Record<string, T>>,
  tableName: string,
): Record<string, T> {
  return Object.fromEntries(
    Object.entries(record).filter(([key]) => key !== tableName),
  );
}

export function MemoryVisibilityConfig({ characterId }: MemoryVisibilityConfigProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const {
    configs,
    loading,
    error,
    refresh: refreshVisibility,
    updateVisibility,
  } = useMemoryVisibility(characterId);
  const {
    schemes,
    loading: tableSchemesLoading,
    error: tableSchemesError,
    refresh: refreshTableSchemes,
  } = useTableSchemes();
  const {
    config: autoFillConfig,
    loading: autoFillConfigLoading,
    error: autoFillConfigError,
    refresh: refreshAutoFillConfig,
  } = useAutoFillConfig(characterId);
  const [localState, setLocalState] = useState<Record<string, RowState>>({});
  const [savingTables, setSavingTables] = useState<ReadonlySet<string>>(
    () => new Set(),
  );
  const [actionErrors, setActionErrors] = useState<Readonly<Record<string, string>>>({});
  const characterIdRef = useRef(characterId);
  const saveRequestSeqRef = useRef(0);
  const saveGenerationRef = useRef(0);
  const latestSaveRequestsRef = useRef<Readonly<Record<string, number>>>({});
  const dirtyTablesRef = useRef<ReadonlySet<string>>(new Set());
  const rowEditVersionsRef = useRef<Readonly<Record<string, number>>>({});
  characterIdRef.current = characterId;

  useEffect(() => {
    saveGenerationRef.current += 1;
    latestSaveRequestsRef.current = {};
    dirtyTablesRef.current = new Set();
    rowEditVersionsRef.current = {};
    setSavingTables(new Set());
    setActionErrors({});
  }, [characterId]);

  const activeScheme = useMemo(() => {
    if (!autoFillConfig && (autoFillConfigLoading || autoFillConfigError)) {
      return null;
    }
    if (autoFillConfig?.table_scheme_id) {
      return schemes.find((s) => s.id === autoFillConfig.table_scheme_id) ?? schemes[0] ?? null;
    }
    return schemes[0] ?? null;
  }, [autoFillConfig, autoFillConfigError, autoFillConfigLoading, schemes]);

  const visibilityTables = useMemo(() => {
    const schemeTables = activeScheme
      ? Object.entries(activeScheme.tables).map(([key, def]) => ({
          key,
          displayName: def.display_name,
        }))
      : [];
    const schemeTableNames = new Set(schemeTables.map((table) => table.key));
    const configuredTables = configs
      .filter((config) => !schemeTableNames.has(config.table_name))
      .map((config) => ({
        key: config.table_name,
        displayName: config.table_name,
      }));
    return [...schemeTables, ...configuredTables];
  }, [activeScheme, configs]);

  useEffect(() => {
    const configsByTable = new Map(
      configs.map((config) => [config.table_name, config] as const),
    );
    setLocalState((previousState) => {
      const nextState: Record<string, RowState> = {};
      for (const table of visibilityTables) {
        const previousRow = previousState[table.key];
        nextState[table.key] = dirtyTablesRef.current.has(table.key) && previousRow
          ? previousRow
          : { visible: configsByTable.get(table.key)?.visible ?? true };
      }
      return nextState;
    });
  }, [configs, visibilityTables]);

  function updateLocal(tableName: string, visible: boolean) {
    dirtyTablesRef.current = new Set(dirtyTablesRef.current).add(tableName);
    rowEditVersionsRef.current = {
      ...rowEditVersionsRef.current,
      [tableName]: (rowEditVersionsRef.current[tableName] ?? 0) + 1,
    };
    setActionErrors((previousErrors) => withoutTable(previousErrors, tableName));
    setLocalState((prev) => ({
      ...prev,
      [tableName]: { ...prev[tableName], visible },
    }));
  }

  async function handleSave(tableName: string) {
    const row = localState[tableName];
    if (!row) return;
    const requestCharacterId = characterId;
    const requestGeneration = saveGenerationRef.current;
    const requestSeq = saveRequestSeqRef.current + 1;
    saveRequestSeqRef.current = requestSeq;
    latestSaveRequestsRef.current = {
      ...latestSaveRequestsRef.current,
      [tableName]: requestSeq,
    };
    const requestEditVersion = rowEditVersionsRef.current[tableName] ?? 0;
    const isCurrentSaveRequest = () => (
      saveGenerationRef.current === requestGeneration &&
      latestSaveRequestsRef.current[tableName] === requestSeq &&
      characterIdRef.current === requestCharacterId
    );

    setSavingTables((previousTables) => new Set(previousTables).add(tableName));
    setActionErrors((previousErrors) => withoutTable(previousErrors, tableName));
    try {
      await updateVisibility(tableName, {
        visible: row.visible,
      });
      if (!isCurrentSaveRequest()) return;
      if ((rowEditVersionsRef.current[tableName] ?? 0) === requestEditVersion) {
        const nextDirtyTables = new Set(dirtyTablesRef.current);
        nextDirtyTables.delete(tableName);
        dirtyTablesRef.current = nextDirtyTables;
      }
    } catch (error) {
      if (!isCurrentSaveRequest()) return;
      setActionErrors((previousErrors) => ({
        ...previousErrors,
        [tableName]: resolveMemoryActionError(error, t("memorySaveFailed")),
      }));
    } finally {
      if (isCurrentSaveRequest()) {
        latestSaveRequestsRef.current = withoutTable(
          latestSaveRequestsRef.current,
          tableName,
        );
        setSavingTables((previousTables) => {
          const nextTables = new Set(previousTables);
          nextTables.delete(tableName);
          return nextTables;
        });
      }
    }
  }

  if (
    (loading || tableSchemesLoading || autoFillConfigLoading) &&
    visibilityTables.length === 0
  ) {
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

      {error ? (
        <div className="space-y-2">
          <MemoryInlineError title={t("memoryLoadFailed")} detail={error} />
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => void refreshVisibility()}
            disabled={loading}
            aria-label={`${t("retryMemoryLoad")}: ${error}`}
            aria-busy={loading}
            title={`${t("retryMemoryLoad")}: ${error}`}
          >
            <RefreshCw
              className={loading
                ? "h-4 w-4 animate-spin motion-reduce:animate-none"
                : "h-4 w-4"}
              aria-hidden="true"
            />
            {loading ? t("retryingMemoryLoad") : t("retryMemoryLoad")}
          </Button>
        </div>
      ) : null}
      {autoFillConfigError ? (
        <div className="space-y-2">
          <MemoryInlineError
            title={t("loadAutoFillConfigError")}
            detail={autoFillConfigError}
          />
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => void refreshAutoFillConfig()}
            disabled={autoFillConfigLoading}
            aria-label={`${t("retryAutoFillConfig")}: ${autoFillConfigError}`}
            aria-busy={autoFillConfigLoading}
            title={`${t("retryAutoFillConfig")}: ${autoFillConfigError}`}
          >
            <RefreshCw
              className={autoFillConfigLoading
                ? "h-4 w-4 animate-spin motion-reduce:animate-none"
                : "h-4 w-4"}
              aria-hidden="true"
            />
            {autoFillConfigLoading
              ? t("retryingAutoFillConfig")
              : t("retryAutoFillConfig")}
          </Button>
        </div>
      ) : null}
      {tableSchemesError ? (
        <div className="space-y-2">
          <MemoryInlineError
            title={t("tableSchemesLoadFailed")}
            detail={tableSchemesError}
          />
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => void refreshTableSchemes({ force: true })}
            disabled={tableSchemesLoading}
            aria-label={t("retryTableSchemes")}
            aria-busy={tableSchemesLoading}
            title={t("retryTableSchemes")}
          >
            <RefreshCw
              className={tableSchemesLoading
                ? "h-4 w-4 animate-spin motion-reduce:animate-none"
                : "h-4 w-4"}
              aria-hidden="true"
            />
            {tableSchemesLoading
              ? t("retryingTableSchemes")
              : t("retryTableSchemes")}
          </Button>
        </div>
      ) : null}
      {tableSchemesLoading && visibilityTables.length > 0 && !tableSchemesError ? (
        <p
          role="status"
          aria-live="polite"
          aria-busy="true"
          aria-atomic="true"
          className="flex items-center gap-2 text-xs text-muted-foreground"
        >
          <RefreshCw
            className="h-3.5 w-3.5 animate-spin motion-reduce:animate-none"
            aria-hidden="true"
          />
          {t("tableSchemesLoading")}
        </p>
      ) : null}
      {autoFillConfigLoading && visibilityTables.length > 0 && !autoFillConfigError ? (
        <p
          role="status"
          aria-live="polite"
          aria-busy="true"
          aria-atomic="true"
          className="flex items-center gap-2 text-xs text-muted-foreground"
        >
          <RefreshCw
            className="h-3.5 w-3.5 animate-spin motion-reduce:animate-none"
            aria-hidden="true"
          />
          {t("autoFillConfigLoading")}
        </p>
      ) : null}

      <div className="space-y-3">
        {visibilityTables.map((table) => {
          const row = localState[table.key];
          if (!row) return null;
          const isSaving = savingTables.has(table.key);
          const actionError = actionErrors[table.key] ?? null;
          const visibilityLabel = t("visibilityToggleFor", {
            name: table.displayName,
          });
          const saveLabel = t(
            isSaving ? "savingVisibilityFor" : "saveVisibilityFor",
            { name: table.displayName },
          );
          return (
            <div key={table.key} className="space-y-2">
              <div className="flex flex-col gap-3 rounded-md border p-3 sm:flex-row sm:items-center">
                <Label className="min-w-[100px] text-sm font-medium">
                  {table.displayName}
                </Label>

                <div className="flex items-center gap-2">
                  <Label className="text-xs text-muted-foreground">{t("visible")}</Label>
                  <Switch
                    size="sm"
                    checked={row.visible}
                    onCheckedChange={(checked: boolean) => updateLocal(table.key, checked)}
                    aria-label={visibilityLabel}
                    title={visibilityLabel}
                  />
                </div>

                <Button
                  size="sm"
                  variant="outline"
                  className="h-8 text-xs sm:ml-auto"
                  onClick={() => handleSave(table.key)}
                  disabled={isSaving}
                  aria-label={saveLabel}
                  aria-busy={isSaving}
                  title={saveLabel}
                >
                  {isSaving ? tc("saving") : tc("save")}
                </Button>
              </div>
              {actionError ? (
                <MemoryInlineError
                  title={t("memorySaveFailedFor", { name: table.displayName })}
                  detail={actionError}
                />
              ) : null}
            </div>
          );
        })}
      </div>
    </div>
  );
}
