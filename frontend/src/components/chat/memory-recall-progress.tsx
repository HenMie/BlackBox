"use client";

import { useTranslations } from "next-intl";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search,
  Zap,
  Database,
  Target,
  FileText,
  ArrowUpDown,
  Check,
  Loader2,
  SkipForward,
  AlertCircle,
} from "lucide-react";
import { MOTION_DURATION } from "@/components/motion";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { useState, useEffect } from "react";
import type { MemoryRecallStep } from "@/stores/chat-store";

const STEP_ICONS: Record<string, React.ReactNode> = {
  query_rewrite: <Search className="h-3.5 w-3.5" aria-hidden="true" />,
  embedding: <Zap className="h-3.5 w-3.5" aria-hidden="true" />,
  structured_retrieval: <Database className="h-3.5 w-3.5" aria-hidden="true" />,
  vector_retrieval: <Target className="h-3.5 w-3.5" aria-hidden="true" />,
  structured_rerank: <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />,
  chat_rerank: <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />,
  chunk_context: <FileText className="h-3.5 w-3.5" aria-hidden="true" />,
  recent_summary: <FileText className="h-3.5 w-3.5" aria-hidden="true" />,
  done: <Check className="h-3.5 w-3.5" aria-hidden="true" />,
};

const STEP_KEYS: Record<string, string> = {
  query_rewrite: "recallStepQueryRewrite",
  embedding: "recallStepEmbedding",
  structured_retrieval: "recallStepStructuredRetrieval",
  vector_retrieval: "recallStepVectorRetrieval",
  structured_rerank: "recallStepStructuredRerank",
  chat_rerank: "recallStepChatRerank",
  chunk_context: "recallStepChunkContext",
  recent_summary: "recallStepRecentSummary",
  done: "recallStepDone",
};

function resolveRecallStatusLabel(status: string, t: ReturnType<typeof useTranslations>) {
  switch (status) {
    case "running":
      return t("recallStepRunning");
    case "completed":
      return t("recallStepCompleted");
    case "skipped":
      return t("recallStepSkipped");
    case "error":
      return t("recallStepError");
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

interface MemoryRecallProgressProps {
  steps: MemoryRecallStep[];
  isComplete: boolean;
}

export function MemoryRecallProgress({ steps, isComplete }: MemoryRecallProgressProps) {
  const t = useTranslations("chat");
  const [isOpen, setIsOpen] = useState(true);

  useEffect(() => {
    if (isComplete) {
      const timer = setTimeout(() => setIsOpen(false), 3000);
      return () => clearTimeout(timer);
    }
  }, [isComplete]);

  if (steps.length === 0) return null;

  const visibleSteps = steps.filter((s) => s.step !== "done");
  const hasError = visibleSteps.some((s) => s.status === "error");
  const progressLabel = isComplete ? t("recallComplete") : t("recallInProgress");

  return (
    <motion.div
      role={hasError ? "alert" : "status"}
      aria-live={hasError ? "assertive" : "polite"}
      aria-busy={!isComplete}
      aria-label={progressLabel}
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: MOTION_DURATION.normal }}
      className="mb-1.5 w-full"
    >
      <Collapsible open={isOpen} onOpenChange={setIsOpen}>
        <CollapsibleTrigger
          aria-label={progressLabel}
          title={progressLabel}
          className="annotation-chip inline-flex items-center gap-2 rounded-full px-2.5 py-0.5 text-[11px] text-muted-foreground transition-colors hover:bg-paper-muted/55"
        >
          <Database className="h-3.5 w-3.5 text-primary/45" aria-hidden="true" />
          <span className="font-medium">
            {progressLabel}
          </span>
          {!isComplete && <Loader2 className="h-3 w-3 animate-spin text-primary ml-auto" aria-hidden="true" />}
          {isComplete && (
            <span className="ml-auto text-[10px] text-muted-foreground/60">
              {visibleSteps.filter((s) => s.status === "completed").length}/{visibleSteps.length}
            </span>
          )}
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="mt-1.5 ml-1 max-w-[50ch] space-y-1.5 border-l border-paper-border/34 pl-2.5">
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
                    {STEP_ICONS[step.step] ?? <FileText className="h-3.5 w-3.5" aria-hidden="true" />}
                  </span>
                  <span className={`flex-1 text-[11px] ${step.status === "skipped" ? "text-muted-foreground/40 line-through" : "text-muted-foreground"}`}>
                    {t(STEP_KEYS[step.step] ?? step.step)}
                  </span>
                  <StatusIcon status={step.status} label={resolveRecallStatusLabel(step.status, t)} />
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </motion.div>
  );
}
