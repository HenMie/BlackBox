"use client";

import { useState, useEffect, useMemo } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { isAuthenticated } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { PageTransition } from "@/components/motion";
import { TokenStatsCards } from "@/components/token-stats-cards";
import { TokenUsageChart } from "@/components/token-usage-chart";
import { TokenLedgerTable } from "@/components/token-ledger-table";
import { useTokenSummary, useTokenHistory } from "@/hooks/use-token-usage";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";

const PAGE_SIZE = 50;

const TASK_TYPES = [
  "main_chat",
  "embedding",
  "memory_analysis",
  "image_generation",
  "vision",
] as const;

export default function TokenDetailPage() {
  const router = useRouter();
  const t = useTranslations("settings");
  const [authed, setAuthed] = useState(false);
  const [dateRange, setDateRange] = useState<"7d" | "30d" | "90d">("30d");
  const [taskTypeFilter, setTaskTypeFilter] = useState("all");
  const [page, setPage] = useState(0);

  const { summary, loading: summaryLoading, fetch: fetchSummary } = useTokenSummary();
  const { entries, loading: historyLoading, fetch: fetchHistory } = useTokenHistory();

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    } else {
      setAuthed(true);
    }
  }, [router]);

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
    if (!authed) return;
    fetchSummary({ from_date: fromDate, to_date: toDate });
  }, [authed, fromDate, toDate, fetchSummary]);

  useEffect(() => {
    if (!authed) return;
    fetchHistory({
      from_date: fromDate,
      to_date: toDate,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    });
  }, [authed, fromDate, toDate, page, fetchHistory]);

  const filteredEntries = useMemo(() => {
    if (taskTypeFilter === "all") return entries;
    return entries.filter((e) => e.task_type === taskTypeFilter);
  }, [entries, taskTypeFilter]);

  if (!authed) return null;

  return (
    <AppLayout>
      <PageTransition>
        <div className="flex h-full flex-col">
          <div className="border-b px-4 pt-4 pb-3 shrink-0 flex items-center gap-3">
            <Link href="/settings">
              <Button variant="ghost" size="icon" className="h-8 w-8">
                <ArrowLeft className="h-4 w-4" />
              </Button>
            </Link>
            <div className="flex items-center gap-1.5">
              <span className="text-sm text-muted-foreground">{t("title")} /</span>
              <h1 className="text-xl font-bold">{t("tokenDetail.title")}</h1>
            </div>
          </div>
          <div className="flex-1 overflow-y-auto">
            <div className="mx-auto max-w-3xl p-4 md:p-6 space-y-6">
              <TokenStatsCards summary={summary} />

              <TokenUsageChart />

              <div className="flex flex-wrap gap-3 items-center">
                <Select
                  value={dateRange}
                  onValueChange={(v: string) => {
                    setDateRange(v as "7d" | "30d" | "90d");
                    setPage(0);
                  }}
                >
                  <SelectTrigger size="sm">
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
                  onValueChange={(v: string) => {
                    setTaskTypeFilter(v);
                    setPage(0);
                  }}
                >
                  <SelectTrigger size="sm">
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

              <TokenLedgerTable
                entries={filteredEntries}
                loading={historyLoading}
                page={page}
                pageSize={PAGE_SIZE}
                onPageChange={setPage}
              />
            </div>
          </div>
        </div>
      </PageTransition>
    </AppLayout>
  );
}
