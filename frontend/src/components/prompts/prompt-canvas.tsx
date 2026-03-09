"use client";

import {
  useState,
  useRef,
  useEffect,
  useCallback,
  useImperativeHandle,
  forwardRef,
} from "react";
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
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { ChevronsDown, ChevronsUp, MoreHorizontal, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ApiError } from "@/lib/api";
import {
  type PromptBlock,
  type TemplateWithBlocks,
  type RenderPreviewResult,
  createBlock,
  updateBlock,
  deleteBlock,
  reorderBlocks,
  renderPreview,
} from "@/hooks/use-prompts";
import { InlineBlockCard, type SaveStatus } from "./inline-block-card";
import { PromptPreview, EmptyBlocksState } from "./prompt-preview";

export interface PromptCanvasRef {
  flushPendingSaves: () => Promise<void>;
}

const PromptCanvas = forwardRef<
  PromptCanvasRef,
  {
    template: TemplateWithBlocks;
    characterId?: string;
    readOnly?: boolean;
    onRefresh?: () => void;
  }
>(function PromptCanvas({ template, characterId, readOnly, onRefresh }, ref) {
  const t = useTranslations("prompts.editor");
  const [blocks, setBlocks] = useState<PromptBlock[]>(template.blocks);
  const [preview, setPreview] = useState<RenderPreviewResult | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());
  const [saveStatuses, setSaveStatuses] = useState<Map<string, SaveStatus>>(
    new Map()
  );
  const [addBlockError, setAddBlockError] = useState<string | null>(null);
  const [addingBlock, setAddingBlock] = useState(false);
  const committedBlocksRef = useRef<PromptBlock[]>(template.blocks);

  // Debounce refs
  const pendingUpdates = useRef<Map<string, Partial<PromptBlock>>>(new Map());
  const debounceTimers = useRef<Map<string, ReturnType<typeof setTimeout>>>(
    new Map()
  );
  const previewTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Sync blocks when template changes externally
  useEffect(() => {
    setBlocks(template.blocks);
    committedBlocksRef.current = template.blocks;
    setAddBlockError(null);
  }, [template]);

  const rollbackToCommitted = useCallback(() => {
    setBlocks(committedBlocksRef.current);
  }, []);

  // --- Auto-refresh preview ---
  const schedulePreviewRefresh = useCallback(() => {
    if (previewTimer.current) clearTimeout(previewTimer.current);
    previewTimer.current = setTimeout(async () => {
      previewTimer.current = null;
      setPreviewLoading(true);
      try {
        const result = await renderPreview({
          template_id: template.id,
          ...(characterId ? { character_id: characterId } : {}),
        });
        setPreview(result);
      } catch {
        setPreview(null);
      } finally {
        setPreviewLoading(false);
      }
    }, 800);
  }, [template.id, characterId]);

  // Auto-load preview on template change
  useEffect(() => {
    setPreview(null);
    schedulePreviewRefresh();
    return () => {
      if (previewTimer.current) clearTimeout(previewTimer.current);
    };
  }, [template.id, schedulePreviewRefresh]);

  // --- flushPendingSaves (exposed via ref) ---
  const flushAllPending = useCallback(async () => {
    // Clear all debounce timers
    for (const timer of debounceTimers.current.values()) {
      clearTimeout(timer);
    }
    debounceTimers.current.clear();

    // Flush all pending updates
    const promises: Promise<void>[] = [];
    for (const [blockId, data] of pendingUpdates.current.entries()) {
      promises.push(
        updateBlock(blockId, data).then(() => {}).catch(() => {})
      );
    }
    pendingUpdates.current.clear();
    await Promise.allSettled(promises);
  }, []);

  useImperativeHandle(
    ref,
    () => ({
      flushPendingSaves: flushAllPending,
    }),
    [flushAllPending]
  );

  // Cleanup debounce timers and flush pending on unmount
  useEffect(() => {
    const pendingEntries = pendingUpdates.current;
    const debounceEntries = debounceTimers.current;

    return () => {
      // Flush all pending updates
      for (const [blockId, data] of pendingEntries.entries()) {
        updateBlock(blockId, data).catch(() => {});
      }
      pendingEntries.clear();
      for (const timer of debounceEntries.values()) {
        clearTimeout(timer);
      }
      debounceEntries.clear();
      if (previewTimer.current) clearTimeout(previewTimer.current);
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
      const updated = await updateBlock(blockId, data);
      committedBlocksRef.current = committedBlocksRef.current.map((b) =>
        b.id === blockId ? updated : b
      );
      setBlocks((prev) => prev.map((b) => (b.id === blockId ? updated : b)));
      setSaveStatus(blockId, "saved");
      schedulePreviewRefresh();
    } catch {
      setSaveStatus(blockId, "error");
      rollbackToCommitted();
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
        .then((updated) => {
          committedBlocksRef.current = committedBlocksRef.current.map((b) =>
            b.id === id ? updated : b
          );
          setBlocks((prev) => prev.map((b) => (b.id === id ? updated : b)));
          setSaveStatus(id, "saved");
          schedulePreviewRefresh();
        })
        .catch(() => {
          setSaveStatus(id, "error");
          rollbackToCommitted();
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
      committedBlocksRef.current = updated;
      setBlocks(updated);
      schedulePreviewRefresh();
    } catch {
      rollbackToCommitted();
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
      committedBlocksRef.current = committedBlocksRef.current.filter(
        (block) => block.id !== id
      );
      schedulePreviewRefresh();
    } catch {
      rollbackToCommitted();
    }
  }

  async function handleAddBlock() {
    if (addingBlock) return;

    setAddingBlock(true);
    setAddBlockError(null);
    try {
      const newBlock = await createBlock(template.id, {
        title: t("newBlockTitle"),
        content: " ",
        order_no: blocks.length,
      });
      committedBlocksRef.current = [...committedBlocksRef.current, newBlock];
      setBlocks((prev) => [...prev, newBlock]);
      setExpandedIds((prev) => new Set(prev).add(newBlock.id));
      schedulePreviewRefresh();
    } catch (error) {
      if (error instanceof ApiError && error.message.trim()) {
        setAddBlockError(error.message);
      } else {
        setAddBlockError(t("saveFailed"));
      }
    } finally {
      setAddingBlock(false);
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
      rollbackToCommitted();
      onRefresh?.();
    } else {
      committedBlocksRef.current = committedBlocksRef.current.map((b) => ({
        ...b,
        enabled,
      }));
    }
    schedulePreviewRefresh();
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
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleExpandAll}
                  title={t("expandAll")}
                >
                  <ChevronsDown className="size-3.5" />
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleCollapseAll}
                  title={t("collapseAll")}
                >
                  <ChevronsUp className="size-3.5" />
                </Button>
                {!readOnly && (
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
                )}
              </>
            )}
            {!readOnly && (
              <Button
                variant="outline"
                size="sm"
                onClick={handleAddBlock}
                disabled={addingBlock}
              >
                <Plus className="size-3 mr-1" /> {t("addBlock")}
              </Button>
            )}
          </div>
        </div>

        {addBlockError && (
          <p className="text-xs text-destructive">{addBlockError}</p>
        )}

        {blocks.length === 0 ? (
          readOnly ? null : <EmptyBlocksState onAdd={handleAddBlock} />
        ) : readOnly ? (
          blocks.map((block) => (
            <InlineBlockCard
              key={block.id}
              block={block}
              readOnly
              scope={template.scope}
              expanded={expandedIds.has(block.id)}
              onToggleExpand={() => toggleExpand(block.id)}
              onUpdate={handleUpdateBlock}
              onDelete={handleDeleteBlock}
              saveStatus={saveStatuses.get(block.id) ?? "idle"}
            />
          ))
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
                <InlineBlockCard
                  key={block.id}
                  block={block}
                  scope={template.scope}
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
        />
      </div>
    </div>
  );
});

export default PromptCanvas;
export { PromptCanvas };
