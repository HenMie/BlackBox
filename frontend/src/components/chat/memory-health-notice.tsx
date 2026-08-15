"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId } from "react";
import { Button } from "@/components/ui/button";
import type { MemoryHealthSummary } from "@/hooks/use-memory-health";
import { cn } from "@/lib/utils";

interface MemoryHealthNoticeProps {
  health?: MemoryHealthSummary | null;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void | Promise<unknown>;
  onOpenRebuild?: () => void;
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
  onRetry,
  onOpenRebuild,
}: MemoryHealthNoticeProps) {
  const t = useTranslations("chat");
  const tm = useTranslations("memory");
  const titleId = useId();
  const descriptionId = useId();

  if (!(health?.is_stale) && !error) {
    return null;
  }

  const hasStaleHealth = !!health?.is_stale;
  const staleTables = (health?.stale_tables ?? []).map((table) => formatTableLabel(table, tm));
  const title = hasStaleHealth ? t("memoryHealthStaleTitle") : t("memoryHealthFetchError");
  const description = hasStaleHealth
    ? t("memoryHealthStaleDesc")
    : t("memoryHealthFetchErrorDetail", { detail: error ?? "" });
  const retryLabel = error
    ? `${t("retryMemoryHealth")}: ${error}`
    : t("retryMemoryHealth");

  return (
    <div
      role={error ? "alert" : "status"}
      aria-live={error ? "assertive" : "polite"}
      aria-busy={loading}
      aria-labelledby={titleId}
      aria-describedby={descriptionId}
      className={cn(
        "mx-3 mt-3 rounded-[1rem] border px-4 py-3 text-sm shadow-none",
        hasStaleHealth
          ? "border-paper-border/24 bg-paper/86 text-foreground"
          : "border-paper-border/18 bg-transparent text-muted-foreground",
      )}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex min-w-0 gap-2.5">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-primary/80" aria-hidden="true" />
          <div className="min-w-0 space-y-1.5">
            <p id={titleId} className="font-medium text-foreground">{title}</p>
            <p id={descriptionId} className="text-xs leading-5 text-muted-foreground">
              {description}
            </p>
            {staleTables.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-0.5">
                {staleTables.map((label) => (
                  <span key={label} className="rounded-md border border-paper-border/20 bg-paper-muted/46 px-2 py-0.5 text-[10px] text-current shadow-none">
                    {label}
                  </span>
                ))}
              </div>
            )}
            {error && hasStaleHealth && (
              <div className="space-y-1 text-xs text-muted-foreground">
                <p>{t("memoryHealthFetchError")}</p>
                <p>{t("memoryHealthFetchErrorDetail", { detail: error })}</p>
              </div>
            )}
          </div>
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2 sm:justify-end">
          {error && onRetry ? (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => void onRetry()}
              disabled={loading}
              aria-busy={loading}
              title={retryLabel}
              aria-label={retryLabel}
              className="rounded-md border-paper-border/24 bg-transparent shadow-none hover:bg-paper-muted/52"
            >
              <RefreshCw className={cn("size-3.5", loading && "animate-spin")} aria-hidden="true" />
              {loading ? t("retryingMemoryHealth") : t("retryMemoryHealth")}
            </Button>
          ) : null}
          {hasStaleHealth && onOpenRebuild ? (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={onOpenRebuild}
              title={t("openMemoryRebuild")}
              aria-label={t("openMemoryRebuild")}
              className="rounded-md border-paper-border/24 bg-transparent shadow-none hover:bg-paper-muted/52"
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              {t("openMemoryRebuild")}
            </Button>
          ) : null}
        </div>
      </div>
    </div>
  );
}
