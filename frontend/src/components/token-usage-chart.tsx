"use client";

import { useCallback, useEffect, useId, useMemo } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useTokenSummary } from "@/hooks/use-token-usage";
import { sumTokenUsageBreakdowns } from "@/lib/token-usage-breakdown";

export function TokenUsageChart() {
  const { summary, loading, error, fetch } = useTokenSummary();
  const t = useTranslations("settings.tokenChart");
  const tTask = useTranslations("settings.taskTypes");
  const tc = useTranslations("common");
  const locale = useLocale();
  const errorTitleId = useId();
  const errorDetailId = useId();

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

  const fetchLast30Days = useCallback(() => {
    const to = new Date();
    const from = new Date();
    from.setDate(from.getDate() - 30);
    void fetch({
      from_date: from.toISOString().slice(0, 10),
      to_date: to.toISOString().slice(0, 10),
    });
  }, [fetch]);

  useEffect(() => {
    fetchLast30Days();
  }, [fetchLast30Days]);

  const dailyData = useMemo(() => {
    const map = new Map<
      string,
      {
        tokens: number;
        cost: number;
        prompt: number;
        regularInput: number;
        cacheWrite: number;
        cacheRead: number;
        completion: number;
      }
    >();

    for (const row of summary) {
      const breakdown = sumTokenUsageBreakdowns([row]);
      const existing = map.get(row.date) ?? {
        tokens: 0,
        cost: 0,
        prompt: 0,
        regularInput: 0,
        cacheWrite: 0,
        cacheRead: 0,
        completion: 0,
      };
      existing.tokens += breakdown.total;
      existing.cost += breakdown.cost;
      existing.prompt += breakdown.prompt;
      existing.regularInput += breakdown.regularInput;
      existing.cacheWrite += breakdown.cacheWrite;
      existing.cacheRead += breakdown.cacheRead;
      existing.completion += breakdown.completion;
      map.set(row.date, existing);
    }

    return Array.from(map.entries())
      .map(([date, data]) => ({ date, ...data }))
      .sort((a, b) => a.date.localeCompare(b.date));
  }, [summary]);

  const totals = useMemo(() => sumTokenUsageBreakdowns(summary), [summary]);
  const maxTokens = Math.max(1, ...dailyData.map((d) => d.tokens));

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">{t("title")}</CardTitle>
        <CardDescription className="text-xs">
          {t("total", { tokens: totals.total.toLocaleString(locale) })}
          {totals.cost > 0 && ` / $${totals.cost.toFixed(4)}`}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {loading && (
          <p role="status" aria-live="polite" className="text-sm text-muted-foreground">
            {tc("loading")}
          </p>
        )}
        {error ? (
          <div
            role="alert"
            aria-live="assertive"
            aria-labelledby={errorTitleId}
            aria-describedby={errorDetailId}
            className="mb-3 space-y-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm"
          >
            <p id={errorTitleId} className="font-medium text-destructive">
              {t("loadFailed")}
            </p>
            <p id={errorDetailId} className="text-destructive">{error}</p>
            <Button
              variant="outline"
              size="sm"
              onClick={fetchLast30Days}
              aria-label={t("retryLoad")}
              title={t("retryLoad")}
            >
              {t("retryLoad")}
            </Button>
          </div>
        ) : null}
        {!loading && !error && dailyData.length === 0 && (
          <p role="status" aria-live="polite" className="text-sm text-muted-foreground">
            {t("noData")}
          </p>
        )}
        {dailyData.length > 0 && (
          <div role="list" aria-label={t("dailyBreakdown")} className="flex h-32 items-end gap-px">
            {dailyData.map((d) => {
              const barLabel = t("barTitle", {
                  date: d.date,
                  tokens: d.tokens.toLocaleString(locale),
                  regularInput: d.regularInput.toLocaleString(locale),
                  cacheWrite: d.cacheWrite.toLocaleString(locale),
                  cacheRead: d.cacheRead.toLocaleString(locale),
                  completion: d.completion.toLocaleString(locale),
                });
              return (
                <div
                  key={d.date}
                  role="listitem"
                  aria-label={barLabel}
                  className="group relative min-w-[4px] flex-1"
                  title={barLabel}
                >
                  <div
                    className="w-full rounded-t-sm bg-primary/70 transition-colors group-hover:bg-primary"
                    style={{
                      height: `${(d.tokens / maxTokens) * 100}%`,
                      minHeight: d.tokens > 0 ? "2px" : "0",
                    }}
                  />
                </div>
              );
            })}
          </div>
        )}
        {dailyData.length > 0 && (
          <div className="mt-1 flex justify-between text-[10px] text-muted-foreground">
            <span>{dailyData[0]?.date}</span>
            <span>{dailyData[dailyData.length - 1]?.date}</span>
          </div>
        )}

        {summary.length > 0 && (
          <div className="mt-4 space-y-1">
            <p className="text-xs font-medium text-muted-foreground">{t("byTaskType")}</p>
            {Object.entries(
              summary.reduce<Record<string, number>>((acc, row) => {
                acc[row.task_type] = (acc[row.task_type] || 0) + row.total_tokens;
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
