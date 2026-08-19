"use client";

import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { motion, useReducedMotion } from "framer-motion";
import { MessageSquare, Plus, Search } from "lucide-react";

import { CharacterDialog } from "@/components/character-dialog";
import { EmptyState } from "@/components/empty-state";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import type { Character } from "@/hooks/use-characters";
import { useRelativeTime } from "@/hooks/use-relative-time";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import { type Conversation, useChatStore } from "@/stores/chat-store";

interface ContactListProps {
  characters: Character[];
  refreshCharacters: () => void;
  onSelectConversation?: (conversationId: string) => void;
  className?: string;
}

interface ContactListErrorState {
  readonly title: string;
  readonly message: string;
}

function ContactListAlert({
  error,
  titleId,
  detailId,
  retryLabel,
  retrying,
  onRetry,
}: {
  error: ContactListErrorState;
  titleId: string;
  detailId: string;
  retryLabel?: string;
  retrying?: boolean;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
    >
      <p id={titleId} className="sr-only">{error.title}</p>
      <p id={detailId}>{error.message}</p>
      {retryLabel && onRetry ? (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="mt-1 h-7 px-2 text-xs text-destructive hover:text-destructive"
          onClick={onRetry}
          disabled={retrying}
          aria-busy={retrying}
        >
          {retryLabel}
        </Button>
      ) : null}
    </div>
  );
}

function resolveContactErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.message.trim()) return error.message;
  if (error instanceof Error && error.message.trim()) return error.message;
  if (typeof error === "string" && error.trim()) return error.trim();
  return fallback;
}

