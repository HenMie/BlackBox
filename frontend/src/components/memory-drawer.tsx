"use client";

import { useState, useMemo, useRef } from "react";
import { useTranslations } from "next-intl";
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogDescription,
  DialogClose,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Label } from "@/components/ui/label";
import {
  Trash2,
  Plus,
  ChevronDown,
  ChevronRight,
  ChevronLeft,
  Globe,
  Brain,
  Users,
  ListTodo,
  MessageSquareText,
  CalendarDays,
  Sparkles,
  Wrench,
  Table2,
  FileText,
  X,
  Database,
  Eye,
  History,
  RefreshCw,
  SlidersHorizontal,
} from "lucide-react";
import {
  useMemoryTable,
  type MemoryRecord,
} from "@/hooks/use-memory";
import { getFormComponent } from "@/components/memory/forms";
import type { MemoryFormProps } from "@/components/memory/forms";
import { TableFillPanel } from "@/components/memory/table-fill-panel";
import { SchemeEditor } from "@/components/memory/scheme-editor";
import { TableSchemeEditor } from "@/components/memory/table-scheme-editor";
import { MemoryVectorViewer } from "@/components/memory/memory-vector-viewer";
import { MemoryAuditLog } from "@/components/memory/memory-audit-log";
import { MemoryVisibilityConfig } from "@/components/memory/memory-visibility-config";
import { MemoryRecallConfig } from "@/components/memory/memory-recall-config";
import { MemoryRebuildPanel } from "@/components/memory/memory-rebuild-panel";
import { MemoryInlineError } from "@/components/memory/memory-inline-error";
import {
  TypedFieldInput,
  coerceColumnContentValue,
  coerceTypedFieldValue,
  normalizeColumnInputValue,
} from "@/components/memory/typed-field-input";
import { useTableSchemes, type TableSchemeColumnDef } from "@/hooks/use-table-scheme";
import { useAutoFillConfig } from "@/hooks/use-auto-fill-config";
import { cn } from "@/lib/utils";

// ── Types ─────────────────────────────────────────────────

interface DynamicTable {
  key: string;
  displayName: string;
  singleRow: boolean;
  columns?: TableSchemeColumnDef[];
}

// ── Constants ─────────────────────────────────────────────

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

const SPECIAL_MEMORY_VIEWS = new Set([
  "ai_fill",
  "schemes",
  "table_schemes",
  "vectors",
  "audit",
  "visibility",
  "rebuild",
  "recall_config",
]);

function resolveActiveMemoryView(
  activeView: string,
  dynamicTables: DynamicTable[],
): string {
  if (SPECIAL_MEMORY_VIEWS.has(activeView)) return activeView;
  if (dynamicTables.some((table) => table.key === activeView)) return activeView;
  return dynamicTables[0]?.key ?? "";
}

