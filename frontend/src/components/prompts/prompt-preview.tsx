"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { FileText, Plus } from "lucide-react";
import {
  type RenderPreviewResult,
  type RenderedBlock,
} from "@/hooks/use-prompts";

function PromptPreview({
  previewResult,
  loading,
  onRefresh,
}: {
  previewResult: RenderPreviewResult | null;
  loading: boolean;
  onRefresh: () => void;
}) {
  const t = useTranslations("prompts.editor");

  if (!previewResult) {
    return (
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-medium">{t("previewTitle")}</h3>
          <Button variant="outline" size="sm" onClick={onRefresh} disabled={loading}>
            {loading ? "..." : t("refresh")}
          </Button>
        </div>
        {loading ? (
          <p className="text-xs text-muted-foreground animate-pulse">{t("previewHint")}</p>
        ) : (
          <p className="text-xs text-muted-foreground">{t("previewHint")}</p>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium">{t("previewTitle")}</h3>
        <Button variant="outline" size="sm" onClick={onRefresh} disabled={loading}>
          {loading ? "..." : t("refresh")}
        </Button>
      </div>

      {/* Token Stats */}
      <div className="flex flex-wrap gap-2">
        <Badge variant="outline" className="text-xs">
          {t("stats.totalChars")}: {previewResult.total_chars}
        </Badge>
        <Badge variant="outline" className="text-xs">
          {t("stats.estimatedTokens")}: {previewResult.estimated_tokens}
        </Badge>
        {previewResult.trimmed && (
          <Badge variant="destructive" className="text-xs">
            {t("stats.trimmedWarning")}
          </Badge>
        )}
      </div>

      <div className="space-y-2 max-h-96 overflow-y-auto">
        {previewResult.rendered_blocks.map((block: RenderedBlock) => (
          <Card key={block.block_id} className={block.trimmed ? "opacity-50" : ""}>
            <CardContent className="p-3">
              <div className="flex items-center gap-2 mb-1">
                <Badge variant="outline" className="text-xs">{block.role}</Badge>
                <span className="text-xs font-medium">{block.title}</span>
                {block.trimmed && (
                  <Badge variant="destructive" className="text-xs">{t("trimmed")}</Badge>
                )}
              </div>
              <pre className="text-xs whitespace-pre-wrap font-mono text-muted-foreground">
                {block.content}
              </pre>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}

function EmptyBlocksState({ onAdd }: { onAdd: () => void }) {
  const t = useTranslations("prompts.editor");
  return (
    <div className="flex flex-col items-center justify-center py-16 space-y-4">
      <div className="rounded-full bg-muted p-4">
        <FileText className="size-8 text-muted-foreground" />
      </div>
      <div className="text-center space-y-1">
        <p className="text-sm font-medium">{t("emptyTitle")}</p>
        <p className="text-xs text-muted-foreground">{t("emptyDescription")}</p>
      </div>
      <Button onClick={onAdd}>
        <Plus className="size-4 mr-1" />
        {t("addFirstBlock")}
      </Button>
    </div>
  );
}

export { PromptPreview, EmptyBlocksState };
