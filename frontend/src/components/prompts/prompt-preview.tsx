"use client";

import { useId } from "react";
import { useTranslations } from "next-intl";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { FileText, Plus, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  type RenderPreviewResult,
  type RenderedBlock,
  type RenderedSegment,
} from "@/hooks/use-prompts";

function renderPreviewContent(block: RenderedBlock) {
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

    return (
      <span key={index} className={segmentClassName}>
        {segment.text}
        {segment.full_key && (
          <span className={keyClassName}>
            {segment.full_key}
          </span>
        )}
      </span>
    );
  });
}

function PreviewHeader({ loading }: { loading: boolean }) {
  const t = useTranslations("prompts.editor");

  return (
    <div className="flex items-center gap-2">
      <h3 className="text-sm font-medium">{t("previewTitle")}</h3>
      {loading ? (
        <span
          role="status"
          aria-live="polite"
          aria-label={t("previewLoading")}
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
}: {
  previewResult: RenderPreviewResult | null;
  loading: boolean;
  error?: string | null;
}) {
  const t = useTranslations("prompts.editor");
  const previewErrorTitleId = useId();
  const previewErrorDetailId = useId();
  const pendingTitleId = useId();
  const pendingDetailId = useId();
  const emptyPreviewTitleId = useId();
  const emptyPreviewDetailId = useId();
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

  if (!previewResult) {
    return (
      <section className="space-y-2" aria-busy={loading} aria-label={t("previewRegion")}>
        <PreviewHeader loading={loading} />
        {previewError}
        <div
          role="status"
          aria-live="polite"
          aria-labelledby={pendingTitleId}
          aria-describedby={pendingDetailId}
          className="rounded-md border border-dashed border-border bg-muted/30 px-3 py-2 text-xs"
        >
          <p id={pendingTitleId} className="font-medium text-foreground">
            {t("previewPendingTitle")}
          </p>
          <p id={pendingDetailId} className="mt-1 text-muted-foreground">
            {t("previewPendingDescription")}
          </p>
        </div>
      </section>
    );
  }

  const hasRenderedBlocks = previewResult.rendered_blocks.length > 0;

  return (
    <section className="space-y-2" aria-busy={loading} aria-label={t("previewRegion")}>
      <PreviewHeader loading={loading} />
      {previewError}

      {/* Stats */}
      <div className="flex flex-wrap gap-2">
        <Badge
          variant="outline"
          className="text-xs"
          data-testid="prompt-preview-total-chars"
        >
          {t("stats.totalChars")}: {previewResult.total_chars.toLocaleString()}
        </Badge>
        <Badge
          variant="outline"
          className="text-xs"
          data-testid="prompt-preview-total-tokens"
        >
          {t("stats.totalTokens")}: {previewResult.total_token_estimate.toLocaleString()}
        </Badge>
      </div>

      {hasRenderedBlocks ? (
        <div className="space-y-2" role="list" aria-label={t("previewBlocks")}>
          {previewResult.rendered_blocks.map((block: RenderedBlock) => (
            <Card
              key={block.block_id}
              role="listitem"
              aria-label={t("previewBlockLabel", { role: block.role, title: block.title })}
            >
              <CardContent className="p-3">
                <div className="flex items-center gap-2 mb-1">
                  <Badge variant="outline" className="text-xs">{block.role}</Badge>
                  <span className="text-xs font-medium">{block.title}</span>
                </div>
                <pre className="text-xs whitespace-pre-wrap font-mono text-muted-foreground">
                  {renderPreviewContent(block)}
                </pre>
              </CardContent>
            </Card>
          ))}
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
            {t("previewEmptyTitle")}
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
}: {
  onAdd?: () => void;
  readOnly?: boolean;
  actionBusy?: boolean;
}) {
  const t = useTranslations("prompts.editor");
  const titleId = useId();
  const detailId = useId();
  const description = readOnly ? t("emptyReadOnlyDescription") : t("emptyDescription");
  const actionLabel = actionBusy ? t("addingBlock") : t("addFirstBlock");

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
        <p id={titleId} className="text-sm font-medium">{t("emptyTitle")}</p>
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
          {actionLabel}
        </Button>
      ) : null}
    </div>
  );
}

export { PromptPreview, EmptyBlocksState };
