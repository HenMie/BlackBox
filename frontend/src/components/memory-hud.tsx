"use client";

import { useState, useMemo, useEffect, useCallback, useId } from "react";
import { useTranslations } from "next-intl";
import { AlertCircle, Circle, CircleDot, RefreshCw, Settings2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { cn } from "@/lib/utils";
import { useMemoryTable } from "@/hooks/use-memory";
import { useChatStore } from "@/stores/chat-store";
import {
  useTableSchemes,
  type TableSchemeColumnDef,
} from "@/hooks/use-table-scheme";

// ---------------------------------------------------------------------------
// localStorage helpers – pinned tables per character
// ---------------------------------------------------------------------------

const HUD_STORAGE_KEY = "memory-hud-pinned";
const DEFAULT_PINNED = ["world_anchor", "mental_state"];
const HUD_CONTAINER_BASE =
  "flex flex-wrap items-center gap-1.5";

type HudPinnedReadResult = Readonly<{
  tables: string[] | null;
  error: unknown | null;
}>;

type HudAlertState = Readonly<{
  title: string;
  detail: string;
}>;

function hudContainerClass(compact: boolean) {
  return cn(
    HUD_CONTAINER_BASE,
    compact
      ? "justify-start"
      : "mx-3 mt-2 justify-end border-t border-paper-border/12 px-1 pt-2",
  );
}

function getHudPinned(characterId: string): HudPinnedReadResult {
  try {
    const raw = localStorage.getItem(HUD_STORAGE_KEY);
    if (!raw) return { tables: null, error: null };
    const map = JSON.parse(raw) as Record<string, string[]>;
    return { tables: map[characterId] ?? null, error: null };
  } catch (error) {
    return { tables: null, error };
  }
}

function saveHudPinned(characterId: string, tables: string[]) {
  const raw = localStorage.getItem(HUD_STORAGE_KEY);
  const map = raw ? (JSON.parse(raw) as Record<string, string[]>) : {};
  localStorage.setItem(
    HUD_STORAGE_KEY,
    JSON.stringify({ ...map, [characterId]: tables }),
  );
}

function resolveHudStorageErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

function HudInlineError({
  title,
  detail,
  className,
}: HudAlertState & { className?: string }) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={cn(
        "rounded-md border border-destructive/30 bg-destructive/10 px-2 py-1.5 text-[11px] leading-4 text-destructive",
        className,
      )}
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId}>{detail}</p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// MemoryHUD
// ---------------------------------------------------------------------------

interface MemoryHUDProps {
  characterId: string | null;
  compact?: boolean;
}

export function MemoryHUD({ characterId, compact = false }: MemoryHUDProps) {
  if (!characterId) return null;
  return <MemoryHUDContent key={characterId} characterId={characterId} compact={compact} />;
}

