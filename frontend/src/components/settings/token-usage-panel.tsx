"use client";

import { useCallback, useEffect, useId, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { TokenLedgerTable } from "@/components/token-ledger-table";
import { TokenStatsCards } from "@/components/token-stats-cards";
import { TokenUsageChart } from "@/components/token-usage-chart";
import { SettingsPanelCard, SettingsPanelIntro } from "@/components/settings/settings-panel-layout";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useTokenHistory, useTokenSummary } from "@/hooks/use-token-usage";

const PAGE_SIZE = 50;
const TASK_TYPES = [
  "main_chat",
  "embedding",
  "memory_query",
  "memory_rerank",
  "image_generation",
  "vision",
  "table_fill",
] as const;

export function TokenUsagePanel() {
  const t = useTranslations("settings");
  const [dateRange, setDateRange] = useState<"7d" | "30d" | "90d">("30d");
  const [taskTypeFilter, setTaskTypeFilter] = useState("all");
  const [page, setPage] = useState(0);
  const historyErrorTitleId = useId();
  const historyErrorDetailId = useId();
  const {
    summary,
    error: summaryError,
    loading: summaryLoading,
    fetch: fetchSummary,
    isCurrentQuery: isSummaryQueryCurrent,
  } = useTokenSummary();
  const {
    entries,
    error: historyError,
    loading: historyLoading,
    fetch: fetchHistory,
    isCurrentQuery: isHistoryQueryCurrent,
  } = useTokenHistory();

  const { fromDate, toDate } = useMemo(() => {
    const to = new Date();
    const from = new Date();
    const days = dateRange === "7d" ? 7 : dateRange === "90d" ? 90 : 30;
    from.setDate(from.getDate() - days);
    return {
      fromDate: from.toISOString().slice(0, 10),
      toDate: to.toISOString().slice(0, 10),
    };
  }, [dateRange]);

  const summaryQuery = useMemo(
    () => ({ from_date: fromDate, to_date: toDate }),
    [fromDate, toDate],
  );
  const historyQuery = useMemo(
    () => ({
      from_date: fromDate,
      to_date: toDate,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    }),
    [fromDate, page, toDate],
  );

  const loadSummary = useCallback(() => {
    void fetchSummary(summaryQuery);
  }, [fetchSummary, summaryQuery]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    void fetchHistory(historyQuery);
  }, [fetchHistory, historyQuery]);

  const summaryQueryCurrent = isSummaryQueryCurrent(summaryQuery);
  const historyQueryCurrent = isHistoryQueryCurrent(historyQuery);
  const visibleSummary = summaryQueryCurrent ? summary : [];
  const visibleSummaryError = summaryQueryCurrent ? summaryError : null;
  const visibleSummaryLoading = summaryLoading || !summaryQueryCurrent;
  const visibleHistoryError = historyQueryCurrent ? historyError : null;
  const visibleHistoryLoading = historyLoading || !historyQueryCurrent;

  const filteredEntries = useMemo(() => {
    const visibleEntries = historyQueryCurrent ? entries : [];
    if (taskTypeFilter === "all") {
      return visibleEntries;
    }
    return visibleEntries.filter((entry) => entry.task_type === taskTypeFilter);
  }, [entries, historyQueryCurrent, taskTypeFilter]);

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("tokenUsage")}
        description={t("tokenUsageDesc")}
      />

      <TokenStatsCards
        summary={visibleSummary}
        loading={visibleSummaryLoading}
        error={visibleSummaryError}
      />
      <TokenUsageChart
        summary={visibleSummary}
        loading={visibleSummaryLoading}
        error={visibleSummaryError}
        onRetry={loadSummary}
      />

      <SettingsPanelCard title={t("tokenDetail.ledger.title")}>
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <Select
              value={dateRange}
              onValueChange={(value: string) => {
                setDateRange(value as "7d" | "30d" | "90d");
                setPage(0);
              }}
            >
              <SelectTrigger
                size="sm"
                className="w-[160px]"
                aria-label={t("tokenDetail.filters.dateRange")}
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="7d">{t("tokenDetail.filters.last7d")}</SelectItem>
                <SelectItem value="30d">{t("tokenDetail.filters.last30d")}</SelectItem>
                <SelectItem value="90d">{t("tokenDetail.filters.last90d")}</SelectItem>
              </SelectContent>
            </Select>

            <Select
              value={taskTypeFilter}
              onValueChange={(value: string) => {
                setTaskTypeFilter(value);
                setPage(0);
              }}
            >
              <SelectTrigger
                size="sm"
                className="w-[180px]"
                aria-label={t("tokenDetail.filters.taskType")}
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{t("tokenDetail.filters.allTypes")}</SelectItem>
                {TASK_TYPES.map((type) => (
                  <SelectItem key={type} value={type}>
                    {t(`taskTypes.${type}`)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {visibleHistoryError ? (
            <div
              role="alert"
              aria-labelledby={historyErrorTitleId}
              aria-describedby={historyErrorDetailId}
              className="text-xs text-destructive"
            >
              <p id={historyErrorTitleId} className="sr-only">
                {t("tokenDetail.historyLoadFailed")}
              </p>
              <p id={historyErrorDetailId}>{visibleHistoryError}</p>
            </div>
          ) : null}

          <TokenLedgerTable
            entries={filteredEntries}
            loading={visibleHistoryLoading}
            page={page}
            pageSize={PAGE_SIZE}
            onPageChange={setPage}
          />
        </div>
      </SettingsPanelCard>
    </div>
  );
}
