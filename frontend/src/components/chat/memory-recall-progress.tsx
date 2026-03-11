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
  query_rewrite: <Search className="h-3.5 w-3.5" />,
  embedding: <Zap className="h-3.5 w-3.5" />,
  structured_retrieval: <Database className="h-3.5 w-3.5" />,
  vector_retrieval: <Target className="h-3.5 w-3.5" />,
  structured_rerank: <ArrowUpDown className="h-3.5 w-3.5" />,
  chat_rerank: <ArrowUpDown className="h-3.5 w-3.5" />,
  chunk_context: <FileText className="h-3.5 w-3.5" />,
  recent_summary: <FileText className="h-3.5 w-3.5" />,
  done: <Check className="h-3.5 w-3.5" />,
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

  return (
    <motion.div
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: MOTION_DURATION.normal }}
      className="mx-auto w-full max-w-2xl mb-2"
    >
      <Collapsible open={isOpen} onOpenChange={setIsOpen}>
        <CollapsibleTrigger className="flex items-center gap-2 px-3 py-1.5 text-xs rounded-lg bg-muted/40 border border-border/30 hover:bg-muted/60 transition-colors w-full">
          <Database className="h-3.5 w-3.5 text-purple-400" />
          <span className="text-muted-foreground font-medium">
            {isComplete ? t("recallComplete") : t("recallInProgress")}
          </span>
          {!isComplete && <Loader2 className="h-3 w-3 animate-spin text-primary ml-auto" />}
          {isComplete && (
            <span className="ml-auto text-[10px] text-muted-foreground/60">
              {visibleSteps.filter((s) => s.status === "completed").length}/{visibleSteps.length}
            </span>
          )}
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="mt-1.5 px-3 py-2 rounded-lg bg-muted/20 border border-border/20 space-y-1">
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
                    {STEP_ICONS[step.step] ?? <FileText className="h-3.5 w-3.5" />}
                  </span>
                  <span className={`text-xs flex-1 ${step.status === "skipped" ? "text-muted-foreground/40 line-through" : "text-muted-foreground"}`}>
                    {t(STEP_KEYS[step.step] ?? step.step)}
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
