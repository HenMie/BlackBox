"use client";

import { useState, useMemo } from "react";
import { useLocale, useTranslations } from "next-intl";
import {
  useMemoryAuditLog,
} from "@/hooks/use-memory";
import { useTableSchemes } from "@/hooks/use-table-scheme";
import { useAutoFillConfig } from "@/hooks/use-auto-fill-config";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { ChevronDown, ChevronRight, RefreshCw } from "lucide-react";
import { MemoryInlineError } from "./memory-inline-error";
import { MemoryLoadingStatus } from "./memory-loading-status";
import { cn } from "@/lib/utils";

function sourceBadgeVariant(source: string) {
  switch (source) {
    case "user_manual":
    case "user_manual_create":
    case "user_manual_delete":
      return "secondary" as const;
    case "ai_auto":
    case "ai_table_fill":
      return "default" as const;
    case "ai_auto_discarded":
    case "message_delete_stale":
      return "destructive" as const;
    case "rebuild_clear":
      return "secondary" as const;
    default:
      return "outline" as const;
  }
}

function sourceLabel(source: string, t: (key: string) => string) {
  switch (source) {
    case "user_manual":
      return t("sourceUserManual");
    case "user_manual_create":
      return t("sourceUserManualCreate");
    case "user_manual_delete":
      return t("sourceUserManualDelete");
    case "ai_auto":
      return t("sourceAiAuto");
    case "ai_auto_discarded":
      return t("sourceAiDiscarded");
    case "ai_table_fill":
      return t("sourceAiTableFill");
    case "message_delete_stale":
      return t("sourceMessageDeleteStale");
    case "rebuild_clear":
      return t("sourceRebuildClear");
    default:
      return source;
  }
}

function targetLabel(source: string, t: (key: string) => string) {
  return source === "message_delete_stale" || source === "rebuild_clear"
    ? t("memoryHealthTarget")
    : t("recordId");
}

