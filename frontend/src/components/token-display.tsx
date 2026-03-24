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
        className="h-6 w-6 rounded-full border border-white/6 bg-background/38 text-muted-foreground/70 shadow-none backdrop-blur-sm hover:bg-background/54 hover:text-foreground"
      >
        <Coins className="h-3 w-3" />
      </Button>
      {expanded && (
        <span className="animate-in slide-in-from-left-2 rounded-full border border-white/8 bg-background/60 px-2.5 py-1 text-[11px] text-foreground/78 backdrop-blur-sm duration-200">
          {provider}/{model}
          {tokens != null && tokens > 0 && <span className="ml-1 font-mono">{tokens.toLocaleString()} tokens</span>}
        </span>
      )}
    </div>
  );
}
