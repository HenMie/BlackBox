"use client";

import { useState, useEffect, useCallback } from "react";
import { useTranslations } from "next-intl";
import { api } from "@/lib/api";
import { useChatStore, type Conversation } from "@/stores/chat-store";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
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
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { ChevronDown, Plus } from "lucide-react";

interface ConversationSwitcherProps {
  characterId: string;
  characterName: string;
  currentConversationId: string;
}

export function ConversationSwitcher({
  characterId,
  characterName,
  currentConversationId,
}: ConversationSwitcherProps) {
  const t = useTranslations("conversations.switcher");
  const tc = useTranslations("common");
  const selectConversation = useChatStore((s) => s.selectConversation);
  const createConversation = useChatStore((s) => s.createConversation);

  const [open, setOpen] = useState(false);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [switchTarget, setSwitchTarget] = useState<string | null>(null);

  const loadConversations = useCallback(async () => {
    try {
      const data = await api<Conversation[]>(
        `/v1/conversations?character_id=${characterId}&status_filter=all`,
      );
      setConversations(data);
    } catch {
      // silent
    }
  }, [characterId]);

  useEffect(() => {
    if (open) loadConversations();
  }, [open, loadConversations]);

  const handleSelect = (convId: string) => {
    setOpen(false);
    if (convId !== currentConversationId) {
      setSwitchTarget(convId);
    }
  };

  const handleSwitchConfirm = () => {
    if (switchTarget) {
      selectConversation(switchTarget);
    }
    setSwitchTarget(null);
  };

  const handleNew = async () => {
    setOpen(false);
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, "0");
    const title = `${characterName} ${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`;
    try {
      const conv = await createConversation(characterId, title);
      selectConversation(conv.id);
    } catch {
      // silent – store layer handles error logging
    }
  };

  const activeConvs = conversations.filter((c) => c.status === "active");
  const archivedConvs = conversations.filter((c) => c.status === "archived");

  return (
    <>
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <button
            className="group flex items-center gap-1 cursor-pointer"
            type="button"
          >
            <ChevronDown className="size-3 opacity-50 transition-opacity group-hover:opacity-100" />
          </button>
        </PopoverTrigger>
        <PopoverContent
          className="w-72 p-1 bg-popover/95 backdrop-blur-sm"
          align="start"
          sideOffset={8}
        >
          <ScrollArea className="max-h-64">
            <div className="space-y-0.5">
              {activeConvs.map((conv) => (
                <SwitcherItem
                  key={conv.id}
                  conv={conv}
                  characterName={characterName}
                  isCurrent={conv.id === currentConversationId}
                  onSelect={() => handleSelect(conv.id)}
                  t={t}
                />
              ))}

              {archivedConvs.length > 0 && (
                <>
                  <Separator className="my-1" />
                  <div className="px-3 py-1">
                    <span className="text-xs text-muted-foreground">
                      {t("archived")}
                    </span>
                  </div>
                  {archivedConvs.map((conv) => (
                    <SwitcherItem
                      key={conv.id}
                      conv={conv}
                      characterName={characterName}
                      isCurrent={conv.id === currentConversationId}
                      isArchived
                      onSelect={() => handleSelect(conv.id)}
                      t={t}
                    />
                  ))}
                </>
              )}

              {conversations.length === 0 && (
                <div className="px-3 py-2 text-center text-xs text-muted-foreground">
                  {t("noConversations")}
                </div>
              )}
            </div>
          </ScrollArea>

          <Separator className="my-1" />
          <button
            type="button"
            className="flex w-full cursor-pointer items-center gap-2 rounded-md px-3 py-2 text-primary transition-colors duration-200 hover:bg-accent/50"
            onClick={handleNew}
          >
            <Plus className="size-4" />
            <span className="text-sm">{t("newConversation")}</span>
          </button>
        </PopoverContent>
      </Popover>

      <AlertDialog
        open={!!switchTarget}
        onOpenChange={(o) => !o && setSwitchTarget(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("switchTitle")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("switchConfirm")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction onClick={handleSwitchConfirm}>
              {t("switchAction")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}

// ── Item sub-component ──────────────────────────────────────────

function SwitcherItem({
  conv,
  characterName,
  isCurrent,
  isArchived,
  onSelect,
  t,
}: {
  conv: Conversation;
  characterName: string;
  isCurrent: boolean;
  isArchived?: boolean;
  onSelect: () => void;
  t: ReturnType<typeof useTranslations>;
}) {
  const diff = Date.now() - new Date(conv.updated_at).getTime();
  const minutes = Math.floor(diff / 60_000);
  const hours = Math.floor(diff / 3_600_000);
  const days = Math.floor(diff / 86_400_000);

  let timeLabel: string;
  if (minutes < 1) timeLabel = "<1m";
  else if (minutes < 60) timeLabel = `${minutes}m`;
  else if (hours < 24) timeLabel = `${hours}h`;
  else if (days < 7) timeLabel = `${days}d`;
  else
    timeLabel = new Date(conv.updated_at).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
    });

  return (
    <button
      type="button"
      className={`flex w-full cursor-pointer items-center gap-2 rounded-md px-3 py-2 text-left transition-colors duration-200 hover:bg-accent/50 ${isCurrent ? "bg-accent" : ""} ${isArchived ? "opacity-60" : ""}`}
      onClick={onSelect}
    >
      {isCurrent && (
        <span className="size-1.5 shrink-0 rounded-full bg-primary" />
      )}
      <span className="flex-1 truncate text-sm">
        {conv.title || characterName}
      </span>
      <span className="shrink-0 text-xs text-muted-foreground tabular-nums">
        {conv.message_count ?? 0} {t("msgUnit")}
      </span>
      <span className="shrink-0 text-xs text-muted-foreground">
        {timeLabel}
      </span>
    </button>
  );
}
