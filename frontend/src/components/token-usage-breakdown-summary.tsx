"use client";

import { useLocale, useTranslations } from "next-intl";
import type { TokenUsageBreakdown } from "@/lib/token-usage-breakdown";
import { cn } from "@/lib/utils";

interface TokenUsageBreakdownSummaryProps {
  breakdown: TokenUsageBreakdown;
  className?: string;
}

function formatCount(value: number, locale: string) {
  return value.toLocaleString(locale);
}

export function TokenUsageBreakdownSummary({
  breakdown,
  className,
}: TokenUsageBreakdownSummaryProps) {
  const t = useTranslations("settings.tokenDetail.breakdown");
  const locale = useLocale();

  const items = [
    { key: "regularInput", value: breakdown.regularInput },
    { key: "cacheWrite", value: breakdown.cacheWrite },
    { key: "cacheRead", value: breakdown.cacheRead },
  ] as const;

  return (
    <div className={cn("grid gap-2 sm:grid-cols-3", className)}>
      {items.map((item) => (
        <div
          key={item.key}
          className="rounded-md border border-border/60 bg-background/40 px-3 py-2"
        >
          <p className="text-[11px] text-muted-foreground">{t(item.key)}</p>
          <p className="mt-1 font-mono text-sm font-medium">
            {formatCount(item.value, locale)}
          </p>
        </div>
      ))}
    </div>
  );
}
