"use client";

import { useMemo } from "react";
import { useTranslations } from "next-intl";
import { Database, Download, Upload } from "lucide-react";
import { useChatStore } from "@/stores/chat-store";

interface MemoryStatusStripProps {
  recallVisible?: boolean;
  writeVisible?: boolean;
}

export function MemoryStatusStrip({
  recallVisible = true,
  writeVisible = true,
}: MemoryStatusStripProps) {
  const t = useTranslations("calendar");
  const memoryStatus = useChatStore((s) => s.memoryStatus);

  const recallText = useMemo(() => {
    const recall = memoryStatus.recall;
    if (!recall) return null;

    const loadedTables = recall.loaded_tables?.length ?? 0;
    const vectorHitCount = recall.vector_hit_count ?? 0;

    return `${t("memoryRecallStatus")}: ${t("loadedTables")}: ${loadedTables} · ${t("vectorHits")}: ${vectorHitCount}`;
  }, [memoryStatus.recall, t]);

  const writeText = useMemo(() => {
    const write = memoryStatus.write;
    if (!write) return null;

    const rawStatus = write.status ?? "unknown";
    const status =
      rawStatus === "enqueued"
        ? t("writeEnqueued")
        : rawStatus === "auto_filled"
          ? t("writeAutoFilled")
          : rawStatus === "unknown"
            ? t("writeUnknown")
            : rawStatus;

    return `${t("memoryWriteStatus")}: ${status}`;
  }, [memoryStatus.write, t]);

  const shouldShowRecall = recallVisible && Boolean(recallText);
  const shouldShowWrite = writeVisible && Boolean(writeText);

  if (!shouldShowRecall && !shouldShowWrite) {
    return null;
  }

  return (
    <div className="flex flex-wrap items-center gap-2 border-b border-border bg-background/60 px-3 py-2 text-xs text-muted-foreground">
      {shouldShowRecall && (
        <div className="inline-flex items-center gap-1.5 rounded-full border border-border bg-muted/40 px-2.5 py-1">
          <Download className="size-3" />
          <Database className="size-3" />
          <span>{recallText}</span>
        </div>
      )}
      {shouldShowWrite && (
        <div className="inline-flex items-center gap-1.5 rounded-full border border-border bg-muted/40 px-2.5 py-1">
          <Upload className="size-3" />
          <span>{writeText}</span>
        </div>
      )}
    </div>
  );
}

