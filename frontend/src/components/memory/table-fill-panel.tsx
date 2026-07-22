"use client";

import { useState, useEffect, useId, useMemo, useRef, type KeyboardEvent } from "react";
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
  type AutoFillConfig,
  type AutoFillConfigUpsert,
  type TableAutoFillConfig,
} from "@/hooks/use-auto-fill-config";
import {
  useTableFill,
  useTableFillSchemes,
  type EmbeddingInstructionResult,
  type FillInstruction,
} from "@/hooks/use-table-fill";
import { useTableSchemes } from "@/hooks/use-table-scheme";
import { MemoryInlineError } from "./memory-inline-error";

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

interface AutoFillConfigDraft {
  sourceKey: string;
  enabled: boolean;
  schemeId: string | null;
  tableSchemeId: string | null;
  contextDepth: number;
  updateFrequency: number;
  tableConfigs: Record<string, TableAutoFillConfig>;
  dirty: boolean;
}

function buildAutoFillConfigDraft(
  sourceKey: string,
  config: AutoFillConfig | null,
): AutoFillConfigDraft {
  return {
    sourceKey,
    enabled: config?.enabled ?? true,
    schemeId: config?.scheme_id ?? null,
    tableSchemeId: config?.table_scheme_id ?? null,
    contextDepth: config?.context_depth ?? 3,
    updateFrequency: config?.update_frequency ?? 1,
    tableConfigs: ensureRequiredTableConfig(config?.table_configs),
    dirty: false,
  };
}

function resolveAutoFillConfigDraft(
  draft: AutoFillConfigDraft | null,
  sourceKey: string,
  config: AutoFillConfig | null,
): AutoFillConfigDraft {
  if (draft?.sourceKey === sourceKey) {
    return draft;
  }
  return buildAutoFillConfigDraft(sourceKey, config);
}

function buildInstructionSelection(count: number): Set<number> {
  return new Set(Array.from({ length: count }, (_, index) => index));
}

function toDomIdSegment(value: string): string {
  return value.replace(/[^A-Za-z0-9_-]/g, "-");
}

function InlineLoadingStatus({
  label,
  loadingText,
}: {
  label: string;
  loadingText: string;
}) {
  return (
    <div
      role="status"
      aria-label={`${label} ${loadingText}`}
      aria-live="polite"
      aria-busy="true"
      aria-atomic="true"
      className="flex items-center gap-1.5 text-xs text-muted-foreground"
    >
      <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
      <span>{loadingText}</span>
    </div>
  );
}

function InlineWarning({
  title,
  detail,
  indented = true,
}: {
  title: string;
  detail: string;
  indented?: boolean;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="status"
      aria-live="polite"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className={cn(
        "space-y-1 text-xs text-amber-700 dark:text-amber-300",
        indented && "ml-6",
      )}
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId} className="break-words">{detail}</p>
    </div>
  );
}

const OP_STYLES: Record<
  string,
  { border: string; variant: "default" | "secondary" | "outline" | "destructive" }
> = {
  insert: { border: "border-green-500/30 bg-green-500/5", variant: "default" },
  update: { border: "border-blue-500/30 bg-blue-500/5", variant: "secondary" },
  delete: { border: "border-red-500/30 bg-red-500/5", variant: "destructive" },
};

type PanelTab = "config" | "fill";

const PANEL_TAB_ORDER: readonly PanelTab[] = ["config", "fill"];
const PANEL_TAB_IDS: Record<PanelTab, { tabId: string; panelId: string }> = {
  config: {
    tabId: "table-fill-config-tab",
    panelId: "table-fill-config-panel",
  },
  fill: {
    tabId: "table-fill-manual-tab",
    panelId: "table-fill-manual-panel",
  },
};

function resolvePanelTabFromKey(currentTab: PanelTab, key: string): PanelTab | null {
  const currentIndex = PANEL_TAB_ORDER.indexOf(currentTab);
  const lastIndex = PANEL_TAB_ORDER.length - 1;

  switch (key) {
    case "ArrowRight":
    case "ArrowDown":
      return PANEL_TAB_ORDER[(currentIndex + 1) % PANEL_TAB_ORDER.length] ?? currentTab;
    case "ArrowLeft":
    case "ArrowUp":
      return PANEL_TAB_ORDER[(currentIndex - 1 + PANEL_TAB_ORDER.length) % PANEL_TAB_ORDER.length] ?? currentTab;
    case "Home":
      return PANEL_TAB_ORDER[0] ?? currentTab;
    case "End":
      return PANEL_TAB_ORDER[lastIndex] ?? currentTab;
    default:
      return null;
  }
}

