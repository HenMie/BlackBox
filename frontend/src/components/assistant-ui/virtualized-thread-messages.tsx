"use client";

import { useVirtualizer } from "@tanstack/react-virtual";
import {
  ThreadPrimitive,
  unstable_useThreadMessageIds,
} from "@assistant-ui/react";
import {
  useMemo,
  type ComponentType,
  type RefObject,
} from "react";

import { cn } from "@/lib/utils";

const VIRTUALIZATION_THRESHOLD = 48;
const ESTIMATED_MESSAGE_HEIGHT = 168;
const MESSAGE_GAP = 24;

export function VirtualizedThreadMessages({
  viewportRef,
  Message,
  className,
}: {
  viewportRef: RefObject<HTMLDivElement | null>;
  Message: ComponentType;
  className?: string;
}) {
  const messageIds = unstable_useThreadMessageIds();
  const components = useMemo(() => ({ Message }), [Message]);
  // TanStack Virtual returns imperative measurement functions. Keeping it in
  // this isolated boundary intentionally opts this component out of compiler memoization.
  // eslint-disable-next-line react-hooks/incompatible-library
  const virtualizer = useVirtualizer({
    count: messageIds.length,
    getScrollElement: () => viewportRef.current,
    estimateSize: () => ESTIMATED_MESSAGE_HEIGHT,
    getItemKey: (index) => messageIds[index] ?? index,
    overscan: 8,
    gap: MESSAGE_GAP,
  });

  if (messageIds.length <= VIRTUALIZATION_THRESHOLD) {
    return (
      <div
        data-slot="aui_message-group"
        className={cn("mb-14 flex flex-col gap-y-6 empty:hidden", className)}
      >
        {messageIds.map((messageId) => (
          <ThreadPrimitive.Unstable_MessageById
            key={messageId}
            messageId={messageId}
            components={components}
          />
        ))}
      </div>
    );
  }

  const virtualItems = virtualizer.getVirtualItems();
  return (
    <div
      data-slot="aui_virtual-message-group"
      data-message-count={messageIds.length}
      className={cn("relative mb-14 w-full", className)}
      style={{ height: virtualizer.getTotalSize() }}
    >
      {virtualItems.map((item) => {
        const messageId = messageIds[item.index];
        if (!messageId) return null;
        return (
          <div
            key={messageId}
            data-index={item.index}
            ref={virtualizer.measureElement}
            className="absolute left-0 top-0 w-full"
            style={{ transform: `translateY(${item.start}px)` }}
          >
            <ThreadPrimitive.Unstable_MessageById
              messageId={messageId}
              components={components}
            />
          </div>
        );
      })}
    </div>
  );
}
