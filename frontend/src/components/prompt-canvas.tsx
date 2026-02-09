"use client";

import { useState, useRef, useEffect, useCallback } from "react";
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
import {
  GripVertical,
  Plus,
  Trash2,
  ChevronDown,
  ChevronUp,
  ChevronsDown,
  ChevronsUp,
  FileText,
  Check,
  AlertCircle,
  MoreHorizontal,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  type PromptBlock,
  type TemplateWithBlocks,
  type RenderPreviewResult,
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

const VARIABLE_REGEX = /(\{\{[\w.]+\}\})/;
const VARIABLE_REGEX_G = /(\{\{[\w.]+\}\})/g;

// --- Save status type ---
type SaveStatus = "idle" | "saving" | "saved" | "error";

// --- Highlight Textarea ---

function HighlightTextarea({
  value,
  onChange,
  className,
}: {
  value: string;
  onChange: (value: string) => void;
  className?: string;
}) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const overlayRef = useRef<HTMLDivElement>(null);

  const handleScroll = useCallback(() => {
    if (textareaRef.current && overlayRef.current) {
      overlayRef.current.scrollTop = textareaRef.current.scrollTop;
      overlayRef.current.scrollLeft = textareaRef.current.scrollLeft;
    }
  }, []);

  const parts = value.split(VARIABLE_REGEX_G);

  return (
    <div className={`relative ${className ?? ""}`}>
      {/* Highlight overlay */}
      <div
        ref={overlayRef}
        className="absolute inset-0 pointer-events-none overflow-hidden whitespace-pre-wrap break-words text-xs font-mono p-2 leading-[1.625]"
        aria-hidden
      >
        {parts.map((part, i) =>
          VARIABLE_REGEX.test(part) ? (
            <span
              key={i}
              className="bg-primary/20 text-primary rounded px-0.5"
            >
              {part}
            </span>
          ) : (
            <span key={i} className="text-transparent">{part}</span>
          )
        )}
      </div>
      {/* Actual textarea */}
      <textarea
        ref={textareaRef}
        className="relative z-10 w-full min-h-24 bg-transparent text-xs font-mono p-2 leading-[1.625] resize-y border rounded-md focus:outline-none focus:ring-1 focus:ring-ring caret-foreground"
        style={{ color: "var(--foreground)" }}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onScroll={handleScroll}
      />
    </div>
  );
}

// --- Sortable Block Item ---

