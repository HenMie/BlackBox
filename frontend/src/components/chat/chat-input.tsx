"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { useTranslations } from "next-intl";
import { Send, Paperclip, X, Loader2, Plus, ImageIcon, Brain } from "lucide-react";
import { toast } from "sonner";

import { cn } from "@/lib/utils";
import dynamic from "next/dynamic";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import { useMediaUpload, getMediaUrl, type MediaAsset } from "@/hooks/use-media";

const StickerPicker = dynamic(
  () => import("@/components/sticker-picker").then(m => ({ default: m.StickerPicker })),
  { ssr: false, loading: () => <span className="inline-flex size-8" /> }
);
import type { Sticker } from "@/hooks/use-stickers";
import type { SendMessagePayload } from "@/stores/chat-store";

interface ChatInputProps {
  onSend: (payload: SendMessagePayload) => void;
  disabled?: boolean;
  className?: string;
  characterId?: string | null;
  onMemoryOpen?: () => void;
}

interface QueuedAttachment {
  asset: MediaAsset;
  type: "image" | "sticker" | "file";
  stickerId?: string;
}

function resolveAttachmentType(mimeType: string): "image" | "file" {
  return mimeType.startsWith("image/") ? "image" : "file";
}

function extractClipboardFiles(clipboardData: DataTransfer | null): File[] {
  if (!clipboardData) return [];

  const filesFromItems = Array.from(clipboardData.items ?? [])
    .filter((item) => item.kind === "file")
    .map((item) => item.getAsFile())
    .filter((file): file is File => file !== null);

  if (filesFromItems.length > 0) {
    return filesFromItems;
  }

  return Array.from(clipboardData.files ?? []);
}

