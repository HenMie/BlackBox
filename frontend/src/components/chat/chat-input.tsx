"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { useTranslations } from "next-intl";
import { Send, Square, Paperclip, X, Loader2, Plus, ImageIcon, Brain } from "lucide-react";
import { toast } from "sonner";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";

import { cn } from "@/lib/utils";
import dynamic from "next/dynamic";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import { useMediaUpload, getMediaUrl, type MediaAsset } from "@/hooks/use-media";

const MOTION_EASE = [0.22, 1, 0.36, 1] as const;

const StickerPicker = dynamic(
  () => import("@/components/sticker-picker").then(m => ({ default: m.StickerPicker })),
  { ssr: false, loading: () => <span className="inline-flex size-8" /> }
);
import type { Sticker } from "@/hooks/use-stickers";
import type { SendMessagePayload, SendMessageReceipt } from "@/stores/chat-store";

interface ChatInputProps {
  onSend: (payload: SendMessagePayload) => Promise<SendMessageReceipt>;
  onStop?: () => void;
  generating?: boolean;
  stopDisabled?: boolean;
  disabled?: boolean;
  className?: string;
  conversationId?: string | null;
  characterId?: string | null;
  onMemoryOpen?: () => void;
  reduceMotionOverride?: boolean;
}

interface QueuedAttachment {
  asset: MediaAsset;
  type: "image" | "sticker" | "file";
  stickerId?: string;
}

interface UploadContext {
  conversationId: string | null;
  generation: number;
}

function resolveAttachmentType(mimeType: string): "image" | "file" {
  return mimeType.startsWith("image/") ? "image" : "file";
}

function resolveAttachmentUploadErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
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

function getComposerMotionState({
  isFocused,
  shouldReduceMotion,
}: {
  isFocused: boolean;
  shouldReduceMotion: boolean;
}): {
  className: string;
  motionProps?: {
    animate: {
      y: number;
      scale: number;
      boxShadow: string;
    };
    transition: {
      duration: number;
      ease: typeof MOTION_EASE;
    };
  };
} {
  const softenedClassName = isFocused ? "bg-background/78" : "bg-background/64";

  if (shouldReduceMotion) {
    return { className: softenedClassName };
  }

  if (isFocused) {
    return {
      className: softenedClassName,
      motionProps: {
        animate: {
          y: -2,
          scale: 1.002,
          boxShadow: "0 24px 48px -30px rgba(51,65,85,0.18)",
        },
        transition: { duration: 0.24, ease: MOTION_EASE },
      },
    };
  }

  return {
    className: softenedClassName,
    motionProps: {
      animate: {
        y: 0,
        scale: 1,
        boxShadow: "0 18px 40px -32px rgba(51,65,85,0.16)",
      },
      transition: { duration: 0.24, ease: MOTION_EASE },
    },
  };
}

