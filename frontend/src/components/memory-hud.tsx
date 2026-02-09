"use client";

import { Badge } from "@/components/ui/badge";
import { useMemoryTable, type MemoryTableKey } from "@/hooks/use-memory";

interface MemoryHUDProps {
  characterId: string | null;
}

const HUD_TABLES: { key: MemoryTableKey; label: string }[] = [
  { key: "world_anchor", label: "World" },
  { key: "mental_state", label: "Mental" },
];

export function MemoryHUD({ characterId }: MemoryHUDProps) {
  if (!characterId) return null;

  return (
    <div className="flex gap-2 px-3 py-1.5 border-b">
      {HUD_TABLES.map((table) => (
        <HUDItem key={table.key} tableName={table.key} label={table.label} characterId={characterId} />
      ))}
    </div>
  );
}

function HUDItem({
  tableName,
  label,
  characterId,
}: {
  tableName: MemoryTableKey;
  label: string;
  characterId: string;
}) {
  const { records, loading } = useMemoryTable(tableName, characterId);

  if (loading) {
    return <Badge variant="outline" className="text-xs">{label}: ...</Badge>;
  }

  const record = records[0];
  if (!record?.content) {
    return <Badge variant="outline" className="text-xs">{label}: empty</Badge>;
  }

  const keys = Object.keys(record.content);
  const preview = keys.slice(0, 3).join(", ");

  return (
    <Badge variant="secondary" className="text-xs max-w-48 truncate">
      {label}: {preview}{keys.length > 3 ? "..." : ""}
    </Badge>
  );
}
