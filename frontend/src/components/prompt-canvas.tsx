"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import {
  DndContext,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  arrayMove,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripVertical, Plus, Trash2, ChevronDown, ChevronUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  type PromptBlock,
  type TemplateWithBlocks,
  type RenderedBlock,
  createBlock,
  updateBlock,
  deleteBlock,
  reorderBlocks,
  renderPreview,
} from "@/hooks/use-prompts";

// --- Variable injector helpers ---

const VARIABLE_NAMESPACES = [
  { ns: "system", keys: ["date", "time", "timezone", "language"] },
  { ns: "user", keys: ["name", "display_name"] },
  { ns: "chat", keys: ["history_summary", "recent_messages"] },
  { ns: "memory", keys: ["world_anchor", "mental_state", "characters", "tasks", "chat_summaries", "events"] },
  { ns: "rag", keys: ["context", "relevance_score"] },
  { ns: "api", keys: ["model", "provider"] },
  { ns: "custom", keys: [] },
];

// --- Sortable Block Item ---

function SortableBlock({
  block,
  onUpdate,
  onDelete,
}: {
  block: PromptBlock;
  onUpdate: (id: string, data: Partial<PromptBlock>) => void;
  onDelete: (id: string) => void;
}) {
  const t = useTranslations("prompts.editor");
  const [expanded, setExpanded] = useState(false);
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: block.id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  };

  return (
    <Card ref={setNodeRef} style={style} className="mb-2">
      <CardHeader className="flex flex-row items-center gap-2 py-2 px-3">
        <button
          className="cursor-grab active:cursor-grabbing text-muted-foreground hover:text-foreground"
          {...attributes}
          {...listeners}
        >
          <GripVertical className="size-4" />
        </button>
        <Badge variant="outline" className="text-xs">
          {block.role}
        </Badge>
        <span className="text-sm font-medium flex-1 truncate">{block.title}</span>
        <Badge variant="secondary" className="text-xs">
          P{block.priority}
        </Badge>
        <Switch
          size="sm"
          checked={block.enabled}
          onCheckedChange={(v) => onUpdate(block.id, { enabled: v })}
        />
        <button
          className="text-muted-foreground hover:text-foreground"
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? <ChevronUp className="size-4" /> : <ChevronDown className="size-4" />}
        </button>
        <button
          className="text-muted-foreground hover:text-destructive"
          onClick={() => onDelete(block.id)}
        >
          <Trash2 className="size-4" />
        </button>
      </CardHeader>
      {expanded && (
        <CardContent className="px-3 pb-3 pt-0 space-y-3">
          <div className="grid grid-cols-3 gap-2">
            <div className="space-y-1">
              <Label className="text-xs">{t("fields.role")}</Label>
              <Select
                value={block.role}
                onValueChange={(v) => onUpdate(block.id, { role: v })}
              >
                <SelectTrigger className="h-8 text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="system">{t("roleOptions.system")}</SelectItem>
                  <SelectItem value="user">{t("roleOptions.user")}</SelectItem>
                  <SelectItem value="assistant">{t("roleOptions.assistant")}</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label className="text-xs">{t("fields.title")}</Label>
              <Input
                className="h-8 text-xs"
                value={block.title}
                onChange={(e) => onUpdate(block.id, { title: e.target.value })}
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs">{t("fields.priority")}</Label>
              <Input
                className="h-8 text-xs"
                type="number"
                min={0}
                max={100}
                value={block.priority}
                onChange={(e) =>
                  onUpdate(block.id, { priority: parseInt(e.target.value) || 0 })
                }
              />
            </div>
          </div>
          <div className="space-y-1">
            <div className="flex items-center justify-between">
              <Label className="text-xs">{t("fields.content")}</Label>
              <VariableInjector
                onInsert={(variable) => {
                  onUpdate(block.id, {
                    content: block.content + `{{${variable}}}`,
                  });
                }}
              />
            </div>
            <Textarea
              className="min-h-24 text-xs font-mono"
              value={block.content}
              onChange={(e) => onUpdate(block.id, { content: e.target.value })}
            />
          </div>
        </CardContent>
      )}
    </Card>
  );
}

// --- Variable Injector ---

function VariableInjector({ onInsert }: { onInsert: (variable: string) => void }) {
  const t = useTranslations("prompts.editor");
  return (
    <Select onValueChange={(v) => onInsert(v)}>
      <SelectTrigger className="h-6 w-[160px] text-xs">
        <SelectValue placeholder={t("insertVariable")} />
      </SelectTrigger>
      <SelectContent>
        {VARIABLE_NAMESPACES.map((ns) =>
          ns.keys.map((key) => (
            <SelectItem key={`${ns.ns}.${key}`} value={`${ns.ns}.${key}`}>
              {`{{${ns.ns}.${key}}}`}
            </SelectItem>
          ))
        )}
      </SelectContent>
    </Select>
  );
}

// --- Prompt Preview ---

