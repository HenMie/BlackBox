"use client";

import { useRef, useEffect, useCallback, useMemo, useState } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import { useTranslations } from "next-intl";
import { AlertCircle, BookOpenText, Loader2, MessageSquareDashed, Settings, Sparkles } from "lucide-react";
import Link from "next/link";
import { useChatStore } from "@/stores/chat-store";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { MessageItem } from "./message-item";
import { Badge } from "@/components/ui/badge";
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
  const error = useChatStore((s) => s.error);
  const loadOlderMessages = useChatStore((s) => s.loadOlderMessages);
  const hasOlderMessages = useChatStore((s) => s.hasOlderMessages);
  const loadingOlder = useChatStore((s) => s.loadingOlder);
  const conversations = useChatStore((s) => s.conversations);
  const { profiles } = useUserProfiles();
  const currentConversation = useMemo(
    () => conversations.find((c) => c.id === conversationId),
    [conversations, conversationId],
  );
  const currentCharacterId = currentConversation?.character_id ?? undefined;
  const activeUserProfileId = userProfileId ?? currentConversation?.user_profile_id ?? null;
  const activeUserProfile = useMemo(() => {
    if (!activeUserProfileId) return undefined;
    return profiles.find((profile) => profile.id === activeUserProfileId);
  }, [profiles, activeUserProfileId]);
  const resolvedUserAvatarUrl = activeUserProfile?.avatar_url ?? undefined;
  const resolvedUserDisplayName =
    userProfileName ??
    currentConversation?.user_profile_name ??
    activeUserProfile?.username ??
    undefined;
  const t = useTranslations("chat");
  const tc = useTranslations("common");

  const [selectAnchorId, setSelectAnchorId] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<
    | { mode: "single"; anchorId: string }
    | { mode: "range"; anchorId: string; count: number }
    | null
  >(null);
  const selectMode = selectAnchorId !== null;

  const visibleMessages = useMemo(
    () => messages.filter((m) => m.is_active && !m.is_deleted),
    [messages],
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

  const clearPendingDelete = useCallback(() => {
    setPendingDelete(null);
  }, []);

  const handleDeleteClick = useCallback((messageId: string) => {
    setPendingDelete({ mode: "single", anchorId: messageId });
  }, []);

  const handleDeleteFromHereClick = useCallback((messageId: string) => {
    setSelectAnchorId(messageId);
  }, []);

  const handleToggleSelect = useCallback((messageId: string) => {
    const idx = visibleMessages.findIndex((m) => m.id === messageId);
    if (idx === -1) return;

    const anchorIdx = selectAnchorId
      ? visibleMessages.findIndex((m) => m.id === selectAnchorId)
      : -1;
    const isSelected = anchorIdx !== -1 && idx >= anchorIdx;

    if (isSelected) {
      const nextIdx = idx + 1;
      if (nextIdx >= visibleMessages.length) {
        setSelectAnchorId(null);
      } else {
        setSelectAnchorId(visibleMessages[nextIdx].id);
      }
    } else {
      setSelectAnchorId(messageId);
    }
  }, [visibleMessages, selectAnchorId]);

  const handleConfirmDelete = useCallback(() => {
    if (!selectAnchorId) return;
    setPendingDelete({
      mode: "range",
      anchorId: selectAnchorId,
      count: selectedIds.size,
    });
  }, [selectAnchorId, selectedIds.size]);

  const handleExecuteDelete = useCallback(async () => {
    if (!pendingDelete) return;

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
  }, [deleteMessage, deleteMessagesFrom, onMemoryHealthRefresh, pendingDelete, selectAnchorId]);

  useEffect(() => {
    if (!selectAnchorId) return;
    const stillExists = visibleMessages.some((message) => message.id === selectAnchorId);
    if (!stillExists) {
      setSelectAnchorId(null);
    }
  }, [selectAnchorId, visibleMessages]);

  const handleCancelSelect = useCallback(() => {
    setSelectAnchorId(null);
  }, []);

  const displayMessages = useMemo(() => {
    const result = [...visibleMessages];
    const hasStreamingInList = visibleMessages.some((m) => m.id === streamingMessageId);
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

  useEffect(() => {
    knownIdsRef.current = new Set(displayMessages.map((m) => m.id));
  }, [displayMessages]);

  const parentRef = useRef<HTMLDivElement>(null);
  const isNearBottomRef = useRef(true);
  const prevCountRef = useRef(0);

  // eslint-disable-next-line react-hooks/incompatible-library
  const virtualizer = useVirtualizer({
    count: displayMessages.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => 80,
    overscan: 5,
  });

  const rafIdRef = useRef<number>(0);

  const handleScroll = useCallback(() => {
    const el = parentRef.current;
    if (!el) return;

    if (el.scrollTop < 100 && hasOlderMessages && !loadingOlder) {
      loadOlderMessages();
    }

    if (rafIdRef.current) return;
    rafIdRef.current = requestAnimationFrame(() => {
      rafIdRef.current = 0;
      const nextEl = parentRef.current;
      if (!nextEl) return;
      isNearBottomRef.current = nextEl.scrollHeight - nextEl.scrollTop - nextEl.clientHeight < 100;
    });
  }, [hasOlderMessages, loadingOlder, loadOlderMessages]);

  useEffect(() => () => cancelAnimationFrame(rafIdRef.current), []);

  useEffect(() => {
    if (displayMessages.length > 0 && isNearBottomRef.current) {
      virtualizer.scrollToIndex(displayMessages.length - 1, {
        align: "end",
        behavior: "auto",
      });
    }
  }, [displayMessages.length, streamingContent, virtualizer]);

  useEffect(() => {
    const prevCount = prevCountRef.current;
    if (prevCount > 0 && displayMessages.length > prevCount && !isNearBottomRef.current) {
      const added = displayMessages.length - prevCount;
      virtualizer.scrollToIndex(added, {
        align: "start",
        behavior: "auto",
      });
    }
    prevCountRef.current = displayMessages.length;
  }, [displayMessages.length, virtualizer]);

  const prevStreamingIdRef = useRef<string | null>(null);
  const [ariaAnnouncement, setAriaAnnouncement] = useState("");

  useEffect(() => {
    const prevId = prevStreamingIdRef.current;
    prevStreamingIdRef.current = streamingMessageId ?? null;

    if (prevId && !streamingMessageId) {
      const completedMsg = displayMessages.find((m) => m.id === prevId);
      if (completedMsg?.content) {
        setAriaAnnouncement(t("aiReplied", { content: completedMsg.content.slice(0, 200) }));
        const timer = setTimeout(() => setAriaAnnouncement(""), 5000);
        return () => clearTimeout(timer);
      }
    }
  }, [streamingMessageId, displayMessages, t]);

  if (displayMessages.length === 0) {
    return (
      <section className="flex flex-1 items-center justify-center px-6 py-6 text-center" aria-labelledby="chat-empty-state-title" aria-describedby="chat-empty-state-description">
        <div className="paper-note flex max-w-xl flex-col items-center gap-4 rounded-[2rem] px-6 py-10 md:px-8">
          <Badge variant="outline">Message workspace</Badge>
          <div className="flex h-16 w-16 items-center justify-center rounded-[1.4rem] border border-paper-border/80 bg-gold-soft text-primary shadow-sm">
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
          <div className="grid w-full gap-3 text-left md:grid-cols-2">
            <div className="paper-note rounded-[1.4rem] px-4 py-3">
              <div className="flex items-center gap-2 text-sm font-medium text-foreground">
                <BookOpenText className="size-4 text-primary" />
                <span>先选择角色或会话</span>
              </div>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">左侧账本负责检索角色、切换人设并创建新的对话入口。</p>
            </div>
            <div className="paper-note rounded-[1.4rem] px-4 py-3">
              <div className="flex items-center gap-2 text-sm font-medium text-foreground">
                <Sparkles className="size-4 text-primary" />
                <span>错误与状态会明确出现</span>
              </div>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">一旦模型或 API key 不可用，这里会直接给出解释与下一步入口。</p>
            </div>
          </div>
        </div>
      </section>
    );
  }

  return (
    <>
      <div
        ref={parentRef}
        className="flex-1 overflow-y-auto bg-transparent"
        onScroll={handleScroll}
        role="log"
        aria-live="polite"
        aria-relevant="additions text"
        aria-label={t("selectOrStart")}
      >
        <div className="space-y-3 px-4 pb-4 pt-4 md:px-6">
          {error ? null : (
            <div className="paper-note flex flex-wrap items-center justify-between gap-3 rounded-[1.4rem] px-4 py-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Badge variant="outline">Message list</Badge>
                <span className="paper-eyebrow text-[10px] font-medium">Reading flow</span>
              </div>
              <p className="text-sm leading-6 text-muted-foreground">保留回看旧消息、删除语义、错误横幅与提示词检查入口，避免只剩漂亮气泡。</p>
            </div>
            {resolvedUserDisplayName ? <div className="paper-chip rounded-full px-3 py-1 text-[11px]">当前档案：{resolvedUserDisplayName}</div> : null}
            </div>
          )}

          {loadingOlder && (
            <div className="flex items-center justify-center py-2 text-muted-foreground">
              <Loader2 className="size-4 animate-spin" />
            </div>
          )}
          {hasOlderMessages && !loadingOlder && (
            <div className="flex items-center justify-center py-1">
              <button
                onClick={loadOlderMessages}
                aria-label={t("scrollUpForMore")}
                className="paper-chip rounded-full px-4 py-2 text-xs transition-colors hover:text-foreground"
              >
                {t("scrollUpForMore")}
              </button>
            </div>
          )}
        </div>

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
            const recallSteps =
              recallVisible && memoryStatus?.recall?.message_id === msg.id
                ? (memoryStatus.recall.steps ?? [])
                : undefined;
            const recallComplete =
              recallVisible && memoryStatus?.recall?.message_id === msg.id
                ? memoryStatus.recall.is_complete
                : false;
            const showRecall = Boolean(recallSteps && recallSteps.length > 0);

            const imageEntries = msg.content?.includes("[generating_image:")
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
                />
              </div>
            );
          })}
        </div>
        {error && <ChatErrorBanner error={error} t={t} />}
      </div>
      {selectMode && (
        <div className="paper-divider flex items-center justify-between border-t border-paper-border/70 bg-paper/88 px-4 py-3" role="toolbar" aria-label={t("deleteSelectedCount", { count: selectedIds.size })}>
          <span className="text-sm text-muted-foreground">
            {t("deleteSelectedCount", { count: selectedIds.size })}
          </span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={handleCancelSelect}>
              {tc("cancel")}
            </Button>
            <Button variant="destructive" size="sm" onClick={handleConfirmDelete} disabled={selectedIds.size === 0}>
              {tc("delete")}
            </Button>
          </div>
        </div>
      )}
      <div role="status" aria-live="polite" aria-atomic="true" className="sr-only">
        {ariaAnnouncement}
      </div>
      <AlertDialog open={pendingDelete !== null} onOpenChange={(open) => { if (!open) clearPendingDelete(); }}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {pendingDelete?.mode === "range"
                ? `${t("deleteSelectedCount", { count: pendingDelete.count })} · ${t("deleteFromHere")}`
                : pendingDeleteMessage?.content?.trim() || tc("delete")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              className="border border-destructive/40 bg-destructive text-destructive-foreground hover:bg-destructive/90"
              onClick={() => {
                void handleExecuteDelete();
              }}
            >
              {pendingDelete?.mode === "range" ? t("deleteFromHere") : tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}

function ChatErrorBanner({
  error,
  t,
}: {
  error: string;
  t: ReturnType<typeof useTranslations>;
}) {
  const needsSettings = error.includes("No model configured") || error.includes("No valid API key");

  let message: string;
  if (error.includes("No model configured")) {
    message = t("errorNoModel");
  } else if (error.includes("No valid API key")) {
    message = t("errorNoApiKey");
  } else {
    message = t("errorGeneric", { detail: error });
  }

  return (
    <div className="mx-4 mb-4 mt-2 rounded-[1.5rem] border border-destructive/20 bg-destructive/10 px-4 py-3 text-sm text-destructive shadow-[inset_0_1px_0_oklch(1_0_0/0.3)] md:mx-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-2.5">
          <AlertCircle className="mt-0.5 size-4 shrink-0" />
          <div className="space-y-1">
            <p className="font-medium">{message}</p>
            <p className="text-xs leading-5 text-destructive/80">错误必须显式保留，避免把 unknown 状态伪装成可继续发送。</p>
          </div>
        </div>
        {needsSettings ? (
          <Button asChild variant="outline" size="sm" className="border-destructive/25 bg-white/40 hover:bg-white/60 dark:bg-black/20 dark:hover:bg-black/30">
            <Link href="/settings?panel=models">
              <Settings className="size-4" />
              {t("goToSettings")}
            </Link>
          </Button>
        ) : null}
      </div>
    </div>
  );
}
