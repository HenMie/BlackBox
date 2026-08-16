"use client";

import { memo, useState } from "react";
import dynamic from "next/dynamic";
import { useLocale, useTranslations } from "next-intl";
import { Pencil, RefreshCw, Trash2, Copy, Check, FileText, ScissorsLineDashed } from "lucide-react";
import { toast } from "sonner";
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

const PromptInspector = dynamic(
  () => import("./prompt-inspector").then(m => ({ default: m.PromptInspector })),
  { ssr: false }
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
  continuesFromPrevious?: boolean;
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

function resolveCopyErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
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
  continuesFromPrevious,
}: MessageItemProps) {
  const [editing, setEditing] = useState(false);
  const [editContent, setEditContent] = useState(message.content || "");
  const [copied, setCopied] = useState(false);
  const [showPromptInspector, setShowPromptInspector] = useState(false);
  const t = useTranslations("chat");
  const locale = useLocale();
  const { displaySettings } = useDisplayPreferences();
  const tc = useTranslations("common");

  const pendingEdits = useChatStore((s) => message.id ? s.pendingTableEdits[message.id] : undefined);
  const clearPendingTableEdits = useChatStore((s) => s.clearPendingTableEdits);

  const isUser = message.role === "user";
  const isSticker = !!(
    message.metadata?.sticker_id ||
    (message.metadata?.sticker_ids as string[] | undefined)?.length
  );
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
  const messageActionTarget = timestampLabel
    ? t("messageActionTargetWithTime", { role: messageRoleLabel, time: timestampLabel })
    : t("messageActionTarget", { role: messageRoleLabel });
  const messageActionsLabel = t("messageActionsFor", { target: messageActionTarget });
  const copyMessageLabel = t("copyMessage", { target: messageActionTarget });
  const copiedMessageLabel = t("copiedMessage", { target: messageActionTarget });
  const viewPromptMessageLabel = t("viewPromptForMessage", { target: messageActionTarget });
  const editMessageLabel = t("editMessage", { target: messageActionTarget });
  const editMessageContentLabel = t("editMessageContent", { target: messageActionTarget });
  const saveEditedMessageLabel = t("saveEditedMessage", { target: messageActionTarget });
  const cancelEditMessageLabel = t("cancelEditMessage", { target: messageActionTarget });
  const regenerateMessageLabel = t("regenerateMessage", { target: messageActionTarget });
  const deleteMessageLabel = t("deleteMessage", { target: messageActionTarget });
  const deleteFromHereMessageLabel = t("deleteFromHereMessage", { target: messageActionTarget });

  function handleCopy() {
    if (!displayContent) return;
    if (!navigator.clipboard?.writeText) {
      toast.error(tc("copyFailed"));
      return;
    }

    void navigator.clipboard.writeText(displayContent)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      })
      .catch((error) => {
        toast.error(resolveCopyErrorMessage(error, tc("copyFailed")));
      });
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
    {selectMode && (
      <div className="flex justify-center pt-1.5">
        <Checkbox
          checked={isSelected}
          aria-label={tc("select")}
          onCheckedChange={() => onToggleSelect?.(message.id)}
        />
      </div>
    )}
    <article
      aria-label={messageRoleLabel}
      data-testid={`message-row-${message.id}`}
      className={cn(
        "group mx-auto flex w-full max-w-[52rem] gap-2.5 px-3 pb-1.5 md:px-4",
        continuesFromPrevious ? "pt-0.5" : "pt-3",
        isUser ? "flex-row-reverse" : "flex-row",
        selectMode && isSelected && "bg-destructive/10",
      )}
    >
      {/* Avatar */}
      {continuesFromPrevious ? (
        <div
          aria-hidden="true"
          className="h-[var(--chat-avatar-size)] w-[var(--chat-avatar-size)] shrink-0 opacity-0"
        />
      ) : (
        <Avatar className="h-[var(--chat-avatar-size)] w-[var(--chat-avatar-size)] shrink-0 transition-all duration-200">
          {avatarSrc ? <AvatarImage src={avatarSrc} alt={avatarAlt} /> : null}
          <AvatarFallback
            className={cn(
              "[font-size:var(--font-size-caption)] font-semibold",
              isUser
                ? "bg-[color:var(--chat-accent)] text-[color:var(--chat-accent-foreground)]"
                : "bg-[color:var(--chat-selected)] text-[color:var(--chat-accent-strong)]",
            )}
          >
            {avatarFallback}
          </AvatarFallback>
        </Avatar>
      )}

      {/* Message body */}
      <div
        className={cn(
          "flex max-w-[86%] flex-col gap-1 sm:max-w-[76%]",
          isUser ? "items-end" : "items-start",
        )}
      >
        {/* Branch navigator */}
        {message.parent_id && (
          <BranchNavigator
            conversationId={conversationId}
            parentId={message.parent_id}
            currentMessageId={message.id}
          />
        )}

        {showRecall && recallSteps && !isUser && (
          <MemoryRecallProgress
            steps={recallSteps}
            isComplete={Boolean(recallComplete)}
          />
        )}

        {/* Thinking block */}
        {(message.thinking || (isStreaming && streamingThinking)) && (
          <ThinkingBlock
            thinking={isStreaming ? (streamingThinking ?? "") : (message.thinking ?? "")}
            isStreaming={thinkingIsStreaming}
          />
        )}

        {/* Content bubble */}
        <div
          data-testid={`message-bubble-${message.id}`}
          className={cn(
            "[font-size:var(--font-size-body)] leading-[1.58] tracking-normal transition-colors duration-200",
            isSticker
              ? "bg-transparent p-0"
              : cn(
                "chat-message-bubble rounded-xl px-[var(--chat-bubble-px)] py-[var(--chat-bubble-py)]",
                  isUser
                    ? "rounded-tr-[4px] bubble-user"
                    : "rounded-tl-[4px] bubble-ai",
                ),
          )}
        >
          {editing ? (
            <div className="flex flex-col gap-2">
              <Textarea
                value={editContent}
                onChange={(e) => setEditContent(e.target.value)}
                aria-label={editMessageContentLabel}
                className="min-h-[60px] bg-background text-foreground"
                autoFocus
              />
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="xs"
                  onClick={handleEditSubmit}
                  aria-label={saveEditedMessageLabel}
                  title={saveEditedMessageLabel}
                >
                  {t("save")}
                </Button>
                <Button
                  type="button"
                  size="xs"
                  variant="ghost"
                  onClick={handleEditCancel}
                  aria-label={cancelEditMessageLabel}
                  title={cancelEditMessageLabel}
                >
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
            <ContentBlock content={displayContent || ""} media={message.media} imageJobs={imageJobs} metadata={message.metadata} messageId={message.id} isStreaming={isStreaming} pendingEdits={pendingEdits} characterId={characterId} onClearPendingEdits={clearPendingTableEdits} />
          )}
        </div>

        {/* Timestamp */}
        {!editing && !isStreaming && timestampLabel && (
          <time dateTime={message.created_at ?? undefined} className={cn(
            "mt-0.5 px-1 [font-size:var(--font-size-timestamp)] font-normal tracking-normal tabular-nums text-muted-foreground/70",
            isUser ? "text-right" : "text-left",
          )}>
            {timestampLabel}
          </time>
        )}

        {/* Action buttons */}
        {!editing && !isStreaming && !selectMode && (
          <div
            role="group"
            aria-label={messageActionsLabel}
            data-testid={`message-actions-${message.id}`}
            className="flex gap-0.5 rounded-lg bg-[color:var(--chat-header-surface)] p-0.5 opacity-90 transition-opacity md:opacity-0 md:group-hover:opacity-100 md:group-focus-within:opacity-100"
          >
            <Button
              type="button"
              size="icon-xs"
              variant="ghost"
              onClick={handleCopy}
              title={copied ? copiedMessageLabel : copyMessageLabel}
              aria-label={copied ? copiedMessageLabel : copyMessageLabel}
              className="chat-message-action h-8 w-8 rounded-lg text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground transition-colors duration-150"
            >
              {copied ? (
                <Check aria-hidden="true" className="size-3.5" />
              ) : (
                <Copy aria-hidden="true" className="size-3.5" />
              )}
            </Button>
            {!isUser && promptInspectData && (
              <Button
                type="button"
                size="icon-xs"
                variant="ghost"
                onClick={() => setShowPromptInspector(true)}
                title={viewPromptMessageLabel}
                aria-label={viewPromptMessageLabel}
                className="chat-message-action h-8 w-8 rounded-lg text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground transition-colors duration-150"
              >
                <FileText aria-hidden="true" className="size-3.5" />
              </Button>
            )}
            {onEdit && (
              <Button
                type="button"
                size="icon-xs"
                variant="ghost"
                onClick={() => setEditing(true)}
                title={editMessageLabel}
                aria-label={editMessageLabel}
                className="chat-message-action h-8 w-8 rounded-lg text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground transition-colors duration-150"
              >
                <Pencil aria-hidden="true" className="size-3.5" />
              </Button>
            )}
            {!isUser && onRegenerate && (
              <Button
                type="button"
                size="icon-xs"
                variant="ghost"
                onClick={() => onRegenerate(message.id)}
                title={regenerateMessageLabel}
                aria-label={regenerateMessageLabel}
                className="chat-message-action h-8 w-8 rounded-lg text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground transition-colors duration-150"
              >
                <RefreshCw aria-hidden="true" className="size-3.5" />
              </Button>
            )}
            {onDelete && (
              <Button
                type="button"
                size="icon-xs"
                variant="ghost"
                onClick={() => onDelete(message.id)}
                title={deleteMessageLabel}
                aria-label={deleteMessageLabel}
                className="chat-message-action h-8 w-8 rounded-lg text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground transition-colors duration-150"
              >
                <Trash2 aria-hidden="true" className="size-3.5" />
              </Button>
            )}
            {onDeleteFromHere && (
              <Button
                type="button"
                size="icon-xs"
                variant="ghost"
                onClick={() => onDeleteFromHere(message.id)}
                title={deleteFromHereMessageLabel}
                aria-label={deleteFromHereMessageLabel}
                className="chat-message-action h-8 w-8 rounded-lg text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground transition-colors duration-150"
              >
                <ScissorsLineDashed aria-hidden="true" className="size-3.5" />
              </Button>
            )}
          </div>
        )}
      </div>
    </article>
    {!isUser && (
      <PromptInspector
        open={showPromptInspector}
        onOpenChange={setShowPromptInspector}
        data={promptInspectData ?? null}
        thinking={message.thinking}
      />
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
    prev.assistantDisplayName === next.assistantDisplayName
  );
});
