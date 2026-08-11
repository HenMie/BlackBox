"use client";

import { useRef, useEffect, useId, useLayoutEffect, useCallback, useMemo, useState } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import { useTranslations } from "next-intl";
import { AlertCircle, Loader2, MessageSquareDashed, RefreshCw, Settings } from "lucide-react";
import Link from "next/link";
import { ApiError } from "@/lib/api";
import { useChatStore } from "@/stores/chat-store";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { MessageItem } from "./message-item";
import { Button } from "@/components/ui/button";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

interface MessageListProps {
  conversationId: string;
  recallVisible?: boolean;
  assistantAvatarUrl?: string;
  assistantDisplayName?: string;
  userProfileId?: string | null;
  userProfileName?: string | null;
  onMemoryHealthRefresh?: () => Promise<unknown>;
}

const DELETE_MESSAGE_PREVIEW_LENGTH = 180;

function buildDeleteMessagePreview(
  content: string | null | undefined,
  fallback: string,
) {
  const normalized = content?.trim().replace(/\s+/g, " ");
  if (!normalized) return fallback;

  const characters = Array.from(normalized);
  if (characters.length <= DELETE_MESSAGE_PREVIEW_LENGTH) return normalized;

  return `${characters.slice(0, DELETE_MESSAGE_PREVIEW_LENGTH).join("")}...`;
}

function resolveMessageListErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export function MessageList({
  conversationId,
  recallVisible = true,
  assistantAvatarUrl,
  assistantDisplayName,
  userProfileId,
  userProfileName,
  onMemoryHealthRefresh,
}: MessageListProps) {
  const messages = useChatStore((s) => s.messages);
  const streamingMessageId = useChatStore((s) => s.streamingMessageId);
  const streamingContent = useChatStore((s) => s.streamingContent);
  const regenerateMessage = useChatStore((s) => s.regenerateMessage);
  const editMessage = useChatStore((s) => s.editMessage);
  const deleteMessage = useChatStore((s) => s.deleteMessage);
  const deleteMessagesFrom = useChatStore((s) => s.deleteMessagesFrom);
  const imageJobs = useChatStore((s) => s.imageJobs);
  const promptInspectData = useChatStore((s) => s.promptInspectData);
  const memoryStatus = useChatStore((s) => s.memoryStatus);
  const streamingThinking = useChatStore((s) => s.streamingThinking);
  const loading = useChatStore((s) => s.loading);
  const messageLoadError = useChatStore((s) => s.messageLoadError);
  const error = useChatStore((s) => s.error);
  const loadMessages = useChatStore((s) => s.loadMessages);
  const loadOlderMessages = useChatStore((s) => s.loadOlderMessages);
  const hasOlderMessages = useChatStore((s) => s.hasOlderMessages);
  const loadingOlder = useChatStore((s) => s.loadingOlder);
  const olderMessagesError = useChatStore((s) => s.olderMessagesError);
  const conversations = useChatStore((s) => s.conversations);
  const { profiles } = useUserProfiles();
  const olderMessagesErrorTitleId = useId();
  const olderMessagesErrorDetailId = useId();
  const deleteActionErrorTitleId = useId();
  const deleteActionErrorDetailId = useId();
  const currentConversation = useMemo(
    () => conversations.find((c) => c.id === conversationId),
    [conversations, conversationId]
  );
  const currentCharacterId = currentConversation?.character_id ?? undefined;
  const activeUserProfileId = userProfileId ?? currentConversation?.user_profile_id ?? null;
  const profilesById = useMemo(
    () => new Map(profiles.map((profile) => [profile.id, profile])),
    [profiles]
  );
  const activeUserProfile = activeUserProfileId
    ? profilesById.get(activeUserProfileId)
    : undefined;
  const resolvedUserAvatarUrl = activeUserProfile?.avatar_url ?? undefined;
  const resolvedUserDisplayName =
    userProfileName ??
    currentConversation?.user_profile_name ??
    activeUserProfile?.username ??
    undefined;
  const t = useTranslations("chat");
  const tc = useTranslations("common");
  const retryMessages = useCallback(() => {
    void loadMessages(conversationId).catch(() => {
      // loadMessages stores the failure in messageLoadError rendered below.
    });
  }, [conversationId, loadMessages]);

  const [selectAnchorId, setSelectAnchorId] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<
    | { mode: "single"; anchorId: string }
    | { mode: "range"; anchorId: string; count: number }
    | null
  >(null);
  const [deletingMessages, setDeletingMessages] = useState(false);
  const [deleteActionError, setDeleteActionError] = useState("");
  const selectMode = selectAnchorId !== null;

  // 只显示活跃且未删除的消息
  const visibleMessages = useMemo(
    () => messages.filter((m) => m.is_active && !m.is_deleted),
    [messages]
  );

  const pendingDeleteMessage = useMemo(() => {
    if (!pendingDelete) return null;
    return visibleMessages.find((message) => message.id === pendingDelete.anchorId) ?? null;
  }, [pendingDelete, visibleMessages]);

  const selectedIds = useMemo(() => {
    if (!selectAnchorId) return new Set<string>();
    const idx = visibleMessages.findIndex((m) => m.id === selectAnchorId);
    if (idx === -1) return new Set<string>();
    return new Set(visibleMessages.slice(idx).map((m) => m.id));
  }, [selectAnchorId, visibleMessages]);
  const selectedCountLabel = t("deleteSelectedCount", { count: selectedIds.size });
  const pendingDeleteActionLabel = deletingMessages
    ? t("deletingMessages")
    : pendingDelete?.mode === "range" ? t("deleteFromHere") : tc("delete");
  const pendingDeleteDescription = pendingDelete?.mode === "range"
    ? `${t("deleteSelectedCount", { count: pendingDelete.count })} · ${t("deleteFromHere")}`
    : buildDeleteMessagePreview(pendingDeleteMessage?.content, tc("delete"));

  const clearPendingDelete = useCallback(() => {
    setPendingDelete(null);
    setDeleteActionError("");
  }, []);

  const handleDeleteClick = useCallback((messageId: string) => {
    setDeleteActionError("");
    setPendingDelete({ mode: "single", anchorId: messageId });
  }, []);

  const handleDeleteFromHereClick = useCallback((messageId: string) => {
    setSelectAnchorId(messageId);
  }, []);

  // 勾选切换：取消勾选时移除该消息及其上方的选中，勾选时设为新锚点
  const handleToggleSelect = useCallback((messageId: string) => {
    const idx = visibleMessages.findIndex((m) => m.id === messageId);
    if (idx === -1) return;

    const anchorIdx = selectAnchorId
      ? visibleMessages.findIndex((m) => m.id === selectAnchorId)
      : -1;
    const isSelected = anchorIdx !== -1 && idx >= anchorIdx;

    if (isSelected) {
      // 取消勾选：锚点下移到下一条，若无下一条则退出勾选模式
      const nextIdx = idx + 1;
      if (nextIdx >= visibleMessages.length) {
        setSelectAnchorId(null);
      } else {
        setSelectAnchorId(visibleMessages[nextIdx].id);
      }
    } else {
      // 勾选：设为新锚点，从此处到末尾全选
      setSelectAnchorId(messageId);
    }
  }, [visibleMessages, selectAnchorId]);

  const handleConfirmDelete = useCallback(() => {
    if (!selectAnchorId) return;
    setDeleteActionError("");
    setPendingDelete({
      mode: "range",
      anchorId: selectAnchorId,
      count: selectedIds.size,
    });
  }, [selectAnchorId, selectedIds.size]);

  const handleExecuteDelete = useCallback(async () => {
    if (!pendingDelete || deletingMessages) return;

    setDeleteActionError("");
    setDeletingMessages(true);
    try {
      if (pendingDelete.mode === "single") {
        await deleteMessage(pendingDelete.anchorId);
        await onMemoryHealthRefresh?.();
        if (selectAnchorId === pendingDelete.anchorId) {
          setSelectAnchorId(null);
        }
        setPendingDelete(null);
        return;
      }

      await deleteMessagesFrom(pendingDelete.anchorId);
      await onMemoryHealthRefresh?.();
      setSelectAnchorId(null);
      setPendingDelete(null);
    } catch (error) {
      setDeleteActionError(resolveMessageListErrorMessage(error, t("deleteFailed")));
    } finally {
      setDeletingMessages(false);
    }
  }, [deleteMessage, deleteMessagesFrom, deletingMessages, onMemoryHealthRefresh, pendingDelete, selectAnchorId, t]);

  useEffect(() => {
    if (!selectAnchorId) return;
    const stillExists = visibleMessages.some((message) => message.id === selectAnchorId);
    if (!stillExists) {
      setSelectAnchorId(null);
    }
  }, [selectAnchorId, visibleMessages]);

  // 取消勾选模式
  const handleCancelSelect = useCallback(() => {
    setSelectAnchorId(null);
  }, []);

  // 如果有流式消息且不在列表中，追加一个临时消息用于渲染
  const displayMessages = useMemo(() => {
    const result = [...visibleMessages];
    const hasStreamingInList = visibleMessages.some(
      (m) => m.id === streamingMessageId,
    );
    if (streamingMessageId && !hasStreamingInList) {
      result.push({
        id: streamingMessageId,
        conversation_id: conversationId,
        parent_id: null,
        regen_group_id: null,
        role: "assistant" as const,
        content: streamingContent,
        is_active: true,
        is_deleted: false,
        metadata: null,
        media: [],
        created_at: new Date().toISOString(),
      });
    }
    return result;
  }, [visibleMessages, streamingMessageId, streamingContent, conversationId]);

  // Track known message IDs to avoid re-playing animations on virtual remount
  const knownIdsRef = useRef<Set<string>>(new Set());
  const newMessageIds = useMemo(() => {
    const newIds = new Set<string>();
    for (const msg of displayMessages) {
      if (!knownIdsRef.current.has(msg.id)) {
        newIds.add(msg.id);
      }
    }
    return newIds;
  }, [displayMessages]);

  // Sync known IDs after render (avoid side effects in useMemo)
  useEffect(() => {
    knownIdsRef.current = new Set(displayMessages.map((m) => m.id));
  }, [displayMessages]);

  const parentRef = useRef<HTMLDivElement>(null);
  const isNearBottomRef = useRef(true);
  const prevScrollMetricsRef = useRef({ count: 0, scrollHeight: 0 });
  const scrollAnimationFrameRef = useRef<number | null>(null);

  const virtualizer = useVirtualizer({
    count: displayMessages.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => 80,
    overscan: 5,
  });

  // 检测用户是否在底部附近 + 加载旧消息
  const rafIdRef = useRef<number>(0);

  const handleScroll = useCallback(() => {
    const el = parentRef.current;
    if (!el) return;

    // 数据加载：立即触发（不需要 RAF，避免延迟导致顶部空白）
    if (el.scrollTop < 100 && hasOlderMessages && !loadingOlder && !olderMessagesError) {
      loadOlderMessages();
    }

    // 布局读取：通过 RAF 节流
    if (rafIdRef.current) return;
    rafIdRef.current = requestAnimationFrame(() => {
      rafIdRef.current = 0;
      const el = parentRef.current;
      if (!el) return;
      isNearBottomRef.current =
        el.scrollHeight - el.scrollTop - el.clientHeight < 100;
    });
  }, [hasOlderMessages, loadingOlder, loadOlderMessages, olderMessagesError]);

  // Cleanup RAF on unmount
  useEffect(() => () => cancelAnimationFrame(rafIdRef.current), []);

  useEffect(() => {
    const initialEl = parentRef.current;
    const initialWindow = initialEl?.ownerDocument?.defaultView;
    return () => {
      if (scrollAnimationFrameRef.current !== null && initialWindow) {
        initialWindow.cancelAnimationFrame(scrollAnimationFrameRef.current);
      }
      scrollAnimationFrameRef.current = null;
    };
  }, []);

  // 仅在用户已处于底部时自动滚动；避免 tanstack virtual 在卸载期间的 requestAnimationFrame 崩溃路径
  useLayoutEffect(() => {
    const el = parentRef.current;
    const ownerWindow = el?.ownerDocument?.defaultView;
    if (!el || !ownerWindow || displayMessages.length === 0 || !isNearBottomRef.current) {
      return;
    }

    if (scrollAnimationFrameRef.current !== null) {
      ownerWindow.cancelAnimationFrame(scrollAnimationFrameRef.current);
    }

    scrollAnimationFrameRef.current = ownerWindow.requestAnimationFrame(() => {
      const currentEl = parentRef.current;
      if (!currentEl) return;
      currentEl.scrollTop = currentEl.scrollHeight;
      scrollAnimationFrameRef.current = null;
    });

    return () => {
      if (scrollAnimationFrameRef.current !== null) {
        ownerWindow.cancelAnimationFrame(scrollAnimationFrameRef.current);
        scrollAnimationFrameRef.current = null;
      }
    };
  }, [displayMessages.length, streamingContent]);

  // Preserve scroll position when older messages are prepended without using virtualizer.scrollToIndex
  useLayoutEffect(() => {
    const el = parentRef.current;
    if (!el) return;

    const prev = prevScrollMetricsRef.current;
    if (prev.count > 0 && displayMessages.length > prev.count && !isNearBottomRef.current) {
      const scrollDelta = el.scrollHeight - prev.scrollHeight;
      if (scrollDelta > 0) {
        el.scrollTop += scrollDelta;
      }
    }

    prevScrollMetricsRef.current = {
      count: displayMessages.length,
      scrollHeight: el.scrollHeight,
    };
  }, [displayMessages.length]);

  // ARIA live region: announce completed AI responses for screen readers
  const prevStreamingIdRef = useRef<string | null>(null);
  const pendingAnnouncementIdRef = useRef<string | null>(null);
  const [ariaAnnouncement, setAriaAnnouncement] = useState("");

  useEffect(() => {
    prevStreamingIdRef.current = null;
    pendingAnnouncementIdRef.current = null;
    setAriaAnnouncement("");
  }, [conversationId]);

  useEffect(() => {
    const prevId = prevStreamingIdRef.current;
    prevStreamingIdRef.current = streamingMessageId ?? null;

    if (prevId && !streamingMessageId) {
      pendingAnnouncementIdRef.current = prevId;
    }

    const pendingId = pendingAnnouncementIdRef.current;
    if (!pendingId) return;

    const completedMsg = displayMessages.find(
      (message) => message.id === pendingId && message.role === "assistant",
    );
    if (completedMsg?.content) {
      pendingAnnouncementIdRef.current = null;
      setAriaAnnouncement(t("aiReplied", { content: completedMsg.content.slice(0, 200) }));
    }
  }, [streamingMessageId, displayMessages, t]);

  useEffect(() => {
    if (!ariaAnnouncement) return;
    const timer = window.setTimeout(() => setAriaAnnouncement(""), 5000);
    return () => window.clearTimeout(timer);
  }, [ariaAnnouncement]);

  if (displayMessages.length === 0) {
    if (loading) {
      return (
        <section
          role="status"
          aria-busy="true"
          aria-label={t("loadingMessages")}
          className="flex flex-1 items-center justify-center px-6 py-6 text-muted-foreground"
        >
          <Loader2 aria-hidden="true" className="size-5 animate-spin" />
          <span className="sr-only">{t("loadingMessages")}</span>
        </section>
      );
    }

    if (messageLoadError) {
      return (
        <MessageLoadErrorBanner
          error={messageLoadError}
          onRetry={retryMessages}
          t={t}
          centered
        />
      );
    }

    if (error) {
      return (
        <section className="flex flex-1 items-center justify-center px-2 py-6">
          <div className="w-full max-w-lg">
            <ChatErrorBanner error={error} t={t} />
          </div>
        </section>
      );
    }

    return (
      <section
        className="flex flex-1 items-center justify-center px-6 py-6 text-center"
        aria-labelledby="chat-empty-state-title"
        aria-describedby="chat-empty-state-description"
      >
        <div className="flex max-w-xl flex-col items-center gap-4 rounded-[1.75rem] border border-white/8 bg-background/50 px-6 py-10 shadow-[0_24px_60px_-44px_rgba(15,23,42,0.22)] backdrop-blur-2xl md:px-8">
          <div className="flex h-16 w-16 items-center justify-center rounded-[1.4rem] border border-white/8 bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)] shadow-[inset_0_1px_0_rgba(255,255,255,0.24)]">
            <MessageSquareDashed className="size-8" aria-hidden="true" />
          </div>
          <div className="space-y-2">
            <h2 id="chat-empty-state-title" className="text-lg font-semibold text-foreground">
              {t("startNewChat")}
            </h2>
            <p id="chat-empty-state-description" className="max-w-md text-sm leading-7 text-muted-foreground">
              {t("selectOrStart")}
            </p>
          </div>
        </div>
      </section>
    );
  }

  return (
    <>
      <div
        ref={parentRef}
        data-testid="message-list-scroll"
        className="flex-1 overflow-y-auto bg-transparent"
        role="log"
        aria-live="off"
        onScroll={handleScroll}
      >
        {/* Loading older messages indicator */}
        {loadingOlder && (
          <div
            role="status"
            aria-busy="true"
            aria-label={t("loadingOlderMessages")}
            className="flex items-center justify-center py-3 text-muted-foreground"
          >
            <Loader2 aria-hidden="true" className="size-4 animate-spin text-muted-foreground" />
            <span className="sr-only">{t("loadingOlderMessages")}</span>
          </div>
        )}
        {olderMessagesError && !loadingOlder && (
          <div
            role="alert"
            aria-labelledby={olderMessagesErrorTitleId}
            aria-describedby={olderMessagesErrorDetailId}
            className="mx-auto my-2 flex max-w-lg flex-col items-center gap-2 rounded-2xl border border-destructive/25 bg-destructive/5 px-4 py-3 text-center text-xs"
          >
            <p id={olderMessagesErrorTitleId} className="font-medium text-destructive">{t("loadOlderMessagesFailed")}</p>
            <p id={olderMessagesErrorDetailId} className="text-muted-foreground">{olderMessagesError}</p>
            <button
              type="button"
              onClick={loadOlderMessages}
              aria-label={t("retryLoadOlderMessages")}
              title={t("retryLoadOlderMessages")}
              className="rounded-full bg-background/70 px-3 py-1 font-medium text-[color:var(--theme-shell-accent)] transition-colors hover:bg-background"
            >
              {t("retryLoadOlderMessages")}
            </button>
          </div>
        )}
        {hasOlderMessages && !loadingOlder && !olderMessagesError && (
          <div className="flex items-center justify-center py-2">
            <button
              type="button"
              onClick={loadOlderMessages}
              aria-label={t("scrollUpForMore")}
              title={t("scrollUpForMore")}
              className="rounded-full bg-background/52 px-3 py-1 text-xs text-[color:var(--theme-shell-accent)] transition-colors hover:bg-background/70 hover:text-[color:var(--theme-shell-accent)]"
            >
              {t("scrollUpForMore")}
            </button>
          </div>
        )}
        <div
          style={{
            height: `${virtualizer.getTotalSize()}px`,
            width: "100%",
            position: "relative",
          }}
        >
          {virtualizer.getVirtualItems().map((virtualItem) => {
            const msg = displayMessages[virtualItem.index];
            const isStreaming = msg.id === streamingMessageId;
            const previousMessage = virtualItem.index > 0 ? displayMessages[virtualItem.index - 1] : undefined;
            const continuesFromPrevious = Boolean(
              previousMessage &&
              previousMessage.role === msg.role &&
              previousMessage.is_active &&
              !previousMessage.is_deleted,
            );
            const recallSteps =
              recallVisible && memoryStatus?.recall?.message_id === msg.id
                ? (memoryStatus.recall.steps ?? [])
                : undefined;
            const recallComplete =
              recallVisible && memoryStatus?.recall?.message_id === msg.id
                ? memoryStatus.recall.is_complete
                : false;
            const showRecall = Boolean(recallSteps && recallSteps.length > 0);

            // 仅提取该消息相关的 imageJobs（大多数消息为 undefined）
            const imageEntries = msg.content?.includes('[generating_image:')
              ? Object.entries(imageJobs).filter(([id]) => msg.content!.includes(id))
              : undefined;
            const msgImageJobs = imageEntries && imageEntries.length > 0
              ? Object.fromEntries(imageEntries)
              : undefined;

            return (
              <div
                key={virtualItem.key}
                data-index={virtualItem.index}
                ref={virtualizer.measureElement}
                style={{
                  position: "absolute",
                  top: 0,
                  left: 0,
                  width: "100%",
                  transform: `translateY(${virtualItem.start}px)`,
                  contain: "layout style",
                }}
              >
                <MessageItem
                  message={msg}
                  isNew={newMessageIds.has(msg.id)}
                  isStreaming={isStreaming}
                  streamingContent={isStreaming ? streamingContent : undefined}
                  streamingThinking={isStreaming ? streamingThinking : undefined}
                  conversationId={conversationId}
                  imageJobs={msgImageJobs}
                  promptInspectData={promptInspectData[msg.id] ?? null}
                  onRegenerate={regenerateMessage}
                  onEdit={editMessage}
                  onDelete={handleDeleteClick}
                  onDeleteFromHere={handleDeleteFromHereClick}
                  selectMode={selectMode}
                  isSelected={selectedIds.has(msg.id)}
                  onToggleSelect={handleToggleSelect}
                  characterId={currentCharacterId}
                  showRecall={showRecall}
                  recallSteps={recallSteps}
                  recallComplete={recallComplete}
                  assistantAvatarUrl={assistantAvatarUrl}
                  assistantDisplayName={assistantDisplayName}
                  userAvatarUrl={resolvedUserAvatarUrl}
                  userDisplayName={resolvedUserDisplayName}
                  continuesFromPrevious={continuesFromPrevious}
                />
              </div>
            );
          })}
        </div>
        {error && (
          <ChatErrorBanner error={error} t={t} />
        )}
        {messageLoadError && (
          <MessageLoadErrorBanner
            error={messageLoadError}
            onRetry={retryMessages}
            t={t}
          />
        )}
      </div>
      {/* 勾选删除底部操作栏 */}
      {selectMode && (
        <div
          role="toolbar"
          aria-label={selectedCountLabel}
          className="flex items-center justify-between border-t border-white/8 bg-background/64 px-4 py-3 backdrop-blur-xl"
        >
          <span className="text-sm text-muted-foreground">
            {selectedCountLabel}
          </span>
          <div className="flex gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              title={tc("cancel")}
              onClick={handleCancelSelect}
            >
              {tc("cancel")}
            </Button>
            <Button
              type="button"
              variant="destructive"
              size="sm"
              title={tc("delete")}
              onClick={handleConfirmDelete}
              disabled={selectedIds.size === 0}
            >
              {tc("delete")}
            </Button>
          </div>
        </div>
      )}
      {/* ARIA live region for screen readers */}
      <div
        role="status"
        aria-live="polite"
        aria-atomic="true"
        className="sr-only"
      >
        {ariaAnnouncement}
      </div>
      <AlertDialog
        open={pendingDelete !== null}
        onOpenChange={(open) => {
          if (!open && deletingMessages) return;
          if (!open) clearPendingDelete();
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
            <AlertDialogDescription className="break-words">
              {pendingDeleteDescription}
            </AlertDialogDescription>
            {deleteActionError ? (
              <div
                role="alert"
                aria-labelledby={deleteActionErrorTitleId}
                aria-describedby={deleteActionErrorDetailId}
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                <span id={deleteActionErrorTitleId} className="sr-only">{t("deleteFailed")}</span>
                <p id={deleteActionErrorDetailId}>{deleteActionError}</p>
              </div>
            ) : null}
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deletingMessages}>
              {tc("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              className="border border-destructive/40 bg-destructive text-destructive-foreground hover:bg-destructive/90"
              disabled={deletingMessages}
              aria-busy={deletingMessages}
              aria-label={pendingDeleteActionLabel}
              title={pendingDeleteActionLabel}
              onClick={(event) => {
                event.preventDefault();
                void handleExecuteDelete();
              }}
            >
              {pendingDeleteActionLabel}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}

function MessageLoadErrorBanner({
  error,
  onRetry,
  t,
  centered = false,
}: {
  error: string;
  onRetry: () => void;
  t: ReturnType<typeof useTranslations>;
  centered?: boolean;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={
        centered
          ? "flex flex-1 items-center justify-center px-6 py-6 text-center"
          : "mx-4 my-3 flex flex-col items-start gap-2.5 rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm"
      }
    >
      <div className={centered ? "flex max-w-md flex-col items-center gap-4" : "flex flex-col items-start gap-2.5"}>
        <div className={centered ? "flex flex-col items-center gap-2" : "flex items-start gap-2.5"}>
          <AlertCircle
            aria-hidden="true"
            className={centered ? "size-8 text-destructive" : "mt-0.5 size-4 shrink-0 text-destructive"}
          />
          <div className={centered ? "space-y-2" : "space-y-1"}>
            <p id={titleId} className="font-semibold text-foreground">
              {t("messageLoadFailed")}
            </p>
            <p id={detailId} className="text-sm leading-6 text-muted-foreground">
              {error}
            </p>
          </div>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={onRetry}
          aria-label={t("retryLoadMessages")}
          title={t("retryLoadMessages")}
        >
          <RefreshCw aria-hidden="true" className="size-3.5" />
          {t("retryLoadMessages")}
        </Button>
      </div>
    </div>
  );
}

function ChatErrorBanner({
  error,
  t,
}: {
  error: string;
  t: ReturnType<typeof useTranslations>;
}) {
  const messageId = useId();
  const needsSettings =
    error.includes("No model configured") ||
    error.includes("No valid API key");

  let message: string;
  if (error.includes("No model configured")) {
    message = t("errorNoModel");
  } else if (error.includes("No valid API key")) {
    message = t("errorNoApiKey");
  } else {
    message = t("errorGeneric", { detail: error });
  }

  return (
    <div
      role="alert"
      aria-labelledby={messageId}
      className="mx-4 my-3 flex flex-col gap-2.5 rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        <span id={messageId}>{message}</span>
      </div>
      {needsSettings && (
        <Link
          href="/settings"
          aria-label={t("goToSettings")}
          title={t("goToSettings")}
          className="inline-flex w-fit items-center gap-1.5 rounded-lg bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground transition-colors hover:bg-primary/85"
        >
          <Settings aria-hidden="true" className="size-3.5" />
          {t("goToSettings")}
        </Link>
      )}
    </div>
  );
}
