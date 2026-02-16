"use client";

import { useState, useEffect, useMemo } from "react";
import { useTranslations } from "next-intl";
import { useMemoryVisibility } from "@/hooks/use-memory";
import { useTableSchemes } from "@/hooks/use-table-scheme";
import { useAutoFillConfig } from "@/hooks/use-auto-fill-config";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

interface MemoryVisibilityConfigProps {
  characterId: string;
}

interface RowState {
  visible: boolean;
  trigger_mode: string;
  display_order: number;
}

const DEFAULT_TABLE_CONFIG: Record<string, { trigger_mode: string; display_order: number }> = {
  world_anchor: { trigger_mode: "always", display_order: 0 },
  mental_state: { trigger_mode: "always", display_order: 1 },
  tasks: { trigger_mode: "semantic", display_order: 2 },
  characters: { trigger_mode: "semantic", display_order: 3 },
  events: { trigger_mode: "semantic", display_order: 4 },
  chat_summaries: { trigger_mode: "semantic", display_order: 5 },
};

export function MemoryVisibilityConfig({ characterId }: MemoryVisibilityConfigProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const { configs, loading, updateVisibility } = useMemoryVisibility(characterId);
  const { schemes, refresh: refreshSchemes } = useTableSchemes();
  const { config: autoFillConfig } = useAutoFillConfig(characterId);
  const [localState, setLocalState] = useState<Record<string, RowState>>({});
  const [savingTable, setSavingTable] = useState<string | null>(null);

  useEffect(() => { refreshSchemes(); }, [refreshSchemes]);

  const activeScheme = useMemo(() => {
    if (autoFillConfig?.table_scheme_id) {
      return schemes.find((s) => s.id === autoFillConfig.table_scheme_id) ?? schemes[0] ?? null;
    }
    return schemes[0] ?? null;
  }, [autoFillConfig?.table_scheme_id, schemes]);

  const schemeTables = useMemo(() => {
    if (!activeScheme) return [];
    return Object.entries(activeScheme.tables)
      .map(([key, def]) => ({
        key,
        displayName: def.display_name,
      }))
      .sort((a, b) => (DEFAULT_TABLE_CONFIG[a.key]?.display_order ?? 99) - (DEFAULT_TABLE_CONFIG[b.key]?.display_order ?? 99));
  }, [activeScheme]);

  useEffect(() => {
    const state: Record<string, RowState> = {};
    for (let i = 0; i < schemeTables.length; i++) {
      const defaults = DEFAULT_TABLE_CONFIG[schemeTables[i].key];
      state[schemeTables[i].key] = {
        visible: true,
        trigger_mode: defaults?.trigger_mode ?? "semantic",
        display_order: defaults?.display_order ?? i,
      };
    }
    for (const cfg of configs) {
      state[cfg.table_name] = {
        visible: cfg.visible,
        trigger_mode: cfg.trigger_mode,
        display_order: cfg.display_order,
      };
    }
    setLocalState(state);
  }, [configs, schemeTables]);

  function updateLocal(tableName: string, patch: Partial<RowState>) {
    setLocalState((prev) => ({
      ...prev,
      [tableName]: { ...prev[tableName], ...patch },
    }));
  }

  async function handleSave(tableName: string) {
    const row = localState[tableName];
    if (!row) return;
    setSavingTable(tableName);
    try {
      await updateVisibility(tableName, {
        visible: row.visible,
        trigger_mode: row.trigger_mode,
        display_order: row.display_order,
      });
    } finally {
      setSavingTable(null);
    }
  }

  if (loading) {
    return <p className="text-sm text-muted-foreground">{tc("loading")}</p>;
  }

  return (
    <div className="space-y-4">
      <div className="space-y-1">
        <p className="text-xs text-muted-foreground leading-relaxed">
          {t("visibilityHint")}
        </p>
        <ul className="text-[11px] text-muted-foreground/70 leading-relaxed space-y-0.5 list-disc list-inside">
          <li>{t("visibleHint")}</li>
          <li>{t("triggerModeHint")}</li>
          <li>{t("displayOrderHint")}</li>
        </ul>
      </div>

      <div className="space-y-3">
      {schemeTables.map((table) => {
        const row = localState[table.key];
        if (!row) return null;
        const isSaving = savingTable === table.key;
        return (
          <div
            key={table.key}
            className="flex flex-col sm:flex-row sm:items-center gap-3 rounded-md border p-3"
          >
            <Label className="min-w-[100px] text-sm font-medium">
              {table.displayName}
            </Label>

            <div className="flex items-center gap-2">
              <Label className="text-xs text-muted-foreground">{t("visible")}</Label>
              <Switch
                size="sm"
                checked={row.visible}
                onCheckedChange={(checked: boolean) =>
                  updateLocal(table.key, { visible: checked })
                }
              />
            </div>

            <div className="flex items-center gap-2">
              <Label className="text-xs text-muted-foreground">{t("triggerMode")}</Label>
              <Select
                value={row.trigger_mode}
                onValueChange={(val: string) =>
                  updateLocal(table.key, { trigger_mode: val })
                }
              >
                <SelectTrigger className="w-[120px] h-8 text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="always">{t("triggerAlways")}</SelectItem>
                  <SelectItem value="semantic">{t("triggerSemantic")}</SelectItem>
                  <SelectItem value="manual">{t("triggerManual")}</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="flex items-center gap-2">
              <Label className="text-xs text-muted-foreground">{t("displayOrder")}</Label>
              <Input
                type="number"
                className="w-[70px] h-8 text-xs"
                value={row.display_order}
                onChange={(e) =>
                  updateLocal(table.key, {
                    display_order: parseInt(e.target.value) || 0,
                  })
                }
              />
            </div>

            <Button
              size="sm"
              variant="outline"
              className="h-8 text-xs sm:ml-auto"
              onClick={() => handleSave(table.key)}
              disabled={isSaving}
            >
              {isSaving ? tc("saving") : tc("save")}
            </Button>
          </div>
        );
      })}
      </div>
    </div>
  );
}
