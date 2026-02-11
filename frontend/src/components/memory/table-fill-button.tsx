"use client";

import { useTranslations } from "next-intl";
import { Sparkles, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useTableFill } from "@/hooks/use-table-fill";
import { TableFillPreview } from "@/components/memory/table-fill-preview";
import { useState } from "react";

interface TableFillButtonProps {
  characterId: string;
  conversationId?: string;
}

export function TableFillButton({ characterId, conversationId }: TableFillButtonProps) {
  const t = useTranslations("memory");
  const { generating, applying, response, applyResult, error, generate, apply, reset } = useTableFill(characterId);
  const [previewOpen, setPreviewOpen] = useState(false);

  async function handleClick() {
    await generate(conversationId);
    setPreviewOpen(true);
  }

  function handleClose() {
    setPreviewOpen(false);
    reset();
  }

  async function handleApply() {
    if (!response) return;
    await apply(response.instructions);
  }

  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        className="gap-1.5 text-xs text-muted-foreground h-7"
        onClick={handleClick}
        disabled={generating}
      >
        {generating ? (
          <Loader2 className="h-3 w-3 animate-spin" />
        ) : (
          <Sparkles className="h-3 w-3" />
        )}
        {generating ? t("generating") : t("aiTableFill")}
      </Button>
      <TableFillPreview
        open={previewOpen && !!response}
        onOpenChange={(open) => { if (!open) handleClose(); }}
        response={response}
        onApply={handleApply}
        applying={applying}
        applyResult={applyResult}
        error={error}
      />
    </>
  );
}
