"use client";

import { Badge } from "@/components/ui/badge";
import { useChatStore } from "@/stores/chat-store";
import { MemoryWriteProgress } from "@/components/chat/memory-write-progress";

interface MemoryStatusStripProps {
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
    <div className="mx-3 mt-2 flex flex-wrap items-center gap-2 rounded-[1.25rem] border border-paper-border/70 bg-paper/86 px-3 py-2 text-xs text-muted-foreground">
      <Badge variant="outline">Memory write</Badge>
      <MemoryWriteProgress messageId={writeMessageId} enabled={writeEnabled} />
    </div>
  );
}
