"use client";

import { useId } from "react";
import { useTranslations } from "next-intl";
import { ChevronDown, CheckCircle2, Loader2, XCircle } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Collapsible,
  CollapsibleTrigger,
  CollapsibleContent,
} from "@/components/ui/collapsible";
import type { FillResponse, FillInstruction, ApplyResult } from "@/hooks/use-table-fill";

interface TableFillPreviewProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  response:
    | (Pick<FillResponse, "thought" | "instructions"> &
        Partial<Pick<FillResponse, "token_usage_recorded" | "warnings">>)
    | null;
  onApply: () => void;
  onRetryFailed?: () => void;
  applying: boolean;
  applyResult: ApplyResult | null;
  error: string | null;
}

const OP_STYLES: Record<string, { surface: string; variant: "default" | "secondary" | "outline" | "destructive" }> = {
  insert: { surface: "border-green-500/30 bg-green-500/5", variant: "default" },
  update: { surface: "border-blue-500/30 bg-blue-500/5", variant: "secondary" },
  delete: { surface: "border-red-500/30 bg-red-500/5", variant: "destructive" },
};

function TableFillInlineAlert({ title, detail }: { title: string; detail: string }) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-live="assertive"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="space-y-1 text-sm text-destructive"
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId} className="text-xs">{detail}</p>
    </div>
  );
}

function TableFillInlineWarning({ title, detail }: { title: string; detail: string }) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="status"
      aria-live="polite"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="space-y-1 text-sm text-amber-700 dark:text-amber-300"
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId} className="text-xs">{detail}</p>
    </div>
  );
}

