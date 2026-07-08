"use client";

import {
  useState,
  useRef,
  useId,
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
import { ChevronsDown, ChevronsUp, Loader2, MoreHorizontal, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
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

interface PromptCanvasAlertMessage {
  title: string;
  detail: string;
}

interface PendingDeleteBlock {
  id: string;
  title: string;
}

function resolvePromptCanvasErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

function PromptCanvasInlineAlert({ title, detail }: PromptCanvasAlertMessage) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-live="assertive"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
    >
      <p id={titleId} className="font-medium">{title}</p>
      <p id={detailId}>{detail}</p>
    </div>
  );
}

const SAVE_STATUS_CONFIRMATION_MS = 1500;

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
  const tc = useTranslations("common");
  const [blocks, setBlocks] = useState<PromptBlock[]>(template.blocks);
  const [preview, setPreview] = useState<RenderPreviewResult | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());
  const [saveStatuses, setSaveStatuses] = useState<Map<string, SaveStatus>>(
    new Map()
  );
  const [editorError, setEditorError] = useState<PromptCanvasAlertMessage | null>(null);
  const [addBlockError, setAddBlockError] = useState<PromptCanvasAlertMessage | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<PendingDeleteBlock | null>(null);
  const [addingBlock, setAddingBlock] = useState(false);
  const [batchUpdating, setBatchUpdating] = useState(false);
  const [reordering, setReordering] = useState(false);
  const [deletingBlock, setDeletingBlock] = useState<PendingDeleteBlock | null>(null);
  const structureSaving =
    addingBlock || batchUpdating || reordering || deletingBlock !== null;
  const addBlockText = addingBlock ? t("addingBlock") : t("addBlock");
  const addBlockLabel = addingBlock
    ? t("addingBlockFor", { name: template.name })
    : t("addBlockFor", { name: template.name });
  const batchActionsLabel = batchUpdating ? t("updatingBlocks") : t("batchActions");
  const reorderStatusLabel = t("reorderingBlocksFor", { name: template.name });
  const deleteStatusLabel = deletingBlock
    ? t("deletingBlockFor", { title: deletingBlock.title })
    : t("deletingBlock");
  const expandAllBlocksLabel = t("expandAllBlocks");
  const collapseAllBlocksLabel = t("collapseAllBlocks");
  const blockLayoutControlsLockedTitle = t("blockLayoutControlsLocked");
  const enableAllBlocksLabel = t("enableAllBlocks");
  const disableAllBlocksLabel = t("disableAllBlocks");
  const expandedBlockCount = blocks.filter((block) => expandedIds.has(block.id)).length;
  const allBlocksExpanded = blocks.length > 0 && expandedBlockCount === blocks.length;
  const allBlocksCollapsed = expandedBlockCount === 0;
  const allBlocksEnabled = blocks.length > 0 && blocks.every((block) => block.enabled);
  const allBlocksDisabled = blocks.length > 0 && blocks.every((block) => !block.enabled);
  const expandAllBlocksTitle = structureSaving
    ? blockLayoutControlsLockedTitle
    : allBlocksExpanded
      ? t("allBlocksAlreadyExpanded")
      : expandAllBlocksLabel;
  const collapseAllBlocksTitle = structureSaving
    ? blockLayoutControlsLockedTitle
    : allBlocksCollapsed
      ? t("allBlocksAlreadyCollapsed")
      : collapseAllBlocksLabel;
  const enableAllBlocksTitle = allBlocksEnabled
    ? t("allBlocksAlreadyEnabled")
    : enableAllBlocksLabel;
  const disableAllBlocksTitle = allBlocksDisabled
    ? t("allBlocksAlreadyDisabled")
    : disableAllBlocksLabel;
  const deleteDialogTitle = deleteTarget
    ? t("deleteBlockConfirmFor", { title: deleteTarget.title })
    : t("deleteBlockConfirm");
  const deleteDialogDescription = deleteTarget
    ? t("deleteBlockConfirmDescriptionFor", { title: deleteTarget.title })
    : t("deleteBlockConfirm");
  const committedBlocksRef = useRef<PromptBlock[]>(template.blocks);
  const templateIdRef = useRef(template.id);
  templateIdRef.current = template.id;
  const previousTemplateIdRef = useRef(template.id);
  const batchRequestSeqRef = useRef(0);
  const activeBatchRequestRef = useRef<number | null>(null);
  const addBlockRequestSeqRef = useRef(0);
  const activeAddBlockRequestRef = useRef<number | null>(null);
  const deleteRequestSeqRef = useRef(0);
  const activeDeleteRequestRef = useRef<number | null>(null);
  const reorderRequestSeqRef = useRef(0);
  const activeReorderRequestRef = useRef<number | null>(null);
  const previewRequestSeqRef = useRef(0);
  const activePreviewRequestRef = useRef<number | null>(null);
  const blockSaveRequestSeqRef = useRef(0);
  const activeBlockSaveRequestRef = useRef<Map<string, number>>(new Map());

  // Debounce refs
  const pendingUpdates = useRef<Map<string, Partial<PromptBlock>>>(new Map());
  const debounceTimers = useRef<Map<string, ReturnType<typeof setTimeout>>>(
    new Map()
  );
  const previewTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const saveStatusTimers = useRef<Map<string, ReturnType<typeof setTimeout>>>(
    new Map()
  );

  const rollbackToCommitted = useCallback(() => {
    setBlocks(committedBlocksRef.current);
  }, []);

  const startBlockSaveRequest = useCallback((blockId: string) => {
    const requestSeq = blockSaveRequestSeqRef.current + 1;
    blockSaveRequestSeqRef.current = requestSeq;
    activeBlockSaveRequestRef.current.set(blockId, requestSeq);
    return requestSeq;
  }, []);

  const isCurrentBlockSaveRequest = useCallback(
    (blockId: string, requestSeq: number) =>
      activeBlockSaveRequestRef.current.get(blockId) === requestSeq,
    []
  );

  const clearBlockSaveRequest = useCallback((blockId: string, requestSeq: number) => {
    if (activeBlockSaveRequestRef.current.get(blockId) === requestSeq) {
      activeBlockSaveRequestRef.current.delete(blockId);
    }
  }, []);

  const clearSaveStatusTimer = useCallback((blockId: string) => {
    const timer = saveStatusTimers.current.get(blockId);
    if (!timer) return;

    clearTimeout(timer);
    saveStatusTimers.current.delete(blockId);
  }, []);

  const clearAllSaveStatusTimers = useCallback(() => {
    for (const timer of saveStatusTimers.current.values()) {
      clearTimeout(timer);
    }
    saveStatusTimers.current.clear();
  }, []);

  const pruneSaveStatusesToBlocks = useCallback(
    (nextBlocks: readonly PromptBlock[]) => {
      const blockIds = new Set(nextBlocks.map((block) => block.id));

      for (const blockId of Array.from(saveStatusTimers.current.keys())) {
        if (!blockIds.has(blockId)) {
          clearSaveStatusTimer(blockId);
        }
      }

      setSaveStatuses((prev) => {
        const next = new Map(prev);
        let changed = false;
        for (const blockId of prev.keys()) {
          if (!blockIds.has(blockId)) {
            next.delete(blockId);
            changed = true;
          }
        }
        return changed ? next : prev;
      });
    },
    [clearSaveStatusTimer]
  );

  const clearSaveStatus = useCallback(
    (blockId: string) => {
      clearSaveStatusTimer(blockId);
      setSaveStatuses((prev) => {
        if (!prev.has(blockId)) return prev;

        const next = new Map(prev);
        next.delete(blockId);
        return next;
      });
    },
    [clearSaveStatusTimer]
  );

  const setSaveStatus = useCallback(
    (blockId: string, status: SaveStatus) => {
      clearSaveStatusTimer(blockId);
      setSaveStatuses((prev) => new Map(prev).set(blockId, status));
      if (status === "saved") {
        const timer = setTimeout(() => {
          saveStatusTimers.current.delete(blockId);
          setSaveStatuses((prev) => {
            if (prev.get(blockId) !== "saved") return prev;

            const next = new Map(prev);
            next.delete(blockId);
            return next;
          });
        }, SAVE_STATUS_CONFIRMATION_MS);
        saveStatusTimers.current.set(blockId, timer);
      }
    },
    [clearSaveStatusTimer]
  );

  const consumePendingBlockUpdate = useCallback((blockId: string) => {
    const pendingData = pendingUpdates.current.get(blockId);
    const existingTimer = debounceTimers.current.get(blockId);
    if (existingTimer) clearTimeout(existingTimer);

    debounceTimers.current.delete(blockId);
    pendingUpdates.current.delete(blockId);
    return pendingData;
  }, []);

  const cancelPendingBlockSave = useCallback(
    (blockId: string) => {
      consumePendingBlockUpdate(blockId);
      activeBlockSaveRequestRef.current.delete(blockId);
      clearSaveStatus(blockId);
    },
    [clearSaveStatus, consumePendingBlockUpdate]
  );

  const cancelAllPendingBlockSaves = useCallback(() => {
    for (const timer of debounceTimers.current.values()) {
      clearTimeout(timer);
    }
    debounceTimers.current.clear();
    pendingUpdates.current.clear();
    activeBlockSaveRequestRef.current.clear();
    clearAllSaveStatusTimers();
    setSaveStatuses(new Map());
  }, [clearAllSaveStatusTimers]);

  // --- Auto-refresh preview ---
  const schedulePreviewRefresh = useCallback(() => {
    if (previewTimer.current) clearTimeout(previewTimer.current);
    const requestTemplateId = template.id;
    const requestSeq = previewRequestSeqRef.current + 1;
    previewRequestSeqRef.current = requestSeq;
    activePreviewRequestRef.current = requestSeq;
    setPreviewError(null);
    setPreviewLoading(true);
    previewTimer.current = setTimeout(async () => {
      previewTimer.current = null;

      const isCurrentPreviewRequest = () =>
        activePreviewRequestRef.current === requestSeq &&
        templateIdRef.current === requestTemplateId;

      try {
        const result = await renderPreview({
          template_id: requestTemplateId,
          ...(characterId ? { character_id: characterId } : {}),
        });
        if (!isCurrentPreviewRequest()) return;

        setPreview(result);
        setPreviewError(null);
      } catch (error) {
        if (!isCurrentPreviewRequest()) return;
        setPreviewError(resolvePromptCanvasErrorMessage(error, t("previewFailed")));
      } finally {
        if (activePreviewRequestRef.current === requestSeq) {
          activePreviewRequestRef.current = null;
          setPreviewLoading(false);
        }
      }
    }, 800);
  }, [template.id, characterId, t]);

  // Sync external template state and refresh the preview source together.
  useEffect(() => {
    const templateChanged = previousTemplateIdRef.current !== template.id;
    previousTemplateIdRef.current = template.id;

    setBlocks(template.blocks);
    committedBlocksRef.current = template.blocks;
    setDeleteTarget(null);
    setAddBlockError(null);
    setEditorError(null);
    activeBatchRequestRef.current = null;
    setBatchUpdating(false);
    activeAddBlockRequestRef.current = null;
    setAddingBlock(false);
    activeReorderRequestRef.current = null;
    setReordering(false);
    activeDeleteRequestRef.current = null;
    setDeletingBlock(null);
    if (templateChanged) {
      cancelAllPendingBlockSaves();
      setPreview(null);
    } else {
      pruneSaveStatusesToBlocks(template.blocks);
    }
    schedulePreviewRefresh();
    return () => {
      if (previewTimer.current) {
        clearTimeout(previewTimer.current);
        previewTimer.current = null;
      }
    };
  }, [
    template,
    schedulePreviewRefresh,
    cancelAllPendingBlockSaves,
    pruneSaveStatusesToBlocks,
  ]);

  // --- flushPendingSaves (exposed via ref) ---
  const flushAllPending = useCallback(async () => {
    // Clear all debounce timers
    for (const timer of debounceTimers.current.values()) {
      clearTimeout(timer);
    }
    debounceTimers.current.clear();

    const pendingEntries = Array.from(pendingUpdates.current.entries()).map(
      ([blockId, data]) => ({
        blockId,
        data,
        requestSeq: startBlockSaveRequest(blockId),
      })
    );
    if (pendingEntries.length === 0) return;

    pendingUpdates.current.clear();
    setEditorError(null);
    for (const { blockId } of pendingEntries) {
      setSaveStatus(blockId, "saving");
    }

    const results = await Promise.all(
      pendingEntries.map(async ({ blockId, data, requestSeq }) => {
        try {
          return {
            status: "fulfilled" as const,
            blockId,
            requestSeq,
            updated: await updateBlock(blockId, data),
          };
        } catch (reason) {
          return {
            status: "rejected" as const,
            blockId,
            requestSeq,
            reason,
          };
        }
      })
    );
    const fulfilled = results.filter(
      (result) =>
        result.status === "fulfilled" &&
        isCurrentBlockSaveRequest(result.blockId, result.requestSeq)
    );
    if (fulfilled.length > 0) {
      const updatedById = new Map(
        fulfilled.map((result) => [result.blockId, result.updated])
      );
      committedBlocksRef.current = committedBlocksRef.current.map((block) =>
        updatedById.get(block.id) ?? block
      );
      setBlocks((prev) => prev.map((block) => updatedById.get(block.id) ?? block));
      for (const result of fulfilled) {
        setSaveStatus(result.blockId, "saved");
        clearBlockSaveRequest(result.blockId, result.requestSeq);
      }
      schedulePreviewRefresh();
    }

    const failed = results.find(
      (result) =>
        result.status === "rejected" &&
        isCurrentBlockSaveRequest(result.blockId, result.requestSeq)
    );
    if (failed?.status === "rejected") {
      const message = resolvePromptCanvasErrorMessage(failed.reason, t("saveFailed"));
      for (const result of results) {
        if (
          result.status === "rejected" &&
          isCurrentBlockSaveRequest(result.blockId, result.requestSeq)
        ) {
          setSaveStatus(result.blockId, "error");
          clearBlockSaveRequest(result.blockId, result.requestSeq);
        }
      }
      setEditorError({ title: t("saveFailed"), detail: message });
      rollbackToCommitted();
      throw failed.reason instanceof Error ? failed.reason : new Error(message);
    }
  }, [
    clearBlockSaveRequest,
    isCurrentBlockSaveRequest,
    rollbackToCommitted,
    schedulePreviewRefresh,
    setSaveStatus,
    startBlockSaveRequest,
    t,
  ]);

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
    const activeBlockSaveRequests = activeBlockSaveRequestRef.current;

    return () => {
      // Flush all pending updates
      for (const [blockId, data] of pendingEntries.entries()) {
        updateBlock(blockId, data).catch((error) => {
          console.error("Pending prompt block update failed", error);
        });
      }
      pendingEntries.clear();
      for (const timer of debounceEntries.values()) {
        clearTimeout(timer);
      }
      debounceEntries.clear();
      activeBlockSaveRequests.clear();
      if (previewTimer.current) clearTimeout(previewTimer.current);
      clearAllSaveStatusTimers();
    };
  }, [clearAllSaveStatusTimers]);

  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  // --- Debounced update ---
  async function flushUpdate(blockId: string) {
    const data = pendingUpdates.current.get(blockId);
    if (!data) return;
    pendingUpdates.current.delete(blockId);

    const requestSeq = startBlockSaveRequest(blockId);
    setSaveStatus(blockId, "saving");
    setEditorError(null);
    try {
      const updated = await updateBlock(blockId, data);
      if (!isCurrentBlockSaveRequest(blockId, requestSeq)) return;

      committedBlocksRef.current = committedBlocksRef.current.map((b) =>
        b.id === blockId ? updated : b
      );
      setBlocks((prev) => prev.map((b) => (b.id === blockId ? updated : b)));
      setSaveStatus(blockId, "saved");
      clearBlockSaveRequest(blockId, requestSeq);
      schedulePreviewRefresh();
    } catch (error) {
      if (!isCurrentBlockSaveRequest(blockId, requestSeq)) return;

      setSaveStatus(blockId, "error");
      clearBlockSaveRequest(blockId, requestSeq);
      setEditorError({
        title: t("saveFailed"),
        detail: resolvePromptCanvasErrorMessage(error, t("saveFailed")),
      });
      rollbackToCommitted();
    }
  }

  function handleUpdateBlock(id: string, data: Partial<PromptBlock>) {
    if (structureSaving) return;

    // Optimistic update
    setBlocks((prev) =>
      prev.map((b) => (b.id === id ? { ...b, ...data } : b))
    );

    // For boolean toggles (enabled), send immediately
    if ("enabled" in data && Object.keys(data).length === 1) {
      const pendingData = consumePendingBlockUpdate(id);
      const updateData = pendingData ? { ...pendingData, ...data } : data;

      const requestSeq = startBlockSaveRequest(id);
      setSaveStatus(id, "saving");
      setEditorError(null);
      updateBlock(id, updateData)
        .then((updated) => {
          if (!isCurrentBlockSaveRequest(id, requestSeq)) return;

          committedBlocksRef.current = committedBlocksRef.current.map((b) =>
            b.id === id ? updated : b
          );
          setBlocks((prev) => prev.map((b) => (b.id === id ? updated : b)));
          setSaveStatus(id, "saved");
          clearBlockSaveRequest(id, requestSeq);
          schedulePreviewRefresh();
        })
        .catch((error) => {
          if (!isCurrentBlockSaveRequest(id, requestSeq)) return;

          setSaveStatus(id, "error");
          clearBlockSaveRequest(id, requestSeq);
          setEditorError({
            title: t("saveFailed"),
            detail: resolvePromptCanvasErrorMessage(error, t("saveFailed")),
          });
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
    if (activeReorderRequestRef.current !== null || structureSaving) return;

    const { active, over } = event;
    if (!over || active.id === over.id) return;

    const oldIndex = blocks.findIndex((block) => block.id === active.id);
    const newIndex = blocks.findIndex((block) => block.id === over.id);
    if (oldIndex < 0 || newIndex < 0) return;

    const requestTemplateId = template.id;
    const requestSeq = reorderRequestSeqRef.current + 1;
    reorderRequestSeqRef.current = requestSeq;
    activeReorderRequestRef.current = requestSeq;
    setReordering(true);

    const isCurrentReorderRequest = () =>
      activeReorderRequestRef.current === requestSeq &&
      templateIdRef.current === requestTemplateId;

    setEditorError(null);

    try {
      try {
        await flushAllPending();
      } catch {
        return;
      }
      if (!isCurrentReorderRequest()) return;

      const currentBlocks = committedBlocksRef.current;
      const currentOldIndex = currentBlocks.findIndex(
        (block) => block.id === active.id
      );
      const currentNewIndex = currentBlocks.findIndex(
        (block) => block.id === over.id
      );
      if (currentOldIndex < 0 || currentNewIndex < 0) return;

      const reordered = arrayMove(currentBlocks, currentOldIndex, currentNewIndex);
      setBlocks(reordered);

      const updated = await reorderBlocks(
        template.id,
        reordered.map((b) => b.id)
      );
      if (!isCurrentReorderRequest()) return;

      committedBlocksRef.current = updated;
      setBlocks(updated);
      schedulePreviewRefresh();
    } catch (error) {
      if (!isCurrentReorderRequest()) return;

      setEditorError({
        title: t("reorderFailed"),
        detail: resolvePromptCanvasErrorMessage(error, t("reorderFailed")),
      });
      rollbackToCommitted();
    } finally {
      if (activeReorderRequestRef.current === requestSeq) {
        activeReorderRequestRef.current = null;
        setReordering(false);
      }
    }
  }

  function handleDeleteBlock(id: string, title: string) {
    if (structureSaving) return;

    setDeleteTarget({ id, title });
  }

  async function confirmDeleteBlock() {
    if (!deleteTarget || activeDeleteRequestRef.current !== null) return;

    const { id, title } = deleteTarget;
    const requestTemplateId = template.id;
    const requestSeq = deleteRequestSeqRef.current + 1;
    deleteRequestSeqRef.current = requestSeq;
    activeDeleteRequestRef.current = requestSeq;
    setDeleteTarget(null);
    cancelPendingBlockSave(id);
    setEditorError(null);
    setDeletingBlock({ id, title });

    const isCurrentDeleteRequest = () =>
      activeDeleteRequestRef.current === requestSeq &&
      templateIdRef.current === requestTemplateId;

    try {
      try {
        await flushAllPending();
      } catch {
        return;
      }
      if (!isCurrentDeleteRequest()) return;

      setBlocks((prev) => prev.filter((b) => b.id !== id));
      setExpandedIds((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
      await deleteBlock(id);
      if (!isCurrentDeleteRequest()) return;

      committedBlocksRef.current = committedBlocksRef.current.filter(
        (block) => block.id !== id
      );
      activeBlockSaveRequestRef.current.delete(id);
      clearSaveStatus(id);
      schedulePreviewRefresh();
    } catch (error) {
      if (!isCurrentDeleteRequest()) return;

      setEditorError({
        title: t("deleteBlockFailed"),
        detail: resolvePromptCanvasErrorMessage(error, t("deleteBlockFailed")),
      });
      rollbackToCommitted();
    } finally {
      if (activeDeleteRequestRef.current === requestSeq) {
        activeDeleteRequestRef.current = null;
        setDeletingBlock(null);
      }
    }
  }

  async function handleAddBlock() {
    if (activeAddBlockRequestRef.current !== null || structureSaving) return;

    const requestTemplateId = template.id;
    const requestSeq = addBlockRequestSeqRef.current + 1;
    addBlockRequestSeqRef.current = requestSeq;
    activeAddBlockRequestRef.current = requestSeq;
    setAddingBlock(true);
    setAddBlockError(null);
    setEditorError(null);

    const isCurrentAddBlockRequest = () =>
      activeAddBlockRequestRef.current === requestSeq &&
      templateIdRef.current === requestTemplateId;

    try {
      try {
        await flushAllPending();
      } catch {
        return;
      }
      if (!isCurrentAddBlockRequest()) return;

      const newBlock = await createBlock(requestTemplateId, {
        title: t("newBlockTitle"),
        content: " ",
        order_no: committedBlocksRef.current.length,
      });
      if (!isCurrentAddBlockRequest()) return;

      committedBlocksRef.current = [...committedBlocksRef.current, newBlock];
      setBlocks((prev) => [...prev, newBlock]);
      setExpandedIds((prev) => new Set(prev).add(newBlock.id));
      schedulePreviewRefresh();
    } catch (error) {
      if (!isCurrentAddBlockRequest()) return;

      setAddBlockError({
        title: t("addBlockFailed"),
        detail: resolvePromptCanvasErrorMessage(error, t("addBlockFailed")),
      });
    } finally {
      if (activeAddBlockRequestRef.current === requestSeq) {
        activeAddBlockRequestRef.current = null;
        setAddingBlock(false);
      }
    }
  }

  // --- Expand/Collapse all ---
  function handleExpandAll() {
    if (structureSaving) return;

    setExpandedIds(new Set(blocks.map((b) => b.id)));
  }

  function handleCollapseAll() {
    if (structureSaving) return;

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
    if (activeBatchRequestRef.current !== null || structureSaving) return;
    if ((enabled && allBlocksEnabled) || (!enabled && allBlocksDisabled)) return;

    const requestTemplateId = template.id;
    const requestSeq = batchRequestSeqRef.current + 1;
    batchRequestSeqRef.current = requestSeq;
    activeBatchRequestRef.current = requestSeq;
    setBatchUpdating(true);

    const isCurrentBatchRequest = () =>
      activeBatchRequestRef.current === requestSeq &&
      templateIdRef.current === requestTemplateId;

    // Optimistic update
    setBlocks((prev) => prev.map((b) => ({ ...b, enabled })));
    setEditorError(null);

    const batchUpdates = blocks.map((block) => {
      const pendingData = consumePendingBlockUpdate(block.id);
      return {
        blockId: block.id,
        data: pendingData ? { ...pendingData, enabled } : { enabled },
        requestSeq: startBlockSaveRequest(block.id),
      };
    });
    for (const { blockId } of batchUpdates) {
      setSaveStatus(blockId, "saving");
    }

    try {
      const results = await Promise.all(
        batchUpdates.map(async ({ blockId, data, requestSeq }) => {
          try {
            return {
              status: "fulfilled" as const,
              blockId,
              requestSeq,
              updated: await updateBlock(blockId, data),
            };
          } catch (reason) {
            return {
              status: "rejected" as const,
              blockId,
              requestSeq,
              reason,
            };
          }
        })
      );
      const currentResults = results.filter((result) =>
        isCurrentBlockSaveRequest(result.blockId, result.requestSeq)
      );
      if (!isCurrentBatchRequest()) {
        for (const result of currentResults) {
          clearSaveStatus(result.blockId);
          clearBlockSaveRequest(result.blockId, result.requestSeq);
        }
        return;
      }

      const failed = currentResults.find((r) => r.status === "rejected");
      if (failed?.status === "rejected") {
        setEditorError({
          title: t("batchUpdateFailed"),
          detail: resolvePromptCanvasErrorMessage(failed.reason, t("batchUpdateFailed")),
        });
        for (const result of currentResults) {
          if (result.status === "rejected") {
            setSaveStatus(result.blockId, "error");
          } else {
            clearSaveStatus(result.blockId);
          }
          clearBlockSaveRequest(result.blockId, result.requestSeq);
        }
        rollbackToCommitted();
        onRefresh?.();
      } else {
        const fulfilled = currentResults.filter(
          (result) => result.status === "fulfilled"
        );
        const updatedBlocksById = new Map(
          fulfilled.map((result) => [result.updated.id, result.updated])
        );
        committedBlocksRef.current = committedBlocksRef.current.map((b) =>
          updatedBlocksById.get(b.id) ?? b
        );
        setBlocks((prev) =>
          prev.map((b) => updatedBlocksById.get(b.id) ?? b)
        );
        for (const result of fulfilled) {
          setSaveStatus(result.blockId, "saved");
          clearBlockSaveRequest(result.blockId, result.requestSeq);
        }
      }
      schedulePreviewRefresh();
    } finally {
      if (activeBatchRequestRef.current === requestSeq) {
        activeBatchRequestRef.current = null;
        setBatchUpdating(false);
      }
    }
  }

  return (
    <>
      <AlertDialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open) setDeleteTarget(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{deleteDialogTitle}</AlertDialogTitle>
            <AlertDialogDescription>
              {deleteDialogDescription}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel title={tc("cancel")}>
              {tc("cancel")}
            </AlertDialogCancel>
            <Button
              type="button"
              variant="destructive"
              onClick={() => void confirmDeleteBlock()}
              title={tc("delete")}
            >
              {tc("delete")}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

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
                    disabled={structureSaving || allBlocksExpanded}
                    aria-busy={false}
                    aria-label={expandAllBlocksLabel}
                    title={expandAllBlocksTitle}
                  >
                    <ChevronsDown className="size-3.5" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleCollapseAll}
                    disabled={structureSaving || allBlocksCollapsed}
                    aria-busy={false}
                    aria-label={collapseAllBlocksLabel}
                    title={collapseAllBlocksTitle}
                  >
                    <ChevronsUp className="size-3.5" />
                  </Button>
                  {!readOnly && (
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={structureSaving}
                          aria-busy={batchUpdating}
                          aria-label={batchActionsLabel}
                          title={batchActionsLabel}
                        >
                          {batchUpdating ? (
                            <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
                          ) : (
                            <MoreHorizontal aria-hidden="true" className="size-3.5" />
                          )}
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem
                          aria-label={enableAllBlocksLabel}
                          title={enableAllBlocksTitle}
                          disabled={allBlocksEnabled}
                          onClick={() => handleBatchToggle(true)}
                        >
                          {t("enableAll")}
                        </DropdownMenuItem>
                        <DropdownMenuItem
                          aria-label={disableAllBlocksLabel}
                          title={disableAllBlocksTitle}
                          disabled={allBlocksDisabled}
                          onClick={() => handleBatchToggle(false)}
                        >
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
                  disabled={addingBlock || structureSaving}
                  aria-busy={addingBlock}
                  aria-label={addBlockLabel}
                  title={addBlockLabel}
                >
                  {addingBlock ? (
                    <Loader2 aria-hidden="true" className="size-3 mr-1 animate-spin" />
                  ) : (
                    <Plus aria-hidden="true" className="size-3 mr-1" />
                  )}
                  {addBlockText}
                </Button>
              )}
            </div>
          </div>

          {editorError ? <PromptCanvasInlineAlert {...editorError} /> : null}

          {addBlockError ? <PromptCanvasInlineAlert {...addBlockError} /> : null}

          {reordering ? (
            <div
              role="status"
              aria-busy="true"
              aria-live="polite"
              aria-label={reorderStatusLabel}
              title={reorderStatusLabel}
              className="inline-flex items-center gap-2 rounded-md border border-border bg-muted/30 px-3 py-2 text-xs text-muted-foreground"
            >
              <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
              <span>{t("reorderingBlocks")}</span>
            </div>
          ) : null}

          {deletingBlock !== null ? (
            <div
              role="status"
              aria-busy="true"
              aria-live="polite"
              aria-label={deleteStatusLabel}
              title={deleteStatusLabel}
              className="inline-flex items-center gap-2 rounded-md border border-border bg-muted/30 px-3 py-2 text-xs text-muted-foreground"
            >
              <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
              <span>{t("deletingBlock")}</span>
            </div>
          ) : null}

          {blocks.length === 0 ? (
            <EmptyBlocksState
              onAdd={handleAddBlock}
              readOnly={readOnly}
              actionBusy={addingBlock}
              templateName={template.name}
            />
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
                reordering={reordering}
                interactionLocked={structureSaving}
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
                    reordering={reordering}
                    interactionLocked={structureSaving}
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
            error={previewError}
            templateName={template.name}
          />
        </div>
      </div>
    </>
  );
});

export default PromptCanvas;
export { PromptCanvas };
