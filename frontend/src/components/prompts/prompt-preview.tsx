"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Check, Clipboard, FileText, Plus, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  type RenderPreviewResult,
  type RenderedBlock,
  type RenderedSegment,
} from "@/hooks/use-prompts";
import { getPromptRoleLabel } from "./prompt-role-label";

type CopyPreviewStatus = {
  blockId: string;
  kind: "pending" | "copied" | "error";
  message: string;
};

type CopyActionStatus = {
  kind: "pending" | "copied" | "error";
  message: string;
};

const COPY_FEEDBACK_CONFIRMATION_MS = 2500;

function resolvePreviewCopyErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

function countPreviewVariables(
  previewResult: RenderPreviewResult | null,
  kind: Extract<RenderedSegment["kind"], "resolved_variable" | "unresolved_variable">,
) {
  if (!previewResult) {
    return 0;
  }
  return previewResult.rendered_blocks.reduce((blockTotal, block) => {
    const matchesInBlock = block.segments?.reduce((segmentTotal, segment) => {
      return segment.kind === kind ? segmentTotal + 1 : segmentTotal;
    }, 0) ?? 0;
    return blockTotal + matchesInBlock;
  }, 0);
}

function hasCopyableRenderedContent(content: string) {
  return content.trim().length > 0;
}

function getCopyableRenderedPreviewText(blocks: readonly RenderedBlock[]) {
  return blocks
    .filter((block) => hasCopyableRenderedContent(block.content))
    .map((block) => block.content)
    .join("\n\n");
}

function countUncopyableRenderedBlocks(blocks: readonly RenderedBlock[]) {
  return blocks.reduce((count, block) => (
    hasCopyableRenderedContent(block.content) ? count : count + 1
  ), 0);
}

function renderPreviewContent(block: RenderedBlock, t: ReturnType<typeof useTranslations>) {
  if (!hasCopyableRenderedContent(block.content)) {
    const emptyContentLabel = t("previewBlockEmptyContentFor", { title: block.title });
    return (
      <span
        aria-label={emptyContentLabel}
        className="font-sans text-muted-foreground"
        title={emptyContentLabel}
      >
        {t("previewBlockEmptyContent")}
      </span>
    );
  }
  if (!block.segments || block.segments.length === 0) {
    return block.content;
  }
  return block.segments.map((segment: RenderedSegment, index: number) => {
    if (segment.kind === "text") {
      return <span key={index}>{segment.text}</span>;
    }
    const isResolved = segment.kind === "resolved_variable";
    const segmentClassName = isResolved
      ? "rounded bg-primary/15 text-foreground px-0.5"
      : "rounded border border-amber-500/30 bg-amber-500/15 text-foreground px-0.5";
    const keyClassName = isResolved
      ? "ml-1 align-middle rounded border border-primary/30 bg-background/70 px-1 text-[10px] text-muted-foreground"
      : "ml-1 align-middle rounded border border-amber-500/30 bg-background/70 px-1 text-[10px] text-muted-foreground";
    const statusClassName = isResolved
      ? "ml-1 align-middle rounded border border-primary/30 bg-background/70 px-1 text-[10px] font-medium text-foreground"
      : "ml-1 align-middle rounded border border-amber-500/40 bg-background/70 px-1 text-[10px] font-medium text-foreground";
    const variableKey = segment.full_key ?? segment.text;
    const segmentLabel = t(
      isResolved ? "resolvedVariableLabel" : "unresolvedVariableLabel",
      {
        key: variableKey,
        value: segment.text,
      },
    );
    const statusText = t(isResolved ? "resolvedVariableStatus" : "unresolvedVariableStatus");

    return (
      <span
        key={index}
        aria-label={segmentLabel}
        className={segmentClassName}
        title={segmentLabel}
      >
        {segment.text}
        <span aria-hidden="true" className={statusClassName}>
          {statusText}
        </span>
        {segment.full_key && (
          <span aria-hidden="true" className={keyClassName} title={segment.full_key}>
            {segment.full_key}
          </span>
        )}
      </span>
    );
  });
}

function PreviewHeader({
  loading,
  templateName,
}: {
  loading: boolean;
  templateName: string;
}) {
  const t = useTranslations("prompts.editor");
  const loadingLabel = t("previewLoadingFor", { name: templateName });

  return (
    <div className="flex items-center gap-2">
      <h3 className="text-sm font-medium">{t("previewTitle")}</h3>
      {loading ? (
        <span
          role="status"
          aria-live="polite"
          aria-label={loadingLabel}
          title={loadingLabel}
          className="inline-flex items-center gap-1 text-xs text-muted-foreground"
        >
          <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
          {t("previewLoading")}
        </span>
      ) : null}
    </div>
  );
}

