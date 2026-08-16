"use client";

import { useId, useRef, useState, type KeyboardEvent } from "react";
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

type RebuildMode = "vectors" | "table_fill" | "all";

const REBUILD_MODE_ORDER: readonly RebuildMode[] = ["vectors", "table_fill", "all"];

function resolveRebuildModeFromKey(currentMode: RebuildMode, key: string): RebuildMode | null {
  const currentIndex = REBUILD_MODE_ORDER.indexOf(currentMode);
  const lastIndex = REBUILD_MODE_ORDER.length - 1;

  switch (key) {
    case "ArrowRight":
    case "ArrowDown":
      return REBUILD_MODE_ORDER[(currentIndex + 1) % REBUILD_MODE_ORDER.length] ?? currentMode;
    case "ArrowLeft":
    case "ArrowUp":
      return REBUILD_MODE_ORDER[(currentIndex - 1 + REBUILD_MODE_ORDER.length) % REBUILD_MODE_ORDER.length] ?? currentMode;
    case "Home":
      return REBUILD_MODE_ORDER[0] ?? currentMode;
    case "End":
      return REBUILD_MODE_ORDER[lastIndex] ?? currentMode;
    default:
      return null;
  }
}

function capitalize(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function objectValue(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function numericValue(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

function completedTableFillOutcome(result: Record<string, unknown> | null) {
  const nestedTableFill = objectValue(result?.table_fill);
  const nestedVectors = objectValue(result?.vectors);
  const tableFill = nestedTableFill ?? result;
  const resultParts = nestedTableFill || nestedVectors
    ? [nestedTableFill, nestedVectors].filter(
        (part): part is Record<string, unknown> => part !== null,
      )
    : result
      ? [result]
      : [];
  return {
    hasPartialError:
      result?.status === "partial_error" ||
      result?.status === "cancelled" ||
      result?.cancelled === true ||
      resultParts.some(
        (part) =>
          part.status === "partial_error" ||
          part.status === "cancelled" ||
          part.cancelled === true ||
          part.error !== undefined ||
          objectValue(part.compression)?.error,
      ),
    applyErrors: numericValue(tableFill?.instructions_failed),
    embeddingErrors: numericValue(tableFill?.embedding_error_count),
    embeddingWarnings: numericValue(tableFill?.embedding_warning_count),
    compressionErrors: resultParts.filter(
      (part) => objectValue(part.compression)?.error,
    ).length,
  };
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

function MemoryRebuildInlineWarning({
  title,
  detail,
}: {
  title: string;
  detail: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="note"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="flex gap-2 rounded-md bg-yellow-500/10 px-3 py-2.5"
    >
      <AlertTriangle
        aria-hidden="true"
        className="h-4 w-4 shrink-0 text-yellow-600 dark:text-yellow-400 mt-0.5"
      />
      <div className="space-y-1 text-xs text-yellow-600 dark:text-yellow-400">
        <p id={titleId}>{title}</p>
        <p id={detailId}>{detail}</p>
      </div>
    </div>
  );
}

function MemoryRebuildStatus({
  text,
  busy = false,
  className,
}: {
  text: string;
  busy?: boolean;
  className?: string;
}) {
  return (
    <p
      role="status"
      aria-live="polite"
      aria-busy={busy ? "true" : undefined}
      aria-atomic="true"
      aria-label={text}
      className={className}
    >
      {text}
    </p>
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
    retryStatus,
    activeJob,
    setActiveJob,
    isRebuilding,
    isCancelling,
    error,
  } = useMemoryRebuild(characterId);

  const [mode, setMode] = useState<RebuildMode>("vectors");
  const [startFrom, setStartFrom] = useState(0);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [discardConfirmOpen, setDiscardConfirmOpen] = useState(false);
  const partialHintId = useId();
  const modeRefs = useRef<Record<RebuildMode, HTMLButtonElement | null>>({
    vectors: null,
    table_fill: null,
    all: null,
  });

  const isRunning = Boolean(
    activeJob &&
    (activeJob.status === "running" || activeJob.status === "pending"),
  );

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
  const runningStatusText = isCancelling ? t("rebuildCancelling") : progressText;
  const partialHintText =
    estimate && startFrom > 0
      ? t("rebuildPartialHint", {
          skip: startFrom,
          process: estimate.message_count - startFrom,
        })
      : null;

  function handleStartClick() {
    setConfirmOpen(true);
  }

  function handleModeKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    const nextMode = resolveRebuildModeFromKey(mode, event.key);
    if (!nextMode) {
      return;
    }

    event.preventDefault();
    setMode(nextMode);
    modeRefs.current[nextMode]?.focus();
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

        <MemoryRebuildStatus
          text={runningStatusText}
          busy
          className="text-sm text-muted-foreground"
        />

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

        {error && (
          <MemoryRebuildInlineAlert title={t("rebuildControlFailed")} detail={error} />
        )}

        {error && !isRebuilding && !isCancelling && (
          <Button
            variant="outline"
            onClick={retryStatus}
            className="w-full gap-1.5 cursor-pointer"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            {t("rebuildRetryStatus")}
          </Button>
        )}

        <div className="flex gap-2" aria-busy={isCancelling || undefined}>
          <Button
            variant="outline"
            onClick={handleCancelKeep}
            disabled={isCancelling}
            className="flex-1 cursor-pointer"
          >
            {t("rebuildCancelKeep")}
          </Button>
          <Button
            variant="destructive"
            onClick={() => setDiscardConfirmOpen(true)}
            disabled={isCancelling}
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
              <AlertDialogAction
                onClick={handleCancelDiscard}
                disabled={isCancelling}
                className="cursor-pointer"
              >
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
    const outcome = completedTableFillOutcome(activeJob.result);
    const hasErrors =
      outcome.hasPartialError ||
      outcome.applyErrors > 0 ||
      outcome.embeddingErrors > 0 ||
      outcome.compressionErrors > 0;
    const hasWarnings = outcome.embeddingWarnings > 0;
    const completedText = t("rebuildCompleted");
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          {hasErrors || hasWarnings ? (
            <AlertTriangle
              className={cn(
                "h-4 w-4",
                hasErrors
                  ? "text-destructive"
                  : "text-yellow-600 dark:text-yellow-400",
              )}
              aria-hidden="true"
            />
          ) : (
            <RefreshCw
              className="h-4 w-4 text-green-600 dark:text-green-400"
              aria-hidden="true"
            />
          )}
          <Label className="text-sm font-medium">{t("rebuildTitle")}</Label>
        </div>
        {hasErrors ? (
          <MemoryRebuildInlineAlert
            title={t("rebuildCompletedWithErrors")}
            detail={t("rebuildPartialErrorSummary", {
              applyErrors: outcome.applyErrors,
              embeddingErrors: outcome.embeddingErrors,
              compressionErrors: outcome.compressionErrors,
            })}
          />
        ) : hasWarnings ? (
          <MemoryRebuildInlineWarning
            title={t("rebuildCompletedWithWarnings")}
            detail={t("rebuildEmbeddingWarningSummary", {
              warnings: outcome.embeddingWarnings,
            })}
          />
        ) : (
          <MemoryRebuildStatus
            text={completedText}
            className="text-sm text-green-600 dark:text-green-400"
          />
        )}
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
    const cancelledText = wasDiscarded ? t("rebuildDiscarded") : t("rebuildCancelled");
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <RefreshCw className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          <Label className="text-sm font-medium">{t("rebuildTitle")}</Label>
        </div>
        <MemoryRebuildStatus
          text={cancelledText}
          className="text-sm text-muted-foreground"
        />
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
        <div role="radiogroup" aria-label={t("rebuildMode")} className="space-y-1.5">
          {REBUILD_MODE_ORDER.map((modeKey) => {
            const selected = mode === modeKey;
            const label =
              modeKey === "vectors"
                ? t("rebuildVectors")
                : modeKey === "table_fill"
                  ? t("rebuildTableFill")
                  : t("rebuildAll");

            return (
              <button
                key={modeKey}
                ref={(node) => {
                  modeRefs.current[modeKey] = node;
                }}
                type="button"
                role="radio"
                aria-checked={selected}
                tabIndex={selected ? 0 : -1}
                onClick={() => setMode(modeKey)}
                onKeyDown={handleModeKeyDown}
                className={cn(
                  "flex items-center gap-2.5 w-full rounded-md border px-3 py-2.5 text-sm transition-colors text-left cursor-pointer",
                  selected
                    ? "border-primary bg-primary/5 text-foreground"
                    : "border-border text-muted-foreground hover:border-muted-foreground/30",
                )}
              >
                <div
                  aria-hidden="true"
                  className={cn(
                    "h-3.5 w-3.5 rounded-full border-2 shrink-0 flex items-center justify-center",
                    selected ? "border-primary" : "border-muted-foreground/40",
                  )}
                >
                  {selected && (
                    <div className="h-1.5 w-1.5 rounded-full bg-primary" />
                  )}
                </div>
                {label}
              </button>
            );
          })}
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
              aria-describedby={partialHintText ? partialHintId : undefined}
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
          {partialHintText && (
            <p id={partialHintId} className="text-xs text-blue-600 dark:text-blue-400">
              {partialHintText}
            </p>
          )}
        </div>
      )}

      {/* Warning for "all" or "table_fill" mode (only in full rebuild, not incremental) */}
      {(mode === "all" || mode === "table_fill") && startFrom === 0 && (
        <MemoryRebuildInlineWarning
          title={t("rebuildWarningClear")}
          detail={t("rebuildWarningLLM")}
        />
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
