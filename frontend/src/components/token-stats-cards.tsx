"use client";

import { useLocale, useTranslations } from "next-intl";
import { Card, CardContent } from "@/components/ui/card";
import type { TokenUsageSummary } from "@/hooks/use-token-usage";

interface Props {
  summary: TokenUsageSummary[];
}

export function TokenStatsCards({ summary }: Props) {
  const t = useTranslations("settings.tokenDetail.stats");
  const locale = useLocale();

  const totals = summary.reduce(
    (acc, r) => ({
      prompt: acc.prompt + r.prompt_tokens,
      completion: acc.completion + r.completion_tokens,
      total: acc.total + r.total_tokens,
      cost: acc.cost + r.estimated_cost,
    }),
    { prompt: 0, completion: 0, total: 0, cost: 0 }
  );

  function formatNumber(n: number): { display: string; exact: string } {
    const exact = n.toLocaleString(locale);
    if (n >= 1_000_000) return { display: `${(n / 1_000_000).toFixed(1)}M`, exact };
    if (n >= 1_000) return { display: `${(n / 1_000).toFixed(1)}k`, exact };
    return { display: exact, exact };
  }

  const cards = [
    { label: t("totalTokens"), ...formatNumber(totals.total) },
    { label: t("totalCost"), display: `$${totals.cost.toFixed(4)}`, exact: `$${totals.cost.toFixed(6)}` },
    { label: t("promptTokens"), ...formatNumber(totals.prompt) },
    { label: t("completionTokens"), ...formatNumber(totals.completion) },
  ];

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
      {cards.map((card) => (
        <Card key={card.label}>
          <CardContent className="p-4">
            <p className="text-xs text-muted-foreground">{card.label}</p>
            <p className="text-xl font-bold mt-1 font-mono" title={card.exact}>
              {card.display}
            </p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