export function TableFillPreview({
  open,
  onOpenChange,
  response,
  onApply,
  onRetryFailed,
  applying,
  applyResult,
  error,
}: TableFillPreviewProps) {
  const t = useTranslations("memory");
  const tCommon = useTranslations("common");

  if (!response) return null;

  const { instructions, thought, token_usage_recorded: tokenUsageRecorded } = response;

  const grouped = instructions.reduce<Record<string, { instruction: FillInstruction; index: number }[]>>(
    (acc, inst, idx) => {
      const key = inst.table;
      if (!acc[key]) acc[key] = [];
      acc[key].push({ instruction: inst, index: idx });
      return acc;
    },
    {},
  );

  const hasResults = !!applyResult;
  const allMutationsSuccessful =
    hasResults &&
    instructions.every(
      (_, index) => applyResult.results.find((result) => result.index === index)?.success === true,
    );
  const hasMutationFailures = hasResults && !allMutationsSuccessful;
  const hasEmbeddingErrors =
    applyResult?.embedding_results.some((result) => result.status === "embedding_error") ?? false;
  const allSuccess = allMutationsSuccessful && !hasEmbeddingErrors;

  return (
    <Dialog
      open={open}
      onOpenChange={(nextOpen) => {
        if (!nextOpen && applying) return;
        onOpenChange(nextOpen);
      }}
    >
      <DialogContent
        showCloseButton={!applying}
        className="sm:max-w-lg max-h-[80vh] flex flex-col"
      >
        <DialogHeader>
          <DialogTitle>{t("aiTableFill")}</DialogTitle>
          <DialogDescription>{t("aiTableFillPreviewDesc")}</DialogDescription>
        </DialogHeader>

        <ScrollArea className="flex-1 min-h-0 -mx-6 px-6">
          <div className="space-y-4 py-2">
            {tokenUsageRecorded === false && (
              <TableFillInlineWarning
                title={t("tableFillGenerationWarning")}
                detail={t("tableFillTokenUsageWarning")}
              />
            )}

            {thought && (
              <Collapsible>
                <CollapsibleTrigger className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors">
                  <ChevronDown className="h-3.5 w-3.5" />
                  {t("aiThought")}
                </CollapsibleTrigger>
                <CollapsibleContent>
                  <p className="mt-2 text-sm text-muted-foreground whitespace-pre-wrap rounded-md bg-muted p-3">
                    {thought}
                  </p>
                </CollapsibleContent>
              </Collapsible>
            )}

            {instructions.length === 0 ? (
              <p className="text-sm text-muted-foreground py-4 text-center">
                {t("noSuggestions")}
              </p>
            ) : (
              Object.entries(grouped).map(([tableName, items]) => (
                <div key={tableName} className="space-y-2">
                  <h4 className="text-sm font-medium">
                    {t("table")}: {tableName}
                  </h4>
                  {items.map(({ instruction, index }) => {
                    const style = OP_STYLES[instruction.op] ?? OP_STYLES.update;
                    const result = applyResult?.results.find((r) => r.index === index);
                    const embeddingResult = applyResult?.embedding_results.find(
                      (candidate) => candidate.index === index,
                    );
                    const embeddingWarningDetail = [
                      ...(embeddingResult?.status === "skipped" && embeddingResult.error
                        ? [embeddingResult.error]
                        : []),
                      ...(embeddingResult?.warnings ?? []),
                    ].join("; ");

                    return (
                      <div
                        key={index}
                        className={`rounded-md border ${style.surface} p-3 space-y-1.5`}
                      >
                        <div className="flex items-center gap-2">
                          <Badge variant={style.variant} className="text-[10px]">
                            {instruction.op === "insert"
                              ? t("opInsert")
                              : instruction.op === "update"
                                ? t("opUpdate")
                                : t("opDelete")}
                          </Badge>
                          {instruction.record_id && (
                            <span className="text-[10px] text-muted-foreground font-mono">
                              {instruction.record_id.slice(0, 8)}
                            </span>
                          )}
                          {result && (
                            result.success ? (
                              <CheckCircle2 className="h-3.5 w-3.5 text-green-500 ml-auto" aria-hidden="true" />
                            ) : (
                              <XCircle className="h-3.5 w-3.5 text-red-500 ml-auto" aria-hidden="true" />
                            )
                          )}
                        </div>
                        {instruction.data && Object.keys(instruction.data).length > 0 && (
                          <div className="text-xs space-y-0.5">
                            {Object.entries(instruction.data).map(([key, value]) => (
                              <div key={key} className="flex gap-2">
                                <span className="text-muted-foreground font-medium shrink-0">{key}:</span>
                                <span className="text-foreground truncate">
                                  {typeof value === "string" ? value : JSON.stringify(value)}
                                </span>
                              </div>
                            ))}
                          </div>
                        )}
                        {result && !result.success && result.error && (
                          <TableFillInlineAlert
                            title={t("tableFillRowError")}
                            detail={result.error}
                          />
                        )}
                        {embeddingResult?.status === "embedding_error" && embeddingResult.error && (
                          <TableFillInlineAlert
                            title={t("tableFillEmbeddingError")}
                            detail={embeddingResult.error}
                          />
                        )}
                        {embeddingWarningDetail && (
                          <TableFillInlineWarning
                            title={t("tableFillEmbeddingWarning")}
                            detail={embeddingWarningDetail}
                          />
                        )}
                      </div>
                    );
                  })}
                </div>
              ))
            )}

            {error && (
              <TableFillInlineAlert title={t("tableFillError")} detail={error} />
            )}

            {hasResults && (
              <p
                role="status"
                aria-live="polite"
                aria-atomic="true"
                className="text-sm font-medium text-center"
              >
                {allSuccess
                  ? t("applySuccess")
                  : hasEmbeddingErrors && allMutationsSuccessful
                    ? t("tableFillEmbeddingPartialFail")
                    : t("applyPartialFail")}
              </p>
            )}
          </div>
        </ScrollArea>

        <DialogFooter>
          <Button
            variant="outline"
            disabled={applying}
            onClick={() => onOpenChange(false)}
          >
            {hasResults ? tCommon("close") : t("cancelChanges")}
          </Button>
          {hasMutationFailures && onRetryFailed && (
            <Button onClick={onRetryFailed} disabled={applying}>
              {t("fillRetryFailed")}
            </Button>
          )}
          {!hasResults && instructions.length > 0 && (
            <Button
              onClick={onApply}
              disabled={applying}
              aria-busy={applying ? "true" : undefined}
              aria-live={applying ? "polite" : undefined}
              aria-atomic={applying ? "true" : undefined}
              className="gap-1.5"
            >
              {applying && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
              {applying
                ? tCommon("applying")
                : t("applyNChanges", { count: instructions.length })}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
