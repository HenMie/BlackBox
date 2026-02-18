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
} from "lucide-react";
import { useWritebackStatus } from "@/hooks/use-writeback-status";

const WRITE_STEP_ICONS: Record<string, React.ReactNode> = {
  chunking: <Scissors className="h-3 w-3" />,
  embedding: <Zap className="h-3 w-3" />,
  storing: <Database className="h-3 w-3" />,
  compressing: <Minimize2 className="h-3 w-3" />,
  auto_filling: <Table className="h-3 w-3" />,
  summarizing: <FileText className="h-3 w-3" />,
  done: <Check className="h-3 w-3" />,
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

interface MemoryWriteProgressProps {
  messageId: string | null;
  enabled: boolean;
}

export function MemoryWriteProgress({ messageId, enabled }: MemoryWriteProgressProps) {
  const t = useTranslations("chat");
  const { currentStep, isDone, isTimeout } = useWritebackStatus({
    messageId,
    enabled,
  });

  if (!enabled && !currentStep) return null;

  return (
    <AnimatePresence>
      {(currentStep || enabled) && !isDone && (
        <motion.div
          initial={{ opacity: 0, height: 0 }}
          animate={{ opacity: 1, height: "auto" }}
          exit={{ opacity: 0, height: 0 }}
          transition={{ duration: 0.2 }}
          className="flex items-center gap-2 px-3 py-1.5 text-xs rounded-lg bg-muted/30 border border-border/20"
        >
          {isTimeout ? (
            <>
              <Clock className="h-3 w-3 text-amber-400" />
              <span className="text-muted-foreground">{t("writeTimeout")}</span>
            </>
          ) : (
            <>
              <Loader2 className="h-3 w-3 animate-spin text-primary" />
              <span className="text-muted-foreground">{t("writeInProgress")}</span>
              {currentStep && (
                <span className="flex items-center gap-1 text-muted-foreground/70">
                  {WRITE_STEP_ICONS[currentStep.step]}
                  {t(WRITE_STEP_KEYS[currentStep.step] ?? currentStep.step)}
                </span>
              )}
            </>
          )}
        </motion.div>
      )}
      {isDone && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.3, delay: 0.2 }}
          className="flex items-center gap-2 px-3 py-1.5 text-xs rounded-lg bg-emerald-500/5 border border-emerald-500/10"
        >
          <Check className="h-3 w-3 text-emerald-400" />
          <span className="text-emerald-400/80">{t("writeComplete")}</span>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