/* ── Main Panel ────────────────────────────────────────────── */

interface TableFillPanelProps {
  characterId: string;
  conversationId?: string;
}

export function TableFillPanel({ characterId, conversationId }: TableFillPanelProps) {
  const t = useTranslations("memory");
  const [activeTab, setActiveTab] = useState<PanelTab>("config");
  const tabRefs = useRef<Record<PanelTab, HTMLButtonElement | null>>({
    config: null,
    fill: null,
  });

  const tabs: { key: PanelTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { key: "config", label: t("autoFillConfig"), icon: Settings },
    { key: "fill", label: t("manualFill"), icon: Sparkles },
  ];

  const handleTabKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    const nextTab = resolvePanelTabFromKey(activeTab, event.key);
    if (!nextTab) {
      return;
    }

    event.preventDefault();
    setActiveTab(nextTab);
    tabRefs.current[nextTab]?.focus();
  };

  return (
    <div className="space-y-4">
      {/* Sub-tab pills */}
      <div
        role="tablist"
        aria-label={`${t("autoFillConfig")} / ${t("manualFill")}`}
        className="flex gap-1.5"
      >
        {tabs.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            ref={(node) => {
              tabRefs.current[key] = node;
            }}
            type="button"
            role="tab"
            id={PANEL_TAB_IDS[key].tabId}
            aria-selected={activeTab === key}
            aria-controls={PANEL_TAB_IDS[key].panelId}
            tabIndex={activeTab === key ? 0 : -1}
            onClick={() => setActiveTab(key)}
            onKeyDown={handleTabKeyDown}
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
      {activeTab === "config" && (
        <div
          role="tabpanel"
          id={PANEL_TAB_IDS.config.panelId}
          aria-labelledby={PANEL_TAB_IDS.config.tabId}
        >
          <AutoFillConfigTab characterId={characterId} />
        </div>
      )}
      {activeTab === "fill" && (
        <div
          role="tabpanel"
          id={PANEL_TAB_IDS.fill.panelId}
          aria-labelledby={PANEL_TAB_IDS.fill.tabId}
        >
          <ManualFillTab characterId={characterId} conversationId={conversationId} />
        </div>
      )}
    </div>
  );
}

/* ── Auto Fill Config Tab ──────────────────────────────────── */

