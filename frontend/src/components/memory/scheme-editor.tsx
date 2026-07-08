"use client";

import { useState, useEffect, useCallback } from "react";
import { useLocale, useTranslations } from "next-intl";
import { toast } from "sonner";
import {
  ArrowLeft,
  Plus,
  Copy,
  Trash2,
  Lock,
  Loader2,
  GripVertical,
  ChevronDown,
  ChevronRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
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
import { cn } from "@/lib/utils";
import {
  useTableFillSchemes,
  createTableFillScheme,
  updateTableFillScheme,
  deleteTableFillScheme,
  duplicateTableFillScheme,
  createSchemeBlock,
  updateSchemeBlock,
  deleteSchemeBlock,
  reorderSchemeBlocks,
  type TableFillScheme,
  type TableFillSchemeBlock,
} from "@/hooks/use-table-fill";
import { MemoryInlineError } from "./memory-inline-error";

function resolveSchemeEditorErrorMessage(error: unknown, fallback: string) {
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

export function SchemeEditor() {
  const locale = useLocale();
  const { schemes, loading, error, refresh } = useTableFillSchemes(locale);
  const [editingSchemeId, setEditingSchemeId] = useState<string | null>(null);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const editingScheme = editingSchemeId
    ? schemes.find((s) => s.id === editingSchemeId) ?? null
    : null;

  if (editingScheme) {
    return (
      <SchemeDetail
        scheme={editingScheme}
        onBack={() => setEditingSchemeId(null)}
        onRefresh={refresh}
      />
    );
  }

  return (
    <SchemeList
      schemes={schemes}
      loading={loading}
      error={error}
      onEdit={(id) => setEditingSchemeId(id)}
      onRefresh={refresh}
    />
  );
}

/* ── List View ──────────────────────────────────────────── */

function SchemeList({
  schemes,
  loading,
  error,
  onEdit,
  onRefresh,
}: {
  schemes: TableFillScheme[];
  loading: boolean;
  error: string | null;
  onEdit: (id: string) => void;
  onRefresh: () => void;
}) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const [creating, setCreating] = useState(false);
  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState("");
  const [deleting, setDeleting] = useState(false);
  const pendingDeleteScheme = pendingDeleteId
    ? schemes.find((scheme) => scheme.id === pendingDeleteId) ?? null
    : null;
  const pendingDeleteSchemeName = resolveDisplayName(
    pendingDeleteScheme?.name,
    tc("untitled"),
  );

  async function handleCreate() {
    setCreating(true);
    try {
      const scheme = await createTableFillScheme({
        name: t("schemeNamePlaceholder"),
      });
      onRefresh();
      onEdit(scheme.id);
    } catch (error) {
      toast.error(resolveSchemeEditorErrorMessage(error, tc("createFailed")));
    } finally {
      setCreating(false);
    }
  }

  async function handleDuplicate(id: string) {
    try {
      await duplicateTableFillScheme(id);
      onRefresh();
    } catch (error) {
      toast.error(resolveSchemeEditorErrorMessage(error, tc("createFailed")));
    }
  }

  async function handleConfirmDelete() {
    if (!pendingDeleteId || deleting) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await deleteTableFillScheme(pendingDeleteId);
      onRefresh();
      setPendingDeleteId(null);
    } catch (error) {
      setDeleteError(resolveSchemeEditorErrorMessage(error, tc("saveFailed")));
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
          title={t("schemeLoadFailed")}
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
            title={t("schemeLoadFailed")}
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
          <p className="text-sm text-muted-foreground mb-3">{t("noSchemes")}</p>
        </div>
      ) : (
        <div className="space-y-2">
          {schemes.map((scheme) => {
            const schemeName = resolveDisplayName(scheme.name, tc("untitled"));
            const editSchemeLabel = t("editSchemeFor", { name: schemeName });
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
                      {scheme.is_default && (
                        <Badge variant="secondary" className="text-[10px] px-1.5 py-0 gap-1">
                          <Lock className="h-2.5 w-2.5" />
                          {t("defaultScheme")}
                        </Badge>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground mt-0.5">
                      {t("schemeBlockCount", { count: scheme.blocks.length })}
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
                    {!scheme.is_default && (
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
        variant="outline"
        size="sm"
        className="w-full gap-1.5 cursor-pointer"
        onClick={handleCreate}
        disabled={creating}
        aria-busy={creating ? "true" : undefined}
        aria-live={creating ? "polite" : undefined}
        aria-atomic={creating ? "true" : undefined}
      >
        {creating ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : (
          <Plus className="h-3.5 w-3.5" />
        )}
        {creating ? tc("creating") : t("createScheme")}
      </Button>

      {/* Delete confirmation */}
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
              {t("schemeDeleteConfirmFor", { name: pendingDeleteSchemeName })}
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

function SchemeDetail({
  scheme,
  onBack,
  onRefresh,
}: {
  scheme: TableFillScheme;
  onBack: () => void;
  onRefresh: () => void;
}) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const isDefault = scheme.is_default;

  const [name, setName] = useState(scheme.name);
  const [promptText, setPromptText] = useState(scheme.prompt_text);
  const [temperature, setTemperature] = useState(scheme.temperature);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);

  // Sync when scheme updates from parent
  useEffect(() => {
    setName(scheme.name);
    setPromptText(scheme.prompt_text);
    setTemperature(scheme.temperature);
    setDirty(false);
  }, [scheme.id, scheme.name, scheme.prompt_text, scheme.temperature]);

  async function handleSave() {
    setSaving(true);
    try {
      const body: Record<string, unknown> = { temperature };
      if (!isDefault) {
        body.name = name;
        body.prompt_text = promptText;
      }
      await updateTableFillScheme(scheme.id, body);
      setDirty(false);
      onRefresh();
    } catch (error) {
      toast.error(resolveSchemeEditorErrorMessage(error, tc("saveFailed")));
    } finally {
      setSaving(false);
    }
  }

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
        <h3 className="text-sm font-medium truncate">{t("editScheme")}</h3>
        {isDefault && (
          <Badge variant="secondary" className="text-[10px] px-1.5 py-0 gap-1 shrink-0">
            <Lock className="h-2.5 w-2.5" />
            {t("defaultScheme")}
          </Badge>
        )}
      </div>

      {/* Name */}
      <div className="space-y-1.5">
        <Label className="text-xs text-muted-foreground">{t("schemeName")}</Label>
        <Input
          aria-label={t("schemeName")}
          value={name}
          onChange={(e) => { setName(e.target.value); setDirty(true); }}
          placeholder={t("schemeNamePlaceholder")}
          className="h-8 text-sm"
          disabled={isDefault}
        />
      </div>

      {/* Prompt text */}
      <div className="space-y-1.5">
        <Label className="text-xs text-muted-foreground">{t("fillPrompt")}</Label>
        {isDefault ? (
          <p className="text-xs text-muted-foreground italic">{t("defaultSchemeReadonly")}</p>
        ) : (
          <Textarea
            aria-label={t("fillPrompt")}
            value={promptText}
            onChange={(e) => { setPromptText(e.target.value); setDirty(true); }}
            placeholder={t("fillPromptPlaceholder")}
            rows={3}
            className="text-sm resize-y min-h-[60px]"
          />
        )}
      </div>

      {/* Temperature */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label className="text-xs text-muted-foreground">{t("temperature")}</Label>
          <span className="text-xs font-mono text-muted-foreground">{temperature.toFixed(2)}</span>
        </div>
        <input
          aria-label={t("temperature")}
          type="range"
          min={0}
          max={2}
          step={0.05}
          value={temperature}
          onChange={(e) => { setTemperature(parseFloat(e.target.value)); setDirty(true); }}
          className="w-full accent-primary h-1.5 cursor-pointer"
        />
      </div>

      {/* Save button */}
      {dirty && (
        <Button
          onClick={handleSave}
          disabled={saving || (!isDefault && !name.trim())}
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

      <Separator />

      {/* Blocks section */}
      <BlocksEditor scheme={scheme} onRefresh={onRefresh} readOnly={isDefault} />
    </div>
  );
}

/* ── Blocks Editor ──────────────────────────────────────── */

const ROLES = ["system", "user", "assistant"] as const;

function BlocksEditor({
  scheme,
  onRefresh,
  readOnly = false,
}: {
  scheme: TableFillScheme;
  onRefresh: () => void;
  readOnly?: boolean;
}) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const blocks = [...scheme.blocks].sort((a, b) => a.order_no - b.order_no);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [addingBlock, setAddingBlock] = useState(false);
  const [pendingDeleteBlockId, setPendingDeleteBlockId] = useState<string | null>(null);
  const [deleteBlockError, setDeleteBlockError] = useState("");
  const [deletingBlock, setDeletingBlock] = useState(false);
  const [draggedIdx, setDraggedIdx] = useState<number | null>(null);
  const [dragOverIdx, setDragOverIdx] = useState<number | null>(null);
  const pendingDeleteBlock = pendingDeleteBlockId
    ? blocks.find((block) => block.id === pendingDeleteBlockId) ?? null
    : null;
  const pendingDeleteBlockTitle = resolveDisplayName(
    pendingDeleteBlock?.title,
    tc("untitled"),
  );

  async function handleAddBlock() {
    setAddingBlock(true);
    try {
      const block = await createSchemeBlock(scheme.id, {
        role: "system",
        title: t("blockTitlePlaceholder"),
        content: "",
        enabled: true,
        order_no: blocks.length,
      });
      onRefresh();
      setExpandedId(block.id);
    } catch (error) {
      toast.error(resolveSchemeEditorErrorMessage(error, tc("createFailed")));
    } finally {
      setAddingBlock(false);
    }
  }

  async function handleDeleteBlock() {
    if (!pendingDeleteBlockId || deletingBlock) return;
    setDeletingBlock(true);
    setDeleteBlockError("");
    try {
      await deleteSchemeBlock(pendingDeleteBlockId);
      if (expandedId === pendingDeleteBlockId) setExpandedId(null);
      onRefresh();
      setPendingDeleteBlockId(null);
    } catch (error) {
      setDeleteBlockError(resolveSchemeEditorErrorMessage(error, tc("saveFailed")));
    } finally {
      setDeletingBlock(false);
    }
  }

  const handleDragStart = useCallback((idx: number) => {
    setDraggedIdx(idx);
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent, idx: number) => {
    e.preventDefault();
    setDragOverIdx(idx);
  }, []);

  const handleDrop = useCallback(async (targetIdx: number) => {
    if (draggedIdx === null || draggedIdx === targetIdx) {
      setDraggedIdx(null);
      setDragOverIdx(null);
      return;
    }
    const reordered = [...blocks];
    const [moved] = reordered.splice(draggedIdx, 1);
    reordered.splice(targetIdx, 0, moved);
    setDraggedIdx(null);
    setDragOverIdx(null);
    try {
      await reorderSchemeBlocks(scheme.id, reordered.map((b) => b.id));
      onRefresh();
    } catch (error) {
      toast.error(resolveSchemeEditorErrorMessage(error, tc("saveFailed")));
    }
  }, [draggedIdx, blocks, scheme.id, onRefresh, tc]);

  const roleLabels: Record<string, string> = {
    system: t("roleSystem"),
    user: t("roleUser"),
    assistant: t("roleAssistant"),
  };

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <Label className="text-xs text-muted-foreground">{t("schemeBlocks")}</Label>
        <span className="text-xs text-muted-foreground">
          {t("schemeBlockCount", { count: blocks.length })}
        </span>
      </div>

      {blocks.length === 0 ? (
        <p className="text-xs text-muted-foreground text-center py-4">{t("blockEmpty")}</p>
      ) : (
        <div className="space-y-1.5">
          {blocks.map((block, idx) => {
            const isExpanded = expandedId === block.id;
            const blockTitle = resolveDisplayName(block.title, tc("untitled"));
            const toggleBlockLabel = t(isExpanded ? "collapseBlock" : "expandBlock", {
              name: blockTitle,
            });
            const blockPanelId = `scheme-block-${block.id}-panel`;
            return (
              <div
                key={block.id}
                draggable={!readOnly}
                onDragStart={() => !readOnly && handleDragStart(idx)}
                onDragOver={(e) => !readOnly && handleDragOver(e, idx)}
                onDrop={() => !readOnly && handleDrop(idx)}
                onDragEnd={() => { setDraggedIdx(null); setDragOverIdx(null); }}
                className={cn(
                  "rounded-lg border transition-all",
                  dragOverIdx === idx && draggedIdx !== idx && "border-primary",
                  draggedIdx === idx && "opacity-50",
                  !block.enabled && "opacity-60",
                )}
              >
                <div className="flex items-center gap-2 p-2.5 transition-colors hover:bg-muted/50">
                  <button
                    type="button"
                    className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                    onClick={() => setExpandedId(isExpanded ? null : block.id)}
                    aria-expanded={isExpanded}
                    aria-controls={blockPanelId}
                    aria-label={toggleBlockLabel}
                    title={toggleBlockLabel}
                  >
                    {!readOnly && <GripVertical className="h-3.5 w-3.5 text-muted-foreground shrink-0 cursor-grab" />}
                    {isExpanded ? (
                      <ChevronDown className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
                    ) : (
                      <ChevronRight className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
                    )}
                    <Badge variant="outline" className="text-[10px] px-1.5 py-0 shrink-0">
                      {roleLabels[block.role] ?? block.role}
                    </Badge>
                    <span className="min-w-0 flex-1 truncate text-sm">{blockTitle}</span>
                  </button>
                  {!block.enabled && (
                    <Badge variant="secondary" className="text-[10px] px-1.5 py-0">OFF</Badge>
                  )}
                  {!readOnly && (
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-6 w-6 text-muted-foreground hover:text-destructive shrink-0 cursor-pointer"
                      onClick={() => {
                        setDeleteBlockError("");
                        setPendingDeleteBlockId(block.id);
                      }}
                      aria-label={t("deleteBlockFor", { name: blockTitle })}
                      title={t("deleteBlockFor", { name: blockTitle })}
                    >
                      <Trash2 className="h-3 w-3" />
                    </Button>
                  )}
                </div>

                {isExpanded && (
                  <div id={blockPanelId} className="border-t p-3">
                    <BlockForm block={block} onRefresh={onRefresh} readOnly={readOnly} />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {!readOnly && (
        <Button
          variant="outline"
          size="sm"
          className="w-full gap-1.5 cursor-pointer"
          onClick={handleAddBlock}
          disabled={addingBlock}
          aria-busy={addingBlock ? "true" : undefined}
          aria-live={addingBlock ? "polite" : undefined}
          aria-atomic={addingBlock ? "true" : undefined}
        >
          {addingBlock ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Plus className="h-3.5 w-3.5" />
          )}
          {addingBlock ? tc("adding") : t("addBlock")}
        </Button>
      )}

      {/* Delete block confirmation */}
      <AlertDialog
        open={!!pendingDeleteBlockId}
        onOpenChange={(open) => {
          if (!open && !deletingBlock) {
            setDeleteBlockError("");
            setPendingDeleteBlockId(null);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("deleteBlockConfirmFor", { name: pendingDeleteBlockTitle })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteBlockError ? (
            <MemoryInlineError
              title={tc("saveFailed")}
              detail={deleteBlockError}
              className="bg-destructive/10"
            />
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel className="cursor-pointer" disabled={deletingBlock}>
              {tc("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleDeleteBlock();
              }}
              disabled={deletingBlock}
              aria-busy={deletingBlock ? "true" : undefined}
              aria-live={deletingBlock ? "polite" : undefined}
              aria-atomic={deletingBlock ? "true" : undefined}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90 cursor-pointer"
            >
              {deletingBlock ? tc("deleting") : tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

/* ── Block Form ─────────────────────────────────────────── */

function BlockForm({
  block,
  onRefresh,
  readOnly = false,
}: {
  block: TableFillSchemeBlock;
  onRefresh: () => void;
  readOnly?: boolean;
}) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");

  const [role, setRole] = useState(block.role);
  const [title, setTitle] = useState(block.title);
  const [content, setContent] = useState(block.content);
  const [enabled, setEnabled] = useState(block.enabled);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    setRole(block.role);
    setTitle(block.title);
    setContent(block.content);
    setEnabled(block.enabled);
    setDirty(false);
  }, [block.id, block.role, block.title, block.content, block.enabled]);

  async function handleSave() {
    setSaving(true);
    try {
      await updateSchemeBlock(block.id, { role, title, content, enabled });
      setDirty(false);
      onRefresh();
    } catch (error) {
      toast.error(resolveSchemeEditorErrorMessage(error, tc("saveFailed")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-3">
      {/* Role + Enabled */}
      <div className="flex items-center gap-3">
        <div className="flex-1 space-y-1">
          <Label className="text-xs text-muted-foreground">{t("blockRole")}</Label>
          <Select value={role} onValueChange={(v) => { setRole(v); setDirty(true); }} disabled={readOnly}>
            <SelectTrigger className="h-8 text-xs" aria-label={t("blockRole")}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {ROLES.map((r) => (
                <SelectItem key={r} value={r}>
                  {r === "system" ? t("roleSystem") : r === "user" ? t("roleUser") : t("roleAssistant")}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex items-center gap-2 pt-4">
          <Label className="text-xs text-muted-foreground">{t("blockEnabled")}</Label>
          <Switch
            aria-label={t("blockEnabled")}
            checked={enabled}
            onCheckedChange={(v) => { setEnabled(v); setDirty(true); }}
            className="scale-75 cursor-pointer"
            disabled={readOnly}
          />
        </div>
      </div>

      {/* Title */}
      <div className="space-y-1">
        <Label className="text-xs text-muted-foreground">{t("blockTitle")}</Label>
        <Input
          aria-label={t("blockTitle")}
          value={title}
          onChange={(e) => { setTitle(e.target.value); setDirty(true); }}
          placeholder={t("blockTitlePlaceholder")}
          className="h-8 text-sm"
          disabled={readOnly}
        />
      </div>

      {/* Content */}
      <div className="space-y-1">
        <Label className="text-xs text-muted-foreground">{t("blockContent")}</Label>
        <Textarea
          aria-label={t("blockContent")}
          value={content}
          onChange={(e) => { setContent(e.target.value); setDirty(true); }}
          placeholder={t("blockContentPlaceholder")}
          rows={4}
          className="text-sm resize-y min-h-[80px]"
          disabled={readOnly}
        />
      </div>

      {/* Save */}
      {dirty && (
        <Button
          onClick={handleSave}
          disabled={saving}
          aria-busy={saving ? "true" : undefined}
          aria-live={saving ? "polite" : undefined}
          aria-atomic={saving ? "true" : undefined}
          size="sm"
          className="w-full gap-1.5 cursor-pointer"
        >
          {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          {saving ? tc("saving") : tc("save")}
        </Button>
      )}
    </div>
  );
}