export function ChatInput({ onSend, disabled, className, characterId, onMemoryOpen }: ChatInputProps) {
  const [attachments, setAttachments] = useState<QueuedAttachment[]>([]);
  const [hasText, setHasText] = useState(false);
  const [showAttachMenu, setShowAttachMenu] = useState(false);
  const [queuedUploadBatches, setQueuedUploadBatches] = useState(0);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const uploadQueueRef = useRef<Promise<void>>(Promise.resolve());
  const { upload, uploading } = useMediaUpload();
  const sendRef = useRef<() => void>(() => {});
  const t = useTranslations("chat");
  const tc = useTranslations("common");
  const tu = useTranslations("upload");

  const uploadFiles = useCallback(
    async (files: File[]) => {
      if (files.length === 0) return;

      let hasFailure = false;
      for (const file of files) {
        const asset = await upload(file);
        if (!asset) {
          hasFailure = true;
          continue;
        }

        const type = resolveAttachmentType(asset.mime_type);
        setAttachments((prev) => [...prev, { asset, type }]);
      }

      if (hasFailure) {
        toast.error(tu("uploadFailed"));
      }
    },
    [tu, upload],
  );

  const enqueueUpload = useCallback(
    (files: File[]) => {
      if (disabled || files.length === 0) return;

      setQueuedUploadBatches((prev) => prev + 1);
      uploadQueueRef.current = uploadQueueRef.current
        .catch((error: unknown) => {
          console.error("Previous queued upload failed", error);
        })
        .then(() => uploadFiles(files))
        .finally(() => {
          setQueuedUploadBatches((prev) => Math.max(0, prev - 1));
        });
    },
    [disabled, uploadFiles],
  );
  const isUploadingFiles = uploading || queuedUploadBatches > 0;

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
    onUpdate: ({ editor: e }) => {
      setHasText(!!e.getText().trim());
    },
    editorProps: {
      attributes: {
        class:
          "prose prose-sm dark:prose-invert max-w-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 min-h-[60px] max-h-[180px] overflow-y-auto [font-size:var(--font-size-body-lg)] leading-[1.9] tracking-[0.005em]",
      },
      handleKeyDown: (_view, event) => {
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          sendRef.current();
          return true;
        }
        return false;
      },
      handlePaste: (_view, event) => {
        const files = extractClipboardFiles(event.clipboardData);
        if (files.length === 0) return false;

        enqueueUpload(files);
        // Keep default text paste behavior while uploading clipboard files.
        return false;
      },
    },
  });

  const handleSend = useCallback(() => {
    if (disabled || isUploadingFiles) return;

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
    setHasText(false);
    setAttachments([]);
  }, [editor, attachments, disabled, isUploadingFiles, onSend]);

  useEffect(() => {
    sendRef.current = handleSend;
  }, [handleSend]);

  const handleFileSelect = useCallback(
    (files: FileList | null) => {
      if (!files?.length) return;
      enqueueUpload(Array.from(files));
    },
    [enqueueUpload],
  );

  const handleStickerSelect = useCallback((sticker: Sticker) => {
    setAttachments((prev) => [
      ...prev,
      {
        asset: {
          id: sticker.media_asset_id,
          filename: sticker.tags.split(",")[0]?.trim() || "sticker",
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

  const hasContent = hasText || attachments.length > 0;

  return (
    <div className={cn("px-3 pb-3 pt-2 sm:px-4 sm:pb-4", className)}>
      <div className="relative mx-auto w-full max-w-3xl pt-3">
        <div className="relative overflow-hidden rounded-[0.9rem] border border-transparent bg-transparent shadow-none before:absolute before:inset-x-4 before:top-0 before:h-px before:bg-[linear-gradient(90deg,transparent,var(--ink-blue),transparent)] before:opacity-20">
          {/* Attachment Preview Area */}
          {attachments.length > 0 && (
            <div className="flex flex-wrap gap-2 px-3 pb-2 pt-3">
              {attachments.map((att, i) => (
                <div
                  key={`${att.asset.id}-${i}`}
                  className="group relative"
                >
                  {att.type === "image" || att.type === "sticker" ? (
                    <div className="relative h-14 w-14 overflow-hidden rounded-[0.9rem] bg-paper/40 shadow-[inset_0_0_0_1px_oklch(0.8_0.01_70/0.06)]">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={getMediaUrl(att.asset.id)}
                        alt={att.asset.filename}
                        width={56}
                        height={56}
                        loading="lazy"
                        className="h-full w-full object-cover"
                      />
                    </div>
                  ) : (
                    <div className="flex h-14 items-center gap-2 rounded-[0.9rem] bg-paper/40 px-3 shadow-[inset_0_0_0_1px_oklch(0.8_0.01_70/0.06)]">
                      <Paperclip className="size-3.5 shrink-0 text-muted-foreground" />
                      <span className="max-w-[80px] truncate text-xs text-muted-foreground">
                        {att.asset.filename}
                      </span>
                    </div>
                  )}
                  <button
                    onClick={() => removeAttachment(i)}
                    aria-label={tc("delete")}
                    className="absolute -right-1.5 -top-1.5 flex size-5 items-center justify-center rounded-full bg-destructive text-destructive-foreground shadow-none transition-opacity md:opacity-0 md:group-hover:opacity-100"
                  >
                    <X className="size-3" />
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Editor Area */}
          <div className="px-3 pb-1 pt-4">
            <EditorContent editor={editor} />
          </div>

          {/* Toolbar */}
          <div className="mx-3 flex items-center justify-between border-t border-paper-border/8 px-0 pb-1.5 pt-2">
            {/* Left: Attach + Sticker */}
            <div className="flex items-center gap-0.5">
              {/* Attach menu */}
              <DropdownMenu open={showAttachMenu} onOpenChange={setShowAttachMenu}>
                <DropdownMenuTrigger asChild>
                  <button
                    disabled={disabled || isUploadingFiles}
                    aria-label={t("uploadFile")}
                    className="flex size-7 items-center justify-center rounded-full bg-transparent text-muted-foreground/76 transition-[background-color,color,transform,opacity] duration-200 hover:bg-paper-muted/10 hover:text-foreground active:scale-95 disabled:opacity-50"
                  >
                    {isUploadingFiles ? (
                      <Loader2 className="size-4 animate-spin" />
                    ) : (
                      <Plus className={cn("size-4 transition-transform duration-200", showAttachMenu && "rotate-45")} />
                    )}
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent side="top" align="start" className="min-w-[160px] rounded-[1rem] glass">
                  <DropdownMenuItem
                    onClick={() => fileInputRef.current?.click()}
                    className="gap-3 rounded-md px-3 py-2"
                  >
                    <Paperclip className="size-4" />
                    <span>{t("uploadFile")}</span>
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    onClick={() => imageInputRef.current?.click()}
                    className="gap-3 rounded-md px-3 py-2"
                  >
                    <ImageIcon className="size-4" />
                    <span>{t("addImage")}</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>

              {/* Hidden file inputs */}
              <input
                ref={fileInputRef}
                type="file"
                multiple
                className="hidden"
                onChange={(e) => {
                  void handleFileSelect(e.target.files);
                  e.target.value = "";
                }}
              />
              <input
                ref={imageInputRef}
                type="file"
                multiple
                accept="image/*"
                className="hidden"
                onChange={(e) => {
                  void handleFileSelect(e.target.files);
                  e.target.value = "";
                }}
              />

              {/* Sticker picker */}
              <StickerPicker
                onSelect={handleStickerSelect}
                className="size-7 rounded-full text-muted-foreground/76 hover:bg-paper-muted/10 hover:text-[color:var(--ink-blue)]"
              />

              {/* Memory drawer trigger */}
              {characterId && (
                <button
                  onClick={() => onMemoryOpen?.()}
                  aria-label={t("promptInspector.memory")}
                  className="flex size-7 items-center justify-center rounded-full text-muted-foreground/76 transition-[background-color,color,transform] duration-200 hover:bg-paper-muted/10 hover:text-[color:var(--ink-blue)] active:scale-95"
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
              disabled={disabled || isUploadingFiles || !hasContent}
              aria-label={t("send")}
              className="flex items-center gap-1.5 rounded-full border border-[color:var(--ink-blue)]/18 bg-[color:var(--ink-blue)]/10 px-3.5 py-1.5 text-[13px] font-medium text-[color:var(--ink-blue)] shadow-none transition-[background-color,box-shadow,transform,opacity,color] duration-200 hover:bg-[color:var(--ink-blue)]/14 active:scale-95 disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none"
            >
              <span className="hidden sm:inline">{t("send")}</span>
              <Send className="size-4" />
            </button>
          </div>
        </div>
      </div>

    </div>
  );
}
