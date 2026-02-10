"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { useTranslations } from "next-intl";
import { Send, Paperclip, X, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { StickerPicker } from "@/components/sticker-picker";
import { cn } from "@/lib/utils";
import { useMediaUpload, getMediaUrl, type MediaAsset } from "@/hooks/use-media";
import type { Sticker } from "@/hooks/use-stickers";
import type { SendMessagePayload } from "@/stores/chat-store";

interface ChatInputProps {
  onSend: (payload: SendMessagePayload) => void;
  disabled?: boolean;
  className?: string;
}

interface QueuedAttachment {
  asset: MediaAsset;
  type: "image" | "sticker" | "file";
  stickerId?: string;
}

export function ChatInput({ onSend, disabled, className }: ChatInputProps) {
  const [attachments, setAttachments] = useState<QueuedAttachment[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);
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
          "prose prose-sm dark:prose-invert max-w-none focus:outline-none min-h-[40px] max-h-[160px] overflow-y-auto px-3 py-2",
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

    // Collect sticker_id (only the first sticker)
    const stickerAttachment = attachments.find((a) => a.type === "sticker");
    if (stickerAttachment?.stickerId) {
      payload.sticker_id = stickerAttachment.stickerId;
    }

    // Collect media_asset_ids (non-sticker attachments)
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

  // Keep sendRef in sync so the keydown handler always calls the latest version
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

  return (
    <div className={cn("border-t border-border bg-background/70 glass", className)}>
      {/* Attachment Preview Area */}
      {attachments.length > 0 && (
        <div className="flex flex-wrap gap-2 border-b px-3 py-2">
          {attachments.map((att, i) => (
            <div
              key={`${att.asset.id}-${i}`}
              className="group relative"
            >
              {att.type === "image" || att.type === "sticker" ? (
                <div className="relative h-16 w-16 overflow-hidden rounded-md border bg-muted">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={getMediaUrl(att.asset.id)}
                    alt={att.asset.filename}
                    className="h-full w-full object-cover"
                  />
                </div>
              ) : (
                <div className="flex h-16 items-center gap-2 rounded-md border bg-muted/30 px-3">
                  <Paperclip className="size-4 shrink-0 text-muted-foreground" />
                  <span className="max-w-[100px] truncate text-xs">
                    {att.asset.filename}
                  </span>
                </div>
              )}
              <button
                onClick={() => removeAttachment(i)}
                className="absolute -right-1.5 -top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-destructive text-destructive-foreground md:opacity-0 transition-opacity md:group-hover:opacity-100"
              >
                <X className="size-3" />
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Input Area */}
      <div className="flex items-end gap-2 px-3 py-2">
        {/* File upload button */}
        <Button
          variant="ghost"
          size="icon"
          className="shrink-0"
          onClick={() => fileInputRef.current?.click()}
          disabled={disabled || uploading}
        >
          {uploading ? (
            <Loader2 className="size-5 animate-spin" />
          ) : (
            <Paperclip className="size-5" />
          )}
        </Button>
        <input
          ref={fileInputRef}
          type="file"
          multiple
          className="hidden"
          onChange={(e) => handleFileSelect(e.target.files)}
        />

        {/* Sticker picker */}
        <StickerPicker
          onSelect={handleStickerSelect}
          className="shrink-0"
        />

        {/* TipTap Editor */}
        <div className="min-w-0 flex-1 rounded-2xl border bg-muted/40 transition-all focus-within:border-primary focus-within:bg-muted/60 focus-within:shadow-sm">
          <EditorContent editor={editor} />
        </div>

        {/* Send button */}
        <Button
          size="icon"
          className="shrink-0 rounded-full h-10 w-10 shadow-sm"
          onClick={handleSend}
          disabled={disabled || uploading}
        >
          <Send className="size-4" />
        </Button>
      </div>
    </div>
  );
}
