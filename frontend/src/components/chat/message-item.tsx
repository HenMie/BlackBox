"use client";

import { memo, useState } from "react";
import dynamic from "next/dynamic";
import { useLocale, useTranslations } from "next-intl";
import { Pencil, RefreshCw, Trash2, Copy, Check, FileText, ScissorsLineDashed } from "lucide-react";
import { cn } from "@/lib/utils";
import { formatChatTimestamp } from "@/lib/chat-timestamp-format";
import { useDisplayPreferences } from "@/components/settings/display-preferences-provider";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Checkbox } from "@/components/ui/checkbox";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { motion } from "framer-motion";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import { ContentBlock } from "./content-block";
import { BranchNavigator } from "./branch-navigator";
import { ThinkingBlock } from "./thinking-block";
import { MemoryRecallProgress } from "./memory-recall-progress";
import { useChatStore } from "@/stores/chat-store";
import type { Message, ImageJobState, PromptInspectData, MemoryRecallStep } from "@/stores/chat-store";

const ACTION_BUTTON_CLASSNAME =
  "h-8 w-8 md:h-7 md:w-7 rounded-full text-muted-foreground/72 transition-[transform,colors,background-color,box-shadow] duration-150 hover:text-foreground hover:bg-paper-muted/10 active:scale-95 focus-visible:ring-2 focus-visible:ring-primary/40";

const DESTRUCTIVE_ACTION_BUTTON_CLASSNAME = `${ACTION_BUTTON_CLASSNAME} hover:text-destructive`;

const PromptInspector = dynamic(
  () => import("./prompt-inspector").then((m) => ({ default: m.PromptInspector })),
  { ssr: false },
);

interface MessageItemProps {
  message: Message;
  isNew?: boolean;
  isStreaming?: boolean;
  streamingContent?: string;
  streamingThinking?: string;
  conversationId: string;
  imageJobs?: Record<string, ImageJobState>;
  promptInspectData?: PromptInspectData | null;
  onRegenerate?: (messageId: string) => void;
  onEdit?: (messageId: string, content: string) => void;
  onDelete?: (messageId: string) => void;
  onDeleteFromHere?: (messageId: string) => void;
  selectMode?: boolean;
  isSelected?: boolean;
  onToggleSelect?: (messageId: string) => void;
  characterId?: string;
  showRecall?: boolean;
  recallSteps?: MemoryRecallStep[];
  recallComplete?: boolean;
  userAvatarUrl?: string;
  userDisplayName?: string;
  assistantAvatarUrl?: string;
  assistantDisplayName?: string;
}

