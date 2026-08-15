"use client";

import { useTranslations } from "next-intl";
import { motion, AnimatePresence } from "framer-motion";
import {
  Loader2,
  Check,
  Scissors,
  Zap,
  Database,
  Minimize2,
  Table,
  FileText,
  Clock,
  AlertCircle,
  SkipForward,
  PenTool,
  RefreshCw,
} from "lucide-react";
import { MOTION_DURATION } from "@/components/motion";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { useState, useEffect } from "react";
import { useWritebackStatus } from "@/hooks/use-writeback-status";
import { Button } from "@/components/ui/button";

const WRITE_STEP_ICONS: Record<string, React.ReactNode> = {
  chunking: <Scissors className="h-3.5 w-3.5" aria-hidden="true" />,
  embedding: <Zap className="h-3.5 w-3.5" aria-hidden="true" />,
  storing: <Database className="h-3.5 w-3.5" aria-hidden="true" />,
  compressing: <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" />,
  auto_filling: <Table className="h-3.5 w-3.5" aria-hidden="true" />,
  summarizing: <FileText className="h-3.5 w-3.5" aria-hidden="true" />,
  done: <Check className="h-3.5 w-3.5" aria-hidden="true" />,
};

const WRITE_STEP_KEYS: Record<string, string> = {
  chunking: "writeStepChunking",
  embedding: "writeStepEmbedding",
  storing: "writeStepStoring",
  compressing: "writeStepCompressing",
  auto_filling: "writeStepAutoFilling",
  summarizing: "writeStepSummarizing",
  done: "writeStepDone",
};

function resolveWriteStatusLabel(status: string, t: ReturnType<typeof useTranslations>) {
  switch (status) {
    case "running":
      return t("writeStepRunning");
    case "completed":
      return t("writeStepCompleted");
    case "skipped":
      return t("writeStepSkipped");
    case "error":
      return t("writeStepError");
    default:
      return status;
  }
}

function StatusIcon({ status, label }: { status: string; label: string }) {
  let icon: React.ReactNode = null;
  switch (status) {
    case "running":
      icon = <Loader2 className="h-3 w-3 animate-spin text-primary" aria-hidden="true" />;
      break;
    case "completed":
      icon = <Check className="h-3 w-3 text-emerald-400" aria-hidden="true" />;
      break;
    case "skipped":
      icon = <SkipForward className="h-3 w-3 text-muted-foreground/50" aria-hidden="true" />;
      break;
    case "error":
      icon = <AlertCircle className="h-3 w-3 text-destructive" aria-hidden="true" />;
      break;
    default:
      return null;
  }
  return (
    <span className="inline-flex items-center" title={label}>
      {icon}
      <span className="sr-only">{label}</span>
    </span>
  );
}

interface MemoryWriteProgressProps {
  messageId: string | null;
  enabled: boolean;
}