function resolveMemoryDrawerActionError(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

interface MemoryDrawerActionErrorState {
  readonly title: string;
  readonly detail: string;
}

interface MemoryDrawerSchemeStatusProps {
  readonly loading: boolean;
  readonly error: string | null;
  readonly onRetry: () => void;
}

function MemoryDrawerSchemeStatus({
  loading,
  error,
  onRetry,
}: MemoryDrawerSchemeStatusProps) {
  const t = useTranslations("memory");

  if (!error) {
    return (
      <div
        role="status"
        aria-label={t("tableSchemesLoading")}
        aria-live="polite"
        aria-busy="true"
        aria-atomic="true"
        className="flex min-h-40 flex-col items-center justify-center gap-2 text-center"
      >
        <RefreshCw
          className="h-5 w-5 animate-spin text-muted-foreground motion-reduce:animate-none"
          aria-hidden="true"
        />
        <p className="text-sm text-muted-foreground">{t("tableSchemesLoading")}</p>
      </div>
    );
  }

  const retryLabel = `${t("retryTableSchemes")}: ${error}`;

  return (
    <div className="space-y-3">
      <MemoryInlineError title={t("tableSchemesLoadFailed")} detail={error} />
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={onRetry}
        disabled={loading}
        aria-label={retryLabel}
        aria-busy={loading}
        title={retryLabel}
        className="cursor-pointer disabled:cursor-not-allowed"
      >
        <RefreshCw
          className={cn("h-4 w-4", loading && "animate-spin motion-reduce:animate-none")}
          aria-hidden="true"
        />
        {loading ? t("retryingTableSchemes") : t("retryTableSchemes")}
      </Button>
    </div>
  );
}

interface MemoryDrawerAutoFillConfigStatusProps {
  readonly loading: boolean;
  readonly error: string | null;
  readonly onRetry: () => void;
}

function MemoryDrawerAutoFillConfigStatus({
  loading,
  error,
  onRetry,
}: MemoryDrawerAutoFillConfigStatusProps) {
  const t = useTranslations("memory");

  if (!error) {
    return (
      <div
        role="status"
        aria-label={t("autoFillConfigLoading")}
        aria-live="polite"
        aria-busy="true"
        aria-atomic="true"
        className="flex min-h-40 flex-col items-center justify-center gap-2 text-center"
      >
        <RefreshCw
          className="h-5 w-5 animate-spin text-muted-foreground motion-reduce:animate-none"
          aria-hidden="true"
        />
        <p className="text-sm text-muted-foreground">{t("autoFillConfigLoading")}</p>
      </div>
    );
  }

  const retryLabel = `${t("retryAutoFillConfig")}: ${error}`;

  return (
    <div className="space-y-3">
      <MemoryInlineError title={t("loadAutoFillConfigError")} detail={error} />
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={onRetry}
        disabled={loading}
        aria-label={retryLabel}
        aria-busy={loading}
        title={retryLabel}
        className="cursor-pointer disabled:cursor-not-allowed"
      >
        <RefreshCw
          className={cn("h-4 w-4", loading && "animate-spin motion-reduce:animate-none")}
          aria-hidden="true"
        />
        {loading ? t("retryingAutoFillConfig") : t("retryAutoFillConfig")}
      </Button>
    </div>
  );
}

// ── Main Component ────────────────────────────────────────

interface MemoryDrawerProps {
  characterId: string | null;
  open: boolean;
  initialView?: string | null;
  onOpenChange?: (open: boolean) => void;
}

export function MemoryDrawer({ characterId, open, initialView, onOpenChange }: MemoryDrawerProps) {
  const drawerIdentityKey = `${characterId ?? "none"}:${open ? initialView ?? "default" : "closed"}`;
  return (
    <MemoryDrawerContent
      key={drawerIdentityKey}
      characterId={characterId}
      open={open}
      initialView={initialView}
      onOpenChange={onOpenChange}
    />
  );
}

function MemoryDrawerContent({ characterId, open, initialView, onOpenChange }: MemoryDrawerProps) {
  const [activeView, setActiveView] = useState<string>(initialView ?? "");
  const t = useTranslations("memory");

  const {
    schemes,
    loading: tableSchemesLoading,
    error: tableSchemesError,
    refresh: refreshSchemes,
  } = useTableSchemes({ enabled: open && Boolean(characterId) });
  const {
    config,
    loading: autoFillConfigLoading,
    error: autoFillConfigError,
    refresh: refreshAutoFillConfig,
  } = useAutoFillConfig(characterId);
  const activeSchemeId = config?.table_scheme_id ?? null;
  const autoFillConfigUnresolved =
    !config && (autoFillConfigLoading || Boolean(autoFillConfigError));

  // Resolve active scheme from AutoFillConfig
  const activeScheme = useMemo(() => {
    if (!activeSchemeId) return null;
    return schemes.find((s) => s.id === activeSchemeId) ?? null;
  }, [activeSchemeId, schemes]);

  // Build dynamic table list from scheme (fallback to first available scheme)
  const dynamicTables = useMemo((): DynamicTable[] => {
    if (autoFillConfigUnresolved) return [];
    const scheme = activeScheme ?? schemes[0] ?? null;
    if (!scheme) return [];
    return Object.entries(scheme.tables)
      .map(([key, def]) => ({
        key,
        displayName: def.display_name,
        singleRow: def.single_row,
        columns: def.columns,
      }))
      .sort((a, b) => (TABLE_DISPLAY_ORDER[a.key] ?? 99) - (TABLE_DISPLAY_ORDER[b.key] ?? 99));
  }, [activeScheme, autoFillConfigUnresolved, schemes]);

  const resolvedActiveView = useMemo(() => {
    const resolvedView = resolveActiveMemoryView(activeView, dynamicTables);
    if (resolvedView) return resolvedView;
    if (!tableSchemesLoading && !tableSchemesError && schemes.length === 0) {
      return "table_schemes";
    }
    return "";
  }, [activeView, dynamicTables, schemes.length, tableSchemesError, tableSchemesLoading]);


  if (!characterId) return null;

  // Find current dynamic table for passing singleRow / columns to editor
  const currentTable = dynamicTables.find((dt) => dt.key === resolvedActiveView);
  const vectorMemoryLabel = t("vectorMemory");
  const auditLogLabel = t("auditLog");
  const memorySectionsLabel = t("memorySections");
  const aiTableFillLabel = t("aiTableFill");
  const schemeEditorLabel = t("schemeEditor");
  const tableSchemeEditorLabel = t("tsEditor");
  const visibilityConfigLabel = t("visibilityConfig");
  const rebuildLabel = t("rebuild");
  const recallConfigLabel = t("recallConfig");
  const blocksTableSchemeDependentContent =
    !resolvedActiveView &&
    schemes.length === 0 &&
    (tableSchemesLoading || Boolean(tableSchemesError));
  const isAutoFillConfigDependentView = !SPECIAL_MEMORY_VIEWS.has(activeView);
  const blocksAutoFillConfigDependentContent =
    isAutoFillConfigDependentView && autoFillConfigUnresolved;
  const showsNonBlockingSchemeError =
    Boolean(tableSchemesError) &&
    resolvedActiveView !== "table_schemes" &&
    resolvedActiveView !== "visibility";
  const showsNonBlockingAutoFillConfigError =
    isAutoFillConfigDependentView && Boolean(config) && Boolean(autoFillConfigError);
  const showTableSchemeStatus =
    blocksTableSchemeDependentContent || showsNonBlockingSchemeError;
  const showAutoFillConfigStatus =
    !blocksTableSchemeDependentContent &&
    (blocksAutoFillConfigDependentContent || showsNonBlockingAutoFillConfigError);
  const blocksDependentContent =
    blocksTableSchemeDependentContent || blocksAutoFillConfigDependentContent;
  const showsDependencyStatus = showTableSchemeStatus || showAutoFillConfigStatus;

  const retryTableSchemes = () => {
    void refreshSchemes({ force: true });
  };

  const retryAutoFillConfig = () => {
    void refreshAutoFillConfig();
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className="flex flex-col gap-0 p-0 overflow-hidden h-[calc(100dvh-3rem)] sm:h-[80vh] sm:max-h-[80vh] sm:max-w-4xl rounded-xl"
      >
        {/* ── Header ─── */}
        <div className="flex items-center justify-between px-4 py-3 sm:px-5 shrink-0">
          <div className="min-w-0">
            <DialogTitle className="text-base font-semibold">{t("editor")}</DialogTitle>
          </div>
          <DialogDescription className="sr-only">{t("manageMemoryDesc")}</DialogDescription>
          <div className="flex items-center gap-1">
            <DialogClose asChild>
              <Button
                variant="ghost"
                size="icon"
                className="h-7 w-7 text-muted-foreground hover:text-foreground cursor-pointer"
                aria-label={t("closeDrawer")}
                title={t("closeDrawer")}
              >
                <X className="h-4 w-4" />
              </Button>
            </DialogClose>
          </div>
        </div>

        {/* ── Mobile: pill navigation ─── */}
        <nav aria-label={memorySectionsLabel} className="sm:hidden shrink-0 bg-paper/70">
          <div className="flex gap-1.5 px-3 py-1.5 overflow-x-auto scrollbar-none">
            {dynamicTables.map((table) => {
              const Icon = KNOWN_TABLE_ICONS[table.key] ?? FileText;
              const isActive = resolvedActiveView === table.key;
              return (
                <button
                  key={table.key}
                  type="button"
                  title={table.displayName}
                  aria-current={isActive ? "page" : undefined}
                  onClick={() => setActiveView(table.key)}
                  className={cn(
                    "flex min-h-[2.75rem] shrink-0 items-center gap-1.5 rounded-full px-3 text-xs font-medium transition-colors cursor-pointer",
                    isActive
                      ? "bg-primary text-primary-foreground"
                      : "bg-muted/60 text-muted-foreground active:bg-muted"
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {table.displayName}
                </button>
              );
            })}
            <button
              type="button"
              title={vectorMemoryLabel}
              aria-current={resolvedActiveView === "vectors" ? "page" : undefined}
              onClick={() => setActiveView("vectors")}
              className={cn(
                "flex items-center gap-1.5 shrink-0 rounded-full px-3 min-h-[2.75rem] text-xs font-medium transition-colors cursor-pointer",
                resolvedActiveView === "vectors"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted/60 text-muted-foreground active:bg-muted"
              )}
            >
              <Database className="h-3.5 w-3.5" />
              {vectorMemoryLabel}
            </button>
            <button
              type="button"
              title={auditLogLabel}
              aria-current={resolvedActiveView === "audit" ? "page" : undefined}
              onClick={() => setActiveView("audit")}
              className={cn(
                "flex items-center gap-1.5 shrink-0 rounded-full px-3 min-h-[2.75rem] text-xs font-medium transition-colors cursor-pointer",
                resolvedActiveView === "audit"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted/60 text-muted-foreground active:bg-muted"
              )}
            >
              <History className="h-3.5 w-3.5" />
              {auditLogLabel}
            </button>
            <button
              type="button"
              title={aiTableFillLabel}
              aria-current={resolvedActiveView === "ai_fill" ? "page" : undefined}
              onClick={() => setActiveView("ai_fill")}
              className={cn(
                "flex items-center gap-1.5 shrink-0 rounded-full px-3 min-h-[2.75rem] text-xs font-medium transition-colors cursor-pointer",
                resolvedActiveView === "ai_fill"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted/60 text-muted-foreground active:bg-muted"
              )}
            >
              <Sparkles className="h-3.5 w-3.5" />
              {aiTableFillLabel}
            </button>
            <button
              type="button"
              title={schemeEditorLabel}
              aria-current={resolvedActiveView === "schemes" ? "page" : undefined}
              onClick={() => setActiveView("schemes")}
              className={cn(
                "flex items-center gap-1.5 shrink-0 rounded-full px-3 min-h-[2.75rem] text-xs font-medium transition-colors cursor-pointer",
                resolvedActiveView === "schemes"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted/60 text-muted-foreground active:bg-muted"
              )}
            >
              <Wrench className="h-3.5 w-3.5" />
              {schemeEditorLabel}
            </button>
            <button
              type="button"
              title={tableSchemeEditorLabel}
              aria-current={resolvedActiveView === "table_schemes" ? "page" : undefined}
              onClick={() => setActiveView("table_schemes")}
              className={cn(
                "flex items-center gap-1.5 shrink-0 rounded-full px-3 min-h-[2.75rem] text-xs font-medium transition-colors cursor-pointer",
                resolvedActiveView === "table_schemes"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted/60 text-muted-foreground active:bg-muted"
              )}
            >
              <Table2 className="h-3.5 w-3.5" />
              {tableSchemeEditorLabel}
            </button>
            <button
              type="button"
              title={visibilityConfigLabel}
              aria-current={resolvedActiveView === "visibility" ? "page" : undefined}
              onClick={() => setActiveView("visibility")}
              className={cn(
                "flex items-center gap-1.5 shrink-0 rounded-full px-3 min-h-[2.75rem] text-xs font-medium transition-colors cursor-pointer",
                resolvedActiveView === "visibility"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted/60 text-muted-foreground active:bg-muted"
              )}
            >
              <Eye className="h-3.5 w-3.5" />
              {visibilityConfigLabel}
            </button>
            <button
              type="button"
              title={rebuildLabel}
              aria-current={resolvedActiveView === "rebuild" ? "page" : undefined}
              onClick={() => setActiveView("rebuild")}
              className={cn(
                "flex items-center gap-1.5 shrink-0 rounded-full px-3 min-h-[2.75rem] text-xs font-medium transition-colors cursor-pointer",
                resolvedActiveView === "rebuild"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted/60 text-muted-foreground active:bg-muted"
              )}
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {rebuildLabel}
            </button>
            <button
              type="button"
              title={recallConfigLabel}
              aria-current={resolvedActiveView === "recall_config" ? "page" : undefined}
              onClick={() => setActiveView("recall_config")}
              className={cn(
                "flex items-center gap-1.5 shrink-0 rounded-full px-3 min-h-[2.75rem] text-xs font-medium transition-colors cursor-pointer",
                resolvedActiveView === "recall_config"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted/60 text-muted-foreground active:bg-muted"
              )}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              {recallConfigLabel}
            </button>
          </div>
        </nav>

        {/* ── Body: sidebar + content ─── */}
        <div className="flex flex-1 min-h-0">
          {/* Desktop sidebar */}
          <nav
            aria-label={memorySectionsLabel}
            className="hidden min-h-0 w-52 shrink-0 flex-col overflow-y-auto overscroll-contain bg-paper/58 py-3 sm:flex"
          >
            <div className="flex-1 px-3 space-y-1">
              {dynamicTables.map((table) => {
                const Icon = KNOWN_TABLE_ICONS[table.key] ?? FileText;
                const isActive = resolvedActiveView === table.key;
                return (
                  <button
                    key={table.key}
                    type="button"
                    title={table.displayName}
                    aria-current={isActive ? "page" : undefined}
                    onClick={() => setActiveView(table.key)}
                  className={cn(
                    "flex w-full items-center gap-2.5 rounded-[1rem] px-3 py-2.5 text-left text-sm transition-colors cursor-pointer",
                    isActive
                      ? "bg-gold-soft/70 text-foreground font-medium"
                      : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                  )}
                >
                    <Icon className="h-4 w-4 shrink-0" />
                    {table.displayName}
                  </button>
                );
              })}
              <button
                type="button"
                title={vectorMemoryLabel}
                aria-current={resolvedActiveView === "vectors" ? "page" : undefined}
                onClick={() => setActiveView("vectors")}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-[1rem] px-3 py-2.5 text-left text-sm transition-colors cursor-pointer",
                  resolvedActiveView === "vectors"
                    ? "bg-gold-soft/70 text-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                )}
              >
                <Database className="h-4 w-4 shrink-0" />
                {vectorMemoryLabel}
              </button>
              <button
                type="button"
                title={auditLogLabel}
                aria-current={resolvedActiveView === "audit" ? "page" : undefined}
                onClick={() => setActiveView("audit")}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-[1rem] px-3 py-2.5 text-left text-sm transition-colors cursor-pointer",
                  resolvedActiveView === "audit"
                    ? "bg-gold-soft/70 text-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                )}
              >
                <History className="h-4 w-4 shrink-0" />
                {auditLogLabel}
              </button>
            </div>
            <div className="my-2" />
            <div className="px-3">
              <button
                type="button"
                title={aiTableFillLabel}
                aria-current={resolvedActiveView === "ai_fill" ? "page" : undefined}
                onClick={() => setActiveView("ai_fill")}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-[1rem] px-3 py-2.5 text-left text-sm transition-colors cursor-pointer",
                  resolvedActiveView === "ai_fill"
                    ? "bg-gold-soft/70 text-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                )}
              >
                <Sparkles className="h-4 w-4 shrink-0" />
                {aiTableFillLabel}
              </button>
              <button
                type="button"
                title={schemeEditorLabel}
                aria-current={resolvedActiveView === "schemes" ? "page" : undefined}
                onClick={() => setActiveView("schemes")}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-[1rem] px-3 py-2.5 text-left text-sm transition-colors cursor-pointer",
                  resolvedActiveView === "schemes"
                    ? "bg-gold-soft/70 text-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                )}
              >
                <Wrench className="h-4 w-4 shrink-0" />
                {schemeEditorLabel}
              </button>
              <button
                type="button"
                title={tableSchemeEditorLabel}
                aria-current={resolvedActiveView === "table_schemes" ? "page" : undefined}
                onClick={() => setActiveView("table_schemes")}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-[1rem] px-3 py-2.5 text-left text-sm transition-colors cursor-pointer",
                  resolvedActiveView === "table_schemes"
                    ? "bg-gold-soft/70 text-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                )}
              >
                <Table2 className="h-4 w-4 shrink-0" />
                {tableSchemeEditorLabel}
              </button>
              <button
                type="button"
                title={visibilityConfigLabel}
                aria-current={resolvedActiveView === "visibility" ? "page" : undefined}
                onClick={() => setActiveView("visibility")}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-[1rem] px-3 py-2.5 text-left text-sm transition-colors cursor-pointer",
                  resolvedActiveView === "visibility"
                    ? "bg-gold-soft/70 text-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                )}
              >
                <Eye className="h-4 w-4 shrink-0" />
                {visibilityConfigLabel}
              </button>
              <button
                type="button"
                title={rebuildLabel}
                aria-current={resolvedActiveView === "rebuild" ? "page" : undefined}
                onClick={() => setActiveView("rebuild")}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-[1rem] px-3 py-2.5 text-left text-sm transition-colors cursor-pointer",
                  resolvedActiveView === "rebuild"
                    ? "bg-gold-soft/70 text-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                )}
              >
                <RefreshCw className="h-4 w-4 shrink-0" />
                {rebuildLabel}
              </button>
              <button
                type="button"
                title={recallConfigLabel}
                aria-current={resolvedActiveView === "recall_config" ? "page" : undefined}
                onClick={() => setActiveView("recall_config")}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-[1rem] px-3 py-2.5 text-left text-sm transition-colors cursor-pointer",
                  resolvedActiveView === "recall_config"
                    ? "bg-gold-soft/70 text-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                )}
              >
                <SlidersHorizontal className="h-4 w-4 shrink-0" />
                {recallConfigLabel}
              </button>
            </div>
          </nav>

          {/* Content area */}
          <div className="min-w-0 flex-1 overflow-y-auto bg-[linear-gradient(180deg,color-mix(in_oklab,var(--paper-strong)_86%,white),var(--paper)_68%)]">
            <div className="p-4 sm:p-5">
              {showTableSchemeStatus ? (
                <MemoryDrawerSchemeStatus
                  loading={tableSchemesLoading}
                  error={tableSchemesError}
                  onRetry={retryTableSchemes}
                />
              ) : null}
              {showAutoFillConfigStatus ? (
                <div className={showTableSchemeStatus ? "mt-4" : undefined}>
                  <MemoryDrawerAutoFillConfigStatus
                    loading={autoFillConfigLoading}
                    error={autoFillConfigError}
                    onRetry={retryAutoFillConfig}
                  />
                </div>
              ) : null}
              {!blocksDependentContent ? (
                <div className={showsDependencyStatus ? "mt-4" : undefined}>
                  {resolvedActiveView === "ai_fill" ? (
                    <TableFillPanel key={`${characterId}:ai_fill`} characterId={characterId} />
                  ) : resolvedActiveView === "schemes" ? (
                    <SchemeEditor />
                  ) : resolvedActiveView === "table_schemes" ? (
                    <TableSchemeEditor />
                  ) : resolvedActiveView === "vectors" ? (
                    <MemoryVectorViewer characterId={characterId} />
                  ) : resolvedActiveView === "audit" ? (
                    <MemoryAuditLog characterId={characterId} />
                  ) : resolvedActiveView === "visibility" ? (
                    <MemoryVisibilityConfig characterId={characterId} />
                  ) : resolvedActiveView === "rebuild" ? (
                    <MemoryRebuildPanel characterId={characterId} />
                  ) : resolvedActiveView === "recall_config" ? (
                    <MemoryRecallConfig characterId={characterId} />
                  ) : currentTable ? (
                    <MemoryTableEditor
                      key={`${characterId}:${resolvedActiveView}`}
                      tableName={resolvedActiveView}
                      characterId={characterId}
                      singleRow={currentTable.singleRow}
                      columns={currentTable.columns}
                    />
                  ) : null}
                </div>
              ) : null}
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

// ── Generic Form (for tables without a dedicated form) ───

// Typed DB column names matching MemoryRecordUpdate schema
const TYPED_FIELD_KEYS = new Set([
  "name", "relationship", "description", "recent_dynamics",
  "title", "status", "summary", "source_date", "event_date", "recent_life_track",
]);

function getRecordValue(record: MemoryFormProps["record"], key: string, typedField?: string): string {
  // 1) Check top-level typed field (direct key match)
  const topLevel = record?.[key as keyof NonNullable<typeof record>];
  if (topLevel !== null && topLevel !== undefined && topLevel !== "") return String(topLevel);
  // 2) Check mapped typed_field (e.g. deep_record -> summary)
  if (typedField && typedField !== key) {
    const mapped = record?.[typedField as keyof NonNullable<typeof record>];
    if (mapped !== null && mapped !== undefined && mapped !== "") return String(mapped);
  }
  // 3) Fall back to record.content
  const contentVal = (record?.content as Record<string, unknown> | null | undefined)?.[key];
  if (contentVal !== null && contentVal !== undefined && contentVal !== "") return String(contentVal);
  return "";
}

function buildGenericFormValues(
  columns: TableSchemeColumnDef[],
  record?: MemoryFormProps["record"],
): Record<string, string> {
  const init: Record<string, string> = {};
  for (const col of columns) {
    const rawValue = getRecordValue(record, col.key, col.typed_field);
    init[col.key] = normalizeColumnInputValue(rawValue, col);
  }
  return init;
}

function getGenericFormKey(
  columns: TableSchemeColumnDef[],
  record?: MemoryFormProps["record"],
  preserveDraft = false,
): string {
  const recordKey = record
    ? preserveDraft
      ? record.id
      : `${record.id}:${record.version}:${record.updated_at ?? ""}`
    : "new";
  const columnsKey = columns
    .map((column) => `${column.key}:${column.typed_field ?? ""}`)
    .join("|");
  return `${recordKey}:${columnsKey}`;
}

function GenericForm({
  columns,
  record,
  onSave,
  onCancel,
  saving,
}: {
  columns: TableSchemeColumnDef[];
  record?: MemoryFormProps["record"];
  onSave: (data: Record<string, unknown>) => void;
  onCancel?: () => void;
  saving?: boolean;
}) {
  const tc = useTranslations("common");

  // Build initial values from record (top-level typed fields + content)
  const [values, setValues] = useState<Record<string, string>>(
    () => buildGenericFormValues(columns, record),
  );

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    // Store all values in content; known typed fields are mirrored to top-level.
    const content: Record<string, unknown> = {};
    const data: Record<string, unknown> = { content };
    for (const col of columns) {
      content[col.key] = coerceColumnContentValue(values[col.key] ?? "", col);
    }
    for (const col of columns) {
      const tf = col.typed_field ?? col.key;
      if (TYPED_FIELD_KEYS.has(tf)) {
        data[tf] = coerceTypedFieldValue(values[col.key] ?? "", col);
      }
    }
    onSave(data);
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      {columns.map((col) => (
        <div key={col.key} className="space-y-1.5">
          <Label className="text-sm font-medium">{col.name}</Label>
          <TypedFieldInput
            column={col}
            value={values[col.key] ?? ""}
            onChange={(next) => setValues((prev) => ({ ...prev, [col.key]: next }))}
            disabled={saving}
            ariaLabel={col.name}
          />
        </div>
      ))}
      <div className="flex items-center gap-2 pt-1">
        <Button type="submit" size="sm" disabled={saving} className="cursor-pointer">
          {saving ? tc("saving") : tc("save")}
        </Button>
        {onCancel && (
          <Button type="button" variant="ghost" size="sm" onClick={onCancel} disabled={saving} className="cursor-pointer">
            {tc("cancel")}
          </Button>
        )}
      </div>
    </form>
  );
}

// ── Table Editor ──────────────────────────────────────────

const PAGE_SIZE_OPTIONS = [20, 30, 50, 100] as const;

function MemoryTableEditor({
  tableName,
  characterId,
  singleRow,
  columns,
}: {
  tableName: string;
  characterId: string;
  singleRow: boolean;
  columns?: TableSchemeColumnDef[];
}) {
  const [pageSize, setPageSize] = useState(20);
  const [currentPage, setCurrentPage] = useState(0);

  const pagination = useMemo(
    () => singleRow ? undefined : { limit: pageSize, offset: currentPage * pageSize },
    [singleRow, pageSize, currentPage],
  );
  const {
    records,
    total,
    loading,
    error,
    hasLoaded,
    refresh,
    create,
    update,
    remove,
  } = useMemoryTable(tableName, characterId, undefined, pagination);
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const retryLabel = error
    ? `${t("retryMemoryLoad")}: ${error}`
    : t("retryMemoryLoad");
  const loadError = error ? (
    <div className="space-y-2">
      <MemoryInlineError
        title={t("memoryLoadFailed")}
        detail={error}
        className="rounded-xl"
      />
      <Button
        type="button"
        variant="outline"
        size="sm"
        aria-label={retryLabel}
        title={retryLabel}
        aria-busy={loading}
        disabled={loading}
        onClick={() => void refresh({ force: true })}
        className="gap-1.5"
      >
        <RefreshCw
          className={cn("size-3.5", loading && "animate-spin")}
          aria-hidden="true"
        />
        {loading ? t("retryingMemoryLoad") : t("retryMemoryLoad")}
      </Button>
    </div>
  ) : null;

  if (!hasLoaded && !error) {
    return (
      <div className="flex items-center justify-center py-12">
        <p className="text-sm text-muted-foreground">{tc("loading")}</p>
      </div>
    );
  }

  if (!hasLoaded && error) {
    return <div className="py-2">{loadError}</div>;
  }

  if (singleRow) {
    return (
      <div className="space-y-3">
        {loadError}
        <SingleRowEditor
          record={records[0] ?? null}
          tableName={tableName}
          columns={columns}
          onCreate={create}
          onUpdate={update}
        />
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {loadError}
      <MultiRowEditor
        records={records}
        total={total}
        tableName={tableName}
        columns={columns}
        onCreate={create}
        onUpdate={update}
        onRemove={remove}
        pageSize={pageSize}
        currentPage={currentPage}
        onPageChange={setCurrentPage}
        onPageSizeChange={(size) => {
          setPageSize(size);
          setCurrentPage(0);
        }}
      />
    </div>
  );
}

// ── Single-row Editor ─────────────────────────────────────

function SingleRowEditor({
  record,
  tableName,
  columns,
  onCreate,
  onUpdate,
}: {
  record: MemoryRecord | null;
  tableName: string;
  columns?: TableSchemeColumnDef[];
  onCreate: (data: Record<string, unknown>) => Promise<void>;
  onUpdate: (recordId: string, data: Record<string, unknown>) => Promise<void>;
}) {
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<MemoryDrawerActionErrorState | null>(null);
  const t = useTranslations("memory");

  const FormComponent = getFormComponent(tableName);

  async function handleSave(data: Record<string, unknown>) {
    setSaving(true);
    setSaveError(null);
    try {
      if (record) {
        await onUpdate(record.id, data);
      } else {
        await onCreate(data);
      }
    } catch (error) {
      const title = t("memorySaveFailed");
      setSaveError({
        title,
        detail: resolveMemoryDrawerActionError(error, title),
      });
    } finally {
      setSaving(false);
    }
  }

  // No dedicated form and no columns => nothing to render
  if (!FormComponent && !columns?.length) return null;

  return (
    <div className="space-y-3">
      {record && (
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Badge variant="outline" className="text-[10px] px-1.5 py-0">
            v{record.version}
          </Badge>
          {record.updated_at && (
            <span>{new Date(record.updated_at).toLocaleString()}</span>
          )}
        </div>
      )}
      {columns?.length ? (
        <GenericForm
          key={getGenericFormKey(columns, record)}
          columns={columns}
          record={record}
          onSave={handleSave}
          saving={saving}
        />
      ) : (
        FormComponent && <FormComponent record={record} onSave={handleSave} saving={saving} />
      )}
      {saveError ? (
        <MemoryInlineError
          title={saveError.title}
          detail={saveError.detail}
          className="rounded-xl"
        />
      ) : null}
    </div>
  );
}

// ── Multi-row Editor ──────────────────────────────────────

function MultiRowEditor({
  records,
  total,
  tableName,
  columns,
  onCreate,
  onUpdate,
  onRemove,
  pageSize,
  currentPage,
  onPageChange,
  onPageSizeChange,
}: {
  records: MemoryRecord[];
  total: number;
  tableName: string;
  columns?: TableSchemeColumnDef[];
  onCreate: (data: Record<string, unknown>) => Promise<void>;
  onUpdate: (recordId: string, data: Record<string, unknown>) => Promise<void>;
  onRemove: (recordId: string) => Promise<void>;
  pageSize: number;
  currentPage: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: number) => void;
}) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [savingIds, setSavingIds] = useState<ReadonlySet<string>>(() => new Set());
  const savingIdsRef = useRef<ReadonlySet<string>>(new Set());
  const [savingCreate, setSavingCreate] = useState(false);
  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<MemoryDrawerActionErrorState | null>(null);
  const [createError, setCreateError] = useState<MemoryDrawerActionErrorState | null>(null);
  const [recordSaveErrors, setRecordSaveErrors] = useState<
    ReadonlyMap<string, MemoryDrawerActionErrorState>
  >(() => new Map());
  const t = useTranslations("memory");
  const tc = useTranslations("common");

  const FormComponent = getFormComponent(tableName);

  // Need either a dedicated form or columns for the generic form
  if (!FormComponent && !columns?.length) return null;

  function beginRecordSave(recordId: string): boolean {
    if (savingIdsRef.current.has(recordId)) return false;
    const nextSavingIds = new Set(savingIdsRef.current);
    nextSavingIds.add(recordId);
    savingIdsRef.current = nextSavingIds;
    setSavingIds(nextSavingIds);
    return true;
  }

  function finishRecordSave(recordId: string) {
    if (!savingIdsRef.current.has(recordId)) return;
    const nextSavingIds = new Set(savingIdsRef.current);
    nextSavingIds.delete(recordId);
    savingIdsRef.current = nextSavingIds;
    setSavingIds(nextSavingIds);
  }

  function clearRecordSaveError(recordId: string) {
    setRecordSaveErrors((current) => {
      if (!current.has(recordId)) return current;
      const nextErrors = new Map(current);
      nextErrors.delete(recordId);
      return nextErrors;
    });
  }

  function exposeRecordSaveError(recordId: string, error: MemoryDrawerActionErrorState) {
    setRecordSaveErrors((current) => {
      const nextErrors = new Map(current);
      nextErrors.set(recordId, error);
      return nextErrors;
    });
  }

  async function handleUpdate(recordId: string, data: Record<string, unknown>) {
    if (!beginRecordSave(recordId)) return;
    clearRecordSaveError(recordId);
    try {
      await onUpdate(recordId, data);
      setEditingId((current) => current === recordId ? null : current);
    } catch (error) {
      const record = records.find((candidate) => candidate.id === recordId);
      const title = record
        ? t("memorySaveFailedFor", {
            name: getMemoryRecordDisplayName(record, tableName, t),
          })
        : t("memorySaveFailed");
      exposeRecordSaveError(recordId, {
        title,
        detail: resolveMemoryDrawerActionError(error, title),
      });
    } finally {
      finishRecordSave(recordId);
    }
  }

  async function handleCreate(data: Record<string, unknown>) {
    setSavingCreate(true);
    setCreateError(null);
    try {
      await onCreate(data);
      setCreating(false);
    } catch (error) {
      const title = t("memorySaveFailed");
      setCreateError({
        title,
        detail: resolveMemoryDrawerActionError(error, title),
      });
    } finally {
      setSavingCreate(false);
    }
  }

  async function handleStatusChange(recordId: string, status: string) {
    if (!beginRecordSave(recordId)) return;
    clearRecordSaveError(recordId);
    try {
      await onUpdate(recordId, { status });
    } catch (error) {
      const title = t("memoryStatusUpdateFailed");
      exposeRecordSaveError(recordId, {
        title,
        detail: resolveMemoryDrawerActionError(error, title),
      });
    } finally {
      finishRecordSave(recordId);
    }
  }

  async function handleConfirmDelete() {
    if (!pendingDeleteId || deletingId) return;
    const targetId = pendingDeleteId;
    setDeletingId(targetId);
    setDeleteError(null);
    try {
      await onRemove(targetId);
      if (records.length === 1 && currentPage > 0) {
        onPageChange(currentPage - 1);
      }
      if (editingId === targetId) setEditingId(null);
      setPendingDeleteId(null);
    } catch (error) {
      const title = t("memoryDeleteFailed");
      setDeleteError({
        title,
        detail: resolveMemoryDrawerActionError(error, title),
      });
    } finally {
      setDeletingId(null);
    }
  }

  const renderForm = (props: MemoryFormProps) => {
    if (columns?.length) {
      return (
        <GenericForm
          key={getGenericFormKey(columns, props.record, true)}
          columns={columns}
          record={props.record}
          onSave={props.onSave}
          onCancel={props.onCancel}
          saving={props.saving}
        />
      );
    }
    if (FormComponent) return <FormComponent {...props} />;
    return null;
  };
  const pendingDeleteRecord = records.find((record) => record.id === pendingDeleteId);
  const pendingDeleteRecordName = pendingDeleteRecord
    ? getMemoryRecordDisplayName(pendingDeleteRecord, tableName, t)
    : t("memoryRecordFallback");

  return (
    <>
      <div className="space-y-2">
        {records.length === 0 && !creating && (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <p className="text-sm text-muted-foreground mb-3">{t("noRecords")}</p>
            <Button
              variant="outline"
              size="sm"
              className="gap-1.5 cursor-pointer"
              onClick={() => {
                setCreateError(null);
                setEditingId(null);
                setCreating(true);
              }}
            >
              <Plus className="h-3.5 w-3.5" />
              {t("addRecord")}
            </Button>
          </div>
        )}

        {records.map((record) => {
          const isEditing = editingId === record.id;
          const recordName = getMemoryRecordDisplayName(record, tableName, t);
          const editRecordLabel = t("editMemoryRecordFor", { name: recordName });
          const deleteRecordLabel = t("deleteMemoryRecordFor", { name: recordName });
          const editorPanelId = `memory-drawer-record-${record.id}-panel`;
          const isSavingRecord = savingIds.has(record.id);
          const recordSaveError = recordSaveErrors.get(record.id) ?? null;

          return (
            <div
              key={record.id}
              className={cn(
                "paper-note rounded-xl transition-colors",
                isEditing && "ring-1 ring-ring/40"
              )}
            >
              <div className="flex items-center gap-2 rounded-xl p-3 transition-colors hover:bg-gold-soft/35">
                <button
                  type="button"
                  className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 rounded-lg text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                  onClick={() => {
                    clearRecordSaveError(record.id);
                    setEditingId(isEditing ? null : record.id);
                  }}
                  disabled={isSavingRecord || deletingId === record.id}
                  aria-busy={isSavingRecord}
                  aria-expanded={isEditing}
                  aria-controls={editorPanelId}
                  aria-label={editRecordLabel}
                  title={editRecordLabel}
                >
                  {isEditing ? (
                    <ChevronDown className="h-4 w-4 shrink-0 text-muted-foreground" />
                  ) : (
                    <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
                  )}
                  <div className="min-w-0 flex-1">
                    <RecordCardSummary record={record} tableName={tableName} />
                  </div>
                </button>
                {tableName === "tasks" && record.status && (
                  <StatusBadge
                    status={record.status}
                    saving={isSavingRecord}
                    onStatusChange={(newStatus) => void handleStatusChange(record.id, newStatus)}
                  />
                )}
                <Badge variant="outline" className="text-[10px] px-1.5 py-0 shrink-0">
                  v{record.version}
                </Badge>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 shrink-0 text-muted-foreground hover:text-destructive cursor-pointer"
                  aria-label={deleteRecordLabel}
                  title={deleteRecordLabel}
                  disabled={deletingId !== null || isSavingRecord}
                  onClick={() => {
                    clearRecordSaveError(record.id);
                    setDeleteError(null);
                    setPendingDeleteId(record.id);
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>

              {recordSaveError ? (
                <MemoryInlineError
                  title={recordSaveError.title}
                  detail={recordSaveError.detail}
                  className="mx-3 mb-3 rounded-xl"
                />
              ) : null}

              {isEditing && (
                <div id={editorPanelId} className="px-3 pb-3 pt-1">
                  {renderForm({
                    record,
                    onSave: (data) => handleUpdate(record.id, data),
                    onCancel: () => setEditingId(null),
                    saving: isSavingRecord,
                  })}
                </div>
              )}
            </div>
            );
          })}

        {creating ? (
          <div className="paper-note rounded-xl p-3">
            <p className="text-xs font-medium text-muted-foreground mb-3">{t("newRecordTitle")}</p>
            {createError ? (
              <MemoryInlineError
                title={createError.title}
                detail={createError.detail}
                className="mb-3 rounded-xl"
              />
            ) : null}
            {renderForm({
              onSave: handleCreate,
              onCancel: () => setCreating(false),
              saving: savingCreate,
            })}
          </div>
        ) : records.length > 0 ? (
          <Button
            variant="outline"
            size="sm"
            className="w-full gap-1.5 cursor-pointer"
            onClick={() => {
              setCreateError(null);
              setEditingId(null);
              setCreating(true);
            }}
          >
            <Plus className="h-3.5 w-3.5" />
            {t("addRecord")}
          </Button>
        ) : null}
      </div>

      {/* Pagination */}
      {total > 0 && (
        <PaginationBar
          total={total}
          pageSize={pageSize}
          currentPage={currentPage}
          onPageChange={onPageChange}
          onPageSizeChange={onPageSizeChange}
        />
      )}

      {/* Delete confirmation */}
      <AlertDialog
        open={!!pendingDeleteId}
        onOpenChange={(open) => {
          if (deletingId) return;
          if (!open) {
            setPendingDeleteId(null);
            setDeleteError(null);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("deleteConfirmFor", { name: pendingDeleteRecordName })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteError ? (
            <MemoryInlineError
              title={deleteError.title}
              detail={deleteError.detail}
              className="rounded-xl"
            />
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel className="cursor-pointer" disabled={deletingId !== null}>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleConfirmDelete();
              }}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90 cursor-pointer"
              disabled={deletingId !== null}
              aria-busy={deletingId !== null}
            >
              {tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}

// ── Record Summary ────────────────────────────────────────

function truncateMemorySummary(summary: string) {
  return summary.length > 60 ? `${summary.slice(0, 60)}...` : summary;
}

function getMemoryRecordDisplayName(
  record: MemoryRecord,
  tableName: string,
  t: ReturnType<typeof useTranslations>,
) {
  switch (tableName) {
    case "characters":
      return record.name || t("memoryRecordFallback");
    case "tasks":
      return record.title || t("memoryRecordFallback");
    case "chat_summaries":
      return record.summary ? truncateMemorySummary(record.summary) : t("memoryRecordFallback");
    case "events":
      return record.title || t("memoryRecordFallback");
    default:
      return record.name || record.title || record.summary || `#${record.id.slice(0, 8)}`;
  }
}

function RecordCardSummary({
  record,
  tableName,
}: {
  record: MemoryRecord;
  tableName: string;
}) {
  const t = useTranslations("memory");

  switch (tableName) {
    case "characters":
      return (
        <div className="flex items-center gap-2 text-sm">
          <span className="font-medium truncate">{getMemoryRecordDisplayName(record, tableName, t)}</span>
          {record.relationship && (
            <span className="text-xs text-muted-foreground truncate">
              {record.relationship}
            </span>
          )}
        </div>
      );

    case "tasks":
      return (
        <div className="flex items-center gap-2 text-sm">
          <span className="font-medium truncate">{getMemoryRecordDisplayName(record, tableName, t)}</span>
        </div>
      );

    case "chat_summaries":
      return (
        <p className="text-sm truncate">
          {getMemoryRecordDisplayName(record, tableName, t)}
        </p>
      );

    case "events":
      return (
        <div className="flex items-center gap-2 text-sm">
          <span className="font-medium truncate">{getMemoryRecordDisplayName(record, tableName, t)}</span>
          {record.event_date && (
            <span className="text-[10px] text-muted-foreground shrink-0">
              {new Date(record.event_date).toLocaleDateString()}
            </span>
          )}
        </div>
      );

    default:
      // Generic: try common fields, then fallback to record id
      return (
        <span className="text-sm truncate">
          {getMemoryRecordDisplayName(record, tableName, t)}
        </span>
      );
  }
}

// ── Status Badge ──────────────────────────────────────────

const STATUS_OPTIONS = ["pending", "in_progress", "done"] as const;

function StatusBadge({
  status,
  saving = false,
  onStatusChange,
}: {
  status: string;
  saving?: boolean;
  onStatusChange?: (status: string) => void;
}) {
  const t = useTranslations("memory");

  const labelMap: Record<string, string> = {
    pending: t("statusPending"),
    in_progress: t("statusInProgress"),
    done: t("statusDone"),
  };

  const variantMap: Record<string, "default" | "secondary" | "outline"> = {
    pending: "outline",
    in_progress: "secondary",
    done: "default",
  };
  const currentStatusLabel = labelMap[status] ?? status;
  const changeStatusLabel = `${t("changeStatus")}: ${currentStatusLabel}`;
  const statusButtonLabel = saving ? t("memoryStatusUpdating") : changeStatusLabel;

  if (!onStatusChange) {
    return (
      <Badge variant={variantMap[status] ?? "outline"} className="text-[10px] px-1.5 py-0">
        {currentStatusLabel}
      </Badge>
    );
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label={statusButtonLabel}
          title={statusButtonLabel}
          aria-busy={saving}
          disabled={saving}
          className="inline-flex rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
        >
          <Badge
            variant={variantMap[status] ?? "outline"}
            className="text-[10px] px-1.5 py-0 cursor-pointer hover:opacity-80"
          >
            {currentStatusLabel}
          </Badge>
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start">
        {STATUS_OPTIONS.map((opt) => (
          <DropdownMenuItem
            key={opt}
            disabled={saving || status === opt}
            onSelect={() => onStatusChange(opt)}
          >
            <Badge variant={variantMap[opt] ?? "outline"} className="text-[10px] px-1.5 py-0">
              {labelMap[opt] ?? opt}
            </Badge>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

// ── Pagination Bar ────────────────────────────────────────

function PaginationBar({
  total,
  pageSize,
  currentPage,
  onPageChange,
  onPageSizeChange,
}: {
  total: number;
  pageSize: number;
  currentPage: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: number) => void;
}) {
  const t = useTranslations("memory");
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-paper-muted/60 px-4 py-3">
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <span className="shrink-0">{t("totalRecords", { count: total })}</span>
        <Select
          value={String(pageSize)}
          onValueChange={(v) => onPageSizeChange(Number(v))}
        >
          <SelectTrigger className="h-7 w-14 text-xs px-2" aria-label={t("perPage")}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {PAGE_SIZE_OPTIONS.map((size) => (
              <SelectItem key={size} value={String(size)}>
                {size}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <span className="shrink-0">{t("perPage")}</span>
      </div>
      {totalPages > 1 && (
        <div className="flex items-center gap-1">
          <Button
            variant="outline"
            size="icon"
            className="h-7 w-7 cursor-pointer"
            aria-label={t("previousPage")}
            title={t("previousPage")}
            disabled={currentPage <= 0}
            onClick={() => onPageChange(currentPage - 1)}
          >
            <ChevronLeft className="h-3.5 w-3.5" />
          </Button>
          <span className="text-xs text-muted-foreground px-1.5">
            {currentPage + 1} / {totalPages}
          </span>
          <Button
            variant="outline"
            size="icon"
            className="h-7 w-7 cursor-pointer"
            aria-label={t("nextPage")}
            title={t("nextPage")}
            disabled={currentPage >= totalPages - 1}
            onClick={() => onPageChange(currentPage + 1)}
          >
            <ChevronRight className="h-3.5 w-3.5" />
          </Button>
        </div>
      )}
    </div>
  );
}
