"use client";

import { useLocale, useTranslations } from "next-intl";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { TokenUsageSummary } from "@/hooks/use-token-usage";
import { sumTokenUsageBreakdowns } from "@/lib/token-usage-breakdown";
import { TokenUsageBreakdownSummary } from "@/components/token-usage-breakdown-summary";

interface Props {
  summary: TokenUsageSummary[];
  loading: boolean;
  error: string | null;
}

function formatNumber(
  value: number,
  locale: string,
): { display: string; exact: string } {
  const exact = value.toLocaleString(locale);
  if (value >= 1_000_000) {
    return { display: `${(value / 1_000_000).toFixed(1)}M`, exact };
  }
  if (value >= 1_000) {
    return { display: `${(value / 1_000).toFixed(1)}k`, exact };
  }
  return { display: exact, exact };
}

export function TokenStatsCards({ summary, loading, error }: Props) {
  const t = useTranslations("settings.tokenDetail.stats");
  const tBreakdown = useTranslations("settings.tokenDetail.breakdown");
  const locale = useLocale();
  const totals = sumTokenUsageBreakdowns(summary);
  const unavailable = Boolean(error) && summary.length === 0;

  if (loading && summary.length === 0) {
    return (
      <div className="space-y-3" aria-busy="true">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {Array.from({ length: 4 }, (_, index) => (
            <Card key={index}>
              <CardContent className="space-y-2 p-4">
                <Skeleton className="h-3 w-20" />
                <Skeleton className="h-7 w-24" />
              </CardContent>
            </Card>
          ))}
        </div>
        <Skeleton className="h-3 w-28" />
        <Skeleton className="h-9 w-full" />
      </div>
    );
  }

  const cards = [
    { label: t("totalTokens"), ...formatNumber(totals.total, locale) },
    {
      label: t("totalCost"),
      display: `$${totals.cost.toFixed(4)}`,
      exact: `$${totals.cost.toFixed(6)}`,
    },
    { label: t("promptTokens"), ...formatNumber(totals.prompt, locale) },
    {
      label: t("completionTokens"),
      ...formatNumber(totals.completion, locale),
    },
  ];

  const displayedCards = unavailable
    ? cards.map((card) => ({
        ...card,
        display: "--",
        exact: t("unavailable"),
      }))
    : cards;

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {displayedCards.map((card) => (
          <Card key={card.label}>
            <CardContent className="p-4">
              <p className="text-xs text-muted-foreground">{card.label}</p>
              <p className="mt-1 font-mono text-xl font-bold" title={card.exact}>
                {card.display}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>
      {!unavailable ? (
        <div className="space-y-2">
          <p className="text-xs font-medium text-muted-foreground">
            {tBreakdown("title")}
          </p>
          <TokenUsageBreakdownSummary breakdown={totals} />
        </div>
      ) : null}
    </div>
  );
}
