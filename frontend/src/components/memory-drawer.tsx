"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Settings, Trash2, Plus, ChevronDown, ChevronRight } from "lucide-react";
import {
  useMemoryTable,
  MEMORY_TABLES,
  SINGLE_ROW_TABLES,
  type MemoryTableKey,
  type MemoryRecord,
} from "@/hooks/use-memory";
import { getFormComponent } from "@/components/memory/forms";
import { TableFillButton } from "@/components/memory/table-fill-button";

interface MemoryDrawerProps {
  characterId: string | null;
  open: boolean;
  onOpenChange?: (open: boolean) => void;
}

export function MemoryDrawer({ characterId, open, onOpenChange }: MemoryDrawerProps) {
  const [activeTab, setActiveTab] = useState<MemoryTableKey>("world_anchor");
  const t = useTranslations("memory");

  const tableLabels: Record<MemoryTableKey, string> = {
    world_anchor: t("worldAnchor"),
    mental_state: t("mentalState"),
    characters: t("characters"),
    tasks: t("tasks"),
    chat_summaries: t("chatSummaries"),
    events: t("events"),
  };

  if (!characterId) return null;

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        side="bottom"
        showCloseButton={false}
        className="h-[60vh] max-h-[60vh] mx-auto w-full md:max-w-[800px] rounded-t-2xl flex flex-col gap-0 md:border-x md:shadow-2xl"
      >
        {/* Drag handle */}
        <div className="flex justify-center pt-3 pb-2 shrink-0">
          <div className="h-1 w-10 rounded-full bg-muted-foreground/25" />
        </div>
        <SheetHeader className="px-4 pb-3 pt-0 shrink-0">
          <div className="flex items-center justify-between">
            <SheetTitle className="text-base font-semibold">{t("editor")}</SheetTitle>
            <div className="flex items-center gap-1">
              <TableFillButton characterId={characterId} />
              <Link href="/settings/memory" onClick={() => onOpenChange?.(false)}>
              <Button variant="ghost" size="sm" className="gap-1.5 text-xs text-muted-foreground h-7">
                <Settings className="h-3 w-3" />
                {t("openInSettings")}
              </Button>
            </Link>
            </div>
          </div>
        </SheetHeader>
        <Tabs
          value={activeTab}
          onValueChange={(v) => setActiveTab(v as MemoryTableKey)}
          className="flex-1 flex flex-col min-h-0 px-4"
        >
          <TabsList className="w-full flex-wrap h-auto gap-1 shrink-0">
            {MEMORY_TABLES.map((table) => (
              <TabsTrigger key={table.key} value={table.key} className="text-xs">
                {tableLabels[table.key]}
              </TabsTrigger>
            ))}
          </TabsList>
          <div className="flex-1 min-h-0 overflow-y-auto pb-4">
            {MEMORY_TABLES.map((table) => (
              <TabsContent key={table.key} value={table.key} className="mt-0 pt-2">
                <MemoryTableEditor tableName={table.key} characterId={characterId} />
              </TabsContent>
            ))}
          </div>
        </Tabs>
      </SheetContent>
    </Sheet>
  );
}

function MemoryTableEditor({
  tableName,
  characterId,
}: {
  tableName: MemoryTableKey;
  characterId: string;
}) {
  const { records, loading, create, update, remove } = useMemoryTable(tableName, characterId);
  const t = useTranslations("memory");
  const tc = useTranslations("common");

  const isSingleRow = SINGLE_ROW_TABLES.includes(tableName);

  if (loading) {
    return <p className="py-4 text-sm text-muted-foreground">{tc("loading")}</p>;
  }

  if (isSingleRow) {
    return (
      <SingleRowEditor
        record={records[0] ?? null}
        tableName={tableName}
        onCreate={create}
        onUpdate={update}
      />
    );
  }

  return (
    <MultiRowEditor
      records={records}
      tableName={tableName}
      onCreate={create}
      onUpdate={update}
      onRemove={remove}
    />
  );
}