function MemoryHUDContent({ characterId, compact }: { characterId: string; compact: boolean }) {
  const t = useTranslations("memory");
  const { schemes, loading: schemesLoading, error: schemesError, refresh } = useTableSchemes();
  const [initialPinnedRead] = useState(() => getHudPinned(characterId));
  const [pinned, setPinned] = useState<string[]>(() => [
    ...(initialPinnedRead.tables ?? DEFAULT_PINNED),
  ]);
  const [pinnedPreferenceError, setPinnedPreferenceError] = useState<HudAlertState | null>(() =>
    initialPinnedRead.error
      ? {
          title: t("hudPinnedLoadFailed"),
          detail: resolveHudStorageErrorMessage(initialPinnedRead.error, t("hudPinnedLoadFailed")),
        }
      : null,
  );

  useEffect(() => {
    if (schemes.length === 0) refresh();
  }, [schemes.length, refresh]);

  const scheme = useMemo(
    () => schemes.find((s) => s.is_system) ?? schemes[0] ?? null,
    [schemes],
  );

  const allTables = useMemo(() => {
    if (!scheme) return [];
    return Object.entries(scheme.tables).map(([key, def]) => ({
      key,
      displayName: def.display_name,
      columns: def.columns,
    }));
  }, [scheme]);

  const pinnedTables = useMemo(
    () => allTables.filter((t) => pinned.includes(t.key)),
    [allTables, pinned],
  );

  const toggleTable = useCallback(
    (tableKey: string) => {
      if (!characterId) return;
      const next = pinned.includes(tableKey)
        ? pinned.filter((k) => k !== tableKey)
        : [...pinned, tableKey];
      try {
        saveHudPinned(characterId, next);
        setPinned(next);
        setPinnedPreferenceError(null);
      } catch (error) {
        setPinnedPreferenceError({
          title: t("hudPinnedSaveFailed"),
          detail: resolveHudStorageErrorMessage(error, t("hudPinnedSaveFailed")),
        });
      }
    },
    [characterId, pinned, t],
  );

  if (schemes.length === 0) {
    if (schemesError) {
      return (
        <MemoryHUDStatus
          compact={compact}
          kind="error"
          detail={schemesError}
          onRetry={() => void refresh({ force: true })}
        />
      );
    }
    if (schemesLoading) {
      return <MemoryHUDStatus compact={compact} kind="loading" />;
    }
    return null;
  }

  return (
    <div className={hudContainerClass(compact)}>
      {pinnedTables.map((table) => (
        <HUDItem
          key={table.key}
          tableName={table.key}
          displayName={table.displayName}
          columns={table.columns}
          characterId={characterId}
          compact={compact}
        />
      ))}
      {!compact ? (
        <Popover>
          <PopoverTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              aria-label={
                pinnedPreferenceError
                  ? `${t("hudPinnedTables")}: ${pinnedPreferenceError.detail}`
                  : t("hudPinnedTables")
              }
              title={
                pinnedPreferenceError
                  ? `${t("hudPinnedTables")}: ${pinnedPreferenceError.detail}`
                  : t("hudPinnedTables")
              }
              className={cn(
                "shrink-0 border border-white/8 bg-background/28 p-0 text-muted-foreground/70 shadow-none backdrop-blur-sm hover:bg-background/44 hover:text-foreground/78",
                pinnedPreferenceError &&
                  "border-destructive/30 bg-destructive/10 text-destructive hover:bg-destructive/12 hover:text-destructive",
                compact ? "size-5 rounded-full" : "size-6 rounded-md",
              )}
            >
              {pinnedPreferenceError ? (
                <AlertCircle className="size-3" aria-hidden="true" />
              ) : (
                <Settings2 className="size-3" aria-hidden="true" />
              )}
            </Button>
          </PopoverTrigger>
          <PopoverContent className="ui-paper-dialog w-52 rounded-[1rem] border-white/10 bg-background/88 p-2 backdrop-blur-2xl" align="end">
            <p className="paper-eyebrow mb-1.5 px-1 text-[10px] font-medium">
              {t("hudPinnedTables")}
            </p>
            {allTables.map((table) => (
              <label
                key={table.key}
                className="flex items-center gap-2 rounded-xl px-2 py-1.5 text-xs cursor-pointer hover:bg-background/42"
              >
                <Switch
                  checked={pinned.includes(table.key)}
                  onCheckedChange={() => toggleTable(table.key)}
                  className="scale-75 origin-left"
                />
                <span className="truncate">{table.displayName}</span>
              </label>
            ))}
            {pinnedPreferenceError ? (
              <HudInlineError
                title={pinnedPreferenceError.title}
                detail={pinnedPreferenceError.detail}
                className="mt-1"
              />
            ) : null}
          </PopoverContent>
        </Popover>
      ) : null}
    </div>
  );
}

function MemoryHUDStatus({
  compact,
  kind,
  detail,
  onRetry,
}: {
  compact: boolean;
  kind: "loading" | "error";
  detail?: string;
  onRetry?: () => void;
}) {
  const t = useTranslations("memory");
  const alertTitleId = useId();
  const alertDetailId = useId();

  if (kind === "loading") {
    return (
      <div className={hudContainerClass(compact)} role="status" aria-label={t("hudLoading")}>
        <Badge variant="outline" className="gap-1 shrink-0 border-white/8 bg-background/24 py-0.5 pl-1.5 pr-2 text-[10px] font-medium text-muted-foreground/72 shadow-none backdrop-blur-sm">
          <Skeleton className="size-2 rounded-full" />
          {t("hudLoading")}
        </Badge>
      </div>
    );
  }

  const retryLabel = detail
    ? `${t("hudRetryLoadSchemes")}: ${detail}`
    : t("hudRetryLoadSchemes");

  return (
    <div
      className={hudContainerClass(compact)}
      role="alert"
      aria-labelledby={alertTitleId}
      aria-describedby={detail ? alertDetailId : undefined}
    >
      <Button
        type="button"
        variant="ghost"
        aria-label={retryLabel}
        title={retryLabel}
        onClick={onRetry}
        className={cn(
          "h-auto shrink-0 gap-1 border border-destructive/20 bg-destructive/8 px-2 py-1 text-[11px] font-medium text-destructive shadow-none hover:bg-destructive/12 hover:text-destructive",
          compact ? "rounded-full" : "rounded-md",
        )}
      >
        <AlertCircle className="size-3" />
        <span id={alertTitleId} className="max-w-[8.5rem] truncate">{t("hudLoadFailed")}</span>
        <RefreshCw className="size-3 opacity-70" />
      </Button>
      {detail ? <span id={alertDetailId} className="sr-only">{detail}</span> : null}
    </div>
  );
}

