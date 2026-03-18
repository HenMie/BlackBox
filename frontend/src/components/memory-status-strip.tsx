"use client";

import { useTranslations } from "next-intl";
import { useChatStore } from "@/stores/chat-store";
import { MemoryWriteProgress } from "@/components/chat/memory-write-progress";

interface MemoryStatusStripProps {
  writeVisible?: boolean;
}

export function MemoryStatusStrip({
  writeVisible = true,
}: MemoryStatusStripProps) {
  const t = useTranslations("chat");
  const memoryStatus = useChatStore((s) => s.memoryStatus);

  const writeMessageId = memoryStatus.write?.message_id ?? null;
  const writeEnabled = memoryStatus.write?.status === "enqueued" && Boolean(writeMessageId);

  const shouldShowWrite = writeVisible && (writeEnabled || Boolean(writeMessageId));

  if (!shouldShowWrite) {
    return null;
  }

  return (
    <div className="mx-3 mt-2 flex justify-end">
      <div className="annotation-chip-moss inline-flex flex-wrap items-center gap-2 rounded-md px-2.5 py-1 text-[11px] text-muted-foreground">
      <span className="paper-eyebrow text-[9px] font-medium text-muted-foreground">{t("memoryWriteStatus")}</span>
      <MemoryWriteProgress messageId={writeMessageId} enabled={writeEnabled} />
      </div>
    </div>
  );
}
