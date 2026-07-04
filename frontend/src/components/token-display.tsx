"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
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
  const t = useTranslations("chat");
  const [expanded, setExpanded] = useState(false);
  const actionLabel = expanded ? t("hideTokenDetails") : t("showTokenDetails");

  if (!provider && !model) return null;

  return (
    <div className={cn("inline-flex items-center gap-1.5 text-xs text-muted-foreground", className)}>
      <Button
        type="button"
        variant="ghost"
        size="icon-xs"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
        aria-label={actionLabel}
        title={actionLabel}
        className="h-5 w-5 rounded-full border border-white/6 bg-background/22 text-muted-foreground/58 shadow-none backdrop-blur-sm hover:bg-background/38 hover:text-foreground/76"
      >
        <Coins className="h-3 w-3" aria-hidden="true" />
      </Button>
      {expanded && (
        <span className="animate-in slide-in-from-left-2 rounded-full border border-white/8 bg-background/48 px-2 py-0.5 text-[10px] text-foreground/72 backdrop-blur-sm duration-200">
          {provider}/{model}
          {tokens != null && tokens > 0 && <span className="ml-1 font-mono">{tokens.toLocaleString()} tokens</span>}
        </span>
      )}
    </div>
  );
}