function SingleRowEditor({
  record,
  tableName,
  onCreate,
  onUpdate,
}: {
  record: MemoryRecord | null;
  tableName: MemoryTableKey;
  onCreate: (data: Record<string, unknown>) => Promise<void>;
  onUpdate: (recordId: string, data: Record<string, unknown>) => Promise<void>;
}) {
  const [saving, setSaving] = useState(false);
  const t = useTranslations("memory");

  const FormComponent = getFormComponent(tableName);
  if (!FormComponent) return null;

  async function handleSave(data: Record<string, unknown>) {
    setSaving(true);
    try {
      if (record) {
        await onUpdate(record.id, data);
      } else {
        await onCreate(data);
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="py-2 space-y-2">
      {record && (
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span>v{record.version}</span>
          {record.updated_at && (
            <span>{new Date(record.updated_at).toLocaleString()}</span>
          )}
        </div>
      )}
      <FormComponent
        record={record}
        onSave={handleSave}
        saving={saving}
      />
    </div>
  );
}

function MultiRowEditor({
  records,
  tableName,
  onCreate,
  onUpdate,
  onRemove,
}: {
  records: MemoryRecord[];
  tableName: MemoryTableKey;
  onCreate: (data: Record<string, unknown>) => Promise<void>;
  onUpdate: (recordId: string, data: Record<string, unknown>) => Promise<void>;
  onRemove: (recordId: string) => Promise<void>;
}) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [savingCreate, setSavingCreate] = useState(false);
  const t = useTranslations("memory");

  const FormComponent = getFormComponent(tableName);
  if (!FormComponent) return null;

  async function handleUpdate(recordId: string, data: Record<string, unknown>) {
    setSavingId(recordId);
    try {
      await onUpdate(recordId, data);
      setEditingId(null);
    } finally {
      setSavingId(null);
    }
  }

  async function handleCreate(data: Record<string, unknown>) {
    setSavingCreate(true);
    try {
      await onCreate(data);
      setCreating(false);
    } finally {
      setSavingCreate(false);
    }
  }

  async function handleDelete(recordId: string) {
    if (!confirm(t("deleteConfirm"))) return;
    await onRemove(recordId);
    if (editingId === recordId) setEditingId(null);
  }

  return (
    <ScrollArea className="h-[calc(100vh-280px)]">
      <div className="space-y-2 py-2">
        {records.length === 0 && (
          <p className="text-sm text-muted-foreground">{t("noRecords")}</p>
        )}

        {records.map((record) => {
          const isEditing = editingId === record.id;

          return (
            <div key={record.id} className="rounded-md border">
              <div
                className="flex items-center gap-2 p-2.5 cursor-pointer hover:bg-muted/50 transition-colors"
                onClick={() => setEditingId(isEditing ? null : record.id)}
              >
                {isEditing ? (
                  <ChevronDown className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                )}
                <div className="flex-1 min-w-0">
                  <RecordCardSummary record={record} tableName={tableName} />
                </div>
                <span className="text-[10px] text-muted-foreground shrink-0">
                  v{record.version}
                </span>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-6 w-6 shrink-0 text-muted-foreground hover:text-destructive"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDelete(record.id);
                  }}
                >
                  <Trash2 className="h-3 w-3" />
                </Button>
              </div>

              {isEditing && (
                <div className="border-t p-2.5">
                  <FormComponent
                    record={record}
                    onSave={(data) => handleUpdate(record.id, data)}
                    onCancel={() => setEditingId(null)}
                    saving={savingId === record.id}
                  />
                </div>
              )}
            </div>
          );
        })}

        {creating ? (
          <div className="rounded-md border border-dashed p-2.5">
            <p className="text-xs text-muted-foreground mb-2">{t("newRecordTitle")}</p>
            <FormComponent
              onSave={handleCreate}
              onCancel={() => setCreating(false)}
              saving={savingCreate}
            />
          </div>
        ) : (
          <Button
            variant="outline"
            size="sm"
            className="w-full gap-1.5"
            onClick={() => {
              setEditingId(null);
              setCreating(true);
            }}
          >
            <Plus className="h-3.5 w-3.5" />
            {t("addRecord")}
          </Button>
        )}
      </div>
    </ScrollArea>
  );
}

function RecordCardSummary({
  record,
  tableName,
}: {
  record: MemoryRecord;
  tableName: MemoryTableKey;
}) {
  const t = useTranslations("memory");

  switch (tableName) {
    case "characters":
      return (
        <div className="flex items-center gap-1.5 text-sm">
          <span className="font-medium truncate">{record.name || t("noRecords")}</span>
          {record.relationship && (
            <span className="text-xs text-muted-foreground truncate">
              {record.relationship}
            </span>
          )}
        </div>
      );

    case "tasks":
      return (
        <div className="flex items-center gap-1.5 text-sm">
          <span className="font-medium truncate">{record.title || t("noRecords")}</span>
          {record.status && <StatusBadge status={record.status} />}
        </div>
      );

    case "chat_summaries":
      return (
        <p className="text-sm truncate">
          {record.summary
            ? record.summary.length > 50
              ? record.summary.slice(0, 50) + "..."
              : record.summary
            : t("noRecords")}
        </p>
      );

    case "events":
      return (
        <div className="flex items-center gap-1.5 text-sm">
          <span className="font-medium truncate">{record.title || t("noRecords")}</span>
          {record.event_date && (
            <span className="text-[10px] text-muted-foreground shrink-0">
              {new Date(record.event_date).toLocaleDateString()}
            </span>
          )}
        </div>
      );

    default:
      return <span className="text-sm text-muted-foreground">#{record.id.slice(0, 8)}</span>;
  }
}

function StatusBadge({ status }: { status: string }) {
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

  return (
    <Badge variant={variantMap[status] ?? "outline"} className="text-[10px] px-1.5 py-0">
      {labelMap[status] ?? status}
    </Badge>
  );
}
