"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Brain } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import {
  useMemoryTable,
  MEMORY_TABLES,
  type MemoryTableKey,
  type MemoryRecord,
} from "@/hooks/use-memory";

interface MemoryDrawerProps {
  characterId: string | null;
}

export function MemoryDrawer({ characterId }: MemoryDrawerProps) {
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
    <Sheet>
      <SheetTrigger asChild>
        <Button variant="ghost" size="icon" className="h-8 w-8">
          <Brain className="h-4 w-4" />
        </Button>
      </SheetTrigger>
      <SheetContent className="w-[400px] sm:w-[540px]">
        <SheetHeader>
          <SheetTitle>{t("editor")}</SheetTitle>
        </SheetHeader>
        <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as MemoryTableKey)} className="mt-4">
          <TabsList className="w-full flex-wrap h-auto gap-1">
            {MEMORY_TABLES.map((table) => (
              <TabsTrigger key={table.key} value={table.key} className="text-xs">
                {tableLabels[table.key]}
              </TabsTrigger>
            ))}
          </TabsList>
          {MEMORY_TABLES.map((table) => (
            <TabsContent key={table.key} value={table.key}>
              <MemoryTableEditor tableName={table.key} characterId={characterId} />
            </TabsContent>
          ))}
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
  const { records, loading, refresh } = useMemoryTable(tableName, characterId);
  const t = useTranslations("memory");
  const tc = useTranslations("common");

  if (loading) {
    return <p className="py-4 text-sm text-muted-foreground">{tc("loading")}</p>;
  }

  if (records.length === 0) {
    return (
      <div className="py-4 space-y-2">
        <p className="text-sm text-muted-foreground">{t("noRecords")}</p>
        <CreateRecordForm tableName={tableName} characterId={characterId} onCreated={refresh} />
      </div>
    );
  }

  return (
    <ScrollArea className="h-[calc(100vh-200px)]">
      <div className="space-y-3 py-2">
        {records.map((record) => (
          <RecordEditor
            key={record.id}
            record={record}
            tableName={tableName}
            characterId={characterId}
            onSaved={refresh}
          />
        ))}
        <CreateRecordForm tableName={tableName} characterId={characterId} onCreated={refresh} />
      </div>
    </ScrollArea>
  );
}

function RecordEditor({
  record,
  tableName,
  characterId,
  onSaved,
}: {
  record: MemoryRecord;
  tableName: MemoryTableKey;
  characterId: string;
  onSaved: () => void;
}) {
  const [value, setValue] = useState(JSON.stringify(record.content ?? {}, null, 2));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const t = useTranslations("memory");
  const tc = useTranslations("common");

  async function handleSave() {
    setError("");
    setSaving(true);
    try {
      const parsed = JSON.parse(value);
      await api(`/v1/memory/${tableName}/${record.id}`, {
        method: "PATCH",
        body: JSON.stringify({ content: parsed }),
      });
      onSaved();
    } catch (err) {
      if (err instanceof SyntaxError) setError(tc("invalidJson"));
      else if (err instanceof ApiError) setError(err.message);
      else setError(tc("saveFailed"));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!confirm(t("deleteRecord"))) return;
    await api(`/v1/memory/${tableName}/${record.id}`, { method: "DELETE" });
    onSaved();
  }

  return (
    <div className="rounded-md border p-3 space-y-2">
      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span>v{record.version}</span>
        <Button variant="ghost" size="sm" className="h-6 text-xs text-destructive" onClick={handleDelete}>
          {tc("delete")}
        </Button>
      </div>
      <Textarea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        rows={6}
        className="font-mono text-xs"
      />
      {error && <p className="text-xs text-destructive">{error}</p>}
      <Button size="sm" onClick={handleSave} disabled={saving}>
        {saving ? tc("saving") : tc("save")}
      </Button>
    </div>
  );
}

function CreateRecordForm({
  tableName,
  characterId,
  onCreated,
}: {
  tableName: MemoryTableKey;
  characterId: string;
  onCreated: () => void;
}) {
  const [value, setValue] = useState("{}");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const t = useTranslations("memory");
  const tc = useTranslations("common");

  async function handleCreate() {
    setError("");
    setCreating(true);
    try {
      const parsed = JSON.parse(value);
      await api(`/v1/memory/${tableName}/${characterId}`, {
        method: "POST",
        body: JSON.stringify({ content: parsed }),
      });
      setValue("{}");
      onCreated();
    } catch (err) {
      if (err instanceof SyntaxError) setError(tc("invalidJson"));
      else if (err instanceof ApiError) setError(err.message);
      else setError(tc("createFailed"));
    } finally {
      setCreating(false);
    }
  }

  return (
    <div className="rounded-md border border-dashed p-3 space-y-2">
      <p className="text-xs text-muted-foreground">{t("newRecord")}</p>
      <Textarea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        rows={3}
        className="font-mono text-xs"
      />
      {error && <p className="text-xs text-destructive">{error}</p>}
      <Button size="sm" variant="outline" onClick={handleCreate} disabled={creating}>
        {creating ? tc("creating") : t("addRecord")}
      </Button>
    </div>
  );
}
