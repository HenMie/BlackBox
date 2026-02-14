"use client";

import { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useMemoryTable, type MemoryTableKey } from "@/hooks/use-memory";
import { useChatStore } from "@/stores/chat-store";

interface MemoryHUDProps {
  characterId: string | null;
}

const HUD_TABLES: { key: MemoryTableKey; labelKey: "world" | "mental" }[] = [
  { key: "world_anchor", labelKey: "world" },
  { key: "mental_state", labelKey: "mental" },
];

export function MemoryHUD({ characterId }: MemoryHUDProps) {
  if (!characterId) return null;

  return (
    <div className="flex gap-2 px-3 py-1.5 border-b">
      {HUD_TABLES.map((table) => (
        <HUDItem key={table.key} tableName={table.key} labelKey={table.labelKey} characterId={characterId} />
      ))}
    </div>
  );
}

function HUDItem({
  tableName,
  labelKey,
  characterId,
}: {
  tableName: MemoryTableKey;
  labelKey: "world" | "mental";
  characterId: string;
}) {
  const memoryVersion = useChatStore((s) => s.memoryVersion);
  const { records, loading } = useMemoryTable(tableName, characterId, memoryVersion);
  const t = useTranslations("memory");
  const label = t(labelKey);

  if (loading) {
    return (
      <Badge variant="outline" className="text-xs gap-1.5">
        {label}: <Skeleton className="h-3 w-16 inline-block" />
      </Badge>
    );
  }

  const record = records[0];
  if (!record?.content) {
    return <Badge variant="outline" className="text-xs">{label}: {t("empty")}</Badge>;
  }

  const keys = Object.keys(record.content);
  const preview = keys.slice(0, 3).join(", ");

  return (
    <Badge variant="secondary" className="text-xs max-w-48 truncate">
      {label}: {preview}{keys.length > 3 ? "..." : ""}
    </Badge>
  );
}