function PromptPreview({
  rendered,
  loading,
  onRefresh,
}: {
  rendered: RenderedBlock[] | null;
  loading: boolean;
  onRefresh: () => void;
}) {
  const t = useTranslations("prompts.editor");
  if (!rendered) {
    return (
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-medium">{t("previewTitle")}</h3>
          <Button variant="outline" size="sm" onClick={onRefresh} disabled={loading}>
            {loading ? "..." : t("render")}
          </Button>
        </div>
        <p className="text-xs text-muted-foreground">{t("previewHint")}</p>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium">{t("previewTitle")}</h3>
        <Button variant="outline" size="sm" onClick={onRefresh} disabled={loading}>
          {loading ? "..." : t("refresh")}
        </Button>
      </div>
      <div className="space-y-2 max-h-96 overflow-y-auto">
        {rendered.map((block) => (
          <Card key={block.block_id} className={block.trimmed ? "opacity-50" : ""}>
            <CardContent className="p-3">
              <div className="flex items-center gap-2 mb-1">
                <Badge variant="outline" className="text-xs">{block.role}</Badge>
                <span className="text-xs font-medium">{block.title}</span>
                {block.trimmed && (
                  <Badge variant="destructive" className="text-xs">{t("trimmed")}</Badge>
                )}
              </div>
              <pre className="text-xs whitespace-pre-wrap font-mono text-muted-foreground">
                {block.content}
              </pre>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}

// --- Main PromptCanvas ---

export default function PromptCanvas({
  template,
  onRefresh,
}: {
  template: TemplateWithBlocks;
  onRefresh: () => void;
}) {
  const t = useTranslations("prompts.editor");
  const [blocks, setBlocks] = useState<PromptBlock[]>(template.blocks);
  const [preview, setPreview] = useState<RenderedBlock[] | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [saving, setSaving] = useState<string | null>(null);

  // Sync blocks when template changes
  if (template.blocks !== blocks && template.id !== blocks[0]?.template_id) {
    setBlocks(template.blocks);
  }

  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  async function handleDragEnd(event: DragEndEvent) {
    const { active, over } = event;
    if (!over || active.id === over.id) return;

    const oldIndex = blocks.findIndex((b) => b.id === active.id);
    const newIndex = blocks.findIndex((b) => b.id === over.id);
    const reordered = arrayMove(blocks, oldIndex, newIndex);
    setBlocks(reordered);

    try {
      const updated = await reorderBlocks(
        template.id,
        reordered.map((b) => b.id)
      );
      setBlocks(updated);
    } catch {
      setBlocks(template.blocks);
    }
  }

  async function handleUpdateBlock(id: string, data: Partial<PromptBlock>) {
    // Optimistic update
    setBlocks((prev) =>
      prev.map((b) => (b.id === id ? { ...b, ...data } : b))
    );

    setSaving(id);
    try {
      await updateBlock(id, data);
      onRefresh();
    } catch {
      setBlocks(template.blocks);
    } finally {
      setSaving(null);
    }
  }

  async function handleDeleteBlock(id: string) {
    if (!confirm(t("deleteBlockConfirm"))) return;
    setBlocks((prev) => prev.filter((b) => b.id !== id));
    try {
      await deleteBlock(id);
      onRefresh();
    } catch {
      setBlocks(template.blocks);
    }
  }

  async function handleAddBlock() {
    try {
      const newBlock = await createBlock(template.id, {
        title: t("newBlockTitle"),
        content: "",
        order_no: blocks.length,
      });
      setBlocks((prev) => [...prev, newBlock]);
      onRefresh();
    } catch {
      // ignore
    }
  }

  async function handlePreview() {
    setPreviewLoading(true);
    try {
      const result = await renderPreview({ template_id: template.id });
      setPreview(result.rendered_blocks);
    } catch {
      setPreview(null);
    } finally {
      setPreviewLoading(false);
    }
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Left: Block Canvas */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-medium">
            {t("blocksTitle", { count: blocks.length })}
            {saving && (
              <span className="ml-2 text-xs text-muted-foreground">{t("saving")}</span>
            )}
          </h3>
          <Button variant="outline" size="sm" onClick={handleAddBlock}>
            <Plus className="size-3 mr-1" /> {t("addBlock")}
          </Button>
        </div>

        <DndContext
          sensors={sensors}
          collisionDetection={closestCenter}
          onDragEnd={handleDragEnd}
        >
          <SortableContext
            items={blocks.map((b) => b.id)}
            strategy={verticalListSortingStrategy}
          >
            {blocks.map((block) => (
              <SortableBlock
                key={block.id}
                block={block}
                onUpdate={handleUpdateBlock}
                onDelete={handleDeleteBlock}
              />
            ))}
          </SortableContext>
        </DndContext>

        {blocks.length === 0 && (
          <p className="text-sm text-muted-foreground text-center py-8">
            {t("noBlocks")}
          </p>
        )}
      </div>

      {/* Right: Preview */}
      <div>
        <PromptPreview
          rendered={preview}
          loading={previewLoading}
          onRefresh={handlePreview}
        />
      </div>
    </div>
  );
}