export function MemoryWriteProgress({ messageId, enabled }: MemoryWriteProgressProps) {
  const t = useTranslations("chat");
  const { steps, isDone, hasError, connectionError, timedOut, retry } = useWritebackStatus({
    messageId,
    enabled,
  });
  const [isOpen, setIsOpen] = useState(true);

  useEffect(() => {
    if (isDone && !hasError) {
      const timer = setTimeout(() => setIsOpen(false), 3000);
      return () => clearTimeout(timer);
    }
  }, [hasError, isDone]);

  if (!enabled && steps.length === 0) return null;
  if (steps.length === 0 && enabled) {
    const idleStatusLabel = connectionError
      ? t("writeConnectionError")
      : timedOut
        ? t("writeTimeout")
        : t("writeEnqueued");
    const idleBusy = !connectionError && !timedOut;

    return (
      <motion.div
        role={connectionError ? "alert" : "status"}
        aria-live={connectionError ? "assertive" : "polite"}
        aria-busy={idleBusy}
        aria-label={idleStatusLabel}
        initial={{ opacity: 0, height: 0 }}
        animate={{ opacity: 1, height: "auto" }}
        exit={{ opacity: 0, height: 0 }}
        transition={{ duration: MOTION_DURATION.normal }}
        className="flex items-center gap-2 rounded-lg border border-paper-border/22 bg-paper-muted/36 px-3 py-1.5 text-xs"
      >
        {connectionError ? (
          <>
            <AlertCircle className="h-3 w-3 text-destructive" aria-hidden="true" />
            <span className="text-muted-foreground">{idleStatusLabel}</span>
          </>
        ) : (
          <>
            <Clock className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
            <span className="text-muted-foreground">{idleStatusLabel}</span>
          </>
        )}
        {(connectionError || timedOut) && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={retry}
            aria-label={t("writeRetryStatus")}
            title={t("writeRetryStatus")}
            className="ml-auto h-6 w-6 shrink-0"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
        )}
      </motion.div>
    );
  }

  const visibleSteps = steps.filter((s) => s.step !== "done");
  const progressLabel = connectionError
    ? t("writeConnectionError")
    : timedOut
      ? t("writeTimeout")
      : isDone
        ? hasError
          ? t("writeCompletedWithErrors")
          : t("writeComplete")
        : t("writeInProgress");
  const isBusy = !isDone && !connectionError && !timedOut;
  const isAlert = connectionError || hasError;

  return (
    <motion.div
      role={isAlert ? "alert" : "status"}
      aria-live={isAlert ? "assertive" : "polite"}
      aria-busy={isBusy}
      aria-label={progressLabel}
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.2 }}
      className="w-full"
    >
      <Collapsible open={isOpen} onOpenChange={setIsOpen}>
        <div className="flex items-center gap-1.5">
          <CollapsibleTrigger
            aria-label={progressLabel}
            title={progressLabel}
            className="flex min-w-0 flex-1 items-center gap-2 rounded-lg border border-paper-border/24 bg-paper-muted/44 px-3 py-1.5 text-xs transition-colors hover:bg-paper-muted/64"
          >
            {connectionError || (isDone && hasError) ? (
              <AlertCircle className="h-3.5 w-3.5 text-destructive" aria-hidden="true" />
            ) : timedOut ? (
              <Clock className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
            ) : (
              <PenTool className="h-3.5 w-3.5 text-blue-400" aria-hidden="true" />
            )}
            <span className={connectionError || (hasError && isDone) ? "font-medium text-destructive" : "font-medium text-muted-foreground"}>
              {progressLabel}
            </span>
            {isBusy && <Loader2 className="h-3 w-3 animate-spin text-primary ml-auto" aria-hidden="true" />}
            {isDone && (
              <span className="ml-auto text-[10px] text-muted-foreground/60">
                {visibleSteps.filter((s) => s.status === "completed").length}/{visibleSteps.length}
              </span>
            )}
          </CollapsibleTrigger>
          {(connectionError || timedOut) && (
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={retry}
              aria-label={t("writeRetryStatus")}
              title={t("writeRetryStatus")}
              className="h-7 w-7 shrink-0"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          )}
        </div>
        <CollapsibleContent>
          <div className="mt-1.5 space-y-1 rounded-lg border border-paper-border/20 bg-paper-muted/26 px-3 py-2">
            <AnimatePresence mode="popLayout">
              {visibleSteps.map((step, i) => (
                <motion.div
                  key={step.step}
                  initial={{ opacity: 0, x: -12 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: MOTION_DURATION.fast, delay: i * MOTION_DURATION.stagger }}
                  className="flex items-center gap-2 py-0.5"
                >
                  <span className="text-muted-foreground/60">
                    {WRITE_STEP_ICONS[step.step] ?? <FileText className="h-3.5 w-3.5" aria-hidden="true" />}
                  </span>
                  <span className={`text-xs flex-1 ${step.status === "skipped" ? "text-muted-foreground/40 line-through" : "text-muted-foreground"}`}>
                    {t(WRITE_STEP_KEYS[step.step] ?? step.step)}
                  </span>
                  <StatusIcon status={step.status} label={resolveWriteStatusLabel(step.status, t)} />
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </motion.div>
  );
}