export function ChatInput({
  onSend,
  onStop,
  generating = false,
  stopDisabled = false,
  disabled,
  className,
  conversationId,
  characterId,
  onMemoryOpen,
  reduceMotionOverride,
}: ChatInputProps) {
  const normalizedConversationId = conversationId ?? null;
  const [attachments, setAttachments] = useState<QueuedAttachment[]>([]);
  const [hasText, setHasText] = useState(false);
  const [showAttachMenu, setShowAttachMenu] = useState(false);
  const [queuedUploadBatches, setQueuedUploadBatches] = useState(0);
  const [isFocused, setIsFocused] = useState(false);
  const [sendBurst, setSendBurst] = useState(0);
  const [sendPending, setSendPending] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const uploadQueueRef = useRef<Promise<void>>(Promise.resolve());
  const uploadContextRef = useRef<UploadContext>({
    conversationId: normalizedConversationId,
    generation: 0,
  });
  const isMountedRef = useRef(false);
  const uploadStatusId = useId();
  const { uploadWithResult, uploading } = useMediaUpload();
  const sendRef = useRef<() => void>(() => {});
  const sendPendingRef = useRef(false);
  const systemReduceMotion = Boolean(useReducedMotion());
  const shouldReduceMotion = reduceMotionOverride ?? systemReduceMotion;
  const t = useTranslations("chat");

  const isCurrentUploadContext = useCallback((context: UploadContext) => {
    const current = uploadContextRef.current;
    return isMountedRef.current
      && current.conversationId === context.conversationId
      && current.generation === context.generation;
  }, []);

  const uploadFiles = useCallback(
    async (files: File[], context: UploadContext) => {
      if (files.length === 0) return;

      const failureMessages: string[] = [];
      for (const file of files) {
        try {
          const result = await uploadWithResult(file);
          if (!isCurrentUploadContext(context)) return;

          if (!result.ok) {
            failureMessages.push(result.error);
            continue;
          }

          const type = resolveAttachmentType(result.asset.mime_type);
          setAttachments((prev) => [...prev, { asset: result.asset, type }]);
        } catch (error) {
          if (!isCurrentUploadContext(context)) return;

          failureMessages.push(resolveAttachmentUploadErrorMessage(error, t("attachmentUploadFailed")));
        }
      }

      if (failureMessages.length > 0 && isCurrentUploadContext(context)) {
        toast.error(failureMessages[0]);
      }
    },
    [isCurrentUploadContext, t, uploadWithResult],
  );

  const enqueueUpload = useCallback(
    (files: File[]) => {
      if (disabled || sendPendingRef.current || files.length === 0) return;

      const context = uploadContextRef.current;
      setQueuedUploadBatches((prev) => prev + 1);
      uploadQueueRef.current = uploadQueueRef.current
        .catch((error: unknown) => {
          if (!isCurrentUploadContext(context)) return;

          console.error("Previous queued upload failed", error);
          toast.error(resolveAttachmentUploadErrorMessage(error, t("attachmentUploadFailed")));
        })
        .then(() => {
          if (!isCurrentUploadContext(context)) return;

          return uploadFiles(files, context);
        })
        .finally(() => {
          if (!isCurrentUploadContext(context)) return;

          setQueuedUploadBatches((prev) => Math.max(0, prev - 1));
        });
    },
    [disabled, isCurrentUploadContext, t, uploadFiles],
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
          "ProseMirror prose prose-sm dark:prose-invert max-w-none outline-none focus:outline-none focus-visible:outline-none min-h-[60px] max-h-[160px] overflow-y-auto [font-size:var(--font-size-body-lg)] leading-relaxed",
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

  useEffect(() => {
    isMountedRef.current = true;

    return () => {
      isMountedRef.current = false;
      uploadContextRef.current = {
        conversationId: uploadContextRef.current.conversationId,
        generation: uploadContextRef.current.generation + 1,
      };
      uploadQueueRef.current = Promise.resolve();
    };
  }, []);

  useEffect(() => {
    if (uploadContextRef.current.conversationId === normalizedConversationId) return;

    uploadContextRef.current = {
      conversationId: normalizedConversationId,
      generation: uploadContextRef.current.generation + 1,
    };
    uploadQueueRef.current = Promise.resolve();
    sendPendingRef.current = false;
    setSendPending(false);
    editor?.setEditable(true);
  }, [editor, normalizedConversationId]);

  const handleSend = useCallback(async () => {
    if (disabled || isUploadingFiles || sendPendingRef.current) return;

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

    const sendContext = uploadContextRef.current;
    const sentAttachments = new Set(attachments);
    sendPendingRef.current = true;
    setSendPending(true);
    editor?.setEditable(false);

    try {
      const receipt = await onSend(payload);
      const acceptance = await receipt.acceptance;
      if (!isCurrentUploadContext(sendContext) || acceptance.status !== "accepted") return;

      if (!shouldReduceMotion) {
        setSendBurst((prev) => prev + 1);
      }
      editor?.commands.clearContent();
      setHasText(false);
      setAttachments((current) =>
        current.filter((attachment) => !sentAttachments.has(attachment)),
      );
    } catch (error) {
      if (isCurrentUploadContext(sendContext)) {
        toast.error(resolveAttachmentUploadErrorMessage(error, t("sendFailed")));
      }
    } finally {
      if (isCurrentUploadContext(sendContext)) {
        sendPendingRef.current = false;
        setSendPending(false);
        editor?.setEditable(true);
      }
    }
  }, [
    attachments,
    disabled,
    editor,
    isCurrentUploadContext,
    isUploadingFiles,
    onSend,
    shouldReduceMotion,
    t,
  ]);

  useEffect(() => {
    sendRef.current = () => {
      void handleSend();
    };
  }, [handleSend]);

  const handleFileSelect = useCallback(
    (files: FileList | null) => {
      if (!files?.length) return;
      enqueueUpload(Array.from(files));
    },
    [enqueueUpload],
  );

  const handleStickerSelect = useCallback((sticker: Sticker) => {
    if (sendPendingRef.current) return;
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
    if (sendPendingRef.current) return;
    setAttachments((prev) => prev.filter((_, i) => i !== index));
  }, []);

  const hasContent = hasText || attachments.length > 0;
  const sendButtonLabel = sendPending ? t("sendingMessage") : t("send");
  const composerMotionState = getComposerMotionState({
    isFocused,
    shouldReduceMotion,
  });

  return (
    <div className={cn("px-3 pb-3 pt-2 sm:px-4 sm:pb-4", className)}>
      <div className="relative mx-auto w-full max-w-3xl">
        {/* Main container */}
        <motion.div
          data-testid="chat-composer-shell"
          layout={!shouldReduceMotion}
          animate={composerMotionState.motionProps?.animate}
          transition={composerMotionState.motionProps?.transition}
          className={cn(
            "relative overflow-hidden rounded-[30px] border border-white/10 ring-0 backdrop-blur-xl",
            composerMotionState.className,
          )}
        >
          {/* Attachment Preview Area */}
          <AnimatePresence initial={false}>
            {attachments.length > 0 && (
              <motion.div
                key="attachments"
                initial={shouldReduceMotion ? false : { opacity: 0, y: -8, height: 0 }}
                animate={shouldReduceMotion ? undefined : { opacity: 1, y: 0, height: "auto" }}
                exit={shouldReduceMotion ? undefined : { opacity: 0, y: -8, height: 0 }}
                transition={{ duration: 0.24, ease: MOTION_EASE }}
                className="overflow-hidden"
              >
                <div className="flex flex-wrap gap-2 border-b border-white/8 bg-background/24 px-4 py-2.5">
                  {attachments.map((att, i) => {
                    const attachmentName = att.asset.filename.trim() || t("attachmentFallback", { index: i + 1 });
                    const removeAttachmentLabel = t("removeAttachment", { name: attachmentName });

                    return (
                      <motion.div
                        key={`${att.asset.id}-${i}`}
                        layout={!shouldReduceMotion}
                        initial={shouldReduceMotion ? false : { opacity: 0, scale: 0.96, y: 6 }}
                        animate={shouldReduceMotion ? undefined : { opacity: 1, scale: 1, y: 0 }}
                        exit={shouldReduceMotion ? undefined : { opacity: 0, scale: 0.96, y: -4 }}
                        transition={{ duration: 0.2, delay: i * 0.02, ease: MOTION_EASE }}
                        className="group relative"
                      >
                        {att.type === "image" || att.type === "sticker" ? (
                          <div className="relative h-14 w-14 overflow-hidden rounded-2xl border border-paper-border/24 bg-paper-muted/44">
                            {/* eslint-disable-next-line @next/next/no-img-element */}
                            <img
                              src={getMediaUrl(att.asset.id)}
                              alt={attachmentName}
                              width={56}
                              height={56}
                              loading="lazy"
                              className="h-full w-full object-cover"
                            />
                          </div>
                        ) : (
                          <div className="flex h-14 items-center gap-2 rounded-2xl border border-white/8 bg-background/36 px-3 backdrop-blur-sm">
                            <Paperclip className="size-3.5 shrink-0 text-muted-foreground" />
                            <span className="max-w-[80px] truncate text-xs text-muted-foreground">
                              {attachmentName}
                            </span>
                          </div>
                        )}
                        <button
                          type="button"
                          onClick={() => removeAttachment(i)}
                          disabled={sendPending}
                          aria-label={removeAttachmentLabel}
                          title={removeAttachmentLabel}
                          className="absolute -right-1.5 -top-1.5 flex size-6 items-center justify-center rounded-full bg-destructive text-destructive-foreground shadow-sm transition-opacity focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 md:opacity-0 md:group-hover:opacity-100"
                        >
                          <X className="size-3" />
                        </button>
                      </motion.div>
                    );
                  })}
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Editor Area */}
          <div className="px-4 pb-1 pt-4">
            <div
              onFocusCapture={() => setIsFocused(true)}
              onBlurCapture={(event) => {
                if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
                  setIsFocused(false);
                }
              }}
            >
              <EditorContent editor={editor} />
            </div>
          </div>

          {/* Toolbar */}
          <div className="flex items-center justify-between border-t border-white/8 bg-background/24 px-3 pb-3 pt-2.5 backdrop-blur-sm">
            {/* Left: Attach + Sticker */}
            <div className="flex items-center gap-1.5 rounded-full border border-white/8 bg-background/34 p-1 backdrop-blur-sm">
              {/* Attach menu */}
              <DropdownMenu open={showAttachMenu} onOpenChange={setShowAttachMenu}>
                <DropdownMenuTrigger asChild>
                  <button
                    type="button"
                    disabled={disabled || isUploadingFiles || sendPending}
                    aria-label={isUploadingFiles ? t("uploadingAttachments") : t("uploadFile")}
                    aria-busy={isUploadingFiles}
                    aria-describedby={isUploadingFiles ? uploadStatusId : undefined}
                    title={isUploadingFiles ? t("uploadingAttachments") : t("uploadFile")}
                    className="flex size-9 items-center justify-center rounded-full bg-background/58 text-muted-foreground transition-[background-color,color,transform,opacity] duration-200 hover:bg-background/78 hover:text-foreground active:scale-95 disabled:opacity-50"
                  >
                    {isUploadingFiles ? (
                      <Loader2 aria-hidden="true" className="size-4 animate-spin" />
                    ) : (
                      <Plus className={cn("size-4 transition-transform duration-200", showAttachMenu && "rotate-45")} />
                    )}
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent side="top" align="start" className="min-w-[160px] rounded-xl glass">
                  <DropdownMenuItem
                    onClick={() => fileInputRef.current?.click()}
                    className="gap-3 rounded-lg px-3 py-2"
                  >
                    <Paperclip className="size-4" />
                    <span>{t("uploadFile")}</span>
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    onClick={() => imageInputRef.current?.click()}
                    className="gap-3 rounded-lg px-3 py-2"
                  >
                    <ImageIcon className="size-4" />
                    <span>{t("addImage")}</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>

              {/* Hidden file inputs */}
              <input
                ref={fileInputRef}
                id="chat-upload-file"
                name="chat-upload-file"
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
                id="chat-upload-image"
                name="chat-upload-image"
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
                className="size-9 rounded-full text-muted-foreground hover:bg-background/64 hover:text-foreground"
              />

              {/* Memory drawer trigger */}
              {characterId && (
                <button
                  type="button"
                  onClick={() => onMemoryOpen?.()}
                  aria-label={t("promptInspector.memory")}
                  title={t("promptInspector.memory")}
                  className="flex size-9 items-center justify-center rounded-full bg-background/58 text-muted-foreground transition-[background-color,color,transform] duration-200 hover:bg-background/78 hover:text-foreground active:scale-95"
                >
                  <Brain className="size-4" />
                </button>
              )}
            </div>

            <div className="min-w-0 flex-1 px-2">
              {isUploadingFiles ? (
                <p
                  id={uploadStatusId}
                  role="status"
                  aria-busy="true"
                  aria-live="polite"
                  aria-atomic="true"
                  className="truncate text-xs text-muted-foreground"
                >
                  {t("uploadingAttachmentsStatus")}
                </p>
              ) : null}
            </div>

            {/* Right: Send / stop */}
            {generating ? (
              <motion.button
                type="button"
                onClick={onStop}
                disabled={stopDisabled}
                aria-label={t("stopGenerating")}
                title={t("stopGenerating")}
                whileTap={shouldReduceMotion ? undefined : { scale: 0.94 }}
                className="flex size-10 min-w-[3rem] items-center justify-center rounded-full bg-primary text-primary-foreground transition-[background-color,transform,opacity] duration-200 hover:bg-primary/88 active:scale-95 disabled:cursor-wait disabled:opacity-55"
              >
                <Square aria-hidden="true" className="size-3.5 fill-current" />
              </motion.button>
            ) : (
              <motion.button
              key={sendBurst}
              type="button"
              onClick={handleSend}
              disabled={disabled || isUploadingFiles || sendPending || !hasContent}
              aria-label={sendButtonLabel}
              title={sendButtonLabel}
              aria-busy={sendPending}
              aria-describedby={isUploadingFiles ? uploadStatusId : undefined}
              animate={
                shouldReduceMotion
                  ? undefined
                  : sendBurst > 0
                    ? {
                        scale: [1, 0.94, 1.04, 1],
                        boxShadow: [
                          "0 1px 2px rgba(15,23,42,0.12)",
                          "0 6px 18px rgba(71,85,105,0.24)",
                          "0 8px 22px rgba(71,85,105,0.18)",
                          "0 1px 2px rgba(15,23,42,0.12)",
                        ],
                      }
                    : undefined
              }
              transition={{ duration: 0.34, ease: MOTION_EASE }}
              className="flex min-w-[3rem] items-center justify-center gap-2 rounded-full bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-[background-color,transform,opacity] duration-200 hover:bg-primary/88 active:scale-95 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <motion.span
                animate={
                  shouldReduceMotion
                    ? undefined
                    : sendBurst > 0
                      ? { x: [0, 2, 0] }
                      : undefined
                }
                transition={{ duration: 0.28, ease: MOTION_EASE }}
                className="hidden sm:inline"
              >
                {sendButtonLabel}
              </motion.span>
              <motion.span
                animate={
                  shouldReduceMotion
                    ? undefined
                    : sendBurst > 0
                      ? { x: [0, 3, 0], rotate: [0, -8, 0] }
                      : undefined
                }
                transition={{ duration: 0.28, ease: MOTION_EASE }}
                className="inline-flex"
              >
                <Send className="size-4" />
              </motion.span>
              </motion.button>
            )}
          </div>
        </motion.div>
      </div>

    </div>
  );
}
