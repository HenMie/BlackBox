"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { FileIcon, Download, Sparkles, X } from "lucide-react";
import { getMediaUrl } from "@/hooks/use-media";
import type { MediaAttachment, ImageJobState } from "@/stores/chat-store";
import { useChatStore } from "@/stores/chat-store";
import { useTableFill, type FillInstruction } from "@/hooks/use-table-fill";
import { TableFillPreview } from "@/components/memory/table-fill-preview";
import { MarkdownRenderer } from "./markdown-renderer";

interface ContentBlockProps {
  content: string;
  media?: MediaAttachment[];
  imageJobs?: Record<string, ImageJobState>;
  metadata?: Record<string, unknown> | null;
  messageId?: string;
  isStreaming?: boolean;
}

export function ContentBlock({ content, media, imageJobs, metadata, messageId, isStreaming }: ContentBlockProps) {
  const t = useTranslations("memory");
  const pendingEdits = useChatStore((s) => messageId ? s.pendingTableEdits[messageId] : undefined);
  const clearPendingTableEdits = useChatStore((s) => s.clearPendingTableEdits);
  const characterId = useChatStore((s) => {
    const convId = s.currentConversationId;
    return convId ? s.conversations.find((c) => c.id === convId)?.character_id : undefined;
  });

  const stickerMediaId = metadata?.sticker_id
    ? media?.[0]?.media_asset_id
    : null;
  const aiStickerIds = (metadata?.sticker_ids as string[] | undefined) ?? [];

  // User sticker: single 120x120 image, skip text
  if (stickerMediaId) {
    return (
      <div>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={getMediaUrl(stickerMediaId)}
          alt="sticker"
          className="h-[120px] w-[120px] object-contain"
        />
      </div>
    );
  }

  const images = media?.filter((m) => m.mime_type.startsWith("image/")) ?? [];
  const files = media?.filter((m) => !m.mime_type.startsWith("image/")) ?? [];

  return (
    <div className="space-y-2">
      {/* Markdown-rendered content */}
      {content && (
        <MarkdownRenderer
          content={content}
          isStreaming={isStreaming}
          imageJobs={imageJobs}
        />
      )}

      {/* Image grid */}
      {images.length > 0 && (
        aiStickerIds.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {images.map((img) => (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                key={img.id}
                src={getMediaUrl(img.media_asset_id)}
                alt="sticker"
                className="h-[120px] w-[120px] object-contain"
              />
            ))}
          </div>
        ) : (
          <div
            className={
              images.length === 1
                ? "grid grid-cols-1"
                : images.length === 2
                  ? "grid grid-cols-2 gap-1"
                  : "grid grid-cols-3 gap-1"
            }
          >
            {images.map((img) => (
              <a
                key={img.id}
                href={getMediaUrl(img.media_asset_id)}
                target="_blank"
                rel="noopener noreferrer"
                className="block overflow-hidden rounded-md"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={getMediaUrl(img.media_asset_id)}
                  alt={img.filename}
                  className="h-auto w-full object-cover transition-transform hover:scale-105"
                  loading="lazy"
                />
              </a>
            ))}
          </div>
        )
      )}

      {/* File cards */}
      {files.length > 0 && (
        <div className="space-y-1">
          {files.map((file) => (
            <a
              key={file.id}
              href={getMediaUrl(file.media_asset_id)}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 rounded-md border bg-muted/30 px-3 py-2 text-sm transition-colors hover:bg-muted/50"
            >
              <FileIcon className="size-4 shrink-0 text-muted-foreground" />
              <span className="flex-1 truncate">{file.filename}</span>
              <Download className="size-4 shrink-0 text-muted-foreground" />
            </a>
          ))}
        </div>
      )}

      {/* Table edit suggestions */}
      {pendingEdits && pendingEdits.length > 0 && messageId && characterId && (
        <TableEditSuggestionCard
          edits={pendingEdits}
          characterId={characterId}
          onDismiss={() => clearPendingTableEdits(messageId)}
        />
      )}
    </div>
  );
}

// ---- Table edit suggestion card ----

function TableEditSuggestionCard({
  edits,
  characterId,
  onDismiss,
}: {
  edits: FillInstruction[];
  characterId: string;
  onDismiss: () => void;
}) {
  const t = useTranslations("memory");
  const [previewOpen, setPreviewOpen] = useState(false);
  const { applying, applyResult, error, apply, reset } = useTableFill(characterId);

  const response = { instructions: edits };

  function handleClose() {
    setPreviewOpen(false);
    if (applyResult) {
      onDismiss();
    }
    reset();
  }

  async function handleApply() {
    await apply(edits);
  }

  return (
    <>
      <div className="relative">
        <button
          type="button"
          onClick={() => setPreviewOpen(true)}
          className="flex items-center gap-2 rounded-lg border border-dashed border-primary/30 bg-primary/5 px-3 py-2 text-sm text-primary hover:bg-primary/10 transition-colors w-full text-left"
        >
          <Sparkles className="h-4 w-4 shrink-0" />
          <span>{t("aiTableFill")} ({edits.length})</span>
        </button>
        <button
          type="button"
          onClick={onDismiss}
          className="absolute -top-1.5 -right-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-muted text-muted-foreground hover:bg-destructive hover:text-destructive-foreground transition-colors"
        >
          <X className="h-3 w-3" />
        </button>
      </div>
      <TableFillPreview
        open={previewOpen}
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