function PromptPreview({
  previewResult,
  loading,
  error,
  templateName,
}: {
  previewResult: RenderPreviewResult | null;
  loading: boolean;
  error?: string | null;
  templateName: string;
}) {
  const t = useTranslations("prompts.editor");
  const [copyStatus, setCopyStatus] = useState<CopyPreviewStatus | null>(null);
  const [copyAllStatus, setCopyAllStatus] = useState<CopyActionStatus | null>(null);
  const latestCopyAttemptRef = useRef(0);
  const copyFeedbackResetTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const previewErrorTitleId = useId();
  const previewErrorDetailId = useId();
  const pendingTitleId = useId();
  const pendingDetailId = useId();
  const emptyPreviewTitleId = useId();
  const emptyPreviewDetailId = useId();
  const previewRegionLabel = t("previewRegionFor", { name: templateName });
  const pendingTitle = t("previewPendingTitleFor", { name: templateName });
  const emptyPreviewTitle = t("previewEmptyTitleFor", { name: templateName });
  const previewBlocksLabel = t("previewBlocksFor", { name: templateName });
  const formattedTotalChars = previewResult?.total_chars.toLocaleString() ?? "0";
  const formattedTokenEstimate = previewResult?.total_token_estimate?.toLocaleString() ?? "-";
  const formattedRenderedBlockCount = previewResult?.rendered_blocks.length.toLocaleString() ?? "0";
  const resolvedVariableCount = countPreviewVariables(previewResult, "resolved_variable");
  const unresolvedVariableCount = countPreviewVariables(previewResult, "unresolved_variable");
  const formattedResolvedVariableCount = resolvedVariableCount.toLocaleString();
  const formattedUnresolvedVariableCount = unresolvedVariableCount.toLocaleString();
  const hasPreviewError = Boolean(error);
  const totalCharsLabel = t("stats.totalCharsFor", {
    name: templateName,
    count: formattedTotalChars,
  });
  const totalTokensLabel = t("stats.totalTokensFor", {
    name: templateName,
    count: formattedTokenEstimate,
  });
  const totalBlocksLabel = t("stats.totalBlocksFor", {
    name: templateName,
    count: formattedRenderedBlockCount,
  });
  const resolvedVariablesLabel = t("stats.resolvedVariablesFor", {
    name: templateName,
    count: formattedResolvedVariableCount,
  });
  const unresolvedVariablesLabel = t("stats.unresolvedVariablesFor", {
    name: templateName,
    count: formattedUnresolvedVariableCount,
  });
  const unresolvedVariablesClassName = unresolvedVariableCount > 0
    ? "border-amber-500/40 bg-amber-500/10 text-xs text-foreground"
    : "text-xs";
  const unresolvedVariablesWarning = unresolvedVariableCount > 0
    ? loading
      ? t("unresolvedVariablesRefreshingWarningFor", {
        name: templateName,
        count: formattedUnresolvedVariableCount,
      })
      : hasPreviewError
        ? t("unresolvedVariablesStaleWarningFor", {
          name: templateName,
          count: formattedUnresolvedVariableCount,
        })
        : t("unresolvedVariablesWarningFor", {
          name: templateName,
          count: formattedUnresolvedVariableCount,
        })
    : null;
  const previewError = error ? (
    <div
      role="alert"
      aria-labelledby={previewErrorTitleId}
      aria-describedby={previewErrorDetailId}
      className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
    >
      <p id={previewErrorTitleId} className="sr-only">
        {t("previewFailed")}
      </p>
      <p id={previewErrorDetailId}>{error}</p>
    </div>
  ) : null;

  const clearCopyFeedbackResetTimer = useCallback(() => {
    if (copyFeedbackResetTimerRef.current) {
      clearTimeout(copyFeedbackResetTimerRef.current);
      copyFeedbackResetTimerRef.current = null;
    }
  }, []);

  const scheduleCopyFeedbackReset = useCallback((copyAttemptId: number) => {
    clearCopyFeedbackResetTimer();
    copyFeedbackResetTimerRef.current = setTimeout(() => {
      copyFeedbackResetTimerRef.current = null;
      if (copyAttemptId !== latestCopyAttemptRef.current) {
        return;
      }
      setCopyStatus(null);
      setCopyAllStatus(null);
    }, COPY_FEEDBACK_CONFIRMATION_MS);
  }, [clearCopyFeedbackResetTimer]);

  useEffect(() => {
    clearCopyFeedbackResetTimer();
    latestCopyAttemptRef.current += 1;
    setCopyStatus(null);
    setCopyAllStatus(null);
  }, [previewResult, templateName, clearCopyFeedbackResetTimer]);

  useEffect(() => {
    if (!loading) {
      return;
    }
    clearCopyFeedbackResetTimer();
    latestCopyAttemptRef.current += 1;
    setCopyStatus(null);
    setCopyAllStatus(null);
  }, [loading, clearCopyFeedbackResetTimer]);

  useEffect(() => {
    if (!error) {
      return;
    }
    clearCopyFeedbackResetTimer();
    latestCopyAttemptRef.current += 1;
    setCopyStatus(null);
    setCopyAllStatus(null);
  }, [error, clearCopyFeedbackResetTimer]);

  useEffect(() => {
    return () => {
      clearCopyFeedbackResetTimer();
    };
  }, [clearCopyFeedbackResetTimer]);

  if (!previewResult) {
    return (
      <section className="space-y-2" aria-busy={loading} aria-label={previewRegionLabel}>
        <PreviewHeader loading={loading} templateName={templateName} />
        {previewError}
        <div
          role="status"
          aria-live="polite"
          aria-labelledby={pendingTitleId}
          aria-describedby={pendingDetailId}
          className="rounded-md border border-dashed border-border bg-muted/30 px-3 py-2 text-xs"
        >
          <p id={pendingTitleId} className="font-medium text-foreground">
            {pendingTitle}
          </p>
          <p id={pendingDetailId} className="mt-1 text-muted-foreground">
            {t("previewPendingDescription")}
          </p>
        </div>
      </section>
    );
  }

  const hasRenderedBlocks = previewResult.rendered_blocks.length > 0;
  const renderedPreviewText = getCopyableRenderedPreviewText(previewResult.rendered_blocks);
  const skippedEmptyBlockCount = countUncopyableRenderedBlocks(previewResult.rendered_blocks);
  const formattedSkippedEmptyBlockCount = skippedEmptyBlockCount.toLocaleString();
  const hasSkippedEmptyBlocks = skippedEmptyBlockCount > 0;
  const hasCopyablePreviewContent = renderedPreviewText.length > 0;
  const isAllCopyPending = copyAllStatus?.kind === "pending";
  const isAllCopied = copyAllStatus?.kind === "copied";
  const pendingBlockCopyId = copyStatus?.kind === "pending" ? copyStatus.blockId : null;
  const copyAllBlockedByCopy = !isAllCopyPending && pendingBlockCopyId !== null;
  const showAllCopyPending = !loading && !hasPreviewError && isAllCopyPending;
  const showAllCopied = !loading && !hasPreviewError && isAllCopied;
  const emptyBlocksLabel = t("stats.emptyBlocksFor", {
    name: templateName,
    count: formattedSkippedEmptyBlockCount,
  });
  const copyablePreviewLabel = hasSkippedEmptyBlocks
    ? t("copyPreviewWithSkippedEmptyFor", {
      name: templateName,
      count: formattedSkippedEmptyBlockCount,
    })
    : t("copyPreviewFor", { name: templateName });
  const copyablePreviewText = hasSkippedEmptyBlocks
    ? t("copyPreviewWithSkippedEmpty")
    : t("copyPreview");
  const copiedPreviewLabel = hasSkippedEmptyBlocks
    ? t("copyPreviewCopiedWithSkippedEmptyFor", {
      name: templateName,
      count: formattedSkippedEmptyBlockCount,
    })
    : t("copyPreviewCopiedFor", { name: templateName });
  const copiedPreviewText = skippedEmptyBlockCount > 0
    ? t("copyPreviewCopiedWithSkippedEmpty")
    : t("copyPreviewCopied");
  const copyAllLabel = !hasCopyablePreviewContent
    ? t("copyPreviewEmptyFor", { name: templateName })
    : loading
      ? t("copyPreviewRefreshingFor", { name: templateName })
      : hasPreviewError
        ? t("copyPreviewStaleFor", { name: templateName })
        : copyAllBlockedByCopy
          ? t("copyPreviewBlockedByCopyFor", { name: templateName })
          : isAllCopyPending
            ? t("copyPreviewPendingFor", { name: templateName })
            : isAllCopied
              ? copiedPreviewLabel
              : copyablePreviewLabel;
  const copyAllText = !hasCopyablePreviewContent
    ? t("copyPreviewEmpty")
    : loading
      ? t("copyPreviewRefreshing")
      : hasPreviewError
        ? t("copyPreviewStale")
        : copyAllBlockedByCopy
          ? t("copyPreview")
          : isAllCopyPending
            ? t("copyPreviewPending")
            : isAllCopied
              ? copiedPreviewText
              : copyablePreviewText;

  async function handleCopyPreview() {
    const copyAttemptId = latestCopyAttemptRef.current + 1;
    latestCopyAttemptRef.current = copyAttemptId;
    clearCopyFeedbackResetTimer();
    setCopyStatus(null);
    setCopyAllStatus({
      kind: "pending",
      message: t("copyPreviewPendingFor", { name: templateName }),
    });
    try {
      if (typeof navigator === "undefined" || typeof navigator.clipboard?.writeText !== "function") {
        throw new Error(t("copyPreviewUnavailable"));
      }
      await navigator.clipboard.writeText(renderedPreviewText);
      if (copyAttemptId !== latestCopyAttemptRef.current) {
        return;
      }
      setCopyAllStatus({
        kind: "copied",
        message: copiedPreviewLabel,
      });
      scheduleCopyFeedbackReset(copyAttemptId);
    } catch (copyError) {
      if (copyAttemptId !== latestCopyAttemptRef.current) {
        return;
      }
      setCopyAllStatus({
        kind: "error",
        message: resolvePreviewCopyErrorMessage(copyError, t("copyPreviewFailed")),
      });
    }
  }

  async function handleCopyBlock(block: RenderedBlock) {
    const copyAttemptId = latestCopyAttemptRef.current + 1;
    latestCopyAttemptRef.current = copyAttemptId;
    clearCopyFeedbackResetTimer();
    setCopyAllStatus(null);
    setCopyStatus({
      blockId: block.block_id,
      kind: "pending",
      message: t("copyPreviewBlockPendingFor", { title: block.title }),
    });
    try {
      if (typeof navigator === "undefined" || typeof navigator.clipboard?.writeText !== "function") {
        throw new Error(t("copyPreviewBlockUnavailable"));
      }
      await navigator.clipboard.writeText(block.content);
      if (copyAttemptId !== latestCopyAttemptRef.current) {
        return;
      }
      setCopyStatus({
        blockId: block.block_id,
        kind: "copied",
        message: t("copyPreviewBlockCopiedFor", { title: block.title }),
      });
      scheduleCopyFeedbackReset(copyAttemptId);
    } catch (copyError) {
      if (copyAttemptId !== latestCopyAttemptRef.current) {
        return;
      }
      setCopyStatus({
        blockId: block.block_id,
        kind: "error",
        message: resolvePreviewCopyErrorMessage(copyError, t("copyPreviewBlockFailed")),
      });
    }
  }

  return (
    <section className="space-y-2" aria-busy={loading} aria-label={previewRegionLabel}>
      <PreviewHeader loading={loading} templateName={templateName} />
      {previewError}

      {/* Stats */}
      <div className="flex flex-wrap items-center gap-2">
        <Badge
          variant="outline"
          className="text-xs"
          data-testid="prompt-preview-total-chars"
          aria-label={totalCharsLabel}
          title={totalCharsLabel}
        >
          {t("stats.totalChars")}: {formattedTotalChars}
        </Badge>
        <Badge
          variant="outline"
          className="text-xs"
          data-testid="prompt-preview-total-tokens"
          aria-label={totalTokensLabel}
          title={totalTokensLabel}
        >
          {t("stats.totalTokens")}: {formattedTokenEstimate}
        </Badge>
        <Badge
          variant="outline"
          className="text-xs"
          data-testid="prompt-preview-total-blocks"
          aria-label={totalBlocksLabel}
          title={totalBlocksLabel}
        >
          {t("stats.totalBlocks")}: {formattedRenderedBlockCount}
        </Badge>
        {hasSkippedEmptyBlocks ? (
          <Badge
            variant="outline"
            className="text-xs"
            data-testid="prompt-preview-empty-blocks"
            aria-label={emptyBlocksLabel}
            title={emptyBlocksLabel}
          >
            {t("stats.emptyBlocks")}: {formattedSkippedEmptyBlockCount}
          </Badge>
        ) : null}
        <Badge
          variant="outline"
          className="text-xs"
          data-testid="prompt-preview-resolved-variables"
          aria-label={resolvedVariablesLabel}
          title={resolvedVariablesLabel}
        >
          {t("stats.resolvedVariables")}: {formattedResolvedVariableCount}
        </Badge>
        <Badge
          variant="outline"
          className={unresolvedVariablesClassName}
          data-testid="prompt-preview-unresolved-variables"
          aria-label={unresolvedVariablesLabel}
          title={unresolvedVariablesLabel}
        >
          {t("stats.unresolvedVariables")}: {formattedUnresolvedVariableCount}
        </Badge>
        {hasRenderedBlocks ? (
          <Button
            type="button"
            variant="ghost"
            size="xs"
            className="ml-auto"
            aria-label={copyAllLabel}
            aria-busy={showAllCopyPending}
            title={copyAllLabel}
            disabled={
              isAllCopyPending ||
              copyAllBlockedByCopy ||
              loading ||
              hasPreviewError ||
              !hasCopyablePreviewContent
            }
            onClick={() => void handleCopyPreview()}
          >
            {showAllCopyPending ? (
              <Loader2 aria-hidden="true" className="size-3 animate-spin" />
            ) : showAllCopied ? (
              <Check aria-hidden="true" className="size-3" />
            ) : (
              <Clipboard aria-hidden="true" className="size-3" />
            )}
            {copyAllText}
          </Button>
        ) : null}
      </div>
      {unresolvedVariablesWarning ? (
        <p
          role="status"
          aria-live="polite"
          data-testid="prompt-preview-unresolved-warning"
          title={unresolvedVariablesWarning}
          className="rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-foreground"
        >
          {unresolvedVariablesWarning}
        </p>
      ) : null}
      {copyAllStatus ? (
        <p
          role={copyAllStatus.kind === "error" ? "alert" : "status"}
          aria-live={copyAllStatus.kind === "error" ? "assertive" : "polite"}
          className={
            copyAllStatus.kind === "error"
              ? "text-xs text-destructive"
              : "text-xs text-muted-foreground"
          }
        >
          {copyAllStatus.message}
        </p>
      ) : null}

      {hasRenderedBlocks ? (
        <div className="space-y-2" role="list" aria-label={previewBlocksLabel}>
          {previewResult.rendered_blocks.map((block: RenderedBlock) => {
            const roleLabel = getPromptRoleLabel(t, block.role);
            const previewBlockLabel = t("previewBlockLabel", {
              role: roleLabel,
              title: block.title,
            });
            const hasCopyableBlockContent = hasCopyableRenderedContent(block.content);
            const isCopied = copyStatus?.blockId === block.block_id && copyStatus.kind === "copied";
            const isCopyPending = copyStatus?.blockId === block.block_id && copyStatus.kind === "pending";
            const blockCopyBlockedByCopy =
              !isCopyPending &&
              (isAllCopyPending ||
                (pendingBlockCopyId !== null && pendingBlockCopyId !== block.block_id));
            const showBlockCopyPending = !loading && !hasPreviewError && isCopyPending;
            const showBlockCopied = !loading && !hasPreviewError && isCopied;
            const blockCopyLabel = !hasCopyableBlockContent
              ? t("copyPreviewBlockEmptyFor", { title: block.title })
              : loading
                ? t("copyPreviewBlockRefreshingFor", { title: block.title })
                : hasPreviewError
                  ? t("copyPreviewBlockStaleFor", { title: block.title })
                  : blockCopyBlockedByCopy
                    ? t("copyPreviewBlockBlockedByCopyFor", { title: block.title })
                    : isCopied
                      ? t("copyPreviewBlockCopiedFor", { title: block.title })
                      : isCopyPending
                        ? t("copyPreviewBlockPendingFor", { title: block.title })
                        : t("copyPreviewBlockFor", { title: block.title });
            const blockCopyText = !hasCopyableBlockContent
              ? t("copyPreviewBlockEmpty")
              : loading
                ? t("copyPreviewBlockRefreshing")
                : hasPreviewError
                  ? t("copyPreviewBlockStale")
                  : blockCopyBlockedByCopy
                    ? t("copyPreviewBlock")
                    : isCopied
                      ? t("copyPreviewBlockCopied")
                      : isCopyPending
                        ? t("copyPreviewBlockPending")
                        : t("copyPreviewBlock");
            const blockCopyStatus = copyStatus?.blockId === block.block_id ? copyStatus : null;

            return (
              <Card
                key={block.block_id}
                role="listitem"
                aria-label={previewBlockLabel}
                title={previewBlockLabel}
              >
                <CardContent className="p-3">
                  <div className="mb-1 flex min-w-0 items-center gap-2">
                    <Badge variant="outline" className="shrink-0 text-xs">{roleLabel}</Badge>
                    <span className="min-w-0 truncate text-xs font-medium" title={block.title}>
                      {block.title}
                    </span>
                    <Button
                      type="button"
                      variant="ghost"
                      size="xs"
                      className="ml-auto"
                      aria-label={blockCopyLabel}
                      aria-busy={showBlockCopyPending}
                      title={blockCopyLabel}
                      disabled={
                        isCopyPending ||
                        blockCopyBlockedByCopy ||
                        loading ||
                        hasPreviewError ||
                        !hasCopyableBlockContent
                      }
                      onClick={() => void handleCopyBlock(block)}
                    >
                      {showBlockCopyPending ? (
                        <Loader2 aria-hidden="true" className="size-3 animate-spin" />
                      ) : showBlockCopied ? (
                        <Check aria-hidden="true" className="size-3" />
                      ) : (
                        <Clipboard aria-hidden="true" className="size-3" />
                      )}
                      {blockCopyText}
                    </Button>
                  </div>
                  <pre className="text-xs whitespace-pre-wrap font-mono text-muted-foreground">
                    {renderPreviewContent(block, t)}
                  </pre>
                  {blockCopyStatus ? (
                    <p
                      role={blockCopyStatus.kind === "error" ? "alert" : "status"}
                      aria-live={blockCopyStatus.kind === "error" ? "assertive" : "polite"}
                      className={
                        blockCopyStatus.kind === "error"
                          ? "mt-2 text-xs text-destructive"
                          : "mt-2 text-xs text-muted-foreground"
                      }
                    >
                      {blockCopyStatus.message}
                    </p>
                  ) : null}
                </CardContent>
              </Card>
            );
          })}
        </div>
      ) : (
        <div
          role="status"
          aria-live="polite"
          aria-labelledby={emptyPreviewTitleId}
          aria-describedby={emptyPreviewDetailId}
          className="rounded-md border border-dashed border-border bg-muted/30 px-3 py-2 text-xs"
        >
          <p id={emptyPreviewTitleId} className="font-medium text-foreground">
            {emptyPreviewTitle}
          </p>
          <p id={emptyPreviewDetailId} className="mt-1 text-muted-foreground">
            {t("previewEmptyDescription")}
          </p>
        </div>
      )}
    </section>
  );
}

