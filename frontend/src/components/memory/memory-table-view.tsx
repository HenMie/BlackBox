"use client";

import { useState, useMemo } from "react";
import { useTranslations } from "next-intl";
import {
  useMemoryTable,
  type MemoryRecord,
} from "@/hooks/use-memory";
import { getFormComponent } from "@/components/memory/forms";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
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
import { Plus, RefreshCw, Search, Trash2 } from "lucide-react";
import { MemoryInlineError } from "./memory-inline-error";
import { MemoryLoadingStatus } from "./memory-loading-status";

interface MemoryTableViewProps {
  tableName: string;
  characterId: string;
  singleRow?: boolean;
}

function getRecordLabel(record: MemoryRecord, tableName: string): string {
  switch (tableName) {
    case "characters":
      return record.name || "";
    case "tasks":
      return record.title || "";
    case "chat_summaries":
      return record.summary ? (record.summary.length > 60 ? record.summary.slice(0, 60) + "..." : record.summary) : "";
    case "events":
      return record.title || "";
    default:
      return record.name || record.title || "";
  }
}

function getRecordSubtitle(record: MemoryRecord, tableName: string): string | null {
  switch (tableName) {
    case "characters":
      return record.relationship || null;
    case "events":
      return record.event_date ? new Date(record.event_date).toLocaleDateString() : null;
    default:
      return null;
  }
}

function matchesSearch(record: MemoryRecord, keyword: string): boolean {
  const lk = keyword.toLowerCase();
  return (
    (record.name?.toLowerCase().includes(lk) ?? false) ||
    (record.title?.toLowerCase().includes(lk) ?? false) ||
    (record.summary?.toLowerCase().includes(lk) ?? false) ||
    (record.description?.toLowerCase().includes(lk) ?? false) ||
    (record.relationship?.toLowerCase().includes(lk) ?? false)
  );
}

const STATUS_VARIANTS: Record<string, "secondary" | "default" | "destructive"> = {
  pending: "secondary",
  in_progress: "default",
  done: "destructive",
};

const STATUS_OPTIONS = ["pending", "in_progress", "done"] as const;

interface MemoryActionError {
  title: string;
  detail: string;
}

