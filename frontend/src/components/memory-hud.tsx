"use client";

import { useState, useMemo, useEffect, useCallback } from "react";
import { useTranslations } from "next-intl";
import { Settings2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { useMemoryTable } from "@/hooks/use-memory";
import { useChatStore } from "@/stores/chat-store";
import {
  useTableSchemes,
  type TableSchemeColumnDef,
} from "@/hooks/use-table-scheme";

// ---------------------------------------------------------------------------
// localStorage helpers – pinned tables per character
// ---------------------------------------------------------------------------

const HUD_STORAGE_KEY = "memory-hud-pinned";
const DEFAULT_PINNED = ["world_anchor", "mental_state"];

function getHudPinned(characterId: string): string[] | null {
  try {
    const raw = localStorage.getItem(HUD_STORAGE_KEY);
    if (!raw) return null;
    const map = JSON.parse(raw) as Record<string, string[]>;
    return map[characterId] ?? null;
  } catch {
    return null;
  }
}

function saveHudPinned(characterId: string, tables: string[]) {
  try {
    const raw = localStorage.getItem(HUD_STORAGE_KEY);
    const map: Record<string, string[]> = raw ? JSON.parse(raw) : {};
    map[characterId] = tables;
    localStorage.setItem(HUD_STORAGE_KEY, JSON.stringify(map));
  } catch {
    /* noop */
  }
}

// ---------------------------------------------------------------------------
// MemoryHUD
// ---------------------------------------------------------------------------

interface MemoryHUDProps {
  characterId: string | null;
}

export function MemoryHUD({ characterId }: MemoryHUDProps) {
  const t = useTranslations("memory");
  const { schemes, refresh } = useTableSchemes();
  const [pinned, setPinned] = useState<string[]>(DEFAULT_PINNED);

  // Fetch schemes once on mount
  useEffect(() => {
    refresh();
  }, [refresh]);

  // Load pinned preference from localStorage when character changes
  useEffect(() => {
    if (!characterId) return;
    const saved = getHudPinned(characterId);
    if (saved) setPinned(saved);
    else setPinned(DEFAULT_PINNED);
  }, [characterId]);

  // Resolve active scheme (prefer system default, fallback first available)
  const scheme = useMemo(
    () => schemes.find((s) => s.is_system) ?? schemes[0] ?? null,
    [schemes],
  );

  // All table entries from scheme
  const allTables = useMemo(() => {
    if (!scheme) return [];
    return Object.entries(scheme.tables).map(([key, def]) => ({
      key,
      displayName: def.display_name,
      columns: def.columns,
    }));
  }, [scheme]);

  // Tables that are currently pinned (preserve pin order)
  const pinnedTables = useMemo(
    () => allTables.filter((t) => pinned.includes(t.key)),
    [allTables, pinned],
  );

  const toggleTable = useCallback(
    (tableKey: string) => {
      if (!characterId) return;
      setPinned((prev) => {
        const next = prev.includes(tableKey)
          ? prev.filter((k) => k !== tableKey)
          : [...prev, tableKey];
        saveHudPinned(characterId, next);
        return next;
      });
    },
    [characterId],
  );

  if (!characterId) return null;

  // Still loading scheme — show nothing (avoids flash)
  if (schemes.length === 0) return null;

  // No tables pinned — show only the gear icon
  const showItems = pinnedTables.length > 0;

  return (
    <div className="flex items-center gap-1.5 border-b border-border px-3 py-1 overflow-x-auto">
      {showItems &&
        pinnedTables.map((table) => (
          <HUDItem
            key={table.key}
            tableName={table.key}
            displayName={table.displayName}
            columns={table.columns}
            characterId={characterId}
          />
        ))}
      <Popover>
        <PopoverTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            className="size-6 shrink-0 text-muted-foreground"
          >
            <Settings2 className="size-3" />
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-48 p-2" align="end">
          <p className="text-xs font-medium text-muted-foreground mb-1.5">
            {t("hudPinnedTables")}
          </p>
          {allTables.map((table) => (
            <label
              key={table.key}
              className="flex items-center gap-2 rounded px-1 py-1 text-xs cursor-pointer hover:bg-accent/50"
            >
              <Switch
                checked={pinned.includes(table.key)}
                onCheckedChange={() => toggleTable(table.key)}
                className="scale-75 origin-left"
              />
              <span className="truncate">{table.displayName}</span>
            </label>
          ))}
        </PopoverContent>
      </Popover>
    </div>
  );
}

// ---------------------------------------------------------------------------
// HUDItem – displays a single memory table's content as a compact badge
// ---------------------------------------------------------------------------

function HUDItem({
  tableName,
  displayName,
  columns,
  characterId,
}: {
  tableName: string;
  displayName: string;
  columns: TableSchemeColumnDef[];
  characterId: string;
}) {
  const memoryVersion = useChatStore((s) => s.memoryVersion);
  const { records, loading } = useMemoryTable(
    tableName,
    characterId,
    memoryVersion,
  );

  if (loading) {
    return (
      <Badge variant="outline" className="text-xs gap-1 shrink-0">
        {displayName}: <Skeleton className="h-3 w-16 inline-block" />
      </Badge>
    );
  }

  const record = records[0];
  const content = record?.content as Record<string, unknown> | null;
  if (!content || Object.keys(content).length === 0) {
    return (
      <Badge variant="outline" className="text-xs shrink-0 text-muted-foreground">
        {displayName}: --
      </Badge>
    );
  }

  // Build compact "colName: value" pairs using scheme column definitions
  const pairs: string[] = [];
  for (const col of columns) {
    const val = content[col.key];
    if (val && typeof val === "string" && val.trim()) {
      const short = val.length > 10 ? val.slice(0, 10) + "…" : val;
      pairs.push(`${col.name}: ${short}`);
    }
  }

  if (pairs.length === 0) {
    return (
      <Badge variant="outline" className="text-xs shrink-0 text-muted-foreground">
        {displayName}: --
      </Badge>
    );
  }

  const preview = pairs.slice(0, 3).join(" · ");
  const more = pairs.length > 3 ? " …" : "";

  return (
    <Badge
      variant="secondary"
      className="text-xs max-w-72 truncate shrink-0"
      title={pairs.join(" · ")}
    >
      {displayName}: {preview}
      {more}
    </Badge>
  );
}
