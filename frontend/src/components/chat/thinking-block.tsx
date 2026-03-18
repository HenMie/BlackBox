"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { motion } from "framer-motion";
import { Brain, ChevronDown } from "lucide-react";
import { MOTION_DURATION } from "@/components/motion";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { MarkdownRenderer } from "@/components/chat/markdown-renderer";

interface ThinkingBlockProps {
  thinking: string;
  isStreaming?: boolean;
}

export function ThinkingBlock({ thinking, isStreaming }: ThinkingBlockProps) {
  const t = useTranslations("chat");
  const [manualOpen, setManualOpen] = useState(false);
  const isOpen = Boolean(isStreaming) || manualOpen;

  if (!thinking) return null;

  return (
    <motion.div
      initial={{ opacity: 0, height: 0 }}
      animate={{ opacity: 1, height: "auto" }}
      exit={{ opacity: 0, height: 0 }}
      transition={{ duration: MOTION_DURATION.normal }}
      className="mb-1.5 w-full"
    >
      <Collapsible open={isOpen} onOpenChange={setManualOpen}>
        <CollapsibleTrigger className="annotation-chip inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] transition-colors hover:bg-paper-muted/55">
          <Brain className="h-3.5 w-3.5 text-primary/45" />
          <span className="font-medium tracking-[0.02em] text-muted-foreground">
            {isStreaming ? t("thinkingInProgress") : t("thinkingProcess")}
          </span>
          <ChevronDown
            className={`ml-1 h-3 w-3 text-muted-foreground/50 transition-transform ${isOpen ? "rotate-180" : ""}`}
          />
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="editorial-serif mt-1.5 ml-1 max-h-60 max-w-[58ch] overflow-y-auto whitespace-pre-wrap border-l border-paper-border/38 pl-3 text-xs leading-relaxed text-muted-foreground">
            <MarkdownRenderer content={thinking} isStreaming={isStreaming} />
          </div>
        </CollapsibleContent>
      </Collapsible>
    </motion.div>
  );
}
