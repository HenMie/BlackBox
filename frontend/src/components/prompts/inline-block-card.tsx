"use client";

import { useTranslations } from "next-intl";
import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
import { Button } from "@/components/ui/button";
import {
  GripVertical,
  Check,
  AlertCircle,
  MoreHorizontal,
  Trash2,
  Loader2,
} from "lucide-react";
import { type PromptBlock } from "@/hooks/use-prompts";
import { HighlightTextarea } from "./highlight-textarea";
import { getPromptRoleLabel } from "./prompt-role-label";
import { VariablePicker } from "./variable-picker";

type SaveStatus = "idle" | "saving" | "saved" | "error";

const CONTENT_PREVIEW_MAX_CHARS = 60;
const CONTENT_PREVIEW_TRUNCATION = "...";

interface InlineBlockCardProps {
  block: PromptBlock;
  expanded: boolean;
  readOnly?: boolean;
  scope?: string;
  reordering?: boolean;
  interactionLocked?: boolean;
  onToggleExpand: () => void;
  onUpdate: (id: string, data: Partial<PromptBlock>) => void;
  onDelete: (id: string, title: string) => void;
  saveStatus: SaveStatus;
}

function getContentPreview(content: string, emptyLabel: string) {
  const firstContentLine = content
    .split("\n")
    .map((line) => line.trim())
    .find((line) => line.length > 0);

  if (!firstContentLine) {
    return {
      text: emptyLabel,
      title: emptyLabel,
    };
  }

  const shouldTruncate = firstContentLine.length > CONTENT_PREVIEW_MAX_CHARS;

  return {
    text: shouldTruncate
      ? `${firstContentLine.slice(0, CONTENT_PREVIEW_MAX_CHARS)}${CONTENT_PREVIEW_TRUNCATION}`
      : firstContentLine,
    title: firstContentLine,
  };
}

