"use client";

import { useState, useEffect, useCallback, useId, useRef } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { ApiError, api } from "@/lib/api";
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
  onBusyChange?: (busy: boolean) => void;
}

function resolveConversationManagementErrorMessage(
  error: unknown,
  fallback: string,
) {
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

function getConversationDisplayTitle(
  conv: Pick<Conversation, "title"> | null | undefined,
  t: ReturnType<typeof useTranslations>,
) {
  return conv?.title?.trim() || t("untitledConversation");
}

interface ConversationManagementErrorState {
  readonly title: string;
  readonly message: string;
}

export function ConversationManagementCard({
  characterId,
  characterName,
  onBusyChange,
}: ConversationManagementCardProps) {
  const t = useTranslations("conversations.management");
  const tc = useTranslations("common");
  const tProfile = useTranslations("userProfile");
  const router = useRouter();
  const selectConversation = useChatStore((s) => s.selectConversation);
  const { profiles } = useUserProfiles();

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<ConversationManagementErrorState | null>(null);
  const [actionError, setActionError] = useState<ConversationManagementErrorState | null>(null);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [savingRenameId, setSavingRenameId] = useState<string | null>(null);
  const [creatingConversation, setCreatingConversation] = useState(false);
  const [archivingId, setArchivingId] = useState<string | null>(null);
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [deletingConversation, setDeletingConversation] = useState(false);
  const [deleteError, setDeleteError] = useState<ConversationManagementErrorState | null>(null);
  const [navigateId, setNavigateId] = useState<string | null>(null);
  const [switchingConversation, setSwitchingConversation] = useState(false);
  const [switchError, setSwitchError] = useState<ConversationManagementErrorState | null>(null);
  const characterIdRef = useRef(characterId);
  const loadRequestSeqRef = useRef(0);
  const createRequestSeqRef = useRef(0);
  const archiveRequestSeqRef = useRef(0);
  const renameRequestSeqRef = useRef(0);
  const deleteRequestSeqRef = useRef(0);
  const switchRequestSeqRef = useRef(0);
  const actionErrorTitleId = useId();
  const actionErrorDetailId = useId();
  const loadErrorTitleId = useId();
  const loadErrorDetailId = useId();
  const deleteErrorTitleId = useId();
  const deleteErrorDetailId = useId();
  const switchErrorTitleId = useId();
  const switchErrorDetailId = useId();
  const loadFailedText = t("loadFailed");
  const createConversationLabel = creatingConversation
    ? t("creatingConversation")
    : t("newConversation");
  const pendingDeleteConversation = conversations.find((conv) => conv.id === deleteId);
  const pendingDeleteTitle = getConversationDisplayTitle(pendingDeleteConversation, t);
  const pendingNavigateConversation = conversations.find((conv) => conv.id === navigateId);
  const pendingNavigateTitle = getConversationDisplayTitle(pendingNavigateConversation, t);
  const busy =
    creatingConversation ||
    savingRenameId !== null ||
    archivingId !== null ||
    deletingConversation ||
    switchingConversation;

  characterIdRef.current = characterId;

  useEffect(() => {
    onBusyChange?.(busy);
  }, [busy, onBusyChange]);

  const loadConversations = useCallback(async () => {
    const requestCharacterId = characterId;
    const requestSeq = loadRequestSeqRef.current + 1;
    const isCurrentLoadRequest = () => (
      characterIdRef.current === requestCharacterId
      && loadRequestSeqRef.current === requestSeq
    );
    loadRequestSeqRef.current = requestSeq;
    setLoading(true);
    setLoadError(null);
    setActionError(null);
    try {
      const data = await api<Conversation[]>(
        `/v1/conversations?character_id=${requestCharacterId}&status_filter=all`,
      );
      if (!isCurrentLoadRequest()) return;

      setConversations(data);
    } catch (error) {
      if (!isCurrentLoadRequest()) return;

      setConversations([]);
      setLoadError({
        title: loadFailedText,
        message: resolveConversationManagementErrorMessage(error, loadFailedText),
      });
    } finally {
      if (!isCurrentLoadRequest()) return;

      setLoading(false);
    }
  }, [characterId, loadFailedText]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    createRequestSeqRef.current += 1;
    archiveRequestSeqRef.current += 1;
    renameRequestSeqRef.current += 1;
    deleteRequestSeqRef.current += 1;
    switchRequestSeqRef.current += 1;
    setCreatingConversation(false);
    setArchivingId(null);
    setRenamingId(null);
    setRenameValue("");
    setSavingRenameId(null);
    setDeleteId(null);
    setDeletingConversation(false);
    setDeleteError(null);
    setNavigateId(null);
    setSwitchingConversation(false);
    setSwitchError(null);
  }, [characterId]);

  const handleCreate = async () => {
    if (creatingConversation) return;

    const defaultProfile = profiles.find((p) => p.is_default) ?? profiles[0];
    if (!defaultProfile) {
      toast.error(tProfile("noProfiles"));
      return;
    }
    const requestCharacterId = characterId;
    const requestCharacterName = characterName;
    const requestSeq = createRequestSeqRef.current + 1;
    const isCurrentCreateRequest = () => (
      characterIdRef.current === requestCharacterId
      && createRequestSeqRef.current === requestSeq
    );
    createRequestSeqRef.current = requestSeq;
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, "0");
    const title = `${requestCharacterName} ${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`;
    setActionError(null);
    setCreatingConversation(true);
    try {
      const conv = await api<Conversation>("/v1/conversations", {
        method: "POST",
        body: JSON.stringify({
          character_id: requestCharacterId,
          title,
          user_profile_id: defaultProfile.id,
        }),
      });
      if (!isCurrentCreateRequest()) return;

      setConversations((prev) => [conv, ...prev]);
    } catch (error) {
      if (!isCurrentCreateRequest()) return;

      const fallback = t("createFailed");
      setActionError({
        title: fallback,
        message: resolveConversationManagementErrorMessage(error, fallback),
      });
    } finally {
      if (!isCurrentCreateRequest()) return;

      setCreatingConversation(false);
    }
  };

  const handleRename = async (id: string) => {
    if (savingRenameId) return;

    const trimmedTitle = renameValue.trim();
    if (!trimmedTitle) {
      setRenamingId(null);
      setRenameValue("");
      return;
    }
    const currentTitle = conversations.find((c) => c.id === id)?.title ?? "";
    if (trimmedTitle === currentTitle) {
      setRenamingId(null);
      setRenameValue("");
      return;
    }

    const requestCharacterId = characterId;
    const requestSeq = renameRequestSeqRef.current + 1;
    const isCurrentRenameRequest = () => (
      characterIdRef.current === requestCharacterId
      && renameRequestSeqRef.current === requestSeq
    );
    renameRequestSeqRef.current = requestSeq;
    setActionError(null);
    setSavingRenameId(id);
    try {
      const updated = await api<Conversation>(`/v1/conversations/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ title: trimmedTitle }),
      });
      if (!isCurrentRenameRequest()) return;

      setConversations((prev) =>
        prev.map((c) => (c.id === id ? { ...c, ...updated } : c)),
      );
      setRenamingId(null);
      setRenameValue("");
    } catch (error) {
      if (!isCurrentRenameRequest()) return;

      const fallback = t("renameFailed");
      setActionError({
        title: fallback,
        message: resolveConversationManagementErrorMessage(error, fallback),
      });
    } finally {
      if (!isCurrentRenameRequest()) return;

      setSavingRenameId(null);
    }
  };

  const handleArchiveToggle = async (conv: Conversation) => {
    if (archivingId) return;

    const requestCharacterId = characterId;
    const requestSeq = archiveRequestSeqRef.current + 1;
    const isCurrentArchiveRequest = () => (
      characterIdRef.current === requestCharacterId
      && archiveRequestSeqRef.current === requestSeq
    );
    archiveRequestSeqRef.current = requestSeq;
    const newStatus = conv.status === "archived" ? "active" : "archived";
    setActionError(null);
    setArchivingId(conv.id);
    try {
      const updated = await api<Conversation>(`/v1/conversations/${conv.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: newStatus }),
      });
      if (!isCurrentArchiveRequest()) return;

      setConversations((prev) =>
        prev.map((c) => (c.id === conv.id ? { ...c, ...updated } : c)),
      );
      toast.success(
        newStatus === "archived" ? t("archiveSuccess") : t("unarchiveSuccess"),
      );
    } catch (error) {
      if (!isCurrentArchiveRequest()) return;

      const fallback = newStatus === "archived" ? t("archiveFailed") : t("unarchiveFailed");
      setActionError({
        title: fallback,
        message: resolveConversationManagementErrorMessage(error, fallback),
      });
    } finally {
      if (!isCurrentArchiveRequest()) return;

      setArchivingId(null);
    }
  };

  const handleDelete = async () => {
    if (!deleteId || deletingConversation) return;

    const requestCharacterId = characterId;
    const requestDeleteId = deleteId;
    const requestSeq = deleteRequestSeqRef.current + 1;
    const isCurrentDeleteRequest = () => (
      characterIdRef.current === requestCharacterId
      && deleteRequestSeqRef.current === requestSeq
    );
    deleteRequestSeqRef.current = requestSeq;
    setDeleteError(null);
    setDeletingConversation(true);
    try {
      await api(`/v1/conversations/${requestDeleteId}`, { method: "DELETE" });
      if (!isCurrentDeleteRequest()) return;

      setConversations((prev) => prev.filter((c) => c.id !== requestDeleteId));
      toast.success(t("deleteSuccess"));
      setDeleteId(null);
    } catch (error) {
      if (!isCurrentDeleteRequest()) return;

      const fallback = t("deleteFailed");
      setDeleteError({
        title: fallback,
        message: resolveConversationManagementErrorMessage(error, fallback),
      });
    } finally {
      if (!isCurrentDeleteRequest()) return;

      setDeletingConversation(false);
    }
  };

  const handleNavigate = (convId: string) => {
    setSwitchError(null);
    setNavigateId(convId);
  };

  const handleNavigateConfirm = async () => {
    if (!navigateId || switchingConversation) return;

    const requestCharacterId = characterId;
    const requestNavigateId = navigateId;
    const requestSeq = switchRequestSeqRef.current + 1;
    const isCurrentSwitchRequest = () => (
      characterIdRef.current === requestCharacterId
      && switchRequestSeqRef.current === requestSeq
    );
    switchRequestSeqRef.current = requestSeq;
    setSwitchError(null);
    setSwitchingConversation(true);
    try {
      const result = await selectConversation(requestNavigateId);
      if (!isCurrentSwitchRequest()) return;
      if (result !== "applied") return;

      router.push("/");
      setNavigateId(null);
    } catch (error) {
      if (!isCurrentSwitchRequest()) return;

      const fallback = t("switchFailed");
      setSwitchError({
        title: fallback,
        message: resolveConversationManagementErrorMessage(error, fallback),
      });
    } finally {
      if (!isCurrentSwitchRequest()) return;

      setSwitchingConversation(false);
    }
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
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleCreate()}
            disabled={creatingConversation}
            aria-busy={creatingConversation}
            title={createConversationLabel}
          >
            <Plus aria-hidden="true" className="mr-1.5 size-4" />
            {createConversationLabel}
          </Button>
        </CardHeader>
        <CardContent>
          {actionError && (
            <div
              role="alert"
              aria-labelledby={actionErrorTitleId}
              aria-describedby={actionErrorDetailId}
              className="mb-3 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            >
              <p id={actionErrorTitleId} className="sr-only">
                {actionError.title}
              </p>
              <p id={actionErrorDetailId}>{actionError.message}</p>
            </div>
          )}
          {loading ? (
            <div role="status" className="space-y-3">
              <span className="sr-only">{t("loadingConversations")}</span>
              {[1, 2].map((i) => (
                <div
                  key={i}
                  className="h-16 rounded-md bg-muted animate-pulse"
                />
              ))}
            </div>
          ) : loadError ? (
            <div
              role="alert"
              aria-labelledby={loadErrorTitleId}
              aria-describedby={loadErrorDetailId}
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-3 text-sm text-destructive"
            >
              <p id={loadErrorTitleId} className="sr-only">
                {loadError.title}
              </p>
              <p id={loadErrorDetailId}>{loadError.message}</p>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="mt-3"
                title={t("retryLoad")}
                onClick={() => void loadConversations()}
              >
                {t("retryLoad")}
              </Button>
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
                    isRenameSaving={savingRenameId === conv.id}
                    isArchiveToggling={archivingId === conv.id}
                    renameValue={renameValue}
                    onRenameStart={() => {
                      setActionError(null);
                      setRenamingId(conv.id);
                      setRenameValue(conv.title || "");
                    }}
                    onRenameChange={setRenameValue}
                    onRenameConfirm={() => void handleRename(conv.id)}
                    onRenameCancel={() => {
                      if (savingRenameId !== conv.id) {
                        setRenamingId(null);
                        setRenameValue("");
                      }
                    }}
                    onArchiveToggle={() => void handleArchiveToggle(conv)}
                    onDelete={() => {
                      setDeleteError(null);
                      setDeleteId(conv.id);
                    }}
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
        onOpenChange={(open) => {
          if (!open && !deletingConversation) {
            setDeleteId(null);
            setDeleteError(null);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("delete")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("deleteConfirmFor", { title: pendingDeleteTitle })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteError && (
            <div
              role="alert"
              aria-labelledby={deleteErrorTitleId}
              aria-describedby={deleteErrorDetailId}
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            >
              <p id={deleteErrorTitleId} className="sr-only">
                {deleteError.title}
              </p>
              <p id={deleteErrorDetailId}>{deleteError.message}</p>
            </div>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deletingConversation}>
              {tc("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleDelete();
              }}
              disabled={deletingConversation}
              aria-busy={deletingConversation}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deletingConversation ? t("deletingConversation") : tc("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog
        open={!!navigateId}
        onOpenChange={(open) => {
          if (!open && !switchingConversation) {
            setNavigateId(null);
            setSwitchError(null);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("switchTitle")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("switchConfirmFor", { title: pendingNavigateTitle })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {switchError && (
            <div
              role="alert"
              aria-labelledby={switchErrorTitleId}
              aria-describedby={switchErrorDetailId}
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            >
              <p id={switchErrorTitleId} className="sr-only">
                {switchError.title}
              </p>
              <p id={switchErrorDetailId}>{switchError.message}</p>
            </div>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={switchingConversation}>
              {tc("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleNavigateConfirm();
              }}
              disabled={switchingConversation}
              aria-busy={switchingConversation}
            >
              {switchingConversation ? t("switchingConversation") : t("switchAction")}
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
  isRenameSaving: boolean;
  isArchiveToggling: boolean;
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
  isRenameSaving,
  isArchiveToggling,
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
  const actionsDisabled = isRenameSaving || isArchiveToggling;
  const conversationTitle = getConversationDisplayTitle(conv, t);
  const renameLabel = t("renameConversation", { title: conversationTitle });
  const archiveLabel = isArchived
    ? t("unarchiveConversation", { title: conversationTitle })
    : t("archiveConversation", { title: conversationTitle });
  const deleteLabel = t("deleteConversation", { title: conversationTitle });
  const navigateLabel = `${t("switchTitle")}: ${conversationTitle}`;

  const handleNavigate = () => {
    if (!isRenaming && !actionsDisabled) {
      onNavigate();
    }
  };

  return (
    <div
      className={`rounded-md border px-3 py-2.5 overflow-hidden transition-colors duration-200 hover:bg-accent/50 ${isArchived ? "opacity-60" : ""}`}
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
            className="h-7 text-sm flex-1 min-w-0"
            disabled={isRenameSaving}
            aria-busy={isRenameSaving}
            aria-label={t("renameTitle")}
            title={t("renameTitle")}
            autoFocus
          />
        ) : (
          <button
            type="button"
            title={navigateLabel}
            aria-label={navigateLabel}
            disabled={actionsDisabled}
            onClick={handleNavigate}
            className="min-w-0 flex-1 cursor-pointer truncate rounded-sm text-left text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-default"
          >
            {conversationTitle}
          </button>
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
            aria-label={renameLabel}
            disabled={actionsDisabled}
            onClick={() => {
              onRenameStart();
            }}
            title={renameLabel}
          >
            <Pencil aria-hidden="true" className="size-3.5" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="size-7"
            aria-label={archiveLabel}
            disabled={actionsDisabled}
            aria-busy={isArchiveToggling}
            onClick={() => {
              onArchiveToggle();
            }}
            title={archiveLabel}
          >
            {isArchived ? (
              <ArchiveRestore aria-hidden="true" className="size-3.5" />
            ) : (
              <Archive aria-hidden="true" className="size-3.5" />
            )}
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="size-7 text-destructive hover:text-destructive"
            aria-label={deleteLabel}
            disabled={actionsDisabled}
            onClick={() => {
              onDelete();
            }}
            title={deleteLabel}
          >
            <Trash2 aria-hidden="true" className="size-3.5" />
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
