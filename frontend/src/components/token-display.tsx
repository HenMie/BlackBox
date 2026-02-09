"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp, Coins } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

interface TokenDisplayProps {
  provider?: string;
  model?: string;
  tokens?: number;
  className?: string;
}

/**
 * Compact token usage indicator for the chat page.
 * Shows provider/model and token count; toggleable visibility.
 */
export function TokenDisplay({ provider, model, tokens, className }: TokenDisplayProps) {
  const [expanded, setExpanded] = useState(false);

  if (!provider && !model) return null;

  return (
    <div className={cn("flex items-center gap-1 text-xs text-muted-foreground", className)}>
      <Button
        variant="ghost"
        size="icon-xs"
        onClick={() => setExpanded(!expanded)}
        className="h-5 w-5"
      >
        <Coins className="h-3 w-3" />
      </Button>
      {expanded && (
        <span className="animate-in fade-in slide-in-from-left-2 duration-200">
          {provider}/{model}
          {tokens != null && tokens > 0 && (
            <span className="ml-1 font-mono">~{tokens.toLocaleString()} tokens</span>
          )}
        </span>
      )}
    </div>
  );
}
