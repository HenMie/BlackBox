"use client";

import { useId, useState } from "react";
import { useTranslations } from "next-intl";
import { RefreshCw, AlertTriangle, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { cn } from "@/lib/utils";
import { useMemoryRebuild } from "@/hooks/use-memory-rebuild";

/* ── Helpers ──────────────────────────────────────────────── */

function capitalize(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function MemoryRebuildInlineAlert({
  title,
  detail,
}: {
  title: string;
  detail?: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-live="assertive"
      aria-labelledby={titleId}
      aria-describedby={detail ? detailId : undefined}
      className="space-y-1"
    >
      <p id={titleId} className="text-sm text-destructive">
        {title}
      </p>
      {detail && (
        <p id={detailId} className="text-xs text-muted-foreground">
          {detail}
        </p>
      )}
    </div>
  );
}

/* ── Main Component ───────────────────────────────────────── */

interface MemoryRebuildPanelProps {
  characterId: string;
}

export function MemoryRebuildPanel({ characterId }: MemoryRebuildPanelProps) {
  return <MemoryRebuildPanelContent key={characterId} characterId={characterId} />;
}

function MemoryRebuildPanelContent({ characterId }: MemoryRebuildPanelProps) {
  const t = useTranslations("memory");
  const {
    estimate,
    startRebuild,
    cancelRebuild,
    activeJob,
    setActiveJob,
    isRebuilding,
    error,
  } = useMemoryRebuild(characterId);

  const [mode, setMode] = useState<"vectors" | "table_fill" | "all">("vectors");
  const [startFrom, setStartFrom] = useState(0);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [discardConfirmOpen, setDiscardConfirmOpen] = useState(false);

  const isRunning =
    activeJob &&
    (activeJob.status === "running" || activeJob.status === "pending");

  const progress = activeJob?.progress;
  const processed = progress?.processed ?? 0;
  const total = progress?.total ?? 0;
  const percent = total > 0 ? Math.round((processed / total) * 100) : 0;
  const progressText = progress
    ? t(
        progress.stage === "table_filling" ? "rebuildBatchProgress" : "rebuildProgress",
        {
          stage: t(`stage${capitalize(progress.stage)}`),
          processed,
          total,
        },
      )
    : t("rebuildStarting");

  function handleStartClick() {
    setConfirmOpen(true);
  }

  async function handleConfirm() {
    setConfirmOpen(false);
    await startRebuild(mode, startFrom);
  }

  async function handleCancelKeep() {
    await cancelRebuild(false);
  }

  async function handleCancelDiscard() {
    setDiscardConfirmOpen(false);
    await cancelRebuild(true);
  }

  /* ── Rebuilding state ─── */
  if (isRunning) {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <RefreshCw className="h-4 w-4 text-primary animate-spin" aria-hidden="true" />
          <Label className="text-sm font-medium">{t("rebuildTitle")}</Label>
        </div>

        <p role="status" aria-busy="true" className="text-sm text-muted-foreground">
          {progressText}
        </p>

        {/* Progress bar */}
        <div
          role="progressbar"
          aria-label={progressText}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={percent}
          className="h-2 w-full rounded-full bg-muted overflow-hidden"
        >
          <div
            className="h-full rounded-full bg-primary transition-all duration-300"
            style={{ width: `${percent}%` }}
          />
        </div>

        <div className="flex gap-2">
          <Button
            variant="outline"
            onClick={handleCancelKeep}
            className="flex-1 cursor-pointer"
          >
            {t("rebuildCancelKeep")}
          </Button>
          <Button
            variant="destructive"
            onClick={() => setDiscardConfirmOpen(true)}
            className="flex-1 cursor-pointer"
          >
            {t("rebuildCancelDiscard")}
          </Button>
        </div>

        <AlertDialog open={discardConfirmOpen} onOpenChange={setDiscardConfirmOpen}>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>{t("rebuildDiscardConfirm")}</AlertDialogTitle>
              <AlertDialogDescription>{t("rebuildDiscardConfirmDesc")}</AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel className="cursor-pointer">{t("rebuildCancel")}</AlertDialogCancel>
              <AlertDialogAction onClick={handleCancelDiscard} className="cursor-pointer">
                {t("rebuildCancelDiscard")}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </div>
    );
  }

  /* ── Completed state ─── */
  if (activeJob?.status === "completed") {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <RefreshCw className="h-4 w-4 text-green-600 dark:text-green-400" aria-hidden="true" />
          <Label className="text-sm font-medium">{t("rebuildTitle")}</Label>
        </div>
        <p className="text-sm text-green-600 dark:text-green-400">
          {t("rebuildCompleted")}
        </p>
        <Button
          variant="outline"
          onClick={() => setActiveJob(null)}
          className="w-full cursor-pointer"
        >
          {t("rebuildStart")}
        </Button>
      </div>
    );
  }

  /* ── Failed state ─── */
  if (activeJob?.status === "failed") {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-destructive" aria-hidden="true" />
          <Label className="text-sm font-medium">{t("rebuildTitle")}</Label>
        </div>
        <MemoryRebuildInlineAlert
          title={t("rebuildFailed")}
          detail={activeJob.error}
        />
        <Button
          variant="outline"
          onClick={() => setActiveJob(null)}
          aria-label={t("rebuildStart")}
          title={t("rebuildStart")}
          className="w-full cursor-pointer"
        >
          {t("rebuildStart")}
        </Button>
      </div>
    );
  }

  /* ── Cancelled state ─── */
  if (activeJob?.status === "cancelled") {
    const wasDiscarded = !!activeJob.result?.discarded;
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <RefreshCw className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          <Label className="text-sm font-medium">{t("rebuildTitle")}</Label>
        </div>
        <p className="text-sm text-muted-foreground">
          {wasDiscarded ? t("rebuildDiscarded") : t("rebuildCancelled")}
        </p>
        <Button
          variant="outline"
          onClick={() => setActiveJob(null)}
          className="w-full cursor-pointer"
        >
          {t("rebuildStart")}
        </Button>
      </div>
    );
  }

  /* ── Idle state ─── */
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <RefreshCw className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        <Label className="text-sm font-medium">{t("rebuildTitle")}</Label>
      </div>

      {/* Estimate */}
      {estimate && (
        <div className="space-y-1">
          <p className="text-sm text-muted-foreground">
            {t("rebuildEstimate", {
              conversations: estimate.conversation_count,
              messages: estimate.message_count,
            })}
          </p>
          {(mode === "all" || mode === "table_fill") && estimate.table_fill_batches > 0 && (
            <p className="text-sm text-muted-foreground">
              {t("rebuildTableFillEstimate", {
                batches: estimate.table_fill_batches,
                contextDepth: estimate.context_depth,
                updateFrequency: estimate.update_frequency,
              })}
            </p>
          )}
        </div>
      )}

      {/* Mode selector */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">
          {t("rebuildMode")}
        </Label>
        <div role="group" aria-label={t("rebuildMode")} className="space-y-1.5">
          <button
            type="button"
            aria-pressed={mode === "vectors"}
            onClick={() => setMode("vectors")}
            className={cn(
              "flex items-center gap-2.5 w-full rounded-md border px-3 py-2.5 text-sm transition-colors text-left cursor-pointer",
              mode === "vectors"
                ? "border-primary bg-primary/5 text-foreground"
                : "border-border text-muted-foreground hover:border-muted-foreground/30",
            )}
          >
            <div
              aria-hidden="true"
              className={cn(
                "h-3.5 w-3.5 rounded-full border-2 shrink-0 flex items-center justify-center",
                mode === "vectors" ? "border-primary" : "border-muted-foreground/40",
              )}
            >
              {mode === "vectors" && (
                <div className="h-1.5 w-1.5 rounded-full bg-primary" />
              )}
            </div>
            {t("rebuildVectors")}
          </button>
          <button
            type="button"
            aria-pressed={mode === "table_fill"}
            onClick={() => setMode("table_fill")}
            className={cn(
              "flex items-center gap-2.5 w-full rounded-md border px-3 py-2.5 text-sm transition-colors text-left cursor-pointer",
              mode === "table_fill"
                ? "border-primary bg-primary/5 text-foreground"
                : "border-border text-muted-foreground hover:border-muted-foreground/30",
            )}
          >
            <div
              aria-hidden="true"
              className={cn(
                "h-3.5 w-3.5 rounded-full border-2 shrink-0 flex items-center justify-center",
                mode === "table_fill" ? "border-primary" : "border-muted-foreground/40",
              )}
            >
              {mode === "table_fill" && (
                <div className="h-1.5 w-1.5 rounded-full bg-primary" />
              )}
            </div>
            {t("rebuildTableFill")}
          </button>
          <button
            type="button"
            aria-pressed={mode === "all"}
            onClick={() => setMode("all")}
            className={cn(
              "flex items-center gap-2.5 w-full rounded-md border px-3 py-2.5 text-sm transition-colors text-left cursor-pointer",
              mode === "all"
                ? "border-primary bg-primary/5 text-foreground"
                : "border-border text-muted-foreground hover:border-muted-foreground/30",
            )}
          >
            <div
              aria-hidden="true"
              className={cn(
                "h-3.5 w-3.5 rounded-full border-2 shrink-0 flex items-center justify-center",
                mode === "all" ? "border-primary" : "border-muted-foreground/40",
              )}
            >
              {mode === "all" && (
                <div className="h-1.5 w-1.5 rounded-full bg-primary" />
              )}
            </div>
            {t("rebuildAll")}
          </button>
        </div>
      </div>

      {/* Start position selector */}
      {estimate && estimate.message_count > 0 && (
        <div className="space-y-2">
          <Label className="text-xs text-muted-foreground">
            {t("rebuildStartFromLabel")}
          </Label>
          <div className="flex items-center gap-2">
            <input
              aria-label={t("rebuildStartFromLabel")}
              type="number"
              min={1}
              max={estimate.message_count}
              value={startFrom === 0 ? 1 : startFrom + 1}
              onChange={(e) => {
                const val = parseInt(e.target.value, 10);
                if (isNaN(val) || val <= 1) {
                  setStartFrom(0);
                } else {
                  setStartFrom(Math.min(val - 1, estimate.message_count - 1));
                }
              }}
              className="w-20 rounded-md border border-border bg-background px-2.5 py-1.5 text-sm text-foreground"
            />
            <span className="text-xs text-muted-foreground">
              / {estimate.message_count} {t("rebuildMessageUnit")}
            </span>
          </div>
          {startFrom > 0 && (
            <p className="text-xs text-blue-600 dark:text-blue-400">
              {t("rebuildPartialHint", {
                skip: startFrom,
                process: estimate.message_count - startFrom,
              })}
            </p>
          )}
        </div>
      )}

      {/* Warning for "all" or "table_fill" mode (only in full rebuild, not incremental) */}
      {(mode === "all" || mode === "table_fill") && startFrom === 0 && (
        <div className="flex gap-2 rounded-md bg-yellow-500/10 px-3 py-2.5">
          <AlertTriangle className="h-4 w-4 shrink-0 text-yellow-600 dark:text-yellow-400 mt-0.5" />
          <div className="space-y-1 text-xs text-yellow-600 dark:text-yellow-400">
            <p>{t("rebuildWarningClear")}</p>
            <p>{t("rebuildWarningLLM")}</p>
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <MemoryRebuildInlineAlert title={t("rebuildFailed")} detail={error} />
      )}

      {/* Start button */}
      <Button
        onClick={handleStartClick}
        disabled={isRebuilding}
        className="w-full gap-1.5 cursor-pointer"
      >
        {isRebuilding && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
        <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
        {t("rebuildStart")}
      </Button>

      {/* Confirmation dialog */}
      <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("rebuildConfirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {startFrom > 0 ? t("rebuildConfirmDescPartial") : t("rebuildConfirmDesc")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel className="cursor-pointer">
              {t("rebuildCancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={handleConfirm}
              className="cursor-pointer"
            >
              {t("rebuildStart")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
