"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";
import { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { MemoryHealthSummary } from "@/hooks/use-memory-health";
import { cn } from "@/lib/utils";

interface MemoryHealthNoticeProps {
  health?: MemoryHealthSummary | null;
  loading?: boolean;
  error?: string | null;
  onOpenRebuild: () => void;
}

const TABLE_LABEL_KEYS: Record<string, string> = {
  world_anchor: "worldAnchor",
  mental_state: "mentalState",
  chat_summaries: "chatSummaries",
};

function formatTableLabel(tableName: string, t: ReturnType<typeof useTranslations>) {
  return t(TABLE_LABEL_KEYS[tableName] ?? tableName);
}

export function MemoryHealthNotice({
  health,
  loading = false,
  error,
  onOpenRebuild,
}: MemoryHealthNoticeProps) {
  const t = useTranslations("chat");
  const tm = useTranslations("memory");

  if (!(health?.is_stale) && !error) {
    return null;
  }

  const staleTables = (health?.stale_tables ?? []).map((table) => formatTableLabel(table, tm));

  return (
    <div
      className={cn(
        "mx-3 mt-3 rounded-[1.5rem] border px-4 py-3 text-sm shadow-[0_10px_24px_oklch(0.31_0.03_55/0.08)]",
        health?.is_stale
          ? "border-amber-500/25 bg-[oklch(0.97_0.03_84/0.92)] text-amber-900 dark:text-amber-100"
          : "border-paper-border bg-paper/84 text-muted-foreground",
      )}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex min-w-0 gap-2.5">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-600 dark:text-amber-300" />
          <div className="min-w-0 space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="outline">Memory health</Badge>
              <p className="font-medium text-foreground">{t("memoryHealthStaleTitle")}</p>
            </div>
            <p className="text-xs leading-5 text-amber-800/90 dark:text-amber-100/90">
              {t("memoryHealthStaleDesc")}
            </p>
            {staleTables.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-0.5">
                {staleTables.map((label) => (
                  <Badge key={label} variant="outline" className="border-amber-500/35 bg-transparent text-[11px] text-current">
                    {label}
                  </Badge>
                ))}
              </div>
            )}
            {error && (
              <p className="text-xs text-amber-800/90 dark:text-amber-100/90">
                {t("memoryHealthFetchError")}
              </p>
            )}
          </div>
        </div>

        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={onOpenRebuild}
          className="shrink-0 border-amber-500/35 bg-paper/70 hover:bg-paper"
        >
          <RefreshCw className={cn("size-3.5", loading && "animate-spin")} />
          {t("openMemoryRebuild")}
        </Button>
      </div>
    </div>
  );
}
