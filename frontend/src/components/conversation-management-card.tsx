"use client";

import { useState, useEffect, useCallback } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { useChatStore, type Conversation } from "@/stores/chat-store";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { EmptyState } from "@/components/empty-state";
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
import {
  Plus,
  Pencil,
  Archive,
  ArchiveRestore,
  Trash2,
  MessageSquare,
} from "lucide-react";

interface ConversationManagementCardProps {
  characterId: string;
  characterName: string;
}

export function ConversationManagementCard({
  characterId,
  characterName,
}: ConversationManagementCardProps) {
  const t = useTranslations("conversations.management");
  const tc = useTranslations("common");
  const tProfile = useTranslations("userProfile");
  const router = useRouter();
  const selectConversation = useChatStore((s) => s.selectConversation);
  const { profiles } = useUserProfiles();

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [navigateId, setNavigateId] = useState<string | null>(null);

  const loadConversations = useCallback(async () => {
    try {
      const data = await api<Conversation[]>(
        `/v1/conversations?character_id=${characterId}&status_filter=all`,
      );
      setConversations(data);
    } catch {
      // silent
    } finally {
      setLoading(false);
    }
  }, [characterId]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  const handleCreate = async () => {
    const defaultProfile = profiles.find((p) => p.is_default) ?? profiles[0];
    if (!defaultProfile) {
      toast.error(tProfile("noProfiles"));
      return;
    }
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, "0");
    const title = `${characterName} ${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`;
    try {
      const conv = await api<Conversation>("/v1/conversations", {
        method: "POST",
        body: JSON.stringify({
          character_id: characterId,
          title,
          user_profile_id: defaultProfile.id,
        }),
      });
      setConversations((prev) => [conv, ...prev]);
    } catch {
      toast.error(tc("createFailed"));
    }
  };

  const handleRename = async (id: string) => {
    if (!renameValue.trim()) {
      setRenamingId(null);
      return;
    }
    try {
      const updated = await api<Conversation>(`/v1/conversations/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ title: renameValue.trim() }),
      });
      setConversations((prev) =>
        prev.map((c) => (c.id === id ? { ...c, ...updated } : c)),
      );
    } catch {
      toast.error(t("renameFailed"));
    }
    setRenamingId(null);
  };

  const handleArchiveToggle = async (conv: Conversation) => {
    const newStatus = conv.status === "archived" ? "active" : "archived";
    try {
      const updated = await api<Conversation>(`/v1/conversations/${conv.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: newStatus }),
      });
      setConversations((prev) =>
        prev.map((c) => (c.id === conv.id ? { ...c, ...updated } : c)),
      );
      toast.success(
        newStatus === "archived" ? t("archiveSuccess") : t("unarchiveSuccess"),
      );
    } catch {
      toast.error(tc("saveFailed"));
    }
  };

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      await api(`/v1/conversations/${deleteId}`, { method: "DELETE" });
      setConversations((prev) => prev.filter((c) => c.id !== deleteId));
      toast.success(t("deleteSuccess"));
    } catch {
      toast.error(t("deleteFailed"));
    }
    setDeleteId(null);
  };

  const handleNavigate = (convId: string) => {
    setNavigateId(convId);
  };

  const handleNavigateConfirm = () => {
    if (navigateId) {
      selectConversation(navigateId);
      router.push("/");
    }
    setNavigateId(null);
  };

  const activeConvs = conversations.filter((c) => c.status === "active");
  const archivedConvs = conversations.filter((c) => c.status === "archived");

  return (
    <>
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-4">
          <CardTitle className="text-base font-semibold">
            {t("title")}
          </CardTitle>
          <Button variant="outline" size="sm" onClick={handleCreate}>
            <Plus className="mr-1.5 size-4" />
            {t("newConversation")}
          </Button>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="space-y-3">
              {[1, 2].map((i) => (
                <div
                  key={i}
                  className="h-16 rounded-md bg-muted animate-pulse"
                />
              ))}
            </div>
          ) : conversations.length === 0 ? (
            <EmptyState
              icon={MessageSquare}
              title={t("noConversations")}
              description={t("noConversationsDesc")}
              className="py-8"
            />
          ) : (
            <div className="max-h-80 overflow-y-auto pr-1">
              <div className="space-y-2">
                {[...activeConvs, ...archivedConvs].map((conv) => (
                  <ConversationItem
                    key={conv.id}
                    conv={conv}
                    isRenaming={renamingId === conv.id}
                    renameValue={renameValue}
                    onRenameStart={() => {
                      setRenamingId(conv.id);
                      setRenameValue(conv.title || "");
                    }}
                    onRenameChange={setRenameValue}
                    onRenameConfirm={() => handleRename(conv.id)}
                    onRenameCancel={() => setRenamingId(null)}
                    onArchiveToggle={() => handleArchiveToggle(conv)}
                    onDelete={() => setDeleteId(conv.id)}
                    onNavigate={() => handleNavigate(conv.id)}
                    t={t}
                  />
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <AlertDialog
        open={!!deleteId}
        onOpenChange={(open) => !open && setDeleteId(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("delete")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("deleteConfirm")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDelete}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog
        open={!!navigateId}
        onOpenChange={(open) => !open && setNavigateId(null)}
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
            <AlertDialogAction onClick={handleNavigateConfirm}>
              {t("switchAction")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}

// ── Item sub-component ──────────────────────────────────────────

interface ConversationItemProps {
  conv: Conversation;
  isRenaming: boolean;
  renameValue: string;
  onRenameStart: () => void;
  onRenameChange: (v: string) => void;
  onRenameConfirm: () => void;
  onRenameCancel: () => void;
  onArchiveToggle: () => void;
  onDelete: () => void;
  onNavigate: () => void;
  t: ReturnType<typeof useTranslations>;
}

function ConversationItem({
  conv,
  isRenaming,
  renameValue,
  onRenameStart,
  onRenameChange,
  onRenameConfirm,
  onRenameCancel,
  onArchiveToggle,
  onDelete,
  onNavigate,
  t,
}: ConversationItemProps) {
  const isArchived = conv.status === "archived";

  return (
    <div
      className={`rounded-md border px-3 py-2.5 overflow-hidden transition-colors duration-200 cursor-pointer hover:bg-accent/50 ${isArchived ? "opacity-60" : ""}`}
      onClick={onNavigate}
    >
      {/* Row 1: Title + meta */}
      <div className="flex items-center gap-2 min-w-0">
        {isRenaming ? (
          <Input
            value={renameValue}
            onChange={(e) => onRenameChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") onRenameConfirm();
              if (e.key === "Escape") onRenameCancel();
            }}
            onBlur={onRenameConfirm}
            onClick={(e) => e.stopPropagation()}
            className="h-7 text-sm flex-1 min-w-0"
            autoFocus
          />
        ) : (
          <span className="truncate text-sm font-medium flex-1 min-w-0">
            {conv.title || "—"}
          </span>
        )}
        <div className="flex items-center gap-1.5 shrink-0">
          <Badge
            variant={isArchived ? "outline" : "secondary"}
            className="shrink-0 px-1.5 py-0 text-[10px]"
          >
            {isArchived
              ? t("archived")
              : t("messages", { count: conv.message_count ?? 0 })}
          </Badge>
          <span className="shrink-0 text-xs text-muted-foreground tabular-nums">
            {formatRelativeTime(conv.updated_at)}
          </span>
        </div>
      </div>

      {/* Row 2: Preview + actions */}
      <div className="flex items-center gap-1 mt-1.5 min-w-0">
        <p
          className="text-xs text-muted-foreground flex-1 min-w-0 overflow-hidden text-ellipsis whitespace-nowrap"
          title={conv.last_message_content || ""}
        >
          {conv.last_message_content || "\u00A0"}
        </p>
        <div className="flex items-center gap-0.5 shrink-0">
          <Button
            variant="ghost"
            size="icon"
            className="size-7"
            onClick={(e) => {
              e.stopPropagation();
              onRenameStart();
            }}
            title={t("rename")}
          >
            <Pencil className="size-3.5" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="size-7"
            onClick={(e) => {
              e.stopPropagation();
              onArchiveToggle();
            }}
            title={isArchived ? t("unarchive") : t("archive")}
          >
            {isArchived ? (
              <ArchiveRestore className="size-3.5" />
            ) : (
              <Archive className="size-3.5" />
            )}
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="size-7 text-destructive hover:text-destructive"
            onClick={(e) => {
              e.stopPropagation();
              onDelete();
            }}
            title={t("delete")}
          >
            <Trash2 className="size-3.5" />
          </Button>
        </div>
      </div>
    </div>
  );
}

// ── Helpers ──────────────────────────────────────────────────────

function formatRelativeTime(dateStr: string): string {
  const date = new Date(dateStr);
  const diff = Date.now() - date.getTime();
  const minutes = Math.floor(diff / 60_000);
  const hours = Math.floor(diff / 3_600_000);
  const days = Math.floor(diff / 86_400_000);

  if (minutes < 1) return "<1m";
  if (minutes < 60) return `${minutes}m`;
  if (hours < 24) return `${hours}h`;
  if (days < 7) return `${days}d`;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}