function InlineBlockCard({
  block,
  expanded,
  readOnly,
  scope,
  reordering = false,
  interactionLocked = false,
  onToggleExpand,
  onUpdate,
  onDelete,
  saveStatus,
}: InlineBlockCardProps) {
  const t = useTranslations("prompts.editor");
  const structureLocked = reordering || interactionLocked;
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: block.id, disabled: readOnly || structureLocked });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  };
  const editingDisabled = readOnly || structureLocked;

  const contentPreview = getContentPreview(block.content, t("contentPreview"));
  const roleLabel = getPromptRoleLabel(t, block.role);
  const dragBlockLabel = t("dragBlockFor", { title: block.title });
  const reorderingBlockLabel = t("reorderingBlockFor", { title: block.title });
  const dragHandleLabel = reordering ? reorderingBlockLabel : dragBlockLabel;
  const toggleBlockLabel = t(expanded ? "collapseBlock" : "expandBlock", {
    title: block.title,
  });
  const toggleBlockTitle = structureLocked
    ? t("blockLayoutControlsLocked")
    : toggleBlockLabel;
  const blockInclusionLabel = t("blockInclusion", { title: block.title });
  const blockInclusionStateLabel = t(
    block.enabled ? "blockIncludedFor" : "blockExcludedFor",
    { title: block.title },
  );
  const blockActionsLabel = t("blockActionsFor", { title: block.title });
  const deleteBlockLabel = t("deleteBlockFor", { title: block.title });
  const savingBlockLabel = t("savingBlockFor", { title: block.title });
  const savedBlockLabel = t("savedBlockFor", { title: block.title });
  const saveBlockFailedLabel = t("saveBlockFailedFor", { title: block.title });
  const roleFieldLabel = t("fields.roleFor", { title: block.title });
  const titleFieldLabel = t("fields.titleFor", { title: block.title });
  const contentFieldLabel = t("fields.contentFor", { title: block.title });

  return (
    <Card ref={setNodeRef} style={style} className="mb-2 group">
      <Collapsible
        open={expanded}
        onOpenChange={() => {
          if (structureLocked) return;
          onToggleExpand();
        }}
      >
        {/* Collapsed header row */}
        <div className="flex items-center gap-2 py-2 px-3 h-12">
          {/* Drag handle */}
          {!readOnly && (
            <button
              type="button"
              className={`text-muted-foreground transition-opacity ${
                structureLocked
                  ? "cursor-wait opacity-100"
                  : "cursor-grab active:cursor-grabbing hover:text-foreground opacity-0 group-hover:opacity-100"
              }`}
              disabled={structureLocked}
              aria-busy={reordering}
              aria-label={dragHandleLabel}
              title={dragHandleLabel}
              {...attributes}
              {...listeners}
            >
              {reordering ? (
                <Loader2 aria-hidden="true" className="size-4 animate-spin" />
              ) : (
                <GripVertical aria-hidden="true" className="size-4" />
              )}
            </button>
          )}

          {/* Role badge */}
          <Badge variant="outline" className="text-xs shrink-0">
            {roleLabel}
          </Badge>

          {/* Title + content preview (clickable to toggle) */}
          <CollapsibleTrigger asChild>
            <button
              type="button"
              aria-label={toggleBlockLabel}
              aria-busy={false}
              disabled={structureLocked}
              title={toggleBlockTitle}
              className="flex items-center gap-2 flex-1 min-w-0 text-left"
            >
              <span className="truncate text-sm font-medium" title={block.title}>
                {block.title}
              </span>
              {!expanded && (
                <span
                  className="text-xs text-muted-foreground truncate hidden sm:inline"
                  title={contentPreview.title}
                >
                  {contentPreview.text}
                </span>
              )}
            </button>
          </CollapsibleTrigger>

          {/* Save status indicator */}
          {saveStatus === "saving" && (
            <span
              role="status"
              aria-label={savingBlockLabel}
              title={savingBlockLabel}
              className="text-xs text-muted-foreground animate-pulse shrink-0"
            >
              {t("saving")}
            </span>
          )}
          {saveStatus === "saved" && (
            <span
              role="status"
              aria-label={savedBlockLabel}
              title={savedBlockLabel}
              className="inline-flex shrink-0 text-green-500"
            >
              <Check aria-hidden="true" className="size-3.5" />
              <span className="sr-only">{savedBlockLabel}</span>
            </span>
          )}
          {saveStatus === "error" && (
            <span
              role="alert"
              aria-label={saveBlockFailedLabel}
              title={saveBlockFailedLabel}
              className="inline-flex shrink-0 text-destructive"
            >
              <AlertCircle aria-hidden="true" className="size-3.5" />
              <span className="sr-only">{saveBlockFailedLabel}</span>
            </span>
          )}

          {/* Enabled switch */}
          <Switch
            checked={block.enabled}
            disabled={editingDisabled}
            onCheckedChange={(v) => onUpdate(block.id, { enabled: v })}
            aria-label={blockInclusionLabel}
            title={blockInclusionStateLabel}
          />

          {/* Three-dot dropdown menu */}
          {!readOnly && (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="size-7 shrink-0"
                  disabled={structureLocked}
                  aria-busy={false}
                  aria-label={blockActionsLabel}
                  title={blockActionsLabel}
                >
                  <MoreHorizontal aria-hidden="true" className="size-3.5" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuItem
                  className="text-destructive focus:text-destructive"
                  aria-label={deleteBlockLabel}
                  title={deleteBlockLabel}
                  onClick={() => onDelete(block.id, block.title)}
                >
                  <Trash2 aria-hidden="true" className="size-3.5 mr-2" />
                  {t("deleteBlock")}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </div>

        {/* Expanded content */}
        <CollapsibleContent>
          <div className="px-3 pb-3 pt-0 space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-1">
                <Label className="text-xs">{t("fields.role")}</Label>
                <Select
                  value={block.role}
                  onValueChange={(v) => onUpdate(block.id, { role: v })}
                  disabled={editingDisabled}
                >
                  <SelectTrigger
                    className="h-8 text-xs"
                    aria-label={roleFieldLabel}
                    title={roleFieldLabel}
                  >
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
                  disabled={editingDisabled}
                  aria-label={titleFieldLabel}
                  title={titleFieldLabel}
                  onChange={(e) => onUpdate(block.id, { title: e.target.value })}
                />
              </div>
            </div>
            <div className="space-y-1">
              <div className="flex items-center justify-between">
                <Label className="text-xs">{t("fields.content")}</Label>
                {!editingDisabled && (
                  <VariablePicker
                    scope={scope ?? "chat"}
                    targetTitle={block.title}
                    onInsert={(variable) => {
                      onUpdate(block.id, {
                        content: block.content + `{{${variable}}}`,
                      });
                    }}
                  />
                )}
              </div>
              <HighlightTextarea
                value={block.content}
                disabled={editingDisabled}
                ariaLabel={contentFieldLabel}
                title={contentFieldLabel}
                onChange={(val) => onUpdate(block.id, { content: val })}
              />
            </div>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </Card>
  );
}

export { InlineBlockCard, type SaveStatus, type InlineBlockCardProps };
