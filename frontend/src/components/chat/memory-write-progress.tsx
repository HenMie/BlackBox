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
} from "lucide-react";
import { MOTION_DURATION } from "@/components/motion";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { useState, useEffect } from "react";
import { useWritebackStatus } from "@/hooks/use-writeback-status";

const WRITE_STEP_ICONS: Record<string, React.ReactNode> = {
  chunking: <Scissors className="h-3.5 w-3.5" />,
  embedding: <Zap className="h-3.5 w-3.5" />,
  storing: <Database className="h-3.5 w-3.5" />,
  compressing: <Minimize2 className="h-3.5 w-3.5" />,
  auto_filling: <Table className="h-3.5 w-3.5" />,
  summarizing: <FileText className="h-3.5 w-3.5" />,
  done: <Check className="h-3.5 w-3.5" />,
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

function StatusIcon({ status }: { status: string }) {
  switch (status) {
    case "running":
      return <Loader2 className="h-3 w-3 animate-spin text-primary" />;
    case "completed":
      return <Check className="h-3 w-3 text-emerald-400" />;
    case "skipped":
      return <SkipForward className="h-3 w-3 text-muted-foreground/50" />;
    case "error":
      return <AlertCircle className="h-3 w-3 text-destructive" />;
    default:
      return null;
  }
}

interface MemoryWriteProgressProps {
  messageId: string | null;
  enabled: boolean;
}

export function MemoryWriteProgress({ messageId, enabled }: MemoryWriteProgressProps) {
  const t = useTranslations("chat");
  const { steps, isDone, hasError } = useWritebackStatus({
    messageId,
    enabled,
  });
  const [isOpen, setIsOpen] = useState(true);

  useEffect(() => {
    if (isDone) {
      const timer = setTimeout(() => setIsOpen(false), 3000);
      return () => clearTimeout(timer);
    }
  }, [isDone]);

  if (!enabled && steps.length === 0) return null;
  if (steps.length === 0 && enabled) {
    return (
      <motion.div
        initial={{ opacity: 0, height: 0 }}
        animate={{ opacity: 1, height: "auto" }}
        exit={{ opacity: 0, height: 0 }}
        transition={{ duration: MOTION_DURATION.normal }}
        className="flex items-center gap-2 rounded-lg border border-paper-border/22 bg-paper-muted/36 px-3 py-1.5 text-xs"
      >
        {hasError ? (
          <>
            <AlertCircle className="h-3 w-3 text-destructive" />
            <span className="text-muted-foreground">{t("writeConnectionError")}</span>
          </>
        ) : (
          <>
            <Clock className="h-3 w-3 text-muted-foreground" />
            <span className="text-muted-foreground">{t("writeEnqueued")}</span>
          </>
        )}
      </motion.div>
    );
  }

  const visibleSteps = steps.filter((s) => s.step !== "done");

  return (
    <motion.div
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.2 }}
      className="w-full"
    >
      <Collapsible open={isOpen} onOpenChange={setIsOpen}>
        <CollapsibleTrigger className="flex w-full items-center gap-2 rounded-lg border border-paper-border/24 bg-paper-muted/44 px-3 py-1.5 text-xs transition-colors hover:bg-paper-muted/64">
          <PenTool className="h-3.5 w-3.5 text-blue-400" />
          <span className="text-muted-foreground font-medium">
            {isDone ? t("writeComplete") : t("writeInProgress")}
          </span>
          {!isDone && <Loader2 className="h-3 w-3 animate-spin text-primary ml-auto" />}
          {isDone && (
            <span className="ml-auto text-[10px] text-muted-foreground/60">
              {visibleSteps.filter((s) => s.status === "completed").length}/{visibleSteps.length}
            </span>
          )}
        </CollapsibleTrigger>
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
                    {WRITE_STEP_ICONS[step.step] ?? <FileText className="h-3.5 w-3.5" />}
                  </span>
                  <span className={`text-xs flex-1 ${step.status === "skipped" ? "text-muted-foreground/40 line-through" : "text-muted-foreground"}`}>
                    {t(WRITE_STEP_KEYS[step.step] ?? step.step)}
                  </span>
                  <StatusIcon status={step.status} />
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </motion.div>
  );
}
