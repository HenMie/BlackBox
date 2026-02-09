"use client";

import { useRef, useEffect, useCallback } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import { useTranslations } from "next-intl";
import { useChatStore, type Message } from "@/stores/chat-store";
import { MessageItem } from "./message-item";

interface MessageListProps {
  conversationId: string;
}

export function MessageList({ conversationId }: MessageListProps) {
  const messages = useChatStore((s) => s.messages);
  const streamingMessageId = useChatStore((s) => s.streamingMessageId);
  const streamingContent = useChatStore((s) => s.streamingContent);
  const regenerateMessage = useChatStore((s) => s.regenerateMessage);
  const editMessage = useChatStore((s) => s.editMessage);
  const deleteMessage = useChatStore((s) => s.deleteMessage);
  const imageJobs = useChatStore((s) => s.imageJobs);
  const t = useTranslations("chat");

  // 只显示活跃且未删除的消息
  const visibleMessages = messages.filter((m) => m.is_active && !m.is_deleted);

  // 如果有流式消息且不在列表中，追加一个临时消息用于渲染
  const displayMessages: Message[] = [...visibleMessages];
  const hasStreamingInList = visibleMessages.some(
    (m) => m.id === streamingMessageId,
  );
  if (streamingMessageId && !hasStreamingInList) {
    displayMessages.push({
      id: streamingMessageId,
      conversation_id: conversationId,
      parent_id: null,
      regen_group_id: null,
      role: "assistant",
      content: streamingContent,
      is_active: true,
      is_deleted: false,
      metadata: null,
      media: [],
      created_at: new Date().toISOString(),
    });
  }

  const parentRef = useRef<HTMLDivElement>(null);
  const isNearBottomRef = useRef(true);

  // eslint-disable-next-line react-hooks/incompatible-library
  const virtualizer = useVirtualizer({
    count: displayMessages.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => 80,
    overscan: 5,
  });

  // 检测用户是否在底部附近
  const handleScroll = useCallback(() => {
    const el = parentRef.current;
    if (!el) return;
    const threshold = 100;
    isNearBottomRef.current =
      el.scrollHeight - el.scrollTop - el.clientHeight < threshold;
  }, []);

  // 仅在用户已处于底部时自动滚动
  useEffect(() => {
    if (displayMessages.length > 0 && isNearBottomRef.current) {
      virtualizer.scrollToIndex(displayMessages.length - 1, {
        align: "end",
        behavior: "auto",
      });
    }
  }, [displayMessages.length, streamingContent, virtualizer]);

  if (displayMessages.length === 0) {
    return (
      <div className="flex flex-1 items-center justify-center text-muted-foreground">
        {t("startNewChat")}
      </div>
    );
  }

  return (
    <div
      ref={parentRef}
      className="flex-1 overflow-y-auto bg-background"
      onScroll={handleScroll}
    >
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
              }}
            >
              <MessageItem
                message={msg}
                isStreaming={isStreaming}
                streamingContent={isStreaming ? streamingContent : undefined}
                conversationId={conversationId}
                imageJobs={imageJobs}
                onRegenerate={regenerateMessage}
                onEdit={editMessage}
                onDelete={deleteMessage}
              />
            </div>
          );
        })}
      </div>
    </div>
  );
}
