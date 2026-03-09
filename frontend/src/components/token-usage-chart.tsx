"use client";

import { useEffect, useMemo } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTokenSummary } from "@/hooks/use-token-usage";

/**
 * Token usage history chart for the settings page.
 * Shows daily token usage as a simple bar chart (no external chart library).
 */
export function TokenUsageChart() {
  const { summary, loading, error, fetch } = useTokenSummary();
  const t = useTranslations("settings.tokenChart");
  const tTask = useTranslations("settings.taskTypes");
  const tc = useTranslations("common");
  const locale = useLocale();

  const getTaskTypeLabel = (taskType: string) => {
    switch (taskType) {
      case "main_chat":
        return tTask("main_chat");
      case "embedding":
        return tTask("embedding");
      case "memory_query":
        return tTask("memory_query");
      case "memory_rerank":
        return tTask("memory_rerank");
      case "image_generation":
        return tTask("image_generation");
      case "vision":
        return tTask("vision");
      case "table_fill":
        return tTask("table_fill");
      default:
        return taskType;
    }
  };

  useEffect(() => {
    // Load last 30 days
    const to = new Date();
    const from = new Date();
    from.setDate(from.getDate() - 30);
    fetch({
      from_date: from.toISOString().slice(0, 10),
      to_date: to.toISOString().slice(0, 10),
    });
  }, [fetch]);

  // Aggregate by date (combine all task_types per day)
  const dailyData = useMemo(() => {
    const map = new Map<string, { tokens: number; cost: number }>();
    for (const row of summary) {
      const existing = map.get(row.date) ?? { tokens: 0, cost: 0 };
      existing.tokens += row.total_tokens;
      existing.cost += row.estimated_cost;
      map.set(row.date, existing);
    }
    return Array.from(map.entries())
      .map(([date, data]) => ({ date, ...data }))
      .sort((a, b) => a.date.localeCompare(b.date));
  }, [summary]);

  const maxTokens = Math.max(1, ...dailyData.map((d) => d.tokens));
  const totalTokens = dailyData.reduce((s, d) => s + d.tokens, 0);
  const totalCost = dailyData.reduce((s, d) => s + d.cost, 0);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">{t("title")}</CardTitle>
        <CardDescription className="text-xs">
          {t("total", { tokens: totalTokens.toLocaleString(locale) })}
          {totalCost > 0 && ` / $${totalCost.toFixed(4)}`}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {loading && <p className="text-sm text-muted-foreground">{tc("loading")}</p>}
        {error && <p className="text-sm text-destructive">{t("loadFailed")}</p>}
        {!loading && dailyData.length === 0 && (
          <p className="text-sm text-muted-foreground">{t("noData")}</p>
        )}
        {dailyData.length > 0 && (
          <div className="flex items-end gap-px h-32">
            {dailyData.map((d) => (
              <div
                key={d.date}
                className="flex-1 min-w-[4px] group relative"
                title={t("barTitle", { date: d.date, tokens: d.tokens.toLocaleString(locale) })}
              >
                <div
                  className="w-full rounded-t-sm bg-primary/70 transition-colors group-hover:bg-primary"
                  style={{ height: `${(d.tokens / maxTokens) * 100}%`, minHeight: d.tokens > 0 ? "2px" : "0" }}
                />
              </div>
            ))}
          </div>
        )}
        {dailyData.length > 0 && (
          <div className="flex justify-between mt-1 text-[10px] text-muted-foreground">
            <span>{dailyData[0]?.date}</span>
            <span>{dailyData[dailyData.length - 1]?.date}</span>
          </div>
        )}

        {/* Breakdown by task type */}
        {summary.length > 0 && (
          <div className="mt-4 space-y-1">
            <p className="text-xs font-medium text-muted-foreground">{t("byTaskType")}</p>
            {Object.entries(
              summary.reduce<Record<string, number>>((acc, r) => {
                acc[r.task_type] = (acc[r.task_type] || 0) + r.total_tokens;
                return acc;
              }, {}),
            ).map(([type, tokens]) => (
              <div key={type} className="flex justify-between text-xs">
                <span>{getTaskTypeLabel(type)}</span>
                <span className="font-mono">{tokens.toLocaleString(locale)}</span>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
