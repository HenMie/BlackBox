"use client";

import { useEffect, useId, useMemo, useState } from "react";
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
  const summaryErrorTitleId = useId();
  const summaryErrorDetailId = useId();
  const historyErrorTitleId = useId();
  const historyErrorDetailId = useId();
  const { summary, error: summaryError, fetch: fetchSummary } = useTokenSummary();
  const {
    entries,
    error: historyError,
    loading: historyLoading,
    fetch: fetchHistory,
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

  useEffect(() => {
    fetchSummary({ from_date: fromDate, to_date: toDate });
  }, [fetchSummary, fromDate, toDate]);

  useEffect(() => {
    fetchHistory({
      from_date: fromDate,
      to_date: toDate,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    });
  }, [fetchHistory, fromDate, page, toDate]);

  const filteredEntries = useMemo(() => {
    if (taskTypeFilter === "all") {
      return entries;
    }
    return entries.filter((entry) => entry.task_type === taskTypeFilter);
  }, [entries, taskTypeFilter]);

  return (
    <div className="space-y-6">
      <SettingsPanelIntro
        title={t("tokenUsage")}
        description={t("tokenUsageDesc")}
      />

      <TokenStatsCards summary={summary} />
      <TokenUsageChart />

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

          {summaryError ? (
            <div
              role="alert"
              aria-labelledby={summaryErrorTitleId}
              aria-describedby={summaryErrorDetailId}
              className="text-xs text-destructive"
            >
              <p id={summaryErrorTitleId} className="sr-only">
                {t("tokenDetail.summaryLoadFailed")}
              </p>
              <p id={summaryErrorDetailId}>{summaryError}</p>
            </div>
          ) : null}
          {historyError ? (
            <div
              role="alert"
              aria-labelledby={historyErrorTitleId}
              aria-describedby={historyErrorDetailId}
              className="text-xs text-destructive"
            >
              <p id={historyErrorTitleId} className="sr-only">
                {t("tokenDetail.historyLoadFailed")}
              </p>
              <p id={historyErrorDetailId}>{historyError}</p>
            </div>
          ) : null}

          <TokenLedgerTable
            entries={filteredEntries}
            loading={historyLoading}
            page={page}
            pageSize={PAGE_SIZE}
            onPageChange={setPage}
          />
        </div>
      </SettingsPanelCard>
    </div>
  );
}
