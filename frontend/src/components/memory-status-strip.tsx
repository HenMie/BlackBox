"use client";

import { useTranslations } from "next-intl";
import { useChatStore } from "@/stores/chat-store";
import { MemoryWriteProgress } from "@/components/chat/memory-write-progress";
import { cn } from "@/lib/utils";

interface MemoryStatusStripProps {
  writeVisible?: boolean;
  compact?: boolean;
}

export function MemoryStatusStrip({
  writeVisible = true,
  compact = false,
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
    <div className={cn(compact ? "" : "mx-3 mt-2 flex justify-end")}>
      <div className={cn(
        "inline-flex flex-wrap items-center gap-1.5 border border-white/8 bg-background/24 text-muted-foreground backdrop-blur-sm",
        compact ? "rounded-full pl-1.5 pr-2 py-0.5 text-[10px]" : "rounded-md px-2.5 py-1 text-[11px]",
      )}>
      <span className={cn("paper-eyebrow font-medium text-muted-foreground/72", compact ? "text-[8px]" : "text-[9px]")}>{t("memoryWriteStatus")}</span>
      <MemoryWriteProgress messageId={writeMessageId} enabled={writeEnabled} />
      </div>
    </div>
  );
}
