"use client";

import { useState, useEffect, useMemo } from "react";
import { useLocale, useTranslations } from "next-intl";
import { toast } from "sonner";
import {
  Settings,
  Sparkles,
  Loader2,
  Globe,
  Brain,
  Users,
  ListTodo,
  MessageSquareText,
  CalendarDays,
  CheckCircle2,
  XCircle,
  ChevronDown,
  Lock,
  Table2,
  FileText,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Checkbox } from "@/components/ui/checkbox";
import { Separator } from "@/components/ui/separator";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";
import {
  useAutoFillConfig,
  type AutoFillConfigUpsert,
  type TableAutoFillConfig,
} from "@/hooks/use-auto-fill-config";
import {
  useTableFill,
  useTableFillSchemes,
  type FillInstruction,
} from "@/hooks/use-table-fill";
import { useTableSchemes } from "@/hooks/use-table-scheme";

/* ── Constants ─────────────────────────────────────────────── */

const KNOWN_TABLE_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  world_anchor: Globe,
  mental_state: Brain,
  characters: Users,
  tasks: ListTodo,
  chat_summaries: MessageSquareText,
  events: CalendarDays,
};

const TABLE_DISPLAY_ORDER: Record<string, number> = {
  world_anchor: 0,
  mental_state: 1,
  tasks: 2,
  characters: 3,
  events: 4,
  chat_summaries: 5,
};

const REQUIRED_AUTOFILL_TABLE = "chat_summaries";

function ensureRequiredTableConfig(
  tableConfigs: Record<string, TableAutoFillConfig> | null | undefined,
): Record<string, TableAutoFillConfig> {
  const normalized = { ...(tableConfigs ?? {}) };
  const current = normalized[REQUIRED_AUTOFILL_TABLE] ?? {
    enabled: true,
    context_depth: null,
    update_frequency: null,
  };
  normalized[REQUIRED_AUTOFILL_TABLE] = {
    ...current,
    enabled: true,
  };
  return normalized;
}

const OP_STYLES: Record<
  string,
  { border: string; variant: "default" | "secondary" | "outline" | "destructive" }
> = {
  insert: { border: "border-l-4 border-l-green-500", variant: "default" },
  update: { border: "border-l-4 border-l-blue-500", variant: "secondary" },
  delete: { border: "border-l-4 border-l-red-500", variant: "destructive" },
};

type PanelTab = "config" | "fill";

/* ── Main Panel ────────────────────────────────────────────── */

interface TableFillPanelProps {
  characterId: string;
  conversationId?: string;
}

