"use client";

import { useState } from "react";
import { Coins } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

interface TokenDisplayProps {
  provider?: string;
  model?: string;
  tokens?: number;
  className?: string;
}

export function TokenDisplay({ provider, model, tokens, className }: TokenDisplayProps) {
  const [expanded, setExpanded] = useState(false);

  if (!provider && !model) return null;

  return (
    <div className={cn("inline-flex items-center gap-1.5 text-xs text-muted-foreground", className)}>
      <Button
        variant="ghost"
        size="icon-xs"
        onClick={() => setExpanded(!expanded)}
        className="h-6 w-6 rounded-full border border-transparent bg-transparent text-muted-foreground/70 shadow-none hover:bg-paper-muted/10 hover:text-foreground"
      >
        <Coins className="h-3 w-3" />
      </Button>
      {expanded && (
        <span className="annotation-chip-ink animate-in fade-in slide-in-from-left-2 rounded-full px-2.5 py-1 text-[11px] duration-200">
          {provider}/{model}
          {tokens != null && tokens > 0 && <span className="ml-1 font-mono">{tokens.toLocaleString()} tokens</span>}
        </span>
      )}
    </div>
  );
}
