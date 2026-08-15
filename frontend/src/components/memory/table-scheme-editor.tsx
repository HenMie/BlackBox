"use client";

import { useState, useEffect } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import {
  ArrowLeft,
  Plus,
  Copy,
  Trash2,
  Lock,
  Loader2,
  ChevronDown,
  ChevronRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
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
import {
  useTableSchemes,
  createTableScheme,
  updateTableScheme,
  deleteTableScheme,
  duplicateTableScheme,
  type TableScheme,
  type TableSchemeTableDef,
  type TableSchemeColumnDef,
  type TableSchemeColumnUIType,
  type TableSchemeRuleDef,
} from "@/hooks/use-table-scheme";
import { MemoryInlineError } from "./memory-inline-error";

const UI_TYPE_OPTIONS: Array<{ value: TableSchemeColumnUIType; labelKey: string }> = [
  { value: "text", labelKey: "tsUiTypeText" },
  { value: "textarea", labelKey: "tsUiTypeTextarea" },
  { value: "date", labelKey: "tsUiTypeDate" },
  { value: "time", labelKey: "tsUiTypeTime" },
  { value: "datetime", labelKey: "tsUiTypeDatetime" },
  { value: "select", labelKey: "tsUiTypeSelect" },
  { value: "number", labelKey: "tsUiTypeNumber" },
  { value: "boolean", labelKey: "tsUiTypeBoolean" },
];

function resolveTableSchemeEditorErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

function resolveDisplayName(value: string | null | undefined, fallback: string) {
  const trimmed = value?.trim();
  return trimmed ? trimmed : fallback;
}

/* ── Main Component ─────────────────────────────────────── */

export function TableSchemeEditor() {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const { schemes, loading, error, refresh } = useTableSchemes();
  const [editingSchemeId, setEditingSchemeId] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [newSchemeName, setNewSchemeName] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");

  const editingScheme = editingSchemeId
    ? schemes.find((s) => s.id === editingSchemeId) ?? null
    : null;

  if (editingScheme) {
    return (
      <TableSchemeDetail
        scheme={editingScheme}
        onBack={() => setEditingSchemeId(null)}
        onRefresh={refresh}
      />
    );
  }

  function handleCreateOpenChange(nextOpen: boolean) {
    if (creating) return;
    setCreateOpen(nextOpen);
    setCreateError("");
    if (!nextOpen) {
      setNewSchemeName("");
    }
  }

  async function handleCreate() {
    const name = newSchemeName.trim();
    if (!name || creating) return;

    setCreating(true);
    setCreateError("");
    try {
      const createdScheme = await createTableScheme({ name });
      await refresh({ force: true });
      setEditingSchemeId(createdScheme.id);
      setCreateOpen(false);
      setNewSchemeName("");
    } catch (error) {
      setCreateError(resolveTableSchemeEditorErrorMessage(error, tc("createFailed")));
    } finally {
      setCreating(false);
    }
  }

  return (
    <>
      <TableSchemeList
        schemes={schemes}
        loading={loading}
        error={error}
        onCreate={() => handleCreateOpenChange(true)}
        onEdit={(id) => setEditingSchemeId(id)}
        onRefresh={refresh}
      />
      {createOpen ? (
        <Dialog open={createOpen} onOpenChange={handleCreateOpenChange}>
          <DialogContent showCloseButton={!creating}>
            <DialogHeader>
              <DialogTitle>{t("tsCreateScheme")}</DialogTitle>
              <DialogDescription className="sr-only">
                {t("tsCreateSchemeDesc")}
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-3 py-2">
              {createError ? (
                <MemoryInlineError title={tc("createFailed")} detail={createError} />
              ) : null}
              <div className="space-y-1.5">
                <Label htmlFor="table-scheme-create-name">{tc("name")}</Label>
                <Input
                  id="table-scheme-create-name"
                  value={newSchemeName}
                  onChange={(event) => setNewSchemeName(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      void handleCreate();
                    }
                  }}
                  placeholder={t("tsNewSchemeName")}
                  maxLength={100}
                  disabled={creating}
                  autoFocus
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => handleCreateOpenChange(false)}
                disabled={creating}
              >
                {tc("cancel")}
              </Button>
              <Button
                type="button"
                onClick={() => void handleCreate()}
                disabled={creating || !newSchemeName.trim()}
                aria-busy={creating}
              >
                {creating ? tc("creating") : tc("create")}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      ) : null}
    </>
  );
}