function formatTimestamp(value: string, locale: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(locale, {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

interface MemoryAuditLogProps {
  characterId: string;
}

export function MemoryAuditLog({ characterId }: MemoryAuditLogProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const locale = useLocale();
  const [tableFilter, setTableFilter] = useState<string>("all");
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());

  const { schemes } = useTableSchemes();
  const { config } = useAutoFillConfig(characterId);
  const activeSchemeId = config?.table_scheme_id ?? null;

  const activeScheme = useMemo(() => {
    if (activeSchemeId) {
      return schemes.find((s) => s.id === activeSchemeId) ?? schemes[0] ?? null;
    }
    return schemes[0] ?? null;
  }, [activeSchemeId, schemes]);

  const schemeTables = useMemo(() => {
    if (!activeScheme) return [];
    return Object.entries(activeScheme.tables).map(([key, def]) => ({
      key,
      displayName: def.display_name,
    }));
  }, [activeScheme]);

  const tableDisplayNames = useMemo(() => {
    const map: Record<string, string> = {};
    for (const t of schemeTables) map[t.key] = t.displayName;
    return map;
  }, [schemeTables]);

  const filterKey = tableFilter === "all" ? undefined : tableFilter;
  const {
    logs,
    loading,
    loadingMore,
    hasMore,
    error,
    refresh,
    loadMore,
  } = useMemoryAuditLog(characterId, filterKey);
  const isInitialLoading = loading && logs.length === 0;
  const filterTables = useMemo(() => {
    const currentKeys = new Set(schemeTables.map((table) => table.key));
    const historicalKeys = Array.from(
      new Set(
        logs
          .map((log) => log.table_name)
          .filter((tableName) => !currentKeys.has(tableName)),
      ),
    ).sort((a, b) => a.localeCompare(b));
    return [
      ...schemeTables.map((table) => ({ ...table, historical: false })),
      ...historicalKeys.map((key) => ({
        key,
        displayName: t("historicalTableName", { name: key }),
        historical: true,
      })),
    ];
  }, [logs, schemeTables, t]);

  function toggleExpanded(id: string) {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }

  if (isInitialLoading) {
    return <MemoryLoadingStatus>{tc("loading")}</MemoryLoadingStatus>;
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <Select value={tableFilter} onValueChange={setTableFilter}>
          <SelectTrigger className="w-full sm:w-[220px]" aria-label={t("auditLog")}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{t("allMemoryTables")}</SelectItem>
            {filterTables.map((table) => (
              <SelectItem key={table.key} value={table.key}>
                {table.displayName}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {error ? (
        <div className="space-y-3">
          <MemoryInlineError title={t("auditLogLoadFailed")} detail={error} />
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void refresh()}
            disabled={loading}
            aria-label={`${t("retryAuditLog")}: ${error}`}
            aria-busy={loading}
            title={`${t("retryAuditLog")}: ${error}`}
            className="cursor-pointer disabled:cursor-not-allowed"
          >
            <RefreshCw
              className={cn(
                "h-4 w-4",
                loading && "animate-spin motion-reduce:animate-none",
              )}
              aria-hidden="true"
            />
            {loading ? t("retryingAuditLog") : t("retryAuditLog")}
          </Button>
        </div>
      ) : null}

      {logs.length === 0 && !error ? (
        <p className="text-sm text-muted-foreground">{t("noAuditLogs")}</p>
      ) : logs.length > 0 ? (
        <div className="space-y-2">
          {logs.map((log) => {
            const expanded = expandedIds.has(log.id);
            const detailId = `audit-change-${log.id}`;
            const auditTargetLabel = targetLabel(log.source, t);
            const detailLabel = `${t("changePatch")}: ${auditTargetLabel} ${log.record_id}`;
            return (
              <div key={log.id} className="overflow-hidden rounded-md border border-border/70 bg-card px-3 py-2">
                <div className="flex min-w-0 items-center gap-2 flex-wrap">
                  <Badge variant={sourceBadgeVariant(log.source)} className="text-xs">
                    {sourceLabel(log.source, t)}
                  </Badge>
                  <span className="text-xs text-muted-foreground">
                    {tableDisplayNames[log.table_name] ?? log.table_name}
                  </span>
                  <span
                    className="max-w-full truncate font-mono text-xs text-muted-foreground"
                    aria-label={`${auditTargetLabel}: ${log.record_id}`}
                    title={log.record_id}
                  >
                    {auditTargetLabel} {log.record_id.slice(0, 8)}
                  </span>
                  <time
                    className="text-xs text-muted-foreground"
                    dateTime={log.created_at}
                    title={log.created_at}
                  >
                    {formatTimestamp(log.created_at, locale)}
                  </time>
                </div>
                {log.change_patch && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="mt-1 h-6 px-1 text-xs text-muted-foreground"
                    onClick={() => toggleExpanded(log.id)}
                    aria-label={detailLabel}
                    aria-expanded={expanded}
                    aria-controls={detailId}
                  >
                    {expanded ? (
                      <ChevronDown className="h-3 w-3 mr-1" aria-hidden="true" />
                    ) : (
                      <ChevronRight className="h-3 w-3 mr-1" aria-hidden="true" />
                    )}
                    {t("changePatch")}
                  </Button>
                )}
                {expanded && log.change_patch && (
                  <pre
                    id={detailId}
                    role="region"
                    aria-label={detailLabel}
                    tabIndex={0}
                    className="mt-1 max-h-48 overflow-auto rounded bg-muted p-2 text-xs"
                  >
                    {JSON.stringify(log.change_patch, null, 2)}
                  </pre>
                )}
              </div>
            );
          })}
          {hasMore && !error ? (
            <Button
              type="button"
              variant="outline"
              className="h-9 w-full text-sm"
              onClick={() => void loadMore()}
              disabled={loadingMore}
              aria-busy={loadingMore ? "true" : undefined}
              aria-live={loadingMore ? "polite" : undefined}
              aria-atomic={loadingMore ? "true" : undefined}
            >
              {loadingMore ? t("auditLogLoadingMore") : t("auditLogLoadMore")}
            </Button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