// ---------------------------------------------------------------------------
// HUDItem – compact badge with popover for full content
// ---------------------------------------------------------------------------

function HUDItem({
  tableName,
  displayName,
  columns,
  characterId,
  compact,
}: {
  tableName: string;
  displayName: string;
  columns: TableSchemeColumnDef[];
  characterId: string;
  compact: boolean;
}) {
  const memoryVersion = useChatStore((s) => s.memoryVersion);
  const { records, loading } = useMemoryTable(
    tableName,
    characterId,
    memoryVersion,
  );

  // Build key-value pairs from content
  const pairs = useMemo(() => {
    const record = records[0];
    const content = record?.content as Record<string, unknown> | null;
    if (!content) return [];
    const result: { label: string; value: string }[] = [];
    for (const col of columns) {
      const val = content[col.key];
      if (val && typeof val === "string" && val.trim()) {
        result.push({ label: col.name, value: val.trim() });
      }
    }
    return result;
  }, [records, columns]);

  const hasData = pairs.length > 0;
  const summary = pairs
    .slice(0, compact ? 1 : 2)
    .map((pair) => pair.value)
    .join(" · ");

  if (loading) {
    return (
      <Badge variant="outline" className="gap-1 shrink-0 border-white/8 bg-background/24 py-0.5 pl-1.5 pr-2 text-[10px] font-medium text-muted-foreground/72 shadow-none backdrop-blur-sm">
        <Skeleton className="size-2 rounded-full" />
        {displayName}
      </Badge>
    );
  }

  // Compact badge — click to see full content
  return (
    <Popover>
      <PopoverTrigger asChild>
      <Badge
        variant="outline"
        className={cn(
            "gap-1 shrink-0 border-white/8 bg-background/24 text-muted-foreground/76 cursor-pointer transition-colors shadow-none backdrop-blur-sm hover:bg-background/40 hover:text-foreground/84",
            compact ? "rounded-full pl-1.5 pr-2 py-0.5 text-[10px] font-medium" : "rounded-md px-2 py-1 text-[11px]",
            hasData && "text-foreground/82",
          )}
        >
          {hasData ? (
            <CircleDot className="size-2.5 text-[color:var(--theme-shell-accent)]" />
          ) : (
            <Circle className="size-2.5 text-muted-foreground/50" />
          )}
          <span>{displayName}</span>
          {compact && hasData ? (
            <span className="max-w-[8.5rem] truncate text-muted-foreground/62">
              · {summary}
            </span>
          ) : null}
        </Badge>
      </PopoverTrigger>
      <PopoverContent className="ui-paper-dialog w-64 rounded-[1rem] border-paper-border/28 p-0 shadow-[0_2px_10px_-3px_rgba(0,0,0,0.05)]" align="start">
        <div className="border-b border-paper-border/24 px-3 py-2">
          <p className="text-xs font-medium text-foreground">{displayName}</p>
        </div>
        {hasData ? (
          <div className="max-h-48 space-y-1.5 overflow-y-auto px-3 py-2">
            {pairs.map((pair) => (
              <div key={pair.label} className="text-xs">
                <span className="text-muted-foreground">{pair.label}</span>
                <p className="text-foreground mt-0.5 leading-relaxed break-all">
                  {pair.value}
                </p>
              </div>
            ))}
          </div>
        ) : (
          <p className="px-3 py-3 text-xs text-muted-foreground">--</p>
        )}
      </PopoverContent>
    </Popover>
  );
}