export function TableFillPanel({ characterId, conversationId }: TableFillPanelProps) {
  const t = useTranslations("memory");
  const [activeTab, setActiveTab] = useState<PanelTab>("config");

  const tabs: { key: PanelTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { key: "config", label: t("autoFillConfig"), icon: Settings },
    { key: "fill", label: t("manualFill"), icon: Sparkles },
  ];

  return (
    <div className="space-y-4">
      {/* Sub-tab pills */}
      <div className="flex gap-1.5">
        {tabs.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            type="button"
            onClick={() => setActiveTab(key)}
            className={cn(
              "flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer",
              activeTab === key
                ? "bg-primary text-primary-foreground"
                : "bg-muted/60 text-muted-foreground hover:bg-muted",
            )}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {activeTab === "config" && <AutoFillConfigTab characterId={characterId} />}
      {activeTab === "fill" && (
        <ManualFillTab characterId={characterId} conversationId={conversationId} />
      )}
    </div>
  );
}

/* ── Auto Fill Config Tab ──────────────────────────────────── */

function AutoFillConfigTab({ characterId }: { characterId: string }) {
  const t = useTranslations("memory");
  const locale = useLocale();
  const { config, loading, saving, save } = useAutoFillConfig(characterId);
  const { schemes, loading: schemesLoading, refresh: refreshSchemes } = useTableFillSchemes(locale);
  const { schemes: tableSchemes, loading: tableSchemesLoading, refresh: refreshTableSchemes } = useTableSchemes();

  const [enabled, setEnabled] = useState(true);
  const [schemeId, setSchemeId] = useState<string | null>(null);
  const [tableSchemeId, setTableSchemeId] = useState<string | null>(null);
  const [contextDepth, setContextDepth] = useState(3);
  const [updateFrequency, setUpdateFrequency] = useState(1);
  const [tableConfigs, setTableConfigs] = useState<Record<string, TableAutoFillConfig>>({});
  const [dirty, setDirty] = useState(false);

  // Derive table list from active table scheme
  const activeTableScheme = useMemo(() => {
    if (!tableSchemeId) return tableSchemes[0] ?? null;
    return tableSchemes.find((s) => s.id === tableSchemeId) ?? null;
  }, [tableSchemeId, tableSchemes]);

  const configTables = useMemo(() => {
    if (!activeTableScheme) return [];
    return Object.entries(activeTableScheme.tables)
      .map(([key, def]) => ({
        key,
        displayName: def.display_name,
      }))
      .sort((a, b) => (TABLE_DISPLAY_ORDER[a.key] ?? 99) - (TABLE_DISPLAY_ORDER[b.key] ?? 99));
  }, [activeTableScheme]);

  useEffect(() => {
    refreshSchemes();
    refreshTableSchemes();
  }, [refreshSchemes, refreshTableSchemes]);

  // Sync local state from server config
  useEffect(() => {
    if (config) {
      setEnabled(config.enabled);
      setSchemeId(config.scheme_id);
      setTableSchemeId(config.table_scheme_id);
      setContextDepth(config.context_depth);
      setUpdateFrequency(config.update_frequency);
      setTableConfigs(ensureRequiredTableConfig(config.table_configs));
      setDirty(false);
    }
  }, [config]);

  // Auto-select first table scheme if none set (server config or fresh state)
  useEffect(() => {
    if (tableSchemes.length > 0 && !tableSchemeId) {
      setTableSchemeId(tableSchemes[0].id);
      setDirty(true);
    }
  }, [tableSchemes, tableSchemeId]);

  function markDirty() {
    setDirty(true);
  }

  async function handleSave() {
    const body: AutoFillConfigUpsert = {
      enabled,
      scheme_id: schemeId,
      table_scheme_id: tableSchemeId,
      context_depth: contextDepth,
      update_frequency: updateFrequency,
      table_configs: ensureRequiredTableConfig(tableConfigs),
    };
    try {
      await save(body);
      setDirty(false);
    } catch {
      toast.error(t("saveAutoFillConfigError"));
    }
  }

  function toggleTableEnabled(key: string) {
    if (key === REQUIRED_AUTOFILL_TABLE) {
      return;
    }
    setTableConfigs((prev) => {
      const current = prev[key] ?? { enabled: true, context_depth: null, update_frequency: null };
      return { ...prev, [key]: { ...current, enabled: !current.enabled } };
    });
    markDirty();
  }

  function isTableEnabled(key: string) {
    if (key === REQUIRED_AUTOFILL_TABLE) {
      return true;
    }
    return tableConfigs[key]?.enabled !== false;
  }

  function updateTableConfig(key: string, patch: Partial<TableAutoFillConfig>) {
    setTableConfigs((prev) => {
      const current = prev[key] ?? { enabled: true, context_depth: null, update_frequency: null };
      return { ...prev, [key]: { ...current, ...patch } };
    });
    markDirty();
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Global enable toggle */}
      <div className="flex items-center justify-between">
        <div className="space-y-0.5">
          <Label className="text-sm font-medium">{t("autoFillEnabled")}</Label>
          <p className="text-xs text-muted-foreground">{t("autoFillEnabledDesc")}</p>
        </div>
        <Switch
          checked={enabled}
          onCheckedChange={(v) => {
            setEnabled(v);
            markDirty();
          }}
          className="cursor-pointer"
        />
      </div>

      <Separator />

      {/* Scheme selection */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("fillScheme")}</Label>
        {schemesLoading ? (
          <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />
        ) : (
          <div className="flex gap-2 overflow-x-auto pb-1">
            {schemes.map((scheme) => {
              const selected = schemeId === scheme.id;
              return (
                <button
                  key={scheme.id}
                  type="button"
                  onClick={() => {
                    setSchemeId(scheme.id);
                    markDirty();
                  }}
                  className={cn(
                    "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors flex items-center gap-1 cursor-pointer",
                    selected
                      ? "border-primary bg-primary/10 text-primary"
                      : "border-border text-muted-foreground hover:text-foreground",
                  )}
                >
                  {scheme.is_default && <Lock className="h-3 w-3" />}
                  {scheme.name}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Table scheme selection */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground flex items-center gap-1">
          <Table2 className="h-3 w-3" />
          {t("tsEditor")}
        </Label>
        {tableSchemesLoading ? (
          <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />
        ) : (
          <div className="flex gap-2 overflow-x-auto pb-1">
            {tableSchemes.map((ts) => {
              const selected = tableSchemeId === ts.id;
              return (
                <button
                  key={ts.id}
                  type="button"
                  onClick={() => {
                    setTableSchemeId(ts.id);
                    markDirty();
                  }}
                  className={cn(
                    "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors flex items-center gap-1 cursor-pointer",
                    selected
                      ? "border-primary bg-primary/10 text-primary"
                      : "border-border text-muted-foreground hover:text-foreground",
                  )}
                >
                  {ts.is_system && <Lock className="h-3 w-3" />}
                  {ts.name}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Context depth */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("fillContextDepth")}</Label>
        <div className="flex items-center gap-2">
          <Input
            type="number"
            min={1}
            max={200}
            value={contextDepth}
            onChange={(e) => {
              setContextDepth(Math.min(200, Math.max(1, parseInt(e.target.value) || 1)));
              markDirty();
            }}
            className="w-20 h-8 text-sm"
          />
          <span className="text-xs text-muted-foreground">{t("fillContextMessages", { count: contextDepth })}</span>
        </div>
        <p className="text-[10px] text-muted-foreground">{t("roundUnitHint")}</p>
      </div>

      {/* Update frequency */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("updateFrequency")}</Label>
        <div className="flex items-center gap-2">
          <Input
            type="number"
            min={1}
            max={100}
            value={updateFrequency}
            onChange={(e) => {
              setUpdateFrequency(Math.min(100, Math.max(1, parseInt(e.target.value) || 1)));
              markDirty();
            }}
            className="w-20 h-8 text-sm"
          />
          <span className="text-xs text-muted-foreground">{t("updateFrequencyMessages", { count: updateFrequency })}</span>
        </div>
        <p className="text-[10px] text-muted-foreground">{t("updateFrequencyDesc")}</p>
      </div>

      <Separator />

      {/* Per-table toggles */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("tableSettings")}</Label>
        <div className="space-y-1">
          {configTables.map((table) => {
            const Icon = KNOWN_TABLE_ICONS[table.key] ?? FileText;
            const tEnabled = isTableEnabled(table.key);
            const tConfig = tableConfigs[table.key];
            const isRequiredTable = table.key === REQUIRED_AUTOFILL_TABLE;
            return (
              <div key={table.key} className="rounded-md border px-3 py-2 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4 text-muted-foreground" />
                    <span className="text-sm">{table.displayName}</span>
                    {isRequiredTable && <Lock className="h-3.5 w-3.5 text-muted-foreground" />}
                  </div>
                  <Switch
                    checked={tEnabled}
                    disabled={isRequiredTable}
                    onCheckedChange={() => toggleTableEnabled(table.key)}
                    className={cn(
                      "scale-75",
                      isRequiredTable ? "cursor-not-allowed opacity-70" : "cursor-pointer",
                    )}
                  />
                </div>
                {isRequiredTable && (
                  <p className="pl-6.5 text-[10px] text-muted-foreground">
                    {t("chatSummariesRequiredHint")}
                  </p>
                )}
                {tEnabled && (
                  <div className="flex items-center gap-3 pl-6.5">
                    <div className="flex items-center gap-1.5">
                      <Label className="text-[10px] text-muted-foreground whitespace-nowrap">{t("fillContextDepth")}</Label>
                      <Input
                        type="number"
                        min={1}
                        max={200}
                        placeholder={String(contextDepth)}
                        value={tConfig?.context_depth ?? ""}
                        onChange={(e) => {
                          const val = e.target.value ? parseInt(e.target.value) : null;
                          updateTableConfig(table.key, { context_depth: val });
                        }}
                        className="w-16 h-6 text-xs"
                      />
                      <span className="text-[10px] text-muted-foreground">{t("roundUnit")}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Label className="text-[10px] text-muted-foreground whitespace-nowrap">{t("updateFrequency")}</Label>
                      <Input
                        type="number"
                        min={1}
                        max={100}
                        placeholder={String(updateFrequency)}
                        value={tConfig?.update_frequency ?? ""}
                        onChange={(e) => {
                          const val = e.target.value ? parseInt(e.target.value) : null;
                          updateTableConfig(table.key, { update_frequency: val });
                        }}
                        className="w-16 h-6 text-xs"
                      />
                      <span className="text-[10px] text-muted-foreground">{t("roundUnit")}</span>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Save button */}
      {dirty && (
        <Button
          onClick={handleSave}
          disabled={saving}
          className="w-full gap-1.5 cursor-pointer"
        >
          {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          {t("saveAutoFillConfig")}
        </Button>
      )}
    </div>
  );
}

/* ── Manual Fill Tab ───────────────────────────────────────── */

function ManualFillTab({
  characterId,
  conversationId,
}: {
  characterId: string;
  conversationId?: string;
}) {
  const t = useTranslations("memory");
  const locale = useLocale();
  const { generating, applying, response, applyResult, error, generate, apply, reset } =
    useTableFill(characterId);
  const { schemes, loading: schemesLoading, refresh: refreshSchemes } = useTableFillSchemes(locale);
  const { schemes: tableSchemes, loading: tableSchemesLoading, refresh: refreshTableSchemes } = useTableSchemes();

  const [selectedTables, setSelectedTables] = useState<string[]>([]);
  const [schemeId, setSchemeId] = useState<string | null>(null);
  const [tableSchemeId, setTableSchemeId] = useState<string | null>(null);
  const [contextDepth, setContextDepth] = useState(3);
  const [selectedIndices, setSelectedIndices] = useState<Set<number>>(new Set());
  const [applyMapping, setApplyMapping] = useState<number[]>([]);

  // Derive table list from selected table scheme
  const fillTableScheme = useMemo(() => {
    if (!tableSchemeId) return tableSchemes[0] ?? null;
    return tableSchemes.find((s) => s.id === tableSchemeId) ?? null;
  }, [tableSchemeId, tableSchemes]);

  const fillTables = useMemo(() => {
    if (!fillTableScheme) return [];
    return Object.entries(fillTableScheme.tables)
      .map(([key, def]) => ({
        key,
        displayName: def.display_name,
      }))
      .sort((a, b) => (TABLE_DISPLAY_ORDER[a.key] ?? 99) - (TABLE_DISPLAY_ORDER[b.key] ?? 99));
  }, [fillTableScheme]);

  const tableDisplayNames = useMemo(() => {
    const map: Record<string, string> = {};
    if (fillTableScheme) {
      for (const [key, def] of Object.entries(fillTableScheme.tables)) {
        map[key] = def.display_name;
      }
    }
    return map;
  }, [fillTableScheme]);

  useEffect(() => {
    refreshSchemes();
    refreshTableSchemes();
  }, [refreshSchemes, refreshTableSchemes]);

  // Sync selectedTables when fillTables changes
  useEffect(() => {
    if (fillTables.length > 0) {
      setSelectedTables(fillTables.map((t) => t.key));
    }
  }, [fillTables]);

  // Auto-select first scheme
  useEffect(() => {
    if (schemes.length > 0 && !schemeId) {
      setSchemeId(schemes[0].id);
    }
  }, [schemes, schemeId]);

  // Auto-select first table scheme
  useEffect(() => {
    if (tableSchemes.length > 0 && !tableSchemeId) {
      setTableSchemeId(tableSchemes[0].id);
    }
  }, [tableSchemes, tableSchemeId]);

  // Select all instructions when response arrives
  useEffect(() => {
    if (response?.instructions) {
      setSelectedIndices(new Set(response.instructions.map((_, i) => i)));
    }
  }, [response]);

  const instructions = response?.instructions ?? [];
  const thought = response?.thought;

  const grouped = useMemo(() => {
    return instructions.reduce<
      Record<string, { instruction: FillInstruction; index: number }[]>
    >((acc, inst, idx) => {
      if (!acc[inst.table]) acc[inst.table] = [];
      acc[inst.table].push({ instruction: inst, index: idx });
      return acc;
    }, {});
  }, [instructions]);

  const origIndexToResult = useMemo(() => {
    if (!applyResult || applyMapping.length === 0) return {};
    const map: Record<number, (typeof applyResult.results)[number]> = {};
    applyResult.results.forEach((r) => {
      const origIndex = applyMapping[r.index];
      if (origIndex !== undefined) map[origIndex] = r;
    });
    return map;
  }, [applyResult, applyMapping]);

  function handleGenerate() {
    reset();
    setApplyMapping([]);
    generate({
      conversationId,
      tableNames: selectedTables,
      schemeId,
      tableSchemeId,
      contextDepth,
    });
  }

  function toggleTable(key: string) {
    setSelectedTables((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key],
    );
  }

  function toggleInstruction(index: number) {
    setSelectedIndices((prev) => {
      const next = new Set(prev);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  }

  async function handleApply() {
    const mapping: number[] = [];
    const selected: FillInstruction[] = [];
    instructions.forEach((inst, i) => {
      if (selectedIndices.has(i)) {
        mapping.push(i);
        selected.push(inst);
      }
    });
    setApplyMapping(mapping);
    if (selected.length === 0) return;
    await apply(selected);
  }

  const hasResults = !!applyResult;
  const successCount = applyResult?.results.filter((r) => r.success).length ?? 0;
  const failCount = applyResult?.results.filter((r) => !r.success).length ?? 0;
  const totalApplied = applyResult?.results.length ?? 0;
  const allSuccess = hasResults && failCount === 0;
  const selectedCount = selectedIndices.size;

  return (
    <div className="space-y-4">
      {/* Table selection (compact) */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label className="text-xs text-muted-foreground">{t("fillStepTables")}</Label>
          <Button
            variant="ghost"
            size="sm"
            className="text-xs h-6 cursor-pointer"
            onClick={() => {
              const allSelected = selectedTables.length === fillTables.length;
              setSelectedTables(
                allSelected ? [] : fillTables.map((tbl) => tbl.key),
              );
            }}
          >
            {selectedTables.length === fillTables.length
              ? t("fillDeselectAll")
              : t("fillSelectAll")}
          </Button>
        </div>
        <div className="grid grid-cols-2 gap-1.5">
          {fillTables.map((table) => {
            const Icon = KNOWN_TABLE_ICONS[table.key] ?? FileText;
            const checked = selectedTables.includes(table.key);
            return (
              <div
                key={table.key}
                role="button"
                tabIndex={0}
                onClick={() => toggleTable(table.key)}
                onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggleTable(table.key); } }}
                className={cn(
                  "flex items-center gap-2 rounded-md border px-2.5 py-2 text-xs transition-colors cursor-pointer",
                  checked
                    ? "border-primary bg-primary/5 text-foreground"
                    : "border-border text-muted-foreground hover:border-muted-foreground/30",
                )}
              >
                <Checkbox
                  checked={checked}
                  onCheckedChange={() => toggleTable(table.key)}
                  onClick={(e) => e.stopPropagation()}
                  className="cursor-pointer h-3.5 w-3.5"
                />
                <Icon className="h-3.5 w-3.5" />
                {table.displayName}
              </div>
            );
          })}
        </div>
      </div>

      {/* Scheme selection */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("fillScheme")}</Label>
        {schemesLoading ? (
          <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />
        ) : (
          <div className="flex gap-2 overflow-x-auto pb-1">
            {schemes.map((scheme) => (
              <button
                key={scheme.id}
                type="button"
                onClick={() => setSchemeId(scheme.id)}
                className={cn(
                  "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors flex items-center gap-1 cursor-pointer",
                  schemeId === scheme.id
                    ? "border-primary bg-primary/10 text-primary"
                    : "border-border text-muted-foreground hover:text-foreground",
                )}
              >
                {scheme.is_default && <Lock className="h-3 w-3" />}
                {scheme.name}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Table scheme selection */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground flex items-center gap-1">
          <Table2 className="h-3 w-3" />
          {t("tsEditor")}
        </Label>
        {tableSchemesLoading ? (
          <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />
        ) : (
          <div className="flex gap-2 overflow-x-auto pb-1">
            {tableSchemes.map((ts) => {
              const selected = tableSchemeId === ts.id;
              return (
                <button
                  key={ts.id}
                  type="button"
                  onClick={() => setTableSchemeId(ts.id)}
                  className={cn(
                    "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors flex items-center gap-1 cursor-pointer",
                    selected
                      ? "border-primary bg-primary/10 text-primary"
                      : "border-border text-muted-foreground hover:text-foreground",
                  )}
                >
                  {ts.is_system && <Lock className="h-3 w-3" />}
                  {ts.name}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Context depth */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("fillContextDepth")}</Label>
        <div className="flex items-center gap-2">
          <Input
            type="number"
            min={1}
            max={200}
            value={contextDepth}
            onChange={(e) => setContextDepth(Math.min(200, Math.max(1, parseInt(e.target.value) || 1)))}
            className="w-20 h-8 text-sm"
          />
          <span className="text-xs text-muted-foreground">{t("fillContextMessages", { count: contextDepth })}</span>
        </div>
      </div>

      {/* Generate button */}
      {!response && !generating && (
        <Button
          onClick={handleGenerate}
          disabled={selectedTables.length === 0}
          className="w-full gap-1.5 cursor-pointer"
        >
          <Sparkles className="h-3.5 w-3.5" />
          {t("fillGenerate")}
        </Button>
      )}

      {/* Generating state */}
      {generating && (
        <div className="flex flex-col items-center justify-center py-8 gap-2">
          <Sparkles className="h-6 w-6 text-primary animate-pulse" />
          <p className="text-sm text-muted-foreground">{t("fillAnalyzing")}</p>
        </div>
      )}

      {/* Error state */}
      {error && !response && !generating && (
        <div className="flex flex-col items-center py-6 gap-2">
          <XCircle className="h-6 w-6 text-destructive" />
          <p className="text-sm text-destructive">{t("tableFillError")}</p>
          <Button variant="outline" size="sm" onClick={handleGenerate} className="cursor-pointer">
            {t("fillRetryFailed")}
          </Button>
        </div>
      )}

      {/* No suggestions */}
      {response && instructions.length === 0 && !generating && (
        <div className="flex flex-col items-center py-6 gap-2">
          <p className="text-sm text-muted-foreground">{t("noSuggestions")}</p>
          <Button variant="outline" size="sm" onClick={handleGenerate} className="cursor-pointer">
            {t("fillGenerate")}
          </Button>
        </div>
      )}

      {/* Preview results */}
      {instructions.length > 0 && (
        <>
          {/* Result banner */}
          {hasResults && (
            <div
              className={cn(
                "rounded-md px-3 py-2 text-sm font-medium text-center",
                allSuccess
                  ? "bg-green-500/10 text-green-600 dark:text-green-400"
                  : "bg-yellow-500/10 text-yellow-600 dark:text-yellow-400",
              )}
            >
              {allSuccess
                ? t("fillAllSuccess", { count: successCount })
                : t("fillPartialFail", {
                    success: successCount,
                    total: totalApplied,
                    fail: failCount,
                  })}
            </div>
          )}

          {/* AI thought */}
          {thought && (
            <Collapsible>
              <CollapsibleTrigger className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors cursor-pointer">
                <ChevronDown className="h-3.5 w-3.5" />
                {t("aiThought")}
              </CollapsibleTrigger>
              <CollapsibleContent>
                <p className="mt-2 text-sm text-muted-foreground whitespace-pre-wrap rounded-md bg-muted p-3">
                  {thought}
                </p>
              </CollapsibleContent>
            </Collapsible>
          )}

          {/* Instructions grouped by table */}
          <div className="space-y-3">
            {Object.entries(grouped)
              .sort(([a], [b]) => (TABLE_DISPLAY_ORDER[a] ?? 99) - (TABLE_DISPLAY_ORDER[b] ?? 99))
              .map(([tableName, items]) => (
              <div key={tableName} className="space-y-1.5">
                <h4 className="text-sm font-medium">
                  {tableDisplayNames[tableName] ?? tableName}
                </h4>
                {items.map(({ instruction, index }) => {
                  const style = OP_STYLES[instruction.op] ?? OP_STYLES.update;
                  const checked = selectedIndices.has(index);
                  const result = origIndexToResult[index];
                  return (
                    <div
                      key={index}
                      className={cn(
                        "rounded-md border p-2.5 space-y-1",
                        style.border,
                        !checked && !hasResults && "opacity-50",
                      )}
                    >
                      <div className="flex items-center gap-2">
                        {!hasResults && (
                          <Checkbox
                            checked={checked}
                            onCheckedChange={() => toggleInstruction(index)}
                            className="cursor-pointer"
                          />
                        )}
                        <Badge variant={style.variant} className="text-[10px]">
                          {instruction.op === "insert"
                            ? t("opInsert")
                            : instruction.op === "update"
                              ? t("opUpdate")
                              : t("opDelete")}
                        </Badge>
                        {instruction.record_id && (
                          <span className="text-[10px] text-muted-foreground font-mono">
                            {instruction.record_id.slice(0, 8)}
                          </span>
                        )}
                        {result &&
                          (result.success ? (
                            <CheckCircle2 className="h-3.5 w-3.5 text-green-500 ml-auto" />
                          ) : (
                            <XCircle className="h-3.5 w-3.5 text-red-500 ml-auto" />
                          ))}
                      </div>
                      {instruction.data &&
                        Object.keys(instruction.data).length > 0 && (
                          <div className="text-xs space-y-0.5 ml-6">
                            {Object.entries(instruction.data).map(([key, value]) => (
                              <div key={key} className="flex gap-2">
                                <span className="text-muted-foreground font-medium shrink-0">
                                  {key}:
                                </span>
                                <span className="text-foreground break-all">
                                  {typeof value === "string"
                                    ? value
                                    : JSON.stringify(value)}
                                </span>
                              </div>
                            ))}
                          </div>
                        )}
                      {result && !result.success && result.error && (
                        <p className="text-xs text-red-500 ml-6">{result.error}</p>
                      )}
                    </div>
                  );
                })}
              </div>
            ))}
          </div>

          {/* Apply / Reset buttons */}
          <div className="flex items-center gap-2 pt-1">
            {!hasResults ? (
              <>
                <Button
                  onClick={handleApply}
                  disabled={applying || selectedCount === 0}
                  className="flex-1 gap-1.5 cursor-pointer"
                >
                  {applying && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  {t("fillApplySelected", { count: selectedCount })}
                </Button>
                <Button
                  variant="outline"
                  onClick={() => {
                    reset();
                    setApplyMapping([]);
                  }}
                  className="cursor-pointer"
                >
                  {t("cancelChanges")}
                </Button>
              </>
            ) : (
              <Button
                variant="outline"
                onClick={() => {
                  reset();
                  setApplyMapping([]);
                }}
                className="w-full cursor-pointer"
              >
                {t("fillNewGeneration")}
              </Button>
            )}
          </div>
        </>
      )}
    </div>
  );
}