/* ── List View ──────────────────────────────────────────── */

function TableSchemeList({
  schemes,
  loading,
  error,
  onCreate,
  onEdit,
  onRefresh,
}: {
  schemes: TableScheme[];
  loading: boolean;
  error: string | null;
  onCreate: () => void;
  onEdit: (id: string) => void;
  onRefresh: () => void;
}) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState("");
  const [deleting, setDeleting] = useState(false);
  const pendingDeleteScheme = pendingDeleteId
    ? schemes.find((scheme) => scheme.id === pendingDeleteId) ?? null
    : null;
  const pendingDeleteSchemeName = resolveDisplayName(
    pendingDeleteScheme?.name,
    t("tsUnnamed"),
  );

  async function handleDuplicate(id: string) {
    try {
      await duplicateTableScheme(id);
      onRefresh();
    } catch (error) {
      toast.error(resolveTableSchemeEditorErrorMessage(error, tc("createFailed")));
    }
  }

  async function handleConfirmDelete() {
    if (!pendingDeleteId || deleting) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await deleteTableScheme(pendingDeleteId);
      onRefresh();
      setPendingDeleteId(null);
    } catch (error) {
      setDeleteError(resolveTableSchemeEditorErrorMessage(error, tc("saveFailed")));
    } finally {
      setDeleting(false);
    }
  }

  if (loading && schemes.length === 0) {
    return (
      <div
        role="status"
        aria-live="polite"
        aria-busy="true"
        aria-atomic="true"
        className="flex flex-col items-center justify-center gap-2 py-12"
      >
        <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" aria-hidden="true" />
        <p className="text-xs text-muted-foreground">{tc("loading")}</p>
      </div>
    );
  }

  if (error && schemes.length === 0) {
    return (
      <div className="flex flex-col items-center gap-3 py-8 text-center">
        <MemoryInlineError
          title={t("tsLoadFailed")}
          detail={error}
          className="bg-destructive/10"
        />
        <Button variant="outline" size="sm" onClick={onRefresh} className="cursor-pointer">
          {t("retryLoad")}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {error ? (
        <div className="space-y-2">
          <MemoryInlineError
            title={t("tsLoadFailed")}
            detail={error}
            className="bg-destructive/10"
          />
          <Button variant="outline" size="sm" onClick={onRefresh} className="mt-1 h-8 cursor-pointer rounded-lg bg-background/80 text-xs">
            {t("retryLoad")}
          </Button>
        </div>
      ) : null}
      {loading ? (
        <p
          role="status"
          aria-live="polite"
          aria-busy="true"
          aria-atomic="true"
          className="text-xs text-muted-foreground"
        >
          {tc("loading")}
        </p>
      ) : null}
      {schemes.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-8 text-center">
          <p className="text-sm text-muted-foreground mb-3">{t("tsNoSchemes")}</p>
        </div>
      ) : (
        <div className="space-y-2">
          {schemes.map((scheme) => {
            const tableCount = Object.keys(scheme.tables).length;
            const schemeName = resolveDisplayName(scheme.name, t("tsUnnamed"));
            const editSchemeLabel = t("tsEditSchemeFor", { name: schemeName });
            return (
              <div
                key={scheme.id}
                className="rounded-lg border transition-colors hover:bg-muted/50"
              >
                <div className="flex items-center gap-3 p-3">
                  <button
                    type="button"
                    className="min-w-0 flex-1 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                    onClick={() => onEdit(scheme.id)}
                    aria-label={editSchemeLabel}
                    title={editSchemeLabel}
                  >
                    <div className="flex items-center gap-2">
                      <span className="truncate text-sm font-medium">{schemeName}</span>
                      {scheme.is_system && (
                        <Badge variant="secondary" className="text-[10px] px-1.5 py-0 gap-1">
                          <Lock className="h-2.5 w-2.5" />
                          {t("defaultScheme")}
                        </Badge>
                      )}
                    </div>
                    {scheme.description && (
                      <p className="text-xs text-muted-foreground mt-0.5 truncate">
                        {scheme.description}
                      </p>
                    )}
                    <p className="text-xs text-muted-foreground mt-0.5">
                      {t("tsTableCount", { count: tableCount })}
                    </p>
                  </button>
                  <div className="flex items-center gap-1 shrink-0">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 text-muted-foreground hover:text-foreground cursor-pointer"
                      onClick={() => handleDuplicate(scheme.id)}
                      aria-label={t("duplicateSchemeFor", { name: schemeName })}
                      title={t("duplicateSchemeFor", { name: schemeName })}
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </Button>
                    {!scheme.is_system && (
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-7 w-7 text-muted-foreground hover:text-destructive cursor-pointer"
                        onClick={() => {
                          setDeleteError("");
                          setPendingDeleteId(scheme.id);
                        }}
                        aria-label={t("deleteSchemeFor", { name: schemeName })}
                        title={t("deleteSchemeFor", { name: schemeName })}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <Button
        type="button"
        variant="outline"
        size="sm"
        className="w-full gap-1.5"
        onClick={onCreate}
      >
        <Plus className="h-3.5 w-3.5" />
        {t("tsCreateScheme")}
      </Button>

      <AlertDialog
        open={!!pendingDeleteId}
        onOpenChange={(open) => {
          if (!open && !deleting) {
            setDeleteError("");
            setPendingDeleteId(null);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("tsDeleteConfirmFor", { name: pendingDeleteSchemeName })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteError ? (
            <MemoryInlineError
              title={tc("saveFailed")}
              detail={deleteError}
              className="bg-destructive/10"
            />
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel className="cursor-pointer" disabled={deleting}>
              {tc("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleConfirmDelete();
              }}
              disabled={deleting}
              aria-busy={deleting ? "true" : undefined}
              aria-live={deleting ? "polite" : undefined}
              aria-atomic={deleting ? "true" : undefined}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90 cursor-pointer"
            >
              {deleting ? tc("deleting") : tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

/* ── Detail View ────────────────────────────────────────── */

function TableSchemeDetail({
  scheme,
  onBack,
  onRefresh,
}: {
  scheme: TableScheme;
  onBack: () => void;
  onRefresh: () => void;
}) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const isSystem = scheme.is_system;

  const [name, setName] = useState(scheme.name);
  const [description, setDescription] = useState(scheme.description ?? "");
  const [tables, setTables] = useState<Record<string, TableSchemeTableDef>>(scheme.tables);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [expandedTableKey, setExpandedTableKey] = useState<string | null>(null);

  useEffect(() => {
    setName(scheme.name);
    setDescription(scheme.description ?? "");
    setTables(scheme.tables);
    setDirty(false);
  }, [scheme.id, scheme.name, scheme.description, scheme.tables]);

  async function handleSave() {
    setSaving(true);
    try {
      await updateTableScheme(scheme.id, { name, description, tables });
      setDirty(false);
      onRefresh();
      toast.success(tc("saved"));
    } catch (error) {
      toast.error(resolveTableSchemeEditorErrorMessage(error, tc("saveFailed")));
    } finally {
      setSaving(false);
    }
  }

  function handleTableUpdate(key: string, tableDef: TableSchemeTableDef) {
    setTables((prev) => ({ ...prev, [key]: tableDef }));
    setDirty(true);
  }

  function handleAddTable() {
    const newKey = `table_${Date.now()}`;
    setTables((prev) => ({
      ...prev,
      [newKey]: {
        display_name: t("tsNewTableName"),
        description: "",
        single_row: false,
        columns: [],
        rules: { init: "", insert: "", update: "", delete: "" },
        checks: "",
      },
    }));
    setExpandedTableKey(newKey);
    setDirty(true);
  }

  function handleRemoveTable(key: string) {
    setTables((prev) => {
      const next = { ...prev };
      delete next[key];
      return next;
    });
    if (expandedTableKey === key) setExpandedTableKey(null);
    setDirty(true);
  }

  const tableEntries = Object.entries(tables);

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center gap-2">
        <Button
          variant="ghost"
          size="icon"
          className="h-7 w-7 shrink-0 cursor-pointer"
          aria-label={t("backToList")}
          title={t("backToList")}
          onClick={onBack}
        >
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <h3 className="text-sm font-medium truncate">{t("tsEditScheme")}</h3>
        {isSystem && (
          <Badge variant="secondary" className="text-[10px] px-1.5 py-0 gap-1 shrink-0">
            <Lock className="h-2.5 w-2.5" />
            {t("defaultScheme")}
          </Badge>
        )}
      </div>

      {isSystem && (
        <p className="text-xs text-muted-foreground italic">{t("tsSystemReadonly")}</p>
      )}

      {/* Name */}
      <div className="space-y-1.5">
        <Label className="text-xs text-muted-foreground">{t("schemeName")}</Label>
        <Input
          aria-label={`${t("tsEditScheme")} - ${t("schemeName")}`}
          value={name}
          onChange={(e) => { setName(e.target.value); setDirty(true); }}
          className="h-8 text-sm"
          disabled={isSystem}
        />
      </div>

      {/* Description */}
      <div className="space-y-1.5">
        <Label className="text-xs text-muted-foreground">{t("description")}</Label>
        <Input
          aria-label={`${t("tsEditScheme")} - ${t("description")}`}
          value={description}
          onChange={(e) => { setDescription(e.target.value); setDirty(true); }}
          className="h-8 text-sm"
          disabled={isSystem}
        />
      </div>

      <Separator />

      {/* Tables list */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label className="text-xs text-muted-foreground">{t("tsTableDefinitions")}</Label>
          <span className="text-xs text-muted-foreground">
            {t("tsTableCount", { count: tableEntries.length })}
          </span>
        </div>

        {tableEntries.length === 0 ? (
          <p className="text-xs text-muted-foreground text-center py-4">{t("tsNoTables")}</p>
        ) : (
          <div className="space-y-1.5">
            {tableEntries.map(([key, tableDef]) => {
              const isExpanded = expandedTableKey === key;
              const tableLabel = resolveDisplayName(tableDef.display_name, key);
              const toggleTableLabel = t(isExpanded ? "tsCollapseTable" : "tsExpandTable", { name: tableLabel });
              const tablePanelId = `table-scheme-table-${key}-panel`;
              return (
                <div key={key} className="rounded-lg border transition-all">
                  <div className="flex items-center gap-2 p-2.5 transition-colors hover:bg-muted/50">
                    <button
                      type="button"
                      className="flex min-w-0 flex-1 items-center gap-2 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                      onClick={() => setExpandedTableKey(isExpanded ? null : key)}
                      aria-expanded={isExpanded}
                      aria-controls={tablePanelId}
                      aria-label={toggleTableLabel}
                      title={toggleTableLabel}
                    >
                      {isExpanded ? (
                        <ChevronDown className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
                      ) : (
                        <ChevronRight className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
                      )}
                      <span className="text-sm font-medium truncate flex-1">
                        {tableLabel}
                      </span>
                      <Badge variant="outline" className="text-[10px] px-1.5 py-0 shrink-0">
                        {tableDef.columns.length} {t("tsColumns")}
                      </Badge>
                      {tableDef.single_row && (
                        <Badge variant="secondary" className="text-[10px] px-1.5 py-0 shrink-0">
                          {t("tsSingleRow")}
                        </Badge>
                      )}
                    </button>
                    {!isSystem && (
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-6 w-6 text-muted-foreground hover:text-destructive shrink-0 cursor-pointer"
                        aria-label={t("tsRemoveTable", { name: tableLabel })}
                        title={t("tsRemoveTable", { name: tableLabel })}
                        onClick={() => handleRemoveTable(key)}
                      >
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    )}
                  </div>

                  {isExpanded && (
                    <div id={tablePanelId} className="border-t p-3">
                      <TableDefEditor
                        tableKey={key}
                        tableDef={tableDef}
                        onUpdate={(updated) => handleTableUpdate(key, updated)}
                        readOnly={isSystem}
                      />
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {!isSystem && (
          <Button
            variant="outline"
            size="sm"
            className="w-full gap-1.5 cursor-pointer"
            onClick={handleAddTable}
          >
            <Plus className="h-3.5 w-3.5" />
            {t("tsAddTable")}
          </Button>
        )}
      </div>

      {/* Save button */}
      {dirty && !isSystem && (
        <Button
          onClick={handleSave}
          disabled={saving || !name.trim()}
          aria-busy={saving ? "true" : undefined}
          aria-live={saving ? "polite" : undefined}
          aria-atomic={saving ? "true" : undefined}
          className="w-full gap-1.5 cursor-pointer"
          size="sm"
        >
          {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          {saving ? tc("saving") : tc("save")}
        </Button>
      )}
    </div>
  );
}

/* ── Table Definition Editor ───────────────────────────── */

function TableDefEditor({
  tableKey,
  tableDef,
  onUpdate,
  readOnly = false,
}: {
  tableKey: string;
  tableDef: TableSchemeTableDef;
  onUpdate: (updated: TableSchemeTableDef) => void;
  readOnly?: boolean;
}) {
  const t = useTranslations("memory");
  const [expandedColIdx, setExpandedColIdx] = useState<number | null>(null);
  const tableLabel = tableDef.display_name || tableKey;

  function update(partial: Partial<TableSchemeTableDef>) {
    onUpdate({ ...tableDef, ...partial });
  }

  function updateColumn(idx: number, col: TableSchemeColumnDef) {
    const cols = [...tableDef.columns];
    cols[idx] = col;
    update({ columns: cols });
  }

  function addColumn() {
    const cols = [...tableDef.columns, {
      key: `col_${tableDef.columns.length}`,
      name: "",
      description: "",
      examples: [],
      ui_type: "text" as TableSchemeColumnUIType,
      ui_options: [],
      ui_placeholder: "",
    }];
    update({ columns: cols });
    setExpandedColIdx(cols.length - 1);
  }

  function removeColumn(idx: number) {
    const cols = tableDef.columns.filter((_, i) => i !== idx);
    update({ columns: cols });
    if (expandedColIdx === idx) setExpandedColIdx(null);
  }

  function updateRules(partial: Partial<TableSchemeRuleDef>) {
    update({ rules: { ...tableDef.rules, ...partial } });
  }

  function parseUiOptions(value: string): string[] {
    const parts = value.split(/\r?\n|,|，|、/g).map((item) => item.trim()).filter(Boolean);
    return Array.from(new Set(parts));
  }

  return (
    <div className="space-y-4">
      {/* Table meta */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="space-y-1">
          <Label className="text-xs text-muted-foreground">{t("tsDisplayName")}</Label>
          <Input
            aria-label={`${tableLabel} - ${t("tsDisplayName")}`}
            value={tableDef.display_name}
            onChange={(e) => update({ display_name: e.target.value })}
            className="h-8 text-sm"
            disabled={readOnly}
          />
        </div>
        <div className="flex items-end gap-3">
          <label className="flex items-center gap-2 text-xs text-muted-foreground cursor-pointer">
            <input
              aria-label={`${tableLabel} - ${t("tsSingleRow")}`}
              type="checkbox"
              checked={tableDef.single_row}
              onChange={(e) => update({ single_row: e.target.checked })}
              disabled={readOnly}
              className="accent-primary"
            />
            {t("tsSingleRow")}
          </label>
        </div>
      </div>

      <div className="space-y-1">
        <Label className="text-xs text-muted-foreground">{t("description")}</Label>
        <Textarea
          aria-label={`${tableLabel} - ${t("description")}`}
          value={tableDef.description}
          onChange={(e) => update({ description: e.target.value })}
          rows={2}
          className="text-sm resize-y min-h-[40px]"
          disabled={readOnly}
        />
      </div>

      <Separator />

      {/* Columns */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label className="text-xs text-muted-foreground">{t("tsColumns")}</Label>
          <span className="text-xs text-muted-foreground">{tableDef.columns.length}</span>
        </div>

        {tableDef.columns.map((col, idx) => {
          const isExpanded = expandedColIdx === idx;
          const columnLabel = col.name || col.key || t("tsUnnamed");
          const toggleColumnLabel = t(isExpanded ? "tsCollapseColumn" : "tsExpandColumn", { name: columnLabel });
          const columnPanelId = `table-scheme-column-${tableKey}-${idx}-panel`;
          return (
            <div key={idx} className="rounded-md border">
              <div className="flex items-center gap-2 p-2 transition-colors hover:bg-muted/30">
                <button
                  type="button"
                  className="flex min-w-0 flex-1 items-center gap-2 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                  onClick={() => setExpandedColIdx(isExpanded ? null : idx)}
                  aria-expanded={isExpanded}
                  aria-controls={columnPanelId}
                  aria-label={toggleColumnLabel}
                  title={toggleColumnLabel}
                >
                  {isExpanded ? (
                    <ChevronDown className="h-3 w-3 text-muted-foreground shrink-0" />
                  ) : (
                    <ChevronRight className="h-3 w-3 text-muted-foreground shrink-0" />
                  )}
                  <Badge variant="outline" className="text-[10px] px-1 py-0 shrink-0 font-mono">
                    {idx}
                  </Badge>
                  <span className="text-xs font-medium truncate flex-1">
                    {col.name || col.key || `(${t("tsUnnamed")})`}
                  </span>
                </button>
                {!readOnly && (
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-5 w-5 text-muted-foreground hover:text-destructive shrink-0 cursor-pointer"
                    aria-label={t("tsRemoveColumn", { name: columnLabel })}
                    title={t("tsRemoveColumn", { name: columnLabel })}
                    onClick={() => removeColumn(idx)}
                  >
                    <Trash2 className="h-2.5 w-2.5" />
                  </Button>
                )}
              </div>

              {isExpanded && (
                <div id={columnPanelId} className="border-t p-2.5 space-y-2">
                  <div className="grid grid-cols-2 gap-2">
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">Key</Label>
                      <Input
                        aria-label={`${columnLabel} - Key`}
                        value={col.key}
                        onChange={(e) => updateColumn(idx, { ...col, key: e.target.value })}
                        className="h-7 text-xs"
                        disabled={readOnly}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">{t("name")}</Label>
                      <Input
                        aria-label={`${columnLabel} - ${t("name")}`}
                        value={col.name}
                        onChange={(e) => updateColumn(idx, { ...col, name: e.target.value })}
                        className="h-7 text-xs"
                        disabled={readOnly}
                      />
                    </div>
                  </div>
                  <div className="space-y-1">
                    <Label className="text-[10px] text-muted-foreground">{t("description")}</Label>
                    <Textarea
                      aria-label={`${columnLabel} - ${t("description")}`}
                      value={col.description}
                      onChange={(e) => updateColumn(idx, { ...col, description: e.target.value })}
                      rows={2}
                      className="text-xs resize-y min-h-[36px]"
                      disabled={readOnly}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-[10px] text-muted-foreground">{t("tsExamples")}</Label>
                    <Input
                      aria-label={`${columnLabel} - ${t("tsExamples")}`}
                      value={col.examples.join("、")}
                      onChange={(e) =>
                        updateColumn(idx, {
                          ...col,
                          examples: e.target.value ? e.target.value.split("、").map((s) => s.trim()) : [],
                        })
                      }
                      placeholder={t("tsExamplesPlaceholder")}
                      className="h-7 text-xs"
                      disabled={readOnly}
                    />
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">{t("tsUiType")}</Label>
                      <Select
                        value={col.ui_type ?? "text"}
                        onValueChange={(next) =>
                          updateColumn(idx, {
                            ...col,
                            ui_type: next as TableSchemeColumnUIType,
                          })
                        }
                        disabled={readOnly}
                      >
                        <SelectTrigger
                          className="h-7 text-xs w-full"
                          aria-label={`${t("tsUiType")} - ${columnLabel}`}
                        >
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {UI_TYPE_OPTIONS.map((option) => (
                            <SelectItem key={option.value} value={option.value} className="text-xs">
                              {t(option.labelKey)}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">{t("tsUiPlaceholder")}</Label>
                      <Input
                        aria-label={`${columnLabel} - ${t("tsUiPlaceholder")}`}
                        value={col.ui_placeholder ?? ""}
                        onChange={(e) => updateColumn(idx, { ...col, ui_placeholder: e.target.value })}
                        placeholder={t("tsUiPlaceholderHelp")}
                        className="h-7 text-xs"
                        disabled={readOnly}
                      />
                    </div>
                  </div>
                  {(col.ui_type ?? "text") === "select" && (
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">{t("tsUiOptions")}</Label>
                      <Textarea
                        aria-label={`${columnLabel} - ${t("tsUiOptions")}`}
                        value={(col.ui_options ?? []).join("、")}
                        onChange={(e) =>
                          updateColumn(idx, {
                            ...col,
                            ui_options: parseUiOptions(e.target.value),
                          })
                        }
                        placeholder={t("tsUiOptionsPlaceholder")}
                        rows={2}
                        className="text-xs resize-y min-h-[36px]"
                        disabled={readOnly}
                      />
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}

        {!readOnly && (
          <Button
            variant="outline"
            size="sm"
            className="w-full gap-1 text-xs cursor-pointer"
            onClick={addColumn}
          >
            <Plus className="h-3 w-3" />
            {t("tsAddColumn")}
          </Button>
        )}
      </div>

      <Separator />

      {/* Rules */}
      <div className="space-y-2">
        <Label className="text-xs text-muted-foreground">{t("tsRules")}</Label>
        {(["init", "insert", "update", "delete"] as const).map((ruleKey) => (
          <div key={ruleKey} className="space-y-1">
            <Label className="text-[10px] text-muted-foreground capitalize">
              {t(`tsRule_${ruleKey}`)}
            </Label>
            <Textarea
              aria-label={`${tableLabel} - ${t(`tsRule_${ruleKey}`)}`}
              value={tableDef.rules[ruleKey]}
              onChange={(e) => updateRules({ [ruleKey]: e.target.value })}
              rows={2}
              className="text-xs resize-y min-h-[36px]"
              disabled={readOnly}
            />
          </div>
        ))}
      </div>

      {/* Checks */}
      {(tableDef.checks || !readOnly) && (
        <div className="space-y-1">
          <Label className="text-xs text-muted-foreground">{t("tsChecks")}</Label>
          <Textarea
            aria-label={`${tableLabel} - ${t("tsChecks")}`}
            value={tableDef.checks}
            onChange={(e) => update({ checks: e.target.value })}
            rows={2}
            className="text-xs resize-y min-h-[36px]"
            disabled={readOnly}
          />
        </div>
      )}
    </div>
  );
}