export function ContactList({
  characters,
  refreshCharacters,
  onSelectConversation,
  className,
}: ContactListProps) {
  const shouldReduceMotion = Boolean(useReducedMotion());
  const t = useTranslations("contacts");
  const conversations = useChatStore((state) => state.conversations);
  const currentConversationId = useChatStore((state) => state.currentConversationId);
  const loadConversations = useChatStore((state) => state.loadConversations);
  const selectConversation = useChatStore((state) => state.selectConversation);
  const createConversation = useChatStore((state) => state.createConversation);
  const { profiles } = useUserProfiles();
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadingError, setLoadingError] = useState<ContactListErrorState | null>(null);
  const [conversationError, setConversationError] = useState<ContactListErrorState | null>(null);
  const [selectingConversationId, setSelectingConversationId] = useState<string | null>(null);
  const [newConversationOpen, setNewConversationOpen] = useState(false);
  const [characterDialogOpen, setCharacterDialogOpen] = useState(false);
  const [selectedCharacterId, setSelectedCharacterId] = useState("");
  const [selectedProfileId, setSelectedProfileId] = useState("");
  const [creatingConversation, setCreatingConversation] = useState(false);
  const loadRequestSeqRef = useRef(0);
  const selectRequestSeqRef = useRef(0);
  const createRequestSeqRef = useRef(0);
  const searchInputId = useId();
  const errorTitleId = useId();
  const errorDetailId = useId();

  const characterMap = useMemo(
    () => new Map(characters.map((character) => [character.id, character])),
    [characters],
  );

  const sortedConversations = useMemo(
    () => [...conversations].sort(
      (left, right) => new Date(right.updated_at).getTime() - new Date(left.updated_at).getTime(),
    ),
    [conversations],
  );

  const filteredConversations = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    if (!query) return sortedConversations;

    return sortedConversations.filter((conversation) => {
      const characterName = characterMap.get(conversation.character_id)?.name ?? "";
      return [
        conversation.title,
        conversation.last_message_content,
        conversation.user_profile_name,
        characterName,
      ].some((value) => value?.toLocaleLowerCase().includes(query));
    });
  }, [characterMap, search, sortedConversations]);

  const loadConversationList = useCallback(async () => {
    const requestSeq = loadRequestSeqRef.current + 1;
    loadRequestSeqRef.current = requestSeq;
    setLoading(true);
    try {
      const result = await loadConversations();
      if (loadRequestSeqRef.current !== requestSeq || result !== "applied") return;
      setLoadingError(null);
    } catch (error) {
      if (loadRequestSeqRef.current !== requestSeq) return;
      const fallback = t("loadConversationsFailed");
      setLoadingError({ title: fallback, message: resolveContactErrorMessage(error, fallback) });
    } finally {
      if (loadRequestSeqRef.current === requestSeq) setLoading(false);
    }
  }, [loadConversations, t]);

  useEffect(() => {
    void loadConversationList();
    return () => {
      loadRequestSeqRef.current += 1;
      selectRequestSeqRef.current += 1;
      createRequestSeqRef.current += 1;
    };
  }, [loadConversationList]);

  useEffect(() => {
    if (!newConversationOpen) return;
    setSelectedCharacterId((current) => current || characters[0]?.id || "");
    setSelectedProfileId((current) => current || profiles.find((profile) => profile.is_default)?.id || profiles[0]?.id || "");
    setConversationError(null);
  }, [characters, newConversationOpen, profiles]);

  const handleSelectConversation = useCallback(async (conversation: Conversation) => {
    if (selectingConversationId) return;
    const requestSeq = selectRequestSeqRef.current + 1;
    selectRequestSeqRef.current = requestSeq;
    setConversationError(null);
    setSelectingConversationId(conversation.id);
    try {
      const result = await selectConversation(conversation.id, conversation);
      if (selectRequestSeqRef.current !== requestSeq || result !== "applied") return;
      onSelectConversation?.(conversation.id);
    } catch (error) {
      if (selectRequestSeqRef.current !== requestSeq) return;
      const fallback = t("selectConversationFailed");
      setConversationError({ title: fallback, message: resolveContactErrorMessage(error, fallback) });
    } finally {
      if (selectRequestSeqRef.current === requestSeq) setSelectingConversationId(null);
    }
  }, [onSelectConversation, selectConversation, selectingConversationId, t]);

  const handleCreateConversation = useCallback(async () => {
    if (!selectedCharacterId || !selectedProfileId || creatingConversation) return;
    const requestSeq = createRequestSeqRef.current + 1;
    createRequestSeqRef.current = requestSeq;
    setConversationError(null);
    setCreatingConversation(true);
    try {
      const conversation = await createConversation(selectedCharacterId, undefined, selectedProfileId);
      if (createRequestSeqRef.current !== requestSeq) return;
      const result = await selectConversation(conversation.id, conversation);
      if (createRequestSeqRef.current !== requestSeq || result !== "applied") return;
      setNewConversationOpen(false);
      onSelectConversation?.(conversation.id);
    } catch (error) {
      if (createRequestSeqRef.current !== requestSeq) return;
      const fallback = t("newConversationFailed");
      setConversationError({ title: fallback, message: resolveContactErrorMessage(error, fallback) });
    } finally {
      if (createRequestSeqRef.current === requestSeq) setCreatingConversation(false);
    }
  }, [createConversation, creatingConversation, onSelectConversation, selectConversation, selectedCharacterId, selectedProfileId, t]);

  const errorState = conversationError ?? loadingError;

  return (
    <div className={cn("app-middle-panel relative flex h-full min-h-0 flex-col", className)}>
      <div className="app-middle-panel-header flex items-center justify-between gap-3 px-6">
        <h1 className="app-middle-panel-title text-xl font-semibold text-foreground">{t("recentTitle")}</h1>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="chat-contact-action h-10 w-10 rounded-full text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
          onClick={() => setNewConversationOpen(true)}
          aria-label={t("newConversation")}
          title={t("newConversation")}
          data-testid="new-conversation"
        >
          <Plus aria-hidden="true" className="size-4.5" />
        </Button>
      </div>

      <div className="app-middle-panel-search px-4 py-4">
        <div className="relative">
          <Search aria-hidden="true" className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            id={searchInputId}
            name="conversation-search"
            aria-label={t("searchConversationPlaceholder")}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("searchConversationPlaceholder")}
            className="chat-contact-search h-11 rounded-full border-0 pl-11 pr-4 text-sm shadow-none focus-visible:ring-2 focus-visible:ring-[color:var(--chat-accent-soft)]"
          />
        </div>
      </div>

      {errorState && !(newConversationOpen && conversationError) ? (
        <div className="px-5 pb-2">
          <ContactListAlert
            error={errorState}
            titleId={errorTitleId}
            detailId={errorDetailId}
            retryLabel={loadingError && !conversationError
              ? t(loading ? "retryingLoadConversations" : "retryLoadConversations")
              : undefined}
            retrying={loading}
            onRetry={loadingError && !conversationError
              ? () => void loadConversationList()
              : undefined}
          />
        </div>
      ) : null}

      <ScrollArea className="chat-contact-scroll-area min-h-0 flex-1">
        <div className="space-y-1.5 px-4 pb-6 pt-3">
          {loading && sortedConversations.length === 0 ? (
            Array.from({ length: 5 }).map((_, index) => (
              <div key={index} className="flex min-h-20 items-center gap-4 rounded-lg px-4 py-3">
                <Skeleton className="h-12 w-12 shrink-0 rounded-full" />
                <div className="min-w-0 flex-1 space-y-2">
                  <Skeleton className="h-4 w-2/3" />
                  <Skeleton className="h-3 w-5/6" />
                </div>
              </div>
            ))
          ) : filteredConversations.length > 0 ? (
            filteredConversations.map((conversation, index) => (
              <RecentConversationRow
                key={conversation.id}
                conversation={conversation}
                character={characterMap.get(conversation.character_id)}
                active={conversation.id === currentConversationId}
                selecting={conversation.id === selectingConversationId}
                reduceMotion={shouldReduceMotion}
                index={index}
                fallbackTitle={t("newChat")}
                noMessageLabel={t("lastMessage")}
                onSelect={handleSelectConversation}
              />
            ))
          ) : (
            <EmptyState
              icon={MessageSquare}
              title={search.trim() ? t("noSearchResults") : t("noConversations")}
              description={search.trim() ? undefined : t("noConversationsDesc")}
              className="mx-1 my-6 border-0 bg-transparent px-3 shadow-none"
            />
          )}
        </div>
      </ScrollArea>

      <Dialog open={newConversationOpen} onOpenChange={setNewConversationOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{t("newConversation")}</DialogTitle>
            <DialogDescription>{t("newConversationDesc")}</DialogDescription>
          </DialogHeader>
          {conversationError ? (
            <ContactListAlert
              error={conversationError}
              titleId={errorTitleId}
              detailId={errorDetailId}
            />
          ) : null}
          {characters.length === 0 ? (
            <div className="space-y-3 py-2">
              <p className="text-sm text-muted-foreground">{t("noCharactersDesc")}</p>
              <Button
                type="button"
                className="w-full"
                onClick={() => {
                  setNewConversationOpen(false);
                  setCharacterDialogOpen(true);
                }}
              >
                {t("createCharacter")}
              </Button>
            </div>
          ) : profiles.length === 0 ? (
            <div className="space-y-3 py-2">
              <p className="text-sm text-muted-foreground">{t("profileRequired")}</p>
              <Button asChild className="w-full">
                <Link href="/settings?panel=profile">{t("createProfile")}</Link>
              </Button>
            </div>
          ) : (
            <>
              <div className="grid gap-4 py-2">
                <div className="grid gap-2">
                  <Label htmlFor="new-conversation-character">{t("selectCharacter")}</Label>
                  <Select value={selectedCharacterId} onValueChange={setSelectedCharacterId}>
                    <SelectTrigger id="new-conversation-character">
                      <SelectValue placeholder={t("selectCharacter")} />
                    </SelectTrigger>
                    <SelectContent>
                      {characters.map((character) => (
                        <SelectItem key={character.id} value={character.id}>{character.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="new-conversation-profile">{t("selectProfile")}</Label>
                  <Select value={selectedProfileId} onValueChange={setSelectedProfileId}>
                    <SelectTrigger id="new-conversation-profile">
                      <SelectValue placeholder={t("selectProfile")} />
                    </SelectTrigger>
                    <SelectContent>
                      {profiles.map((profile) => (
                        <SelectItem key={profile.id} value={profile.id}>{profile.username}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <DialogFooter>
                <Button
                  type="button"
                  onClick={() => void handleCreateConversation()}
                  disabled={!selectedCharacterId || !selectedProfileId || creatingConversation}
                  aria-busy={creatingConversation}
                >
                  {creatingConversation ? t("creatingConversation") : t("startConversation")}
                </Button>
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>

      <CharacterDialog
        open={characterDialogOpen}
        onOpenChange={setCharacterDialogOpen}
        character={null}
        onSaved={refreshCharacters}
      />
    </div>
  );
}

function RecentConversationRow({
  conversation,
  character,
  active,
  selecting,
  reduceMotion,
  index,
  fallbackTitle,
  noMessageLabel,
  onSelect,
}: {
  conversation: Conversation;
  character?: Character;
  active: boolean;
  selecting: boolean;
  reduceMotion: boolean;
  index: number;
  fallbackTitle: string;
  noMessageLabel: string;
  onSelect: (conversation: Conversation) => void;
}) {
  const timeLabel = useRelativeTime(conversation.updated_at);
  const title = conversation.title || conversation.user_profile_name || character?.name || fallbackTitle;
  const preview = conversation.last_message_content || noMessageLabel;

  return (
    <motion.button
      type="button"
      onClick={() => onSelect(conversation)}
      disabled={selecting}
      aria-busy={selecting}
      aria-current={active ? "true" : undefined}
      data-testid={`conversation-item-${conversation.id}`}
      initial={reduceMotion ? false : { opacity: 0, y: 5 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: MOTION_DURATION.fast,
        delay: reduceMotion ? 0 : Math.min(index, 6) * 0.025,
        ease: MOTION_EASE.out,
      }}
      className={cn(
        "chat-conversation-row flex min-h-20 w-full items-center gap-4 rounded-lg px-4 py-3 text-left transition-colors",
        active && "chat-conversation-active",
        selecting && "cursor-wait opacity-70",
      )}
    >
      <Avatar className="h-12 w-12 shrink-0">
        <AvatarImage src={character?.avatar_url ?? undefined} alt="" />
        <AvatarFallback className="bg-[color:var(--chat-contact-avatar)] text-sm font-medium text-[color:var(--chat-accent-strong)]">
          {character?.name[0]?.toUpperCase() || "?"}
        </AvatarFallback>
      </Avatar>
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-3">
          <span className="truncate text-sm font-semibold text-foreground">{title}</span>
          <span className="shrink-0 text-[0.6875rem] tabular-nums text-muted-foreground">{timeLabel}</span>
        </div>
        <span className="mt-1 block truncate text-xs leading-5 text-muted-foreground">{preview}</span>
      </div>
    </motion.button>
  );
}