function EmptyBlocksState({
  onAdd,
  readOnly = false,
  actionBusy = false,
  templateName,
}: {
  onAdd?: () => void;
  readOnly?: boolean;
  actionBusy?: boolean;
  templateName: string;
}) {
  const t = useTranslations("prompts.editor");
  const titleId = useId();
  const detailId = useId();
  const title = t("emptyTitleFor", { name: templateName });
  const description = readOnly
    ? t("emptyReadOnlyDescriptionFor", { name: templateName })
    : t("emptyDescriptionFor", { name: templateName });
  const actionLabel = actionBusy
    ? t("addingBlockFor", { name: templateName })
    : t("addFirstBlockFor", { name: templateName });
  const actionText = actionBusy ? t("addingBlock") : t("addFirstBlock");

  return (
    <div
      role="status"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="flex flex-col items-center justify-center py-16 space-y-4"
    >
      <div className="rounded-full bg-muted p-4">
        <FileText aria-hidden="true" className="size-8 text-muted-foreground" />
      </div>
      <div className="text-center space-y-1">
        <p id={titleId} className="text-sm font-medium">{title}</p>
        <p id={detailId} className="text-xs text-muted-foreground">{description}</p>
      </div>
      {!readOnly && onAdd ? (
        <Button
          type="button"
          title={actionLabel}
          aria-label={actionLabel}
          aria-busy={actionBusy}
          disabled={actionBusy}
          onClick={onAdd}
        >
          {actionBusy ? (
            <Loader2 aria-hidden="true" className="size-4 mr-1 animate-spin" />
          ) : (
            <Plus aria-hidden="true" className="size-4 mr-1" />
          )}
          {actionText}
        </Button>
      ) : null}
    </div>
  );
}

export { PromptPreview, EmptyBlocksState };