function SortableBlock({
  block,
  expanded,
  onToggleExpand,
  onUpdate,
  onDelete,
  saveStatus,
}: {
  block: PromptBlock;
  expanded: boolean;
  onToggleExpand: () => void;
  onUpdate: (id: string, data: Partial<PromptBlock>) => void;
  onDelete: (id: string) => void;
  saveStatus: SaveStatus;
}) {
  const t = useTranslations("prompts.editor");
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

        {/* Save status indicator */}
        {saveStatus === "saving" && (
          <span className="text-xs text-muted-foreground animate-pulse">{t("saving")}</span>
        )}
        {saveStatus === "saved" && (
          <Check className="size-3.5 text-green-500" />
        )}
        {saveStatus === "error" && (
          <AlertCircle className="size-3.5 text-destructive" />
        )}

        <Switch
          size="sm"
          checked={block.enabled}
          onCheckedChange={(v) => onUpdate(block.id, { enabled: v })}
        />
        <button
          className="text-muted-foreground hover:text-foreground"
          onClick={onToggleExpand}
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
            <HighlightTextarea
              value={block.content}
              onChange={(val) => onUpdate(block.id, { content: val })}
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

// --- Prompt Preview with Token Stats ---

function PromptPreview({
  previewResult,
  loading,
  onRefresh,
}: {
  previewResult: RenderPreviewResult | null;
  loading: boolean;
  onRefresh: () => void;
}) {
  const t = useTranslations("prompts.editor");

  if (!previewResult) {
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

      {/* Token Stats */}
      <div className="flex flex-wrap gap-2">
        <Badge variant="outline" className="text-xs">
          {t("stats.totalChars")}: {previewResult.total_chars}
        </Badge>
        <Badge variant="outline" className="text-xs">
          {t("stats.estimatedTokens")}: {previewResult.estimated_tokens}
        </Badge>
        {previewResult.trimmed && (
          <Badge variant="destructive" className="text-xs">
            {t("stats.trimmedWarning")}
          </Badge>
        )}
      </div>

      <div className="space-y-2 max-h-96 overflow-y-auto">
        {previewResult.rendered_blocks.map((block: RenderedBlock) => (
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

// --- Empty State ---

function EmptyBlocksState({ onAdd }: { onAdd: () => void }) {
  const t = useTranslations("prompts.editor");
  return (
    <div className="flex flex-col items-center justify-center py-16 space-y-4">
      <div className="rounded-full bg-muted p-4">
        <FileText className="size-8 text-muted-foreground" />
      </div>
      <div className="text-center space-y-1">
        <p className="text-sm font-medium">{t("emptyTitle")}</p>
        <p className="text-xs text-muted-foreground">{t("emptyDescription")}</p>
      </div>
      <Button onClick={onAdd}>
        <Plus className="size-4 mr-1" />
        {t("addFirstBlock")}
      </Button>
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
  const [preview, setPreview] = useState<RenderPreviewResult | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());
  const [saveStatuses, setSaveStatuses] = useState<Map<string, SaveStatus>>(new Map());

  // Debounce refs
  const pendingUpdates = useRef<Map<string, Partial<PromptBlock>>>(new Map());
  const debounceTimers = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());

  // Sync blocks when template changes externally
  useEffect(() => {
    setBlocks(template.blocks);
  }, [template]);

  // Cleanup debounce timers and flush pending on unmount
  useEffect(() => {
    return () => {
      // Flush all pending updates
      for (const [blockId, data] of pendingUpdates.current.entries()) {
        updateBlock(blockId, data).catch(() => {});
      }
      pendingUpdates.current.clear();
      for (const timer of debounceTimers.current.values()) {
        clearTimeout(timer);
      }
      debounceTimers.current.clear();
    };
  }, []);

  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  // --- Save status helpers ---
  function setSaveStatus(blockId: string, status: SaveStatus) {
    setSaveStatuses((prev) => new Map(prev).set(blockId, status));
    if (status === "saved") {
      setTimeout(() => {
        setSaveStatuses((prev) => {
          const next = new Map(prev);
          if (next.get(blockId) === "saved") next.delete(blockId);
          return next;
        });
      }, 1500);
    }
  }

  // --- Debounced update ---
  async function flushUpdate(blockId: string) {
    const data = pendingUpdates.current.get(blockId);
    if (!data) return;
    pendingUpdates.current.delete(blockId);

    setSaveStatus(blockId, "saving");
    try {
      await updateBlock(blockId, data);
      setSaveStatus(blockId, "saved");
      onRefresh();
    } catch {
      setSaveStatus(blockId, "error");
      // Revert to template blocks on error
      setBlocks(template.blocks);
    }
  }

  function handleUpdateBlock(id: string, data: Partial<PromptBlock>) {
    // Optimistic update
    setBlocks((prev) =>
      prev.map((b) => (b.id === id ? { ...b, ...data } : b))
    );

    // For boolean toggles (enabled), send immediately
    if ("enabled" in data && Object.keys(data).length === 1) {
      setSaveStatus(id, "saving");
      updateBlock(id, data)
        .then(() => {
          setSaveStatus(id, "saved");
          onRefresh();
        })
        .catch(() => {
          setSaveStatus(id, "error");
          setBlocks(template.blocks);
        });
      return;
    }

    // Merge into pending
    const existing = pendingUpdates.current.get(id) ?? {};
    pendingUpdates.current.set(id, { ...existing, ...data });

    // Reset debounce timer
    const existingTimer = debounceTimers.current.get(id);
    if (existingTimer) clearTimeout(existingTimer);

    debounceTimers.current.set(
      id,
      setTimeout(() => {
        debounceTimers.current.delete(id);
        flushUpdate(id);
      }, 500)
    );
  }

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

  async function handleDeleteBlock(id: string) {
    if (!confirm(t("deleteBlockConfirm"))) return;
    setBlocks((prev) => prev.filter((b) => b.id !== id));
    setExpandedIds((prev) => {
      const next = new Set(prev);
      next.delete(id);
      return next;
    });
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
      setExpandedIds((prev) => new Set(prev).add(newBlock.id));
      onRefresh();
    } catch {
      // ignore
    }
  }

  async function handlePreview() {
    setPreviewLoading(true);
    try {
      const result = await renderPreview({ template_id: template.id });
      setPreview(result);
    } catch {
      setPreview(null);
    } finally {
      setPreviewLoading(false);
    }
  }

  // --- Expand/Collapse all ---
  function handleExpandAll() {
    setExpandedIds(new Set(blocks.map((b) => b.id)));
  }

  function handleCollapseAll() {
    setExpandedIds(new Set());
  }

  function toggleExpand(id: string) {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  // --- Batch enable/disable ---
  async function handleBatchToggle(enabled: boolean) {
    // Optimistic update
    setBlocks((prev) => prev.map((b) => ({ ...b, enabled })));

    const results = await Promise.allSettled(
      blocks.map((b) => updateBlock(b.id, { enabled }))
    );

    const anyFailed = results.some((r) => r.status === "rejected");
    if (anyFailed) {
      // Reload from server
      onRefresh();
    } else {
      onRefresh();
    }
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Left: Block Canvas */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-medium">
            {t("blocksTitle", { count: blocks.length })}
          </h3>
          <div className="flex items-center gap-1">
            {blocks.length > 0 && (
              <>
                <Button variant="ghost" size="sm" onClick={handleExpandAll} title={t("expandAll")}>
                  <ChevronsDown className="size-3.5" />
                </Button>
                <Button variant="ghost" size="sm" onClick={handleCollapseAll} title={t("collapseAll")}>
                  <ChevronsUp className="size-3.5" />
                </Button>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button variant="ghost" size="sm">
                      <MoreHorizontal className="size-3.5" />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem onClick={() => handleBatchToggle(true)}>
                      {t("enableAll")}
                    </DropdownMenuItem>
                    <DropdownMenuItem onClick={() => handleBatchToggle(false)}>
                      {t("disableAll")}
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </>
            )}
            <Button variant="outline" size="sm" onClick={handleAddBlock}>
              <Plus className="size-3 mr-1" /> {t("addBlock")}
            </Button>
          </div>
        </div>

        {blocks.length === 0 ? (
          <EmptyBlocksState onAdd={handleAddBlock} />
        ) : (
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
                  expanded={expandedIds.has(block.id)}
                  onToggleExpand={() => toggleExpand(block.id)}
                  onUpdate={handleUpdateBlock}
                  onDelete={handleDeleteBlock}
                  saveStatus={saveStatuses.get(block.id) ?? "idle"}
                />
              ))}
            </SortableContext>
          </DndContext>
        )}
      </div>

      {/* Right: Preview */}
      <div>
        <PromptPreview
          previewResult={preview}
          loading={previewLoading}
          onRefresh={handlePreview}
        />
      </div>
    </div>
  );
}