function AutoFillConfigTab({ characterId }: { characterId: string }) {
  const t = useTranslations("memory");
  const tCommon = useTranslations("common");
  const locale = useLocale();
  const {
    config,
    loading,
    saving,
    error: configError,
    refresh,
    save,
  } = useAutoFillConfig(characterId);
  const {
    schemes,
    loading: schemesLoading,
    error: schemesError,
    refresh: refreshSchemes,
  } = useTableFillSchemes(locale);
  const {
    schemes: tableSchemes,
    loading: tableSchemesLoading,
    error: tableSchemesError,
    refresh: refreshTableSchemes,
  } = useTableSchemes();
  const [draft, setDraft] = useState<AutoFillConfigDraft | null>(null);
  const autoFillEnabledDescId = useId();
  const contextDepthHintId = useId();
  const updateFrequencyHintId = useId();
  const configSourceKey = config?.updated_at ?? `empty:${characterId}`;
  const currentDraft = useMemo(
    () => resolveAutoFillConfigDraft(draft, configSourceKey, config),
    [draft, configSourceKey, config],
  );
  const activeSchemeId = currentDraft.schemeId ?? schemes[0]?.id ?? null;
  const activeTableSchemeId =
    currentDraft.tableSchemeId ?? tableSchemes[0]?.id ?? null;
  const configControlsDisabled = saving;

  // Derive table list from active table scheme
  const activeTableScheme = useMemo(() => {
    if (!activeTableSchemeId) return tableSchemes[0] ?? null;
    return tableSchemes.find((s) => s.id === activeTableSchemeId) ?? null;
  }, [activeTableSchemeId, tableSchemes]);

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

  function updateDraft(
    updater: (draft: AutoFillConfigDraft) => AutoFillConfigDraft,
  ) {
    setDraft((prev) => updater(resolveAutoFillConfigDraft(prev, configSourceKey, config)));
  }

  async function handleSave() {
    const body: AutoFillConfigUpsert = {
      enabled: currentDraft.enabled,
      scheme_id: activeSchemeId,
      table_scheme_id: activeTableSchemeId,
      context_depth: currentDraft.contextDepth,
      update_frequency: currentDraft.updateFrequency,
      table_configs: ensureRequiredTableConfig(currentDraft.tableConfigs),
    };
    try {
      await save(body);
    } catch (error) {
      toast.error(resolveTableFillPanelError(error, t("saveAutoFillConfigError")));
    }
  }

  function toggleTableEnabled(key: string) {
    if (key === REQUIRED_AUTOFILL_TABLE) {
      return;
    }
    updateDraft((prev) => {
      const current = prev.tableConfigs[key] ?? {
        enabled: true,
        context_depth: null,
        update_frequency: null,
      };
      return {
        ...prev,
        tableConfigs: {
          ...prev.tableConfigs,
          [key]: { ...current, enabled: !current.enabled },
        },
        dirty: true,
      };
    });
  }

  function isTableEnabled(key: string) {
    if (key === REQUIRED_AUTOFILL_TABLE) {
      return true;
    }
    return currentDraft.tableConfigs[key]?.enabled !== false;
  }

  function updateTableConfig(key: string, patch: Partial<TableAutoFillConfig>) {
    updateDraft((prev) => {
      const current = prev.tableConfigs[key] ?? {
        enabled: true,
        context_depth: null,
        update_frequency: null,
      };
      return {
        ...prev,
        tableConfigs: {
          ...prev.tableConfigs,
          [key]: { ...current, ...patch },
        },
        dirty: true,
      };
    });
  }

  if (loading) {
    return (
      <div
        role="status"
        aria-live="polite"
        aria-busy="true"
        aria-atomic="true"
        className="flex flex-col items-center justify-center gap-2 py-12"
      >
        <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" aria-hidden="true" />
        <p className="text-xs text-muted-foreground">{tCommon("loading")}</p>
      </div>
    );
  }

  if (configError && !config) {
    return (
      <div className="space-y-3">
        <MemoryInlineError
          title={t("loadAutoFillConfigError")}
          detail={configError}
        />
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => void refresh()}
        >
          {t("retryLoad")}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {configError ? (
        <MemoryInlineError
          title={t("loadAutoFillConfigError")}
          detail={configError}
        />
      ) : null}

      {/* Global enable toggle */}
      <div className="flex items-center justify-between">
        <div className="space-y-0.5">
          <Label className="text-sm font-medium">{t("autoFillEnabled")}</Label>
          <p id={autoFillEnabledDescId} className="text-xs text-muted-foreground">{t("autoFillEnabledDesc")}</p>
        </div>
        <Switch
          aria-label={t("autoFillEnabled")}
          aria-describedby={autoFillEnabledDescId}
          checked={currentDraft.enabled}
          disabled={configControlsDisabled}
          onCheckedChange={(v) => {
            updateDraft((prev) => ({ ...prev, enabled: v, dirty: true }));
          }}
          className={cn(
            configControlsDisabled ? "cursor-not-allowed opacity-70" : "cursor-pointer",
          )}
        />
      </div>

      <Separator />

      {/* Scheme selection */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("fillScheme")}</Label>
        {schemesLoading ? (
          <InlineLoadingStatus
            label={t("fillScheme")}
            loadingText={tCommon("loading")}
          />
        ) : (
          <div
            role="group"
            aria-label={t("fillScheme")}
            className="flex gap-2 overflow-x-auto pb-1"
          >
            {schemes.map((scheme) => {
              const selected = activeSchemeId === scheme.id;
              return (
                <button
                  key={scheme.id}
                  type="button"
                  aria-pressed={selected}
                  disabled={configControlsDisabled}
                  onClick={() => {
                    updateDraft((prev) => ({
                      ...prev,
                      schemeId: scheme.id,
                      dirty: true,
                    }));
                  }}
                  className={cn(
                    "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors flex items-center gap-1 cursor-pointer disabled:cursor-not-allowed disabled:opacity-50",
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
        {schemesError ? (
          <MemoryInlineError
            title={t("schemeLoadFailed")}
            detail={schemesError}
          />
        ) : null}
      </div>

      {/* Table scheme selection */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground flex items-center gap-1">
          <Table2 className="h-3 w-3" />
          {t("tsEditor")}
        </Label>
        {tableSchemesLoading ? (
          <InlineLoadingStatus
            label={t("tsEditor")}
            loadingText={tCommon("loading")}
          />
        ) : (
          <div
            role="group"
            aria-label={t("tsEditor")}
            className="flex gap-2 overflow-x-auto pb-1"
          >
            {tableSchemes.map((ts) => {
              const selected = activeTableSchemeId === ts.id;
              return (
                <button
                  key={ts.id}
                  type="button"
                  aria-pressed={selected}
                  disabled={configControlsDisabled}
                  onClick={() => {
                    updateDraft((prev) => ({
                      ...prev,
                      tableSchemeId: ts.id,
                      dirty: true,
                    }));
                  }}
                  className={cn(
                    "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors flex items-center gap-1 cursor-pointer disabled:cursor-not-allowed disabled:opacity-50",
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
        {tableSchemesError ? (
          <MemoryInlineError
            title={t("tsLoadFailed")}
            detail={tableSchemesError}
          />
        ) : null}
      </div>

      {/* Context depth */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("fillContextDepth")}</Label>
        <div className="flex items-center gap-2">
          <Input
            aria-label={t("fillContextDepth")}
            aria-describedby={contextDepthHintId}
            type="number"
            min={1}
            max={200}
            value={currentDraft.contextDepth}
            disabled={configControlsDisabled}
            onChange={(e) => {
              updateDraft((prev) => ({
                ...prev,
                contextDepth: Math.min(
                  200,
                  Math.max(1, parseInt(e.target.value) || 1),
                ),
                dirty: true,
              }));
            }}
            className="w-20 h-8 text-sm"
          />
          <span className="text-xs text-muted-foreground">{t("fillContextMessages", { count: currentDraft.contextDepth })}</span>
        </div>
        <p id={contextDepthHintId} className="text-[10px] text-muted-foreground">{t("roundUnitHint")}</p>
      </div>

      {/* Update frequency */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("updateFrequency")}</Label>
        <div className="flex items-center gap-2">
          <Input
            aria-label={t("updateFrequency")}
            aria-describedby={updateFrequencyHintId}
            type="number"
            min={1}
            max={100}
            value={currentDraft.updateFrequency}
            disabled={configControlsDisabled}
            onChange={(e) => {
              updateDraft((prev) => ({
                ...prev,
                updateFrequency: Math.min(
                  100,
                  Math.max(1, parseInt(e.target.value) || 1),
                ),
                dirty: true,
              }));
            }}
            className="w-20 h-8 text-sm"
          />
          <span className="text-xs text-muted-foreground">{t("updateFrequencyMessages", { count: currentDraft.updateFrequency })}</span>
        </div>
        <p id={updateFrequencyHintId} className="text-[10px] text-muted-foreground">{t("updateFrequencyDesc")}</p>
      </div>

      <Separator />

      {/* Per-table toggles */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("tableSettings")}</Label>
        <div className="space-y-1">
          {configTables.map((table) => {
            const Icon = KNOWN_TABLE_ICONS[table.key] ?? FileText;
            const tEnabled = isTableEnabled(table.key);
            const tConfig = currentDraft.tableConfigs[table.key];
            const isRequiredTable = table.key === REQUIRED_AUTOFILL_TABLE;
            const tableInputIdPrefix = `auto-fill-${toDomIdSegment(table.key)}`;
            const contextDepthUnitId = `${tableInputIdPrefix}-context-depth-unit`;
            const updateFrequencyUnitId = `${tableInputIdPrefix}-update-frequency-unit`;
            const requiredHintId = `${tableInputIdPrefix}-required-hint`;
            const tableTitleId = `${tableInputIdPrefix}-title`;
            return (
              <div
                key={table.key}
                role="group"
                aria-labelledby={tableTitleId}
                className="rounded-md border px-3 py-2 space-y-2"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4 text-muted-foreground" />
                    <span id={tableTitleId} className="text-sm">{table.displayName}</span>
                    {isRequiredTable && <Lock className="h-3.5 w-3.5 text-muted-foreground" />}
                  </div>
                  <Switch
                    aria-label={`${table.displayName} - ${t("autoFillEnabled")}`}
                    aria-describedby={isRequiredTable ? requiredHintId : undefined}
                    checked={tEnabled}
                    disabled={isRequiredTable || configControlsDisabled}
                    onCheckedChange={() => toggleTableEnabled(table.key)}
                    className={cn(
                      "scale-75",
                      isRequiredTable || configControlsDisabled
                        ? "cursor-not-allowed opacity-70"
                        : "cursor-pointer",
                    )}
                  />
                </div>
                {isRequiredTable && (
                  <p id={requiredHintId} className="pl-6.5 text-[10px] text-muted-foreground">
                    {t("chatSummariesRequiredHint")}
                  </p>
                )}
                {tEnabled && (
                  <div className="flex items-center gap-3 pl-6.5">
                    <div className="flex items-center gap-1.5">
                      <Label className="text-[10px] text-muted-foreground whitespace-nowrap">{t("fillContextDepth")}</Label>
                      <Input
                        aria-label={`${table.displayName} - ${t("fillContextDepth")}`}
                        aria-describedby={contextDepthUnitId}
                        type="number"
                        min={1}
                        max={200}
                        placeholder={String(currentDraft.contextDepth)}
                        value={tConfig?.context_depth ?? ""}
                        disabled={configControlsDisabled}
                        onChange={(e) => {
                          const val = e.target.value ? parseInt(e.target.value) : null;
                          updateTableConfig(table.key, { context_depth: val });
                        }}
                        className="w-16 h-6 text-xs"
                      />
                      <span id={contextDepthUnitId} className="text-[10px] text-muted-foreground">{t("roundUnit")}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Label className="text-[10px] text-muted-foreground whitespace-nowrap">{t("updateFrequency")}</Label>
                      <Input
                        aria-label={`${table.displayName} - ${t("updateFrequency")}`}
                        aria-describedby={updateFrequencyUnitId}
                        type="number"
                        min={1}
                        max={100}
                        placeholder={String(currentDraft.updateFrequency)}
                        value={tConfig?.update_frequency ?? ""}
                        disabled={configControlsDisabled}
                        onChange={(e) => {
                          const val = e.target.value ? parseInt(e.target.value) : null;
                          updateTableConfig(table.key, { update_frequency: val });
                        }}
                        className="w-16 h-6 text-xs"
                      />
                      <span id={updateFrequencyUnitId} className="text-[10px] text-muted-foreground">{t("roundUnit")}</span>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Save button */}
      {currentDraft.dirty && (
        <Button
          onClick={handleSave}
          disabled={saving}
          aria-busy={saving ? "true" : undefined}
          aria-live={saving ? "polite" : undefined}
          aria-atomic={saving ? "true" : undefined}
          className="w-full gap-1.5 cursor-pointer"
        >
          {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
          {saving ? tCommon("saving") : t("saveAutoFillConfig")}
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
  const tCommon = useTranslations("common");
  const locale = useLocale();
  const contextDepthHintId = useId();
  const tableSelectionRequiredHintId = useId();
  const instructionSelectionRequiredHintId = useId();
  const { generating, applying, response, applyResult, error, generate, apply, reset } =
    useTableFill(characterId);
  const {
    schemes,
    loading: schemesLoading,
    error: schemesError,
    refresh: refreshSchemes,
  } = useTableFillSchemes(locale);
  const {
    schemes: tableSchemes,
    loading: tableSchemesLoading,
    error: tableSchemesError,
    refresh: refreshTableSchemes,
  } = useTableSchemes();

  const [schemeId, setSchemeId] = useState<string | null>(null);
  const [tableSchemeId, setTableSchemeId] = useState<string | null>(null);
  const [contextDepth, setContextDepth] = useState(3);
  const [selectedTablesByScheme, setSelectedTablesByScheme] = useState<Record<string, string[]>>({});
  const [selectionState, setSelectionState] = useState<{
    responseKey: string;
    selected: Set<number>;
  }>({
    responseKey: "",
    selected: new Set(),
  });
  const [applyMapping, setApplyMapping] = useState<number[]>([]);
  const activeSchemeId = schemeId ?? schemes[0]?.id ?? null;
  const activeTableSchemeId = tableSchemeId ?? tableSchemes[0]?.id ?? null;

  // Derive table list from selected table scheme
  const fillTableScheme = useMemo(() => {
    if (!activeTableSchemeId) return tableSchemes[0] ?? null;
    return tableSchemes.find((s) => s.id === activeTableSchemeId) ?? null;
  }, [activeTableSchemeId, tableSchemes]);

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

  const selectedTables = useMemo(() => {
    if (!activeTableSchemeId) return [];
    const saved = selectedTablesByScheme[activeTableSchemeId];
    if (!saved) {
      return fillTables.map((table) => table.key);
    }
    return saved.filter((key) => fillTables.some((table) => table.key === key));
  }, [activeTableSchemeId, selectedTablesByScheme, fillTables]);

  const instructions = useMemo(
    () => response?.instructions ?? [],
    [response?.instructions],
  );
  const thought = response?.thought;
  const responseKey = useMemo(
    () => instructions
      .map(
        (instruction, index) =>
          `${index}:${instruction.table}:${instruction.op}:${instruction.record_id ?? ""}:${JSON.stringify(instruction.data ?? null)}`,
      )
      .join("|"),
    [instructions],
  );
  const selectedIndices = useMemo(() => {
    if (!responseKey) return new Set<number>();
    if (selectionState.responseKey === responseKey) {
      return selectionState.selected;
    }
    return buildInstructionSelection(instructions.length);
  }, [instructions.length, responseKey, selectionState]);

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

  const origIndexToEmbeddingResult = useMemo(() => {
    if (!applyResult || applyMapping.length === 0) return {};
    const map: Record<number, EmbeddingInstructionResult> = {};
    applyResult.embedding_results.forEach((result) => {
      const origIndex = applyMapping[result.index];
      if (origIndex !== undefined) map[origIndex] = result;
    });
    return map;
  }, [applyResult, applyMapping]);

  function handleGenerate() {
    reset();
    setApplyMapping([]);
    generate({
      conversationId,
      tableNames: selectedTables,
      schemeId: activeSchemeId,
      tableSchemeId: activeTableSchemeId,
      contextDepth,
    });
  }

  function updateSelectedTables(
    updater: (current: string[]) => string[],
  ) {
    if (!activeTableSchemeId) return;
    setSelectedTablesByScheme((prev) => {
      const current = prev[activeTableSchemeId] ?? fillTables.map((table) => table.key);
      return {
        ...prev,
        [activeTableSchemeId]: updater(current),
      };
    });
  }

  function toggleTable(key: string) {
    updateSelectedTables((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key],
    );
  }

  function updateSelectedIndices(
    updater: (current: Set<number>) => Set<number>,
  ) {
    setSelectionState((prev) => {
      const current =
        prev.responseKey === responseKey
          ? new Set(prev.selected)
          : buildInstructionSelection(instructions.length);
      return {
        responseKey,
        selected: updater(current),
      };
    });
  }

  function toggleInstruction(index: number) {
    updateSelectedIndices((current) => {
      const next = new Set(current);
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
  const hasEmbeddingErrors =
    applyResult?.embedding_results.some((result) => result.status === "embedding_error") ?? false;
  const allSuccess = hasResults && failCount === 0 && !hasEmbeddingErrors;
  const selectedCount = selectedIndices.size;
  const noSelectedTables = selectedTables.length === 0;
  const noSelectedInstructions = !hasResults && instructions.length > 0 && selectedCount === 0;
  const generationControlsDisabled = generating;

  return (
    <div className="space-y-4">
      {/* Table selection (compact) */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label className="text-xs text-muted-foreground">{t("fillStepTables")}</Label>
          <Button
            variant="ghost"
            size="sm"
            disabled={generationControlsDisabled}
            className="text-xs h-6 cursor-pointer"
            onClick={() => {
              const allSelected = selectedTables.length === fillTables.length;
              updateSelectedTables(() =>
                allSelected ? [] : fillTables.map((tbl) => tbl.key),
              );
            }}
          >
            {selectedTables.length === fillTables.length
              ? t("fillDeselectAll")
              : t("fillSelectAll")}
          </Button>
        </div>
        <div
          role="group"
          aria-label={t("fillStepTables")}
          className="grid grid-cols-2 gap-1.5"
        >
          {fillTables.map((table) => {
            const Icon = KNOWN_TABLE_ICONS[table.key] ?? FileText;
            const checked = selectedTables.includes(table.key);
            return (
              <button
                key={table.key}
                type="button"
                role="checkbox"
                aria-checked={checked}
                aria-label={table.displayName}
                title={table.displayName}
                disabled={generationControlsDisabled}
                onClick={() => toggleTable(table.key)}
                className={cn(
                  "flex items-center gap-2 rounded-md border px-2.5 py-2 text-left text-xs transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50",
                  checked
                    ? "border-primary bg-primary/5 text-foreground"
                    : "border-border text-muted-foreground hover:border-muted-foreground/30",
                )}
              >
                <span
                  aria-hidden="true"
                  className={cn(
                    "flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-[4px] border",
                    checked
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-input bg-background",
                  )}
                >
                  {checked && <span className="h-1.5 w-1.5 rounded-[2px] bg-current" />}
                </span>
                <Icon className="h-3.5 w-3.5" />
                <span className="min-w-0 truncate">{table.displayName}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Scheme selection */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("fillScheme")}</Label>
        {schemesLoading ? (
          <InlineLoadingStatus
            label={t("fillScheme")}
            loadingText={tCommon("loading")}
          />
        ) : (
          <div
            role="group"
            aria-label={t("fillScheme")}
            className="flex gap-2 overflow-x-auto pb-1"
          >
            {schemes.map((scheme) => {
              const selected = activeSchemeId === scheme.id;
              return (
                <button
                  key={scheme.id}
                  type="button"
                  aria-pressed={selected}
                  disabled={generationControlsDisabled}
                  onClick={() => setSchemeId(scheme.id)}
                  className={cn(
                    "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors flex items-center gap-1 cursor-pointer disabled:cursor-not-allowed disabled:opacity-50",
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
        {schemesError ? (
          <MemoryInlineError
            title={t("schemeLoadFailed")}
            detail={schemesError}
          />
        ) : null}
      </div>

      {/* Table scheme selection */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground flex items-center gap-1">
          <Table2 className="h-3 w-3" />
          {t("tsEditor")}
        </Label>
        {tableSchemesLoading ? (
          <InlineLoadingStatus
            label={t("tsEditor")}
            loadingText={tCommon("loading")}
          />
        ) : (
          <div
            role="group"
            aria-label={t("tsEditor")}
            className="flex gap-2 overflow-x-auto pb-1"
          >
            {tableSchemes.map((ts) => {
              const selected = activeTableSchemeId === ts.id;
              return (
                <button
                  key={ts.id}
                  type="button"
                  aria-pressed={selected}
                  disabled={generationControlsDisabled}
                  onClick={() => setTableSchemeId(ts.id)}
                  className={cn(
                    "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors flex items-center gap-1 cursor-pointer disabled:cursor-not-allowed disabled:opacity-50",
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
        {tableSchemesError ? (
          <MemoryInlineError
            title={t("tsLoadFailed")}
            detail={tableSchemesError}
          />
        ) : null}
      </div>

      {/* Context depth */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("fillContextDepth")}</Label>
        <div className="flex items-center gap-2">
          <Input
            aria-label={t("fillContextDepth")}
            aria-describedby={contextDepthHintId}
            type="number"
            min={1}
            max={200}
            value={contextDepth}
            disabled={generationControlsDisabled}
            onChange={(e) => setContextDepth(Math.min(200, Math.max(1, parseInt(e.target.value) || 1)))}
            className="w-20 h-8 text-sm"
          />
          <span className="text-xs text-muted-foreground">{t("fillContextMessages", { count: contextDepth })}</span>
        </div>
        <p id={contextDepthHintId} className="text-[10px] text-muted-foreground">{t("roundUnitHint")}</p>
      </div>

      {/* Generate button */}
      {!response && !generating && (
        <div className="space-y-1.5">
          <Button
            onClick={handleGenerate}
            disabled={noSelectedTables}
            aria-describedby={noSelectedTables ? tableSelectionRequiredHintId : undefined}
            className="w-full gap-1.5 cursor-pointer"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {t("fillGenerate")}
          </Button>
          {noSelectedTables ? (
            <p id={tableSelectionRequiredHintId} className="text-center text-xs text-muted-foreground">
              {t("fillSelectTableRequired")}
            </p>
          ) : null}
        </div>
      )}

      {/* Generating state */}
      {generating && (
        <div
          role="status"
          aria-live="polite"
          aria-busy="true"
          aria-atomic="true"
          className="flex flex-col items-center justify-center py-8 gap-2"
        >
          <Sparkles className="h-6 w-6 text-primary animate-pulse" aria-hidden="true" />
          <p className="text-sm text-muted-foreground">{t("fillAnalyzing")}</p>
        </div>
      )}

      {/* Error state */}
      {error && !generating && (
        <div className="space-y-3">
          <MemoryInlineError
            title={t("tableFillError")}
            detail={error}
          />
          {!response ? (
            <Button variant="outline" size="sm" onClick={handleGenerate} className="cursor-pointer">
              {t("fillRetryFailed")}
            </Button>
          ) : null}
        </div>
      )}

      {response?.token_usage_recorded === false && !generating && (
        <InlineWarning
          title={t("tableFillGenerationWarning")}
          detail={t("tableFillTokenUsageWarning")}
          indented={false}
        />
      )}

      {/* No suggestions */}
      {response && instructions.length === 0 && !generating && (
        <div
          role="status"
          aria-live="polite"
          aria-atomic="true"
          className="flex flex-col items-center py-6 gap-2"
        >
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
              role="status"
              aria-live="polite"
              aria-atomic="true"
              className={cn(
                "rounded-md px-3 py-2 text-sm font-medium text-center",
                allSuccess
                  ? "bg-green-500/10 text-green-600 dark:text-green-400"
                  : "bg-yellow-500/10 text-yellow-600 dark:text-yellow-400",
              )}
            >
              {allSuccess
                ? t("fillAllSuccess", { count: successCount })
                : hasEmbeddingErrors && failCount === 0
                  ? t("tableFillEmbeddingPartialFail")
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
              .map(([tableName, items]) => {
                const tableDisplayName = tableDisplayNames[tableName] ?? tableName;
                const tableGroupTitleId = `manual-fill-${toDomIdSegment(tableName)}-suggestions-title`;
                return (
                  <div
                    key={tableName}
                    role="group"
                    aria-labelledby={tableGroupTitleId}
                    className="space-y-1.5"
                  >
                    <h4 id={tableGroupTitleId} className="text-sm font-medium">
                      {tableDisplayName}
                    </h4>
                    {items.map(({ instruction, index }) => {
                      const style = OP_STYLES[instruction.op] ?? OP_STYLES.update;
                      const checked = selectedIndices.has(index);
                      const result = origIndexToResult[index];
                      const embeddingResult = origIndexToEmbeddingResult[index];
                      const embeddingWarningDetail = [
                        ...(embeddingResult?.status === "skipped" && embeddingResult.error
                          ? [embeddingResult.error]
                          : []),
                        ...(embeddingResult?.warnings ?? []),
                      ].join("; ");
                      const operationLabel =
                        instruction.op === "insert"
                          ? t("opInsert")
                          : instruction.op === "update"
                            ? t("opUpdate")
                            : t("opDelete");
                      const instructionSelectorLabel = `${tableDisplayName} ${operationLabel} ${t("fillSuggestionSelection")} ${index + 1}`;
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
                                disabled={applying}
                                onCheckedChange={() => toggleInstruction(index)}
                                aria-label={instructionSelectorLabel}
                                className="cursor-pointer"
                              />
                            )}
                            <Badge variant={style.variant} className="text-[10px]">
                              {operationLabel}
                            </Badge>
                            {instruction.record_id && (
                              <span className="text-[10px] text-muted-foreground font-mono">
                                {instruction.record_id.slice(0, 8)}
                              </span>
                            )}
                            {result &&
                              (result.success ? (
                                <CheckCircle2
                                  className="h-3.5 w-3.5 text-green-500 ml-auto"
                                  aria-hidden="true"
                                />
                              ) : (
                                <XCircle
                                  className="h-3.5 w-3.5 text-red-500 ml-auto"
                                  aria-hidden="true"
                                />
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
                            <MemoryInlineError
                              title={t("tableFillRowError")}
                              detail={result.error}
                              className="ml-6 border-0 bg-transparent p-0 text-xs"
                            />
                          )}
                          {embeddingResult?.status === "embedding_error" && embeddingResult.error && (
                            <MemoryInlineError
                              title={t("tableFillEmbeddingError")}
                              detail={embeddingResult.error}
                              className="ml-6 border-0 bg-transparent p-0 text-xs"
                            />
                          )}
                          {embeddingWarningDetail && (
                            <InlineWarning
                              title={t("tableFillEmbeddingWarning")}
                              detail={embeddingWarningDetail}
                            />
                          )}
                        </div>
                      );
                    })}
                  </div>
                );
              })}
          </div>

          {/* Apply / Reset buttons */}
          <div className="flex items-center gap-2 pt-1">
            {!hasResults ? (
              <>
                <Button
                  onClick={handleApply}
                  disabled={applying || noSelectedInstructions}
                  aria-busy={applying ? "true" : undefined}
                  aria-live={applying ? "polite" : undefined}
                  aria-atomic={applying ? "true" : undefined}
                  aria-describedby={
                    noSelectedInstructions ? instructionSelectionRequiredHintId : undefined
                  }
                  className="flex-1 gap-1.5 cursor-pointer"
                >
                  {applying && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
                  {applying ? tCommon("applying") : t("fillApplySelected", { count: selectedCount })}
                </Button>
                <Button
                  variant="outline"
                  disabled={applying}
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
          {noSelectedInstructions ? (
            <p
              id={instructionSelectionRequiredHintId}
              className="text-center text-xs text-muted-foreground"
            >
              {t("fillSelectInstructionRequired")}
            </p>
          ) : null}
        </>
      )}
    </div>
  );
}

function resolveTableFillPanelError(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}
