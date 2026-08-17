"use client";

import {
  ActionBarMorePrimitive,
  ActionBarPrimitive,
  useAui,
  useAuiState,
} from "@assistant-ui/react";
import {
  DownloadIcon,
  Loader2,
  MoreHorizontalIcon,
  PencilIcon,
  Trash2Icon,
  ListXIcon,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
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
  deleteStructuredMessage,
  type MessageDeletionMode,
} from "@/lib/assistant-ui/message-deletion";
import { useBlackBoxAssistantRuntimeActions } from "@/lib/assistant-ui/runtime";
import { useChatStore } from "@/stores/chat-store";

const CONTENT_CLASS = "aui-action-bar-more-content bg-popover/95 text-popover-foreground data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95 data-[state=open]:animate-in data-[state=closed]:fade-out-0 data-[state=closed]:zoom-out-95 data-[state=closed]:animate-out data-[side=bottom]:slide-in-from-top-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 z-50 min-w-[10rem] overflow-hidden rounded-xl border p-1.5 shadow-lg backdrop-blur-sm";
const ITEM_CLASS = "aui-action-bar-more-item hover:bg-accent hover:text-accent-foreground focus:bg-accent focus:text-accent-foreground flex cursor-pointer items-center gap-2 rounded-lg px-2.5 py-1.5 text-sm outline-none select-none";

export function MessageMoreMenu({
  allowEdit,
  allowExport,
}: {
  allowEdit: boolean;
  allowExport: boolean;
}) {
  const t = useTranslations("chat");
  const commonT = useTranslations("common");
  const aui = useAui();
  const { reloadThread, resolveMessageId } = useBlackBoxAssistantRuntimeActions();
  const messageId = useAuiState((state) => state.message.id);
  const conversationId = useChatStore((state) => state.currentConversationId);
  const [mode, setMode] = useState<MessageDeletionMode | null>(null);
  const [deleting, setDeleting] = useState(false);

  const isFromHere = mode === "from-here";
  const title = isFromHere ? t("deleteFromHereTitle") : t("deleteMessageTitle");
  const description = isFromHere
    ? t("deleteFromHereConfirm")
    : t("deleteMessageConfirm");

  async function confirmDelete() {
    if (!mode) return;
    if (!conversationId) {
      toast.error(t("deleteFailed"));
      return;
    }
    setDeleting(true);
    try {
      await deleteStructuredMessage({
        mode,
        conversationId,
        messageId: resolveMessageId(messageId),
        deleteCurrentMessage: () => aui.message.delete(),
        refetchThread: reloadThread,
      });
      setMode(null);
      toast.success(isFromHere ? t("deletedFromHere") : t("messageDeleted"));
    } catch (error) {
      toast.error(error instanceof Error ? error.message : t("deleteFailed"));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <>
      <ActionBarMorePrimitive.Root>
        <ActionBarMorePrimitive.Trigger asChild>
          <TooltipIconButton
            tooltip={commonT("more")}
            className="data-[state=open]:bg-accent"
          >
            <MoreHorizontalIcon />
          </TooltipIconButton>
        </ActionBarMorePrimitive.Trigger>
        <ActionBarMorePrimitive.Content
          side="bottom"
          align="start"
          sideOffset={6}
          className={CONTENT_CLASS}
        >
          {allowEdit && (
            <ActionBarPrimitive.Edit asChild>
              <ActionBarMorePrimitive.Item className={ITEM_CLASS}>
                <PencilIcon className="size-4" />
                {t("edit")}
              </ActionBarMorePrimitive.Item>
            </ActionBarPrimitive.Edit>
          )}
          {allowExport && (
            <ActionBarPrimitive.ExportMarkdown asChild>
              <ActionBarMorePrimitive.Item className={ITEM_CLASS}>
                <DownloadIcon className="size-4" />
                {t("exportMarkdown")}
              </ActionBarMorePrimitive.Item>
            </ActionBarPrimitive.ExportMarkdown>
          )}
          {(allowEdit || allowExport) && <ActionBarMorePrimitive.Separator />}
          <ActionBarMorePrimitive.Item
            className={ITEM_CLASS}
            onSelect={() => setMode("single")}
          >
            <Trash2Icon className="size-4" />
            {t("deleteMessageTitle")}
          </ActionBarMorePrimitive.Item>
          <ActionBarMorePrimitive.Item
            className={`${ITEM_CLASS} text-destructive focus:text-destructive`}
            onSelect={() => setMode("from-here")}
          >
            <ListXIcon className="size-4" />
            {t("deleteFromHere")}
          </ActionBarMorePrimitive.Item>
        </ActionBarMorePrimitive.Content>
      </ActionBarMorePrimitive.Root>

      <AlertDialog
        open={mode !== null}
        onOpenChange={(open) => {
          if (!open && !deleting) setMode(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{title}</AlertDialogTitle>
            <AlertDialogDescription>{description}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleting}>{commonT("cancel")}</AlertDialogCancel>
            <Button
              type="button"
              variant="destructive"
              disabled={deleting}
              aria-busy={deleting}
              onClick={() => void confirmDelete()}
            >
              {deleting && <Loader2 className="size-4 animate-spin motion-reduce:animate-none" />}
              {deleting ? t("deletingMessages") : commonT("confirm")}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
