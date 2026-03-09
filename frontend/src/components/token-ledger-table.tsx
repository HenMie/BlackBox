"use client";

import { useLocale, useTranslations } from "next-intl";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { TokenUsageEntry } from "@/hooks/use-token-usage";

interface Props {
  entries: TokenUsageEntry[];
  loading: boolean;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
}

export function TokenLedgerTable({ entries, loading, page, pageSize, onPageChange }: Props) {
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
    return <p className="text-sm text-muted-foreground text-center py-8">{tc("loading")}</p>;
  }

  if (entries.length === 0) {
    return <p className="text-sm text-muted-foreground text-center py-8">{t("noData")}</p>;
  }

  return (
    <div>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("time")}</TableHead>
            <TableHead>{t("provider")}</TableHead>
            <TableHead>{t("model")}</TableHead>
            <TableHead>{t("taskType")}</TableHead>
            <TableHead className="hidden md:table-cell">{t("promptTokens")}</TableHead>
            <TableHead className="hidden md:table-cell">{t("completionTokens")}</TableHead>
            <TableHead>{t("totalTokens")}</TableHead>
            <TableHead>{t("cost")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {entries.map((entry) => (
            <TableRow key={entry.id}>
              <TableCell className="text-xs">
                {new Date(entry.created_at).toLocaleString(locale)}
              </TableCell>
              <TableCell>{entry.provider}</TableCell>
              <TableCell className="text-xs">{entry.model}</TableCell>
              <TableCell>
                <Badge variant="secondary">{getTaskTypeLabel(entry.task_type)}</Badge>
              </TableCell>
              <TableCell className="hidden md:table-cell font-mono">
                {entry.prompt_tokens.toLocaleString(locale)}
              </TableCell>
              <TableCell className="hidden md:table-cell font-mono">
                {entry.completion_tokens.toLocaleString(locale)}
              </TableCell>
              <TableCell className="font-mono">
                {entry.total_tokens.toLocaleString(locale)}
              </TableCell>
              <TableCell className="font-mono">
                ${entry.estimated_cost.toFixed(4)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>

      <div className="flex items-center justify-between mt-4">
        <Button
          variant="outline"
          size="sm"
          disabled={page === 0}
          onClick={() => onPageChange(page - 1)}
        >
          {t("prev")}
        </Button>
        <span className="text-sm text-muted-foreground">
          {t("page", { current: page + 1, total: "?" })}
        </span>
        <Button
          variant="outline"
          size="sm"
          disabled={entries.length < pageSize}
          onClick={() => onPageChange(page + 1)}
        >
          {t("next")}
        </Button>
      </div>
    </div>
  );
}
