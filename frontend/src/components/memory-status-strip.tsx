"use client";

import { useChatStore } from "@/stores/chat-store";
import { MemoryWriteProgress } from "@/components/chat/memory-write-progress";

interface MemoryStatusStripProps {
  recallVisible?: boolean;
  writeVisible?: boolean;
}

export function MemoryStatusStrip({
  writeVisible = true,
}: MemoryStatusStripProps) {
  const memoryStatus = useChatStore((s) => s.memoryStatus);

  const writeMessageId = memoryStatus.write?.message_id ?? null;
  const writeEnabled = memoryStatus.write?.status === "enqueued" && Boolean(writeMessageId);

  const shouldShowWrite = writeVisible && (writeEnabled || Boolean(writeMessageId));

  if (!shouldShowWrite) {
    return null;
  }

  return (
    <div className="flex flex-wrap items-center gap-2 border-b border-border bg-background/60 px-3 py-2 text-xs text-muted-foreground">
      <MemoryWriteProgress messageId={writeMessageId} enabled={writeEnabled} />
    </div>
  );
}
