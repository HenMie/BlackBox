"use client";

import { useState, useEffect } from "react";
import { useTranslations } from "next-intl";
import { motion } from "framer-motion";
import { Brain, ChevronDown } from "lucide-react";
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
  const [isOpen, setIsOpen] = useState(!!isStreaming);

  useEffect(() => {
    if (isStreaming) {
      setIsOpen(true);
    }
  }, [isStreaming]);

  useEffect(() => {
    if (!isStreaming && thinking) {
      const timer = setTimeout(() => setIsOpen(false), 1500);
      return () => clearTimeout(timer);
    }
  }, [isStreaming, thinking]);

  if (!thinking) return null;

  return (
    <motion.div
      initial={{ opacity: 0, height: 0 }}
      animate={{ opacity: 1, height: "auto" }}
      exit={{ opacity: 0, height: 0 }}
      transition={{ duration: 0.2 }}
      className="mb-1.5"
    >
      <Collapsible open={isOpen} onOpenChange={setIsOpen}>
        <CollapsibleTrigger className="flex items-center gap-1.5 px-2.5 py-1 text-xs rounded-md bg-primary/5 border border-primary/10 hover:bg-primary/10 transition-colors">
          <Brain className="h-3.5 w-3.5 text-primary/60" />
          <span className="text-primary/70 font-medium">
            {isStreaming ? t("thinkingInProgress") : t("thinkingProcess")}
          </span>
          <ChevronDown
            className={`h-3 w-3 text-primary/40 transition-transform ml-1 ${isOpen ? "rotate-180" : ""}`}
          />
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="mt-1 px-3 py-2 rounded-md bg-muted/20 border-l-2 border-primary/30 text-xs leading-relaxed text-muted-foreground whitespace-pre-wrap max-h-60 overflow-y-auto">
            <MarkdownRenderer content={thinking} isStreaming={isStreaming} />
          </div>
        </CollapsibleContent>
      </Collapsible>
    </motion.div>
  );
}
