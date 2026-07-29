"use client";

import { useState, useCallback, useEffect, useId, useRef } from "react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { ApiError, api } from "@/lib/api";
import { useChatStore, type Conversation } from "@/stores/chat-store";
import { useRelativeTime } from "@/hooks/use-relative-time";
import { useUserProfiles } from "@/hooks/use-user-profiles";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Button } from "@/components/ui/button";
import { ChevronDown, Plus } from "lucide-react";

interface ConversationSwitcherProps {
  characterId: string;
  characterName: string;
  currentConversationId: string;
}

function resolveSwitcherErrorMessage(error: unknown, fallback: string) {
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

function getSwitcherConversationDisplayName(
  conv: Pick<Conversation, "title" | "user_profile_name">,
  characterName: string,
) {
  return conv.user_profile_name
    ? `${conv.user_profile_name}\u2192${characterName}`
    : (conv.title || characterName);
}

interface ConversationSwitcherErrorState {
  readonly characterId: string;
  readonly title: string;
  readonly message: string;
}

export function ConversationSwitcher({
  characterId,
  characterName,
  currentConversationId,
}: ConversationSwitcherProps) {
  const t = useTranslations("conversations.switcher");
  const tc = useTranslations("common");
  const tRef = useRef(t);
  const selectConversation = useChatStore((s) => s.selectConversation);
  const createConversation = useChatStore((s) => s.createConversation);
  const { profiles } = useUserProfiles();

  const [open, setOpen] = useState(false);
  const [conversationState, setConversationState] = useState<{
    characterId: string;
    conversations: Conversation[];
  }>({ characterId, conversations: [] });
  const [switchTargetState, setSwitchTargetState] = useState<{
    characterId: string;
    conversationId: string;
  } | null>(null);
  const [profileSelectCharacterId, setProfileSelectCharacterId] = useState<string | null>(null);
  const [loadingConversationsFor, setLoadingConversationsFor] = useState<string | null>(null);
  const [errorState, setErrorState] = useState<ConversationSwitcherErrorState | null>(null);
  const [creatingConversationFor, setCreatingConversationFor] = useState<string | null>(null);
  const [switchingConversationFor, setSwitchingConversationFor] = useState<{
    characterId: string;
    conversationId: string;
  } | null>(null);
  const characterIdRef = useRef(characterId);
  const loadRequestSeqRef = useRef(0);
  const createRequestSeqRef = useRef(0);
  const switchRequestSeqRef = useRef(0);
  const popoverErrorTitleId = useId();
  const popoverErrorDetailId = useId();
  const dialogErrorTitleId = useId();
  const dialogErrorDetailId = useId();
  const defaultProfile = profiles.find((p) => p.is_default) ?? profiles[0];
  const [selectedProfileId, setSelectedProfileId] = useState<string>(defaultProfile?.id ?? "");
  const conversations = conversationState.characterId === characterId ? conversationState.conversations : [];
  const switchTarget = switchTargetState?.characterId === characterId ? switchTargetState.conversationId : null;
  const switchTargetConversation = conversations.find((conv) => conv.id === switchTarget);
  const switchTargetTitle = switchTargetConversation
    ? getSwitcherConversationDisplayName(switchTargetConversation, characterName)
    : characterName;
  const showProfileSelect = profileSelectCharacterId === characterId;
  const loadingConversations = loadingConversationsFor === characterId;
  const currentErrorState = errorState?.characterId === characterId ? errorState : null;
  const errorMessage = currentErrorState?.message ?? "";
  const creatingConversation = creatingConversationFor === characterId;
  const switchingConversation = Boolean(
    switchTarget
      && switchingConversationFor?.characterId === characterId
      && switchingConversationFor.conversationId === switchTarget,
  );
  const createConversationLabel = creatingConversation ? t("creatingConversation") : t("newConversation");
  const switchActionLabel = switchingConversation ? t("switchingConversation") : t("switchAction");

  const isCurrentCharacterRequest = useCallback((requestCharacterId: string) => (
    characterIdRef.current === requestCharacterId
  ), []);

  useEffect(() => {
    tRef.current = t;
  }, [t]);

  useEffect(() => {
    characterIdRef.current = characterId;
    loadRequestSeqRef.current += 1;
    createRequestSeqRef.current += 1;
    switchRequestSeqRef.current += 1;
  }, [characterId]);

  const loadConversations = useCallback(async () => {
    const requestCharacterId = characterId;
    if (!isCurrentCharacterRequest(requestCharacterId)) return;

    const requestSeq = loadRequestSeqRef.current + 1;
    loadRequestSeqRef.current = requestSeq;
    setLoadingConversationsFor(requestCharacterId);
    setErrorState(null);
    setConversationState({ characterId: requestCharacterId, conversations: [] });
    try {
      const data = await api<Conversation[]>(
        `/v1/conversations?character_id=${requestCharacterId}&status_filter=all`,
      );
      if (!isCurrentCharacterRequest(requestCharacterId) || loadRequestSeqRef.current !== requestSeq) return;

      setConversationState({ characterId: requestCharacterId, conversations: data });
    } catch (error) {
      if (!isCurrentCharacterRequest(requestCharacterId) || loadRequestSeqRef.current !== requestSeq) return;

      const fallback = tRef.current("loadFailed");
      setErrorState({
        characterId: requestCharacterId,
        title: fallback,
        message: resolveSwitcherErrorMessage(error, fallback),
      });
    } finally {
      if (!isCurrentCharacterRequest(requestCharacterId) || loadRequestSeqRef.current !== requestSeq) return;

      setLoadingConversationsFor(null);
    }
  }, [characterId, isCurrentCharacterRequest]);

  useEffect(() => {
    if (!open) return;

    void loadConversations();
  }, [loadConversations, open]);

  const handleSelect = (convId: string) => {
    setOpen(false);
    if (convId !== currentConversationId) {
      setSwitchTargetState({ characterId, conversationId: convId });
    }
  };

  const handleSwitchConfirm = async () => {
    if (!switchTarget || switchingConversation) return;
    const requestCharacterId = characterId;
    const requestConversationId = switchTarget;
    const requestSeq = switchRequestSeqRef.current + 1;
    switchRequestSeqRef.current = requestSeq;
    setErrorState(null);
    setSwitchingConversationFor({ characterId: requestCharacterId, conversationId: requestConversationId });
    try {
      const result = await selectConversation(
        requestConversationId,
        switchTargetConversation,
      );
      if (
        !isCurrentCharacterRequest(requestCharacterId)
        || switchRequestSeqRef.current !== requestSeq
      ) return;
      if (result !== "applied") return;

      setSwitchTargetState(null);
    } catch (error) {
      if (
        !isCurrentCharacterRequest(requestCharacterId)
        || switchRequestSeqRef.current !== requestSeq
      ) return;

      const fallback = t("switchFailed");
      setErrorState({
        characterId: requestCharacterId,
        title: fallback,
        message: resolveSwitcherErrorMessage(error, fallback),
      });
    } finally {
      if (
        !isCurrentCharacterRequest(requestCharacterId)
        || switchRequestSeqRef.current !== requestSeq
      ) return;

      setSwitchingConversationFor(null);
    }
  };

  const handleNewClick = () => {
    setErrorState(null);
    setProfileSelectCharacterId(characterId);
  };

  const handleCreateConversation = async () => {
    if (!selectedProfileId || creatingConversation) return;

    const requestCharacterId = characterId;
    const requestCharacterName = characterName;
    const requestDefaultProfileId = defaultProfile?.id ?? "";
    const requestSeq = createRequestSeqRef.current + 1;
    createRequestSeqRef.current = requestSeq;
    setErrorState(null);
    setCreatingConversationFor(requestCharacterId);
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, "0");
    const title = `${requestCharacterName} ${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`;
    let createdConversationId: string | null = null;
    try {
      const conv = await createConversation(requestCharacterId, title, selectedProfileId);
      createdConversationId = conv.id;
      if (
        !isCurrentCharacterRequest(requestCharacterId)
        || createRequestSeqRef.current !== requestSeq
      ) return;

      const result = await selectConversation(conv.id);
      if (
        !isCurrentCharacterRequest(requestCharacterId)
        || createRequestSeqRef.current !== requestSeq
      ) return;
      if (result !== "applied") return;

      setOpen(false);
      setProfileSelectCharacterId(null);
      setSelectedProfileId(requestDefaultProfileId);
    } catch (error) {
      if (
        !isCurrentCharacterRequest(requestCharacterId)
        || createRequestSeqRef.current !== requestSeq
      ) return;

      const fallback = createdConversationId ? t("switchFailed") : t("createFailed");
      setErrorState({
        characterId: requestCharacterId,
        title: fallback,
        message: resolveSwitcherErrorMessage(error, fallback),
      });
    } finally {
      if (
        !isCurrentCharacterRequest(requestCharacterId)
        || createRequestSeqRef.current !== requestSeq
      ) return;

      setCreatingConversationFor(null);
    }
  };

  const activeConvs = conversations.filter((c) => c.status === "active");
  const archivedConvs = conversations.filter((c) => c.status === "archived");

  return (
    <>
      <Popover
        open={open}
        onOpenChange={(nextOpen) => {
          setOpen(nextOpen);
          if (nextOpen) {
            setProfileSelectCharacterId(null);
            setSelectedProfileId(defaultProfile?.id ?? "");
          } else {
            setErrorState(null);
          }
        }}
      >
        <PopoverTrigger asChild>
          <button
            className="group flex items-center gap-1 cursor-pointer"
            type="button"
            aria-label={t("openSwitcher")}
            title={t("openSwitcher")}
          >
            <ChevronDown aria-hidden="true" className="size-3 opacity-50 transition-opacity group-hover:opacity-100" />
          </button>
        </PopoverTrigger>
        <PopoverContent
          aria-label={t("openSwitcher")}
          className="w-72 p-1 bg-popover/95 backdrop-blur-sm"
          align="start"
          sideOffset={8}
        >
          {errorMessage ? (
            <div
              role="alert"
              aria-labelledby={popoverErrorTitleId}
              aria-describedby={popoverErrorDetailId}
              className="mx-1 mb-1 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            >
              <p id={popoverErrorTitleId} className="sr-only">
                {currentErrorState?.title}
              </p>
              <p id={popoverErrorDetailId}>{errorMessage}</p>
            </div>
          ) : null}
          <ScrollArea className="max-h-64">
            <div className="space-y-0.5">
              {loadingConversations ? (
                <div
                  role="status"
                  aria-busy="true"
                  aria-label={t("loadingConversations")}
                  className="px-3 py-2 text-center text-xs text-muted-foreground"
                >
                  {t("loadingConversations")}
                </div>
              ) : activeConvs.map((conv) => (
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

              {!loadingConversations && conversations.length === 0 && !errorMessage && (
                <div className="px-3 py-2 text-center text-xs text-muted-foreground">
                  {t("noConversations")}
                </div>
              )}
            </div>
          </ScrollArea>

          <Separator className="my-1" />

          {showProfileSelect ? (
            <div className="px-2 py-2 space-y-2">
              <p className="text-xs text-muted-foreground px-1">{t("selectProfile")}</p>
              <Select
                value={selectedProfileId}
                onValueChange={setSelectedProfileId}
              >
                <SelectTrigger aria-label={t("selectProfile")} className="h-8 text-xs">
                  <SelectValue placeholder={t("selectProfile")} />
                </SelectTrigger>
                <SelectContent>
                  {profiles.map((p) => (
                    <SelectItem key={p.id} value={p.id}>
                      {p.username}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  size="sm"
                  title={createConversationLabel}
                  className="flex-1 h-7 text-xs"
                  onClick={handleCreateConversation}
                  disabled={!selectedProfileId || creatingConversation}
                  aria-busy={creatingConversation}
                >
                  <Plus aria-hidden="true" className="size-3 mr-1" />
                  {createConversationLabel}
                </Button>
                <Link
                  href="/settings?panel=profile"
                  aria-label={t("createProfile")}
                  title={t("createProfile")}
                  className="text-xs text-primary hover:underline shrink-0"
                >
                  {t("createProfile")}
                </Link>
              </div>
            </div>
          ) : (
            <button
              type="button"
              className="flex w-full cursor-pointer items-center gap-2 rounded-md px-3 py-2 text-primary transition-colors duration-200 hover:bg-accent/50"
              onClick={handleNewClick}
              aria-label={t("newConversation")}
              title={t("newConversation")}
            >
              <Plus aria-hidden="true" className="size-4" />
              <span className="text-sm">{t("newConversation")}</span>
            </button>
          )}
        </PopoverContent>
      </Popover>

      <AlertDialog
        open={!!switchTarget}
        onOpenChange={(open) => {
          if (!open && switchingConversation) return;
          if (!open) setSwitchTargetState(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("switchTitle")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("switchConfirmFor", { title: switchTargetTitle })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {errorMessage ? (
            <div
              role="alert"
              aria-labelledby={dialogErrorTitleId}
              aria-describedby={dialogErrorDetailId}
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            >
              <p id={dialogErrorTitleId} className="sr-only">
                {currentErrorState?.title}
              </p>
              <p id={dialogErrorDetailId}>{errorMessage}</p>
            </div>
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel
              disabled={switchingConversation}
              title={tc("cancel")}
            >
              {tc("cancel")}
            </AlertDialogCancel>
            <AlertDialogAction
              disabled={switchingConversation}
              aria-busy={switchingConversation}
              aria-label={switchActionLabel}
              title={switchActionLabel}
              onClick={(event) => {
                event.preventDefault();
                void handleSwitchConfirm();
              }}
            >
              {switchActionLabel}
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
  const timeLabel = useRelativeTime(conv.updated_at);
  const displayName = getSwitcherConversationDisplayName(conv, characterName);

  return (
    <button
      type="button"
      title={displayName}
      aria-current={isCurrent ? "true" : undefined}
      className={`flex w-full cursor-pointer items-center gap-2 rounded-md px-3 py-2 text-left transition-colors duration-200 hover:bg-accent/50 ${isCurrent ? "bg-accent" : ""} ${isArchived ? "opacity-60" : ""}`}
      onClick={onSelect}
    >
      {isCurrent && (
        <span aria-hidden="true" className="size-1.5 shrink-0 rounded-full bg-primary" />
      )}
      <span className="flex-1 truncate text-sm">
        {displayName}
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