function resolveMemoryActionError(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

function statusLabel(status: string, t: (key: string) => string): string {
  switch (status) {
    case "pending": return t("statusPending");
    case "in_progress": return t("statusInProgress");
    case "done": return t("statusDone");
    default: return status;
  }
}

export function MemoryTableView({ tableName, characterId, singleRow = false }: MemoryTableViewProps) {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const { records, loading, error, hasLoaded, refresh, create, update, remove } = useMemoryTable(
    tableName,
    characterId,
  );

  const [searchKeyword, setSearchKeyword] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingRecord, setEditingRecord] = useState<MemoryRecord | null>(null);
  const [pendingDeleteRecord, setPendingDeleteRecord] = useState<MemoryRecord | null>(null);
  const [deletingRecordId, setDeletingRecordId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [actionError, setActionError] = useState<MemoryActionError | null>(null);
  const [deleteError, setDeleteError] = useState<MemoryActionError | null>(null);

  const isSingleRow = singleRow;
  const FormComponent = getFormComponent(tableName);
  const isDeletingRecord = deletingRecordId !== null;
  const pendingDeleteRecordLabel = pendingDeleteRecord
    ? getRecordLabel(pendingDeleteRecord, tableName) || t("empty")
    : t("empty");

  const filteredRecords = useMemo(() => {
    if (!searchKeyword.trim()) return records;
    return records.filter((r) => matchesSearch(r, searchKeyword));
  }, [records, searchKeyword]);
  const retryLabel = error
    ? `${t("retryMemoryLoad")}: ${error}`
    : t("retryMemoryLoad");
  const loadError = error ? (
    <div className="space-y-2">
      <MemoryInlineError title={t("memoryLoadFailed")} detail={error} />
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
          className={loading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
          aria-hidden="true"
        />
        {loading ? t("retryingMemoryLoad") : t("retryMemoryLoad")}
      </Button>
    </div>
  ) : null;

  async function handleSave(data: Record<string, unknown>) {
    setSaving(true);
    setActionError(null);
    try {
      if (editingRecord) {
        await update(editingRecord.id, data);
      } else {
        await create(data);
      }
      setDialogOpen(false);
      setEditingRecord(null);
    } catch (error) {
      setActionError({
        title: t("memorySaveFailed"),
        detail: resolveMemoryActionError(error, t("memorySaveFailed")),
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleSingleRowSave(data: Record<string, unknown>) {
    setSaving(true);
    setActionError(null);
    try {
      if (records.length > 0) {
        await update(records[0].id, data);
      } else {
        await create(data);
      }
    } catch (error) {
      setActionError({
        title: t("memorySaveFailed"),
        detail: resolveMemoryActionError(error, t("memorySaveFailed")),
      });
    } finally {
      setSaving(false);
    }
  }

  function handleDelete(record: MemoryRecord) {
    setActionError(null);
    setDeleteError(null);
    setPendingDeleteRecord(record);
  }

  async function handleConfirmDelete() {
    if (!pendingDeleteRecord || deletingRecordId) return;

    const recordId = pendingDeleteRecord.id;
    setDeletingRecordId(recordId);
    setDeleteError(null);
    try {
      await remove(recordId);
      setPendingDeleteRecord(null);
    } catch (error) {
      setDeleteError({
        title: t("memoryDeleteFailed"),
        detail: resolveMemoryActionError(error, t("memoryDeleteFailed")),
      });
    } finally {
      setDeletingRecordId(null);
    }
  }

  async function handleStatusChange(recordId: string, newStatus: string) {
    setActionError(null);
    try {
      await update(recordId, { status: newStatus });
    } catch (error) {
      setActionError({
        title: t("memoryStatusUpdateFailed"),
        detail: resolveMemoryActionError(error, t("memoryStatusUpdateFailed")),
      });
    }
  }

  function handleEditorOpenChange(open: boolean) {
    if (!open && saving) return;
    setDialogOpen(open);
    if (!open) {
      setEditingRecord(null);
    }
  }

  function openCreate() {
    setEditingRecord(null);
    setActionError(null);
    setDeleteError(null);
    setDialogOpen(true);
  }

  function openEdit(record: MemoryRecord) {
    setEditingRecord(record);
    setActionError(null);
    setDeleteError(null);
    setDialogOpen(true);
  }

  if (!hasLoaded) {
    if (loadError) {
      return <div className="py-2">{loadError}</div>;
    }
    return <MemoryLoadingStatus className="py-4">{tc("loading")}</MemoryLoadingStatus>;
  }

  if (!FormComponent) {
    return null;
  }

  // Single-row tables: render form directly
  if (isSingleRow) {
    return (
      <div className="space-y-3 py-2">
        {loadError}
        {actionError && (
          <MemoryInlineError title={actionError.title} detail={actionError.detail} />
        )}
        <FormComponent
          record={records[0] ?? null}
          onSave={handleSingleRowSave}
          saving={saving}
        />
      </div>
    );
  }

  // Multi-row tables
  return (
    <div className="space-y-3 py-2">
      {loadError}
      {actionError && !dialogOpen && (
        <MemoryInlineError title={actionError.title} detail={actionError.detail} />
      )}

      {/* Search + Add */}
      <div className="flex items-center gap-2">
        <div className="relative flex-1">
          <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
          <Input
            className="pl-8 h-8 text-sm"
            aria-label={t("searchPlaceholder")}
            title={t("searchPlaceholder")}
            placeholder={t("searchPlaceholder")}
            value={searchKeyword}
            onChange={(e) => setSearchKeyword(e.target.value)}
          />
        </div>
        <Button size="sm" className="h-8" onClick={openCreate}>
          <Plus className="h-3.5 w-3.5 mr-1" />
          {t("addRecord")}
        </Button>
      </div>

      {/* Record list */}
      {filteredRecords.length === 0 ? (
        <div className="text-center py-8">
          <p className="text-sm text-muted-foreground">{t("noRecords")}</p>
          <Button variant="outline" size="sm" className="mt-3" onClick={openCreate}>
            <Plus className="h-3.5 w-3.5 mr-1" />
            {t("addRecord")}
          </Button>
        </div>
      ) : (
        <div className="space-y-2">
          {filteredRecords.map((record) => {
            const recordLabel = getRecordLabel(record, tableName) || t("empty");
            const recordSubtitle = getRecordSubtitle(record, tableName);
            const editRecordLabel = t("editMemoryRecordFor", { name: recordLabel });
            const deleteRecordLabel = t("deleteMemoryRecordFor", { name: recordLabel });
            const currentStatusLabel = record.status ? statusLabel(record.status, t) : null;
            const changeStatusLabel = currentStatusLabel ? `${t("changeStatus")}: ${currentStatusLabel}` : null;

            return (
              <Card
                key={record.id}
                className="transition-colors hover:bg-accent/50"
              >
                <CardContent className="flex items-center justify-between py-2.5 px-4">
                  <div className="flex items-center gap-2 min-w-0 flex-1">
                    <button
                      type="button"
                      className="min-w-0 flex-1 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                      onClick={() => openEdit(record)}
                      aria-label={editRecordLabel}
                      title={editRecordLabel}
                    >
                      <span className="block truncate text-sm font-medium">
                        {recordLabel}
                      </span>
                      {recordSubtitle && (
                        <span className="mt-0.5 block truncate text-xs text-muted-foreground">
                          {recordSubtitle}
                        </span>
                      )}
                    </button>
                    {tableName === "tasks" && record.status && currentStatusLabel && changeStatusLabel && (
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Badge
                            asChild
                            variant={STATUS_VARIANTS[record.status] ?? "secondary"}
                            className="text-xs cursor-pointer hover:opacity-80"
                          >
                            <button
                              type="button"
                              aria-label={changeStatusLabel}
                              title={changeStatusLabel}
                            >
                              {currentStatusLabel}
                            </button>
                          </Badge>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="start">
                          {STATUS_OPTIONS.map((opt) => (
                            <DropdownMenuItem
                              key={opt}
                              disabled={record.status === opt}
                              onSelect={() => handleStatusChange(record.id, opt)}
                            >
                              <Badge variant={STATUS_VARIANTS[opt] ?? "secondary"} className="text-xs">
                                {statusLabel(opt, t)}
                              </Badge>
                            </DropdownMenuItem>
                          ))}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    )}
                  </div>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-7 w-7 p-0 text-muted-foreground hover:text-destructive shrink-0"
                    aria-label={deleteRecordLabel}
                    title={deleteRecordLabel}
                    disabled={isDeletingRecord}
                    onClick={() => handleDelete(record)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* Edit/Create Dialog */}
      <Dialog open={dialogOpen} onOpenChange={handleEditorOpenChange}>
        <DialogContent className="max-h-[85vh] overflow-y-auto" showCloseButton={!saving}>
          <DialogHeader>
            <DialogTitle>
              {editingRecord ? t("editRecord") : t("newRecordTitle")}
            </DialogTitle>
            <DialogDescription className="sr-only">
              {t("recordDialogDescription")}
            </DialogDescription>
          </DialogHeader>
          {actionError && (
            <MemoryInlineError title={actionError.title} detail={actionError.detail} />
          )}
          <FormComponent
            record={editingRecord}
            onSave={handleSave}
            onCancel={() => handleEditorOpenChange(false)}
            saving={saving}
          />
        </DialogContent>
      </Dialog>

      <AlertDialog
        open={pendingDeleteRecord !== null}
        onOpenChange={(open) => {
          if (deletingRecordId) return;
          if (!open) {
            setPendingDeleteRecord(null);
            setDeleteError(null);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tc("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("deleteConfirmFor", { name: pendingDeleteRecordLabel })}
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
            <AlertDialogCancel type="button" disabled={isDeletingRecord}>
              {tc("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleConfirmDelete();
              }}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              disabled={isDeletingRecord}
              aria-busy={isDeletingRecord ? "true" : undefined}
              aria-live={isDeletingRecord ? "polite" : undefined}
              aria-atomic={isDeletingRecord ? "true" : undefined}
            >
              {isDeletingRecord ? tc("deleting") : tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
