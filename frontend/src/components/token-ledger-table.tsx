"use client";

import { useLocale, useTranslations } from "next-intl";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
  TableCaption,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { TokenUsageEntry } from "@/hooks/use-token-usage";
import { createTokenUsageBreakdown } from "@/lib/token-usage-breakdown";

interface Props {
  entries: TokenUsageEntry[];
  loading: boolean;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
}

export function TokenLedgerTable({
  entries,
  loading,
  page,
  pageSize,
  onPageChange,
}: Props) {
  const t = useTranslations("settings.tokenDetail.ledger");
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

  if (loading) {
    return (
      <div
        role="status"
        aria-busy="true"
        aria-label={t("loading")}
        className="space-y-1 py-8 text-center"
      >
        <p className="text-sm font-medium text-foreground">{t("loading")}</p>
        <p className="text-sm text-muted-foreground">{tc("loading")}</p>
      </div>
    );
  }

  if (entries.length === 0) {
    return (
      <div
        role="status"
        aria-label={t("emptyTitle")}
        className="space-y-1 py-8 text-center"
      >
        <p className="text-sm font-medium text-foreground">{t("emptyTitle")}</p>
        <p className="text-sm text-muted-foreground">{t("emptyDesc")}</p>
      </div>
    );
  }

  return (
    <div>
      <Table aria-label={t("title")}>
        <TableCaption className="sr-only">{t("caption")}</TableCaption>
        <TableHeader>
          <TableRow>
            <TableHead>{t("time")}</TableHead>
            <TableHead>{t("provider")}</TableHead>
            <TableHead>{t("model")}</TableHead>
            <TableHead>{t("taskType")}</TableHead>
            <TableHead className="hidden lg:table-cell">{t("promptTokens")}</TableHead>
            <TableHead className="hidden xl:table-cell">{t("regularInputTokens")}</TableHead>
            <TableHead className="hidden xl:table-cell">{t("cacheWriteTokens")}</TableHead>
            <TableHead className="hidden xl:table-cell">{t("cacheReadTokens")}</TableHead>
            <TableHead className="hidden md:table-cell">{t("completionTokens")}</TableHead>
            <TableHead>{t("totalTokens")}</TableHead>
            <TableHead>{t("cost")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {entries.map((entry) => {
            const breakdown = createTokenUsageBreakdown(entry);
            const createdAtLabel = new Date(entry.created_at).toLocaleString(locale);
            const taskTypeLabel = getTaskTypeLabel(entry.task_type);
            const totalTokensLabel = breakdown.total.toLocaleString(locale);
            const costLabel = `$${entry.estimated_cost.toFixed(4)}`;
            return (
              <TableRow
                key={entry.id}
                aria-label={t("rowLabel", {
                  time: createdAtLabel,
                  provider: entry.provider,
                  model: entry.model,
                  taskType: taskTypeLabel,
                  totalTokens: totalTokensLabel,
                  cost: costLabel,
                })}
              >
                <TableCell className="text-xs">
                  {createdAtLabel}
                </TableCell>
                <TableCell>{entry.provider}</TableCell>
                <TableCell className="text-xs">{entry.model}</TableCell>
                <TableCell>
                  <Badge variant="secondary">{taskTypeLabel}</Badge>
                </TableCell>
                <TableCell className="hidden font-mono lg:table-cell">
                  {breakdown.prompt.toLocaleString(locale)}
                </TableCell>
                <TableCell className="hidden font-mono xl:table-cell">
                  {breakdown.regularInput.toLocaleString(locale)}
                </TableCell>
                <TableCell className="hidden font-mono xl:table-cell">
                  {breakdown.cacheWrite.toLocaleString(locale)}
                </TableCell>
                <TableCell className="hidden font-mono xl:table-cell">
                  {breakdown.cacheRead.toLocaleString(locale)}
                </TableCell>
                <TableCell className="hidden font-mono md:table-cell">
                  {breakdown.completion.toLocaleString(locale)}
                </TableCell>
                <TableCell className="font-mono">
                  {totalTokensLabel}
                </TableCell>
                <TableCell className="font-mono">
                  {costLabel}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>

      <nav className="mt-4 flex items-center justify-between" aria-label={t("paginationLabel")}>
        <Button
          variant="outline"
          size="sm"
          disabled={page === 0}
          onClick={() => onPageChange(page - 1)}
          aria-label={t("previousPageLabel")}
          title={t("previousPageLabel")}
        >
          {t("prev")}
        </Button>
        <span
          role="status"
          aria-live="polite"
          aria-label={t("pageStatus", { current: page + 1 })}
          className="text-sm text-muted-foreground"
        >
          {t("page", { current: page + 1, total: "?" })}
        </span>
        <Button
          variant="outline"
          size="sm"
          disabled={entries.length < pageSize}
          onClick={() => onPageChange(page + 1)}
          aria-label={t("nextPageLabel")}
          title={t("nextPageLabel")}
        >
          {t("next")}
        </Button>
      </nav>
    </div>
  );
}
