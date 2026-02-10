"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { useTranslations } from "next-intl";
import { Send, Paperclip, X, Loader2, Plus, Image, Brain } from "lucide-react";
import { cn } from "@/lib/utils";
import { StickerPicker } from "@/components/sticker-picker";
import { MemoryDrawer } from "@/components/memory-drawer";
import { useMediaUpload, getMediaUrl, type MediaAsset } from "@/hooks/use-media";
import type { Sticker } from "@/hooks/use-stickers";
import type { SendMessagePayload } from "@/stores/chat-store";

interface ChatInputProps {
  onSend: (payload: SendMessagePayload) => void;
  disabled?: boolean;
  className?: string;
  characterId?: string | null;
}

interface QueuedAttachment {
  asset: MediaAsset;
  type: "image" | "sticker" | "file";
  stickerId?: string;
}

export function ChatInput({ onSend, disabled, className, characterId }: ChatInputProps) {
  const [attachments, setAttachments] = useState<QueuedAttachment[]>([]);
  const [showAttachMenu, setShowAttachMenu] = useState(false);
  const [memoryOpen, setMemoryOpen] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const { upload, uploading } = useMediaUpload();
  const sendRef = useRef<() => void>(() => {});
  const t = useTranslations("chat");

  const editor = useEditor({
    immediatelyRender: false,
    extensions: [
      StarterKit.configure({
        heading: false,
        blockquote: false,
        codeBlock: false,
        horizontalRule: false,
        listItem: false,
        bulletList: false,
        orderedList: false,
      }),
      Placeholder.configure({
        placeholder: t("inputPlaceholder"),
      }),
    ],
    editorProps: {
      attributes: {
        class:
          "prose prose-sm dark:prose-invert max-w-none focus:outline-none min-h-[60px] max-h-[160px] overflow-y-auto text-[15px] leading-relaxed",
      },
      handleKeyDown: (_view, event) => {
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          sendRef.current();
          return true;
        }
        return false;
      },
    },
  });

  const handleSend = useCallback(() => {
    if (disabled || uploading) return;

    const text = editor?.getText().trim() || "";
    const hasAttachments = attachments.length > 0;

    if (!text && !hasAttachments) return;

    const payload: SendMessagePayload = {};
    if (text) payload.content = text;

    const stickerAttachment = attachments.find((a) => a.type === "sticker");
    if (stickerAttachment?.stickerId) {
      payload.sticker_id = stickerAttachment.stickerId;
    }

    const mediaIds = attachments
      .filter((a) => a.type !== "sticker")
      .map((a) => a.asset.id);
    if (mediaIds.length > 0) {
      payload.media_asset_ids = mediaIds;
    }

    onSend(payload);
    editor?.commands.clearContent();
    setAttachments([]);
  }, [editor, attachments, disabled, uploading, onSend]);

  useEffect(() => {
    sendRef.current = handleSend;
  }, [handleSend]);

  const handleFileSelect = useCallback(
    async (files: FileList | null) => {
      if (!files?.length) return;
      for (const file of Array.from(files)) {
        const asset = await upload(file);
        if (asset) {
          const type = asset.mime_type.startsWith("image/") ? "image" : "file";
          setAttachments((prev) => [...prev, { asset, type }]);
        }
      }
    },
    [upload],
  );

  const handleStickerSelect = useCallback((sticker: Sticker) => {
    setAttachments((prev) => [
      ...prev,
      {
        asset: {
          id: sticker.media_asset_id,
          filename: sticker.label,
          mime_type: "image/png",
          file_size: 0,
          checksum: "",
          width: null,
          height: null,
          created_at: "",
        },
        type: "sticker",
        stickerId: sticker.id,
      },
    ]);
  }, []);

  const removeAttachment = useCallback((index: number) => {
    setAttachments((prev) => prev.filter((_, i) => i !== index));
  }, []);

  const hasContent = !!editor?.getText().trim() || attachments.length > 0;

  return (
    <div className={cn("px-3 pb-3 pt-1.5 sm:px-4 sm:pb-4", className)}>
      <div className="relative mx-auto w-full max-w-3xl">
        {/* Gradient border glow */}
        <div className="absolute -inset-px rounded-2xl bg-gradient-to-b from-border to-transparent opacity-60 pointer-events-none" />

        {/* Main container */}
        <div className="relative rounded-2xl bg-card/80 glass ring-1 ring-border shadow-lg dark:shadow-black/30">
          {/* Attachment Preview Area */}
          {attachments.length > 0 && (
            <div className="flex flex-wrap gap-2 border-b border-border/50 px-4 py-2.5">
              {attachments.map((att, i) => (
                <div
                  key={`${att.asset.id}-${i}`}
                  className="group relative"
                >
                  {att.type === "image" || att.type === "sticker" ? (
                    <div className="relative h-14 w-14 overflow-hidden rounded-xl border border-border/50 bg-muted/30">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={getMediaUrl(att.asset.id)}
                        alt={att.asset.filename}
                        className="h-full w-full object-cover"
                      />
                    </div>
                  ) : (
                    <div className="flex h-14 items-center gap-2 rounded-xl border border-border/50 bg-muted/20 px-3">
                      <Paperclip className="size-3.5 shrink-0 text-muted-foreground" />
                      <span className="max-w-[80px] truncate text-xs text-muted-foreground">
                        {att.asset.filename}
                      </span>
                    </div>
                  )}
                  <button
                    onClick={() => removeAttachment(i)}
                    className="absolute -right-1.5 -top-1.5 flex size-5 items-center justify-center rounded-full bg-destructive text-destructive-foreground shadow-sm transition-opacity md:opacity-0 md:group-hover:opacity-100"
                  >
                    <X className="size-3" />
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Editor Area */}
          <div className="px-4 pt-4 pb-2">
            <EditorContent editor={editor} />
          </div>

          {/* Toolbar */}
          <div className="flex items-center justify-between px-3 pb-3 pt-0.5">
            {/* Left: Attach + Sticker */}
            <div className="flex items-center gap-0.5">
              {/* Attach menu */}
              <div className="relative">
                <button
                  onClick={() => setShowAttachMenu(!showAttachMenu)}
                  disabled={disabled || uploading}
                  className="flex size-8 items-center justify-center rounded-full bg-muted/50 text-muted-foreground transition-all duration-200 hover:bg-muted hover:text-foreground active:scale-95 disabled:opacity-50"
                >
                  {uploading ? (
                    <Loader2 className="size-4 animate-spin" />
                  ) : (
                    <Plus className={cn("size-4 transition-transform duration-200", showAttachMenu && "rotate-45")} />
                  )}
                </button>

                {showAttachMenu && (
                  <>
                    <div className="fixed inset-0 z-40" onClick={() => setShowAttachMenu(false)} />
                    <div className="absolute bottom-full left-0 mb-2 z-50 min-w-[160px] rounded-xl border border-border bg-popover/95 glass shadow-xl overflow-hidden animate-in fade-in slide-in-from-bottom-2 duration-200">
                      <div className="p-1">
                        <button
                          onClick={() => {
                            fileInputRef.current?.click();
                            setShowAttachMenu(false);
                          }}
                          className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
                        >
                          <Paperclip className="size-4" />
                          <span>{t("uploadFile")}</span>
                        </button>
                        <button
                          onClick={() => {
                            imageInputRef.current?.click();
                            setShowAttachMenu(false);
                          }}
                          className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
                        >
                          <Image className="size-4" />
                          <span>{t("addImage")}</span>
                        </button>
                      </div>
                    </div>
                  </>
                )}
              </div>

              {/* Hidden file inputs */}
              <input
                ref={fileInputRef}
                type="file"
                multiple
                className="hidden"
                onChange={(e) => handleFileSelect(e.target.files)}
              />
              <input
                ref={imageInputRef}
                type="file"
                multiple
                accept="image/*"
                className="hidden"
                onChange={(e) => handleFileSelect(e.target.files)}
              />

              {/* Sticker picker */}
              <StickerPicker
                onSelect={handleStickerSelect}
                className="size-8 rounded-full text-muted-foreground hover:bg-muted hover:text-foreground"
              />

              {/* Memory drawer trigger */}
              {characterId && (
                <button
                  onClick={() => setMemoryOpen(true)}
                  className="flex size-8 items-center justify-center rounded-full text-muted-foreground transition-all duration-200 hover:bg-muted hover:text-foreground active:scale-95"
                >
                  <Brain className="size-4" />
                </button>
              )}
            </div>

            {/* Spacer */}
            <div className="flex-1" />

            {/* Right: Send */}
            <button
              onClick={handleSend}
              disabled={disabled || uploading || !hasContent}
              className="flex items-center gap-2 rounded-full bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow-md transition-all duration-200 hover:bg-primary/85 active:scale-95 disabled:opacity-40 disabled:cursor-not-allowed disabled:shadow-none dark:shadow-[0_0_16px_hsl(var(--primary)/0.25)]"
            >
              <span className="hidden sm:inline">{t("send")}</span>
              <Send className="size-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Memory bottom drawer */}
      {characterId && (
        <MemoryDrawer
          characterId={characterId}
          open={memoryOpen}
          onOpenChange={setMemoryOpen}
        />
      )}
    </div>
  );
}