function ConditionalSlideIn({
  enabled,
  fromRight,
  children,
}: {
  enabled?: boolean;
  fromRight?: boolean;
  children: React.ReactNode;
}) {
  if (!enabled) return <>{children}</>;
  return (
    <motion.div
      initial={{ opacity: 0, x: fromRight ? 12 : -12 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
    >
      {children}
    </motion.div>
  );
}

function getAvatarFallback(displayName: string | undefined, defaultFallback: string) {
  const trimmedName = displayName?.trim();
  if (!trimmedName) return defaultFallback;
  const firstChar = Array.from(trimmedName)[0];
  if (!firstChar) return defaultFallback;
  return firstChar.toUpperCase();
}

export const MessageItem = memo(function MessageItem({
  message,
  isNew,
  isStreaming,
  streamingContent,
  streamingThinking,
  conversationId,
  imageJobs,
  promptInspectData,
  onRegenerate,
  onEdit,
  onDelete,
  onDeleteFromHere,
  selectMode,
  isSelected,
  onToggleSelect,
  characterId,
  showRecall,
  recallSteps,
  recallComplete,
  userAvatarUrl,
  userDisplayName,
  assistantAvatarUrl,
  assistantDisplayName,
}: MessageItemProps) {
  const [editing, setEditing] = useState(false);
  const [editContent, setEditContent] = useState(message.content || "");
  const [copied, setCopied] = useState(false);
  const [showPromptInspector, setShowPromptInspector] = useState(false);
  const t = useTranslations("chat");
  const locale = useLocale();
  const { displaySettings } = useDisplayPreferences();
  const tc = useTranslations("common");

  const pendingEdits = useChatStore((s) => (message.id ? s.pendingTableEdits[message.id] : undefined));
  const clearPendingTableEdits = useChatStore((s) => s.clearPendingTableEdits);

  const isUser = message.role === "user";
  const isSticker = !!(message.metadata?.sticker_id || (message.metadata?.sticker_ids as string[] | undefined)?.length);
  const displayContent = isStreaming ? streamingContent : message.content;
  const thinkingIsStreaming = Boolean(isStreaming && !(streamingContent && streamingContent.length > 0));
  const avatarSrc = isUser ? userAvatarUrl : assistantAvatarUrl;
  const timestampLabel = message.created_at
    ? formatChatTimestamp({
        createdAt: message.created_at,
        locale,
        format: displaySettings.chat_timestamp_format,
        now: new Date(),
      })
    : null;
  const avatarName = isUser ? userDisplayName : assistantDisplayName;
  const avatarFallback = getAvatarFallback(avatarName, isUser ? "U" : "AI");
  const avatarAlt = isUser ? t("promptInspector.user") : t("promptInspector.assistant");
  const messageRoleLabel = isUser ? t("promptInspector.user") : t("promptInspector.assistant");

  function handleCopy() {
    if (displayContent) {
      navigator.clipboard.writeText(displayContent);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  }

  function handleEditSubmit() {
    if (editContent.trim() && onEdit) {
      onEdit(message.id, editContent.trim());
      setEditing(false);
    }
  }

  function handleEditCancel() {
    setEditContent(message.content || "");
    setEditing(false);
  }

  return (
    <ConditionalSlideIn enabled={isNew} fromRight={isUser}>
      <div className="px-4 py-3 md:px-6 md:py-3.5">
        {selectMode && (
          <div className="flex justify-center pb-2 pt-1.5">
            <Checkbox checked={isSelected} aria-label={tc("select")} onCheckedChange={() => onToggleSelect?.(message.id)} />
          </div>
        )}
        <article
          className={cn(
            "group flex gap-3 px-2 py-2.5 transition-colors",
            isUser ? "flex-row-reverse" : "flex-row",
            selectMode && isSelected && "rounded-xl bg-destructive/10",
          )}
          aria-label={messageRoleLabel}
        >
          <Avatar className="h-[var(--chat-avatar-size)] w-[var(--chat-avatar-size)] shrink-0 bg-paper/55 shadow-[inset_0_0_0_1px_oklch(0.8_0.01_70/0.12)] transition-all duration-200">
            {avatarSrc ? <AvatarImage src={avatarSrc} alt={avatarAlt} /> : null}
            <AvatarFallback
              className={cn(
                "[font-size:var(--font-size-caption)] font-semibold",
                isUser ? "bg-[color:var(--ink-blue)]/16 text-[color:var(--ink-blue)]" : "bg-paper-muted text-muted-foreground",
              )}
            >
              {avatarFallback}
            </AvatarFallback>
          </Avatar>

          <div
            className={cn(
              "flex w-full max-w-[min(82%,70ch)] flex-col gap-1.5 sm:max-w-[min(70%,66ch)]",
              isUser ? "items-end" : "items-start",
            )}
          >
            {timestampLabel ? (
              <div className={cn("flex items-center px-0.5 pb-0.5", isUser ? "justify-end" : "justify-start")}>
                <time
                  dateTime={message.created_at ?? undefined}
                  className="[font-size:var(--font-size-timestamp)] font-normal tracking-[0.015em] tabular-nums text-muted-foreground/60"
                >
                  {timestampLabel}
                </time>
              </div>
            ) : null}

            {message.parent_id && (
              <BranchNavigator conversationId={conversationId} parentId={message.parent_id} currentMessageId={message.id} />
            )}

            {showRecall && recallSteps && !isUser && <MemoryRecallProgress steps={recallSteps} isComplete={Boolean(recallComplete)} />}

            {(message.thinking || (isStreaming && streamingThinking)) && (
              <ThinkingBlock
                thinking={isStreaming ? streamingThinking ?? "" : message.thinking ?? ""}
                isStreaming={thinkingIsStreaming}
              />
            )}

            <div
              className={cn(
                "[font-size:var(--font-size-body)] leading-[1.9] tracking-[0.005em] transition-all duration-200",
                isSticker
                  ? "bg-transparent p-0"
                  : cn(
                      "max-w-full px-[var(--chat-bubble-px)] py-[var(--chat-bubble-py)] shadow-none",
                      isUser
                        ? "rounded-[1rem] rounded-tr-sm bg-[color:var(--moss-soft)]/10 text-foreground"
                        : "editorial-serif rounded-[1rem] rounded-tl-sm bg-[oklch(0.989_0.004_84/0.68)] text-foreground",
                    ),
              )}
            >
              {editing ? (
                <div className="flex flex-col gap-2">
                  <Textarea
                    value={editContent}
                    onChange={(e) => setEditContent(e.target.value)}
                    className="min-h-[60px] rounded-lg border-paper-border bg-paper text-foreground"
                    autoFocus
                  />
                  <div className="flex gap-2">
                    <Button size="xs" onClick={handleEditSubmit}>
                      {t("save")}
                    </Button>
                    <Button size="xs" variant="ghost" onClick={handleEditCancel}>
                      {tc("cancel")}
                    </Button>
                  </div>
                </div>
              ) : isStreaming && !displayContent ? (
                <div className="flex items-center gap-1.5 px-1 py-1">
                  <span className="h-2 w-2 animate-pulse rounded-full bg-primary/60" />
                  <span className="h-2 w-2 animate-pulse rounded-full bg-primary/60 [animation-delay:0.15s]" />
                  <span className="h-2 w-2 animate-pulse rounded-full bg-primary/60 [animation-delay:0.3s]" />
                </div>
              ) : (
                <ContentBlock
                  content={displayContent || ""}
                  media={message.media}
                  imageJobs={imageJobs}
                  metadata={message.metadata}
                  messageId={message.id}
                  isStreaming={isStreaming}
                  pendingEdits={pendingEdits}
                  characterId={characterId}
                  onClearPendingEdits={clearPendingTableEdits}
                />
              )}
            </div>

            {!editing && !isStreaming && !selectMode && (
              <div
                role="group"
                aria-label="Message actions"
                className="flex gap-1 opacity-100 transition-opacity md:opacity-0 md:group-hover:opacity-100 md:group-focus-within:opacity-100"
              >
                <Button
                  size="icon-xs"
                  variant="ghost"
                  onClick={handleCopy}
                  title={t("copy")}
                  aria-label={t("copy")}
                  className={ACTION_BUTTON_CLASSNAME}
                >
                  {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                </Button>
                {!isUser && promptInspectData && (
                  <Button
                    size="icon-xs"
                    variant="ghost"
                    onClick={() => setShowPromptInspector(true)}
                    title={t("viewPrompt")}
                    aria-label={t("viewPrompt")}
                    className={ACTION_BUTTON_CLASSNAME}
                  >
                    <FileText className="h-3 w-3" />
                  </Button>
                )}
                {onEdit && (
                  <Button
                    size="icon-xs"
                    variant="ghost"
                    onClick={() => setEditing(true)}
                    title={t("edit")}
                    aria-label={t("edit")}
                    className={ACTION_BUTTON_CLASSNAME}
                  >
                    <Pencil className="h-3 w-3" />
                  </Button>
                )}
                {!isUser && onRegenerate && (
                  <Button
                    size="icon-xs"
                    variant="ghost"
                    onClick={() => onRegenerate(message.id)}
                    title={t("regenerate")}
                    aria-label={t("regenerate")}
                    className={ACTION_BUTTON_CLASSNAME}
                  >
                    <RefreshCw className="h-3 w-3" />
                  </Button>
                )}
                {onDelete && (
                  <Button
                    size="icon-xs"
                    variant="ghost"
                    onClick={() => onDelete(message.id)}
                    title={tc("delete")}
                    aria-label={tc("delete")}
                    className={DESTRUCTIVE_ACTION_BUTTON_CLASSNAME}
                  >
                    <Trash2 className="h-3 w-3" />
                  </Button>
                )}
                {onDeleteFromHere && (
                  <Button
                    size="icon-xs"
                    variant="ghost"
                    onClick={() => onDeleteFromHere(message.id)}
                    title={t("deleteFromHere")}
                    aria-label={t("deleteFromHere")}
                    className={DESTRUCTIVE_ACTION_BUTTON_CLASSNAME}
                  >
                    <ScissorsLineDashed className="h-3 w-3" />
                  </Button>
                )}
              </div>
            )}
          </div>
        </article>
      </div>
      {!isUser && (
        <PromptInspector open={showPromptInspector} onOpenChange={setShowPromptInspector} data={promptInspectData ?? null} thinking={message.thinking} />
      )}
    </ConditionalSlideIn>
  );
}, (prev, next) => {
  return (
    prev.message.id === next.message.id &&
    prev.message.content === next.message.content &&
    prev.message.is_active === next.message.is_active &&
    prev.message.is_deleted === next.message.is_deleted &&
    prev.message.created_at === next.message.created_at &&
    prev.message.media === next.message.media &&
    prev.message.metadata === next.message.metadata &&
    prev.message.thinking === next.message.thinking &&
    prev.isStreaming === next.isStreaming &&
    prev.streamingContent === next.streamingContent &&
    prev.streamingThinking === next.streamingThinking &&
    prev.isNew === next.isNew &&
    prev.selectMode === next.selectMode &&
    prev.isSelected === next.isSelected &&
    prev.imageJobs === next.imageJobs &&
    prev.promptInspectData === next.promptInspectData &&
    prev.onDeleteFromHere === next.onDeleteFromHere &&
    prev.conversationId === next.conversationId &&
    prev.characterId === next.characterId &&
    prev.showRecall === next.showRecall &&
    prev.recallComplete === next.recallComplete &&
    prev.recallSteps === next.recallSteps &&
    prev.userAvatarUrl === next.userAvatarUrl &&
    prev.userDisplayName === next.userDisplayName &&
    prev.assistantAvatarUrl === next.assistantAvatarUrl &&
    prev.assistantDisplayName === next.assistantDisplayName &&
    prev.message.created_at === next.message.created_at
  );
});
