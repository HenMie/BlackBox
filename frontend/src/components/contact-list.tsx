"use client";

import { useEffect, useState, useCallback, useMemo, useId, useRef } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { Plus, Search, MessageSquare, Pencil, ChevronRight, User } from "lucide-react";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { CharacterDialog } from "@/components/character-dialog";
import { EmptyState } from "@/components/empty-state";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { Character } from "@/hooks/use-characters";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { useRelativeTime } from "@/hooks/use-relative-time";
import { useChatStore, type Conversation } from "@/stores/chat-store";
import { FadeIn, AnimatedCollapse, fadeVariants, MOTION_DURATION } from "@/components/motion";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";

interface ContactListProps {
  characters: Character[];
  refreshCharacters: () => void;
  onSelectConversation?: (conversationId: string) => void;
  onEditCharacter?: (characterId: string) => void;
  className?: string;
}

function resolveContactErrorMessage(error: unknown, fallback: string) {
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

interface ContactListErrorState {
  readonly title: string;
  readonly message: string;
}

export function ContactList({
  characters,
  refreshCharacters,
  onSelectConversation,
  onEditCharacter,
  className,
}: ContactListProps) {
  const shouldReduceMotion = Boolean(useReducedMotion());
  const t = useTranslations("contacts");
  const tCharacter = useTranslations("character");
  const tProfile = useTranslations("userProfile");
  const loadConversationsFailedText = t("loadConversationsFailed");
  const searchInputId = useId();
  const contactErrorTitleId = useId();
  const contactErrorDetailId = useId();
  const conversations = useChatStore((s) => s.conversations);
  const currentConversationId = useChatStore((s) => s.currentConversationId);
  const loadConversations = useChatStore((s) => s.loadConversations);
  const selectConversation = useChatStore((s) => s.selectConversation);
  const createConversation = useChatStore((s) => s.createConversation);
  const { profiles } = useUserProfiles();
  const defaultProfile = profiles.find((p) => p.is_default) ?? profiles[0];
  const [charDialogOpen, setCharDialogOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadingError, setLoadingError] = useState<ContactListErrorState | null>(null);
  const [hasAnimated, setHasAnimated] = useState(false);
  const [conversationError, setConversationError] = useState<ContactListErrorState | null>(null);
  const [creatingConversationFor, setCreatingConversationFor] = useState<string | null>(null);
  const [selectingConversationId, setSelectingConversationId] = useState<string | null>(null);
  const createRequestSeqRef = useRef(0);
  const selectRequestSeqRef = useRef(0);
  const conversationLoadRequestSeqRef = useRef(0);
  const conversationLoadPendingRef = useRef(false);
  const animationTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [collapsedOverrides, setCollapsedOverrides] = useState<Record<string, boolean>>({});
  // Track which character is showing the profile selector for new conversation
  const [creatingForCharId, setCreatingForCharId] = useState<string | null>(null);
  const [selectedProfileId, setSelectedProfileId] = useState<string>("");

  const loadConversationList = useCallback(async () => {
    if (conversationLoadPendingRef.current) return;

    const requestSeq = conversationLoadRequestSeqRef.current + 1;
    conversationLoadRequestSeqRef.current = requestSeq;
    conversationLoadPendingRef.current = true;
    setLoading(true);
    try {
      const result = await loadConversations();
      if (conversationLoadRequestSeqRef.current !== requestSeq) return;
      if (result !== "applied") {
        setLoadingError((currentError) => currentError ?? {
          title: loadConversationsFailedText,
          message: loadConversationsFailedText,
        });
        return;
      }
      setLoadingError(null);
    } catch (error) {
      if (conversationLoadRequestSeqRef.current !== requestSeq) return;
      setLoadingError({
        title: loadConversationsFailedText,
        message: resolveContactErrorMessage(error, loadConversationsFailedText),
      });
    } finally {
      if (conversationLoadRequestSeqRef.current === requestSeq) {
        conversationLoadPendingRef.current = false;
        setLoading(false);
        if (animationTimerRef.current) {
          clearTimeout(animationTimerRef.current);
        }
        animationTimerRef.current = setTimeout(() => {
          setHasAnimated(true);
        }, 500);
      }
    }
  }, [loadConversations, loadConversationsFailedText]);

  useEffect(() => {
    void loadConversationList();
    return () => {
      conversationLoadRequestSeqRef.current += 1;
      conversationLoadPendingRef.current = false;
      if (animationTimerRef.current) {
        clearTimeout(animationTimerRef.current);
        animationTimerRef.current = null;
      }
    };
  }, [loadConversationList]);

  useEffect(() => () => {
    createRequestSeqRef.current += 1;
    selectRequestSeqRef.current += 1;
  }, []);

  // Build character lookup
  const charMap = useMemo(() => {
    const map = new Map<string, Character>();
    characters.forEach((c) => map.set(c.id, c));
    return map;
  }, [characters]);

  // Group conversations by character, include ALL conversations
  const treeItems = useMemo(() => {
    const grouped = new Map<string, Conversation[]>();
    conversations.forEach((conv) => {
      const existing = grouped.get(conv.character_id) || [];
      existing.push(conv);
      grouped.set(conv.character_id, existing);
    });

    const items: Array<{
      character: Character;
      conversations: Conversation[];
    }> = [];

    // Characters with conversations first
    grouped.forEach((convs, charId) => {
      const char = charMap.get(charId);
      if (!char) return;
      const sorted = [...convs].sort(
        (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
      );
      items.push({ character: char, conversations: sorted });
    });

    // Characters without conversations
    characters.forEach((char) => {
      if (!grouped.has(char.id)) {
        items.push({ character: char, conversations: [] });
      }
    });

    // Sort: characters with recent conversations first, then by name
    items.sort((a, b) => {
      if (a.conversations.length > 0 && b.conversations.length > 0) {
        return new Date(b.conversations[0].updated_at).getTime() - new Date(a.conversations[0].updated_at).getTime();
      }
      if (a.conversations.length > 0) return -1;
      if (b.conversations.length > 0) return 1;
      return a.character.name.localeCompare(b.character.name);
    });

    return items;
  }, [conversations, characters, charMap]);

  // Filter by search (character name or profile name)
  const filteredItems = useMemo(() => {
    if (!search.trim()) return treeItems;
    const q = search.toLowerCase();
    return treeItems
      .map((item) => {
        const charMatch = item.character.name.toLowerCase().includes(q);
        if (charMatch) return item;
        // Filter conversations by profile name
        const matchedConvs = item.conversations.filter(
          (conv) => conv.user_profile_name?.toLowerCase().includes(q)
        );
        if (matchedConvs.length > 0) {
          return { ...item, conversations: matchedConvs };
        }
        return null;
      })
      .filter(Boolean) as typeof treeItems;
  }, [treeItems, search]);

  const toggleExpand = useCallback((charId: string) => {
    setCollapsedOverrides((prev) => {
      const defaultCollapsed = !treeItems.some(
        (item) => item.character.id === charId && item.conversations.length > 0
      );
      const current = prev[charId] ?? defaultCollapsed;
      return {
        ...prev,
        [charId]: !current,
      };
    });
  }, [treeItems]);

  const handleSelectConv = useCallback(
    async (convId: string) => {
      if (selectingConversationId) return;
      const requestSeq = selectRequestSeqRef.current + 1;
      selectRequestSeqRef.current = requestSeq;
      setConversationError(null);
      setSelectingConversationId(convId);
      try {
        const result = await selectConversation(convId);
        if (selectRequestSeqRef.current !== requestSeq) return;
        if (result !== "applied") return;
        onSelectConversation?.(convId);
      } catch (error) {
        if (selectRequestSeqRef.current !== requestSeq) return;
        const fallback = t("selectConversationFailed");
        setConversationError({
          title: fallback,
          message: resolveContactErrorMessage(error, fallback),
        });
      } finally {
        if (selectRequestSeqRef.current !== requestSeq) return;
        setSelectingConversationId(null);
      }
    },
    [selectConversation, onSelectConversation, selectingConversationId, t]
  );

  const handleNewConversation = useCallback(
    async (characterId: string, profileId: string) => {
      if (!profileId || creatingConversationFor) return;
      const requestSeq = createRequestSeqRef.current + 1;
      createRequestSeqRef.current = requestSeq;
      const requestCharacterId = characterId;
      const requestDefaultProfileId = defaultProfile?.id ?? "";
      setConversationError(null);
      setCreatingConversationFor(requestCharacterId);
      const now = new Date();
      const pad = (n: number) => String(n).padStart(2, "0");
      const charName = charMap.get(requestCharacterId)?.name ?? "";
      const title = `${charName} ${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`;
      let createdConversationId: string | null = null;
      try {
        const conv = await createConversation(
          requestCharacterId,
          title,
          profileId,
        );
        if (createRequestSeqRef.current !== requestSeq) return;
        createdConversationId = conv.id;

        setCollapsedOverrides((prev) => ({
          ...prev,
          [requestCharacterId]: false,
        }));
        const result = await selectConversation(conv.id);
        if (createRequestSeqRef.current !== requestSeq) return;
        if (result !== "applied") return;

        onSelectConversation?.(conv.id);
        if (createRequestSeqRef.current !== requestSeq) return;
        setCreatingForCharId(null);
        setSelectedProfileId(requestDefaultProfileId);
      } catch (error) {
        if (createRequestSeqRef.current !== requestSeq) return;

        const fallback = createdConversationId
          ? t("selectConversationFailed")
          : t("newConversationFailed");
        setConversationError({
          title: fallback,
          message: resolveContactErrorMessage(error, fallback),
        });
      } finally {
        if (createRequestSeqRef.current !== requestSeq) return;

        setCreatingConversationFor(null);
      }
    },
    [charMap, createConversation, creatingConversationFor, selectConversation, onSelectConversation, defaultProfile?.id, t]
  );

  const handleNewChat = useCallback(
    () => setCharDialogOpen(true),
    []
  );

  const handleCharacterSaved = useCallback(() => {
    refreshCharacters();
    setConversationError(null);
    void loadConversationList();
  }, [loadConversationList, refreshCharacters]);

  const handlePrepareFirstConversation = useCallback((characterId: string) => {
    if (creatingConversationFor) return;

    setConversationError(null);
    setCollapsedOverrides((prev) => ({
      ...prev,
      [characterId]: false,
    }));
    setCreatingForCharId(characterId);
    setSelectedProfileId(defaultProfile?.id ?? "");
  }, [creatingConversationFor, defaultProfile?.id]);

  const contactError = conversationError ?? loadingError;
  const isCreatingConversation = creatingConversationFor !== null;

  return (
    <div className={cn("flex h-full flex-col", className)}>
      {/* Header */}
      <div className="flex items-center justify-between px-4 pt-4 pb-2.5">
        <h1 className="text-lg font-semibold tracking-tight text-foreground">{t("title")}</h1>
        <Button
          variant="ghost"
          size="icon"
          onClick={handleNewChat}
          disabled={isCreatingConversation}
          aria-busy={isCreatingConversation}
          aria-label={t("newChat")}
          title={t("newChat")}
          style={{
            borderColor: "var(--theme-shell-accent-border)",
            backgroundColor: "var(--theme-shell-accent-soft)",
            color: "var(--theme-shell-accent)",
          }}
          className="h-9 w-9 rounded-full border border-white/10 bg-background/52 text-primary backdrop-blur-sm transition-colors hover:bg-background/68"
        >
          <Plus className="size-5" />
        </Button>
      </div>

      {/* Search */}
      <div className="px-4 pb-3">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 size-4 [transform:translateY(-50%)] text-muted-foreground" />
          <Input
            id={searchInputId}
            name="conversation-search"
            aria-label={t("searchPlaceholder")}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("searchPlaceholder")}
            className="h-10 rounded-2xl border border-white/12 bg-background/52 pl-9 text-sm backdrop-blur-sm transition-colors focus-visible:border-primary/24 focus-visible:ring-1 focus-visible:ring-primary/12"
          />
        </div>
      </div>
      {contactError ? (
        <div className="px-4 pb-2">
          <div
            role="alert"
            aria-labelledby={contactErrorTitleId}
            aria-describedby={contactErrorDetailId}
            className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
          >
            <p id={contactErrorTitleId} className="sr-only">
              {contactError.title}
            </p>
            <p id={contactErrorDetailId}>{contactError.message}</p>
            {loadingError && !conversationError ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => void loadConversationList()}
                disabled={loading}
                aria-busy={loading}
                aria-label={t(loading ? "retryingLoadConversations" : "retryLoadConversations")}
                title={t(loading ? "retryingLoadConversations" : "retryLoadConversations")}
                className="mt-2 h-7 rounded-md px-2 text-xs text-destructive hover:text-destructive"
              >
                {t(loading ? "retryingLoadConversations" : "retryLoadConversations")}
              </Button>
            ) : null}
          </div>
        </div>
      ) : null}

      {/* Contact Tree */}
      <div className="flex-1 overflow-y-auto px-2 pb-4">
        <AnimatePresence mode="wait">
        {loading && filteredItems.length === 0 ? (
          <motion.div key="skeleton" variants={fadeVariants} initial="initial" animate="animate" exit="exit" transition={{ duration: MOTION_DURATION.fast }} className="space-y-1">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="mx-2 flex items-center gap-3 rounded-[1.25rem] border border-paper-border/24 bg-paper/72 px-4 py-3">
                <Skeleton className="h-12 w-12 rounded-full shrink-0" />
                <div className="flex-1 space-y-2">
                  <Skeleton className="h-4 w-24" />
                  <Skeleton className="h-3 w-40" />
                </div>
              </div>
            ))}
          </motion.div>
        ) : !loading && filteredItems.length === 0 ? (
          <motion.div key="empty" variants={fadeVariants} initial="initial" animate="animate" exit="exit" transition={{ duration: MOTION_DURATION.fast }}>
          <EmptyState
            icon={MessageSquare}
            title={characters.length === 0 ? t("noCharacters") : t("noConversations")}
            description={
              characters.length === 0
                ? t("noCharactersDesc")
                : t("noConversationsDesc")
            }
          />
          </motion.div>
        ) : (
          <motion.div key="content" variants={fadeVariants} initial="initial" animate="animate" exit="exit" transition={{ duration: MOTION_DURATION.fast }}>
            {filteredItems.map((item, i) => {
              const isExpanded = !(collapsedOverrides[item.character.id] ?? item.conversations.length === 0);
              const isPreparingConversation = creatingForCharId === item.character.id;
              const isCreatingThisConversation = creatingConversationFor === item.character.id;
              const content = (
                <section
                  key={item.character.id}
                  className="mx-2 mb-2 rounded-[1.35rem] bg-transparent p-0"
                >
                  <div
                    className={cn(
                      "group/contact relative flex min-w-0 items-center gap-1 overflow-hidden rounded-[1.18rem] px-2 py-1.5 transition-[background-color,box-shadow]",
                      isExpanded
                        ? "bg-background/34 backdrop-blur-sm"
                        : "bg-transparent hover:bg-background/18",
                    )}
                  >
                    <button
                      type="button"
                      onClick={() => toggleExpand(item.character.id)}
                      data-testid={`character-row-${item.character.id}`}
                      className="flex min-h-11 min-w-0 flex-1 items-center gap-3 overflow-hidden rounded-[1rem] px-2 py-2 text-left"
                      aria-expanded={isExpanded}
                    >
                      <ChevronRight
                        className={cn(
                          "size-4 shrink-0 text-muted-foreground/80 transition-transform duration-200",
                          isExpanded && "rotate-90",
                        )}
                      />
                      <motion.div
                        layoutId={shouldReduceMotion ? undefined : `chat-character-avatar-${item.character.id}`}
                        transition={{ duration: 0.34, ease: [0.22, 1, 0.36, 1] }}
                        className="relative shrink-0"
                      >
                        <Avatar className="h-10 w-10">
                          <AvatarImage src={item.character.avatar_url ?? undefined} />
                          <AvatarFallback className="bg-paper-muted/76 text-primary text-sm font-semibold">
                            {item.character.name[0]?.toUpperCase()}
                          </AvatarFallback>
                        </Avatar>
                      </motion.div>
                      <div className="min-w-0 flex-1 overflow-hidden">
                        <motion.span
                          layoutId={shouldReduceMotion ? undefined : `chat-character-name-${item.character.id}`}
                          transition={{ duration: 0.34, ease: [0.22, 1, 0.36, 1] }}
                          className="block truncate text-sm font-semibold text-foreground"
                        >
                          {item.character.name}
                        </motion.span>
                      </div>
                    </button>
                    <div className="ml-1 flex shrink-0 items-center gap-1 md:absolute md:right-2 md:top-1/2 md:ml-0 md:-translate-y-1/2 md:translate-x-1 md:opacity-0 md:pointer-events-none md:group-hover/contact:translate-x-0 md:group-hover/contact:opacity-100 md:group-hover/contact:pointer-events-auto md:group-focus-within/contact:translate-x-0 md:group-focus-within/contact:opacity-100 md:group-focus-within/contact:pointer-events-auto">
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => handlePrepareFirstConversation(item.character.id)}
                        data-testid={`new-conversation-row-${item.character.id}`}
                        disabled={isCreatingConversation}
                        aria-busy={isCreatingThisConversation}
                        aria-label={t("newConversation")}
                        title={t("newConversation")}
                        style={{
                          backgroundColor: "var(--theme-shell-accent-soft)",
                          color: "var(--theme-shell-accent)",
                        }}
                        className="h-8 w-8 rounded-full bg-background/38 text-muted-foreground transition-[background-color,color,opacity,transform] hover:bg-background/56 hover:text-foreground"
                      >
                        <Plus className="size-3.5" />
                      </Button>
                      <button
                        type="button"
                        onClick={() => onEditCharacter?.(item.character.id)}
                        aria-label={tCharacter("editCharacter")}
                        title={tCharacter("editCharacter")}
                        className="flex h-8 w-8 shrink-0 items-center justify-center self-center rounded-full bg-background/38 text-muted-foreground transition-[background-color,color] hover:bg-background/56 hover:text-foreground"
                      >
                        <Pencil className="size-3.5" />
                      </button>
                    </div>
                  </div>

                  <AnimatedCollapse open={isExpanded}>
                    <div className="px-2 pb-1.5 pt-0.5">
                      <div className="rounded-[1.05rem] bg-transparent p-1 pl-12">
                        {item.conversations.length > 0 ? (
                          <div className="space-y-1">
                            {item.conversations.map((conv) => (
                              <ConversationSubItem
                                key={conv.id}
                                conv={conv}
                                isActive={conv.id === currentConversationId}
                                fallbackLabel={t("newChat")}
                                noMessageLabel={t("lastMessage")}
                                profiles={profiles}
                                reduceMotion={shouldReduceMotion}
                                isSelecting={conv.id === selectingConversationId}
                                onSelect={handleSelectConv}
                              />
                            ))}
                          </div>
                        ) : !isPreparingConversation ? (
                          <p className="px-4 py-3 text-xs leading-5 text-muted-foreground">
                            {t("noConversationsDesc")}
                          </p>
                        ) : null}

                        {isPreparingConversation ? (
                          profiles.length > 0 ? (
                            <div className="mt-1 flex items-center gap-2.5 rounded-[0.95rem] bg-background/44 px-3 py-2.5 backdrop-blur-sm">
                              <Select
                                value={selectedProfileId}
                                onValueChange={setSelectedProfileId}
                              >
                                <SelectTrigger
                                  aria-label={t("selectProfile")}
                                  className="h-9 flex-1 border-white/12 bg-background/72 text-xs"
                                >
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
                              <Button
                                size="sm"
                                variant="ghost"
                                className="h-9 rounded-full bg-background/64 px-3 text-xs font-medium text-primary hover:bg-background/78"
                                onClick={() => handleNewConversation(item.character.id, selectedProfileId)}
                                disabled={!selectedProfileId || isCreatingConversation}
                                aria-busy={isCreatingThisConversation}
                              >
                                <Plus className="mr-1 size-3" />
                                {isCreatingThisConversation ? t("creatingConversation") : t("newChat")}
                              </Button>
                            </div>
                          ) : (
                            <div
                              data-testid={`profile-required-row-${item.character.id}`}
                              className="mt-1 rounded-[0.95rem] bg-background/44 px-3 py-2.5 backdrop-blur-sm"
                            >
                              <p className="text-xs leading-5 text-muted-foreground">
                                {tProfile("noProfiles")}
                              </p>
                              <Link
                                href="/settings?panel=profile"
                                className="mt-1 inline-flex items-center gap-1.5 rounded-full bg-background/64 px-3 py-1.5 text-xs font-medium text-primary transition-colors hover:bg-background/78"
                              >
                                <Plus className="size-3" />
                                {t("createProfile")}
                              </Link>
                            </div>
                          )
                        ) : null}
                      </div>
                    </div>
                  </AnimatedCollapse>
                </section>
              );

              return hasAnimated ? (
                <div key={item.character.id}>{content}</div>
              ) : (
                <FadeIn key={item.character.id} delay={i * 0.03}>
                  {content}
                </FadeIn>
              );
            })}
          </motion.div>
        )}
        </AnimatePresence>
      </div>

      <CharacterDialog
        open={charDialogOpen}
        onOpenChange={setCharDialogOpen}
        character={null}
        onOpenCharacterSettings={onEditCharacter}
        onCreateFirstConversation={handlePrepareFirstConversation}
        onSaved={handleCharacterSaved}
      />
    </div>
  );
}

// ── Conversation sub-item component ─────────────────────────────

function ConversationSubItem({
  conv,
  isActive,
  fallbackLabel,
  noMessageLabel,
  profiles,
  reduceMotion,
  isSelecting,
  onSelect,
}: {
  conv: Conversation;
  isActive: boolean;
  fallbackLabel: string;
  noMessageLabel: string;
  profiles: { id: string; username: string; avatar_url: string | null }[];
  reduceMotion: boolean;
  isSelecting: boolean;
  onSelect: (id: string) => Promise<void> | void;
}) {
  const timeLabel = useRelativeTime(conv.updated_at);
  const profile = conv.user_profile_id
    ? profiles.find((p) => p.id === conv.user_profile_id)
    : undefined;
  const label = conv.user_profile_name || conv.title || fallbackLabel;
  const preview = conv.last_message_content || conv.title || noMessageLabel;

  return (
    <button
      type="button"
      onClick={() => {
        void onSelect(conv.id);
      }}
      disabled={isSelecting}
      aria-busy={isSelecting}
      data-testid={`conversation-item-${conv.id}`}
      style={
        isActive
          ? {
              backgroundColor: "color-mix(in oklab, var(--theme-shell-accent-soft) 78%, white 22%)",
              boxShadow: "inset 0 0 0 1px color-mix(in oklab, var(--theme-shell-accent-border) 38%, transparent)",
            }
          : undefined
      }
      className={cn(
        "flex min-h-10 w-full items-start gap-2.5 rounded-[0.95rem] px-3 py-2.5 text-left transition-[background-color,box-shadow] cursor-pointer",
        "hover:bg-background/26 active:bg-background/36",
        isActive && "bg-background/60 backdrop-blur-sm",
        isSelecting && "cursor-wait opacity-75",
      )}
    >
      {/* Profile avatar */}
      <Avatar className="h-8 w-8 shrink-0">
        <AvatarImage src={profile?.avatar_url ?? undefined} />
        <AvatarFallback
          style={{
            backgroundColor: "var(--theme-shell-accent-soft)",
            color: "var(--theme-shell-accent)",
          }}
          className="bg-background/48 text-muted-foreground text-xs"
        >
          {profile ? profile.username[0]?.toUpperCase() : <User className="size-3.5" />}
        </AvatarFallback>
      </Avatar>

      {/* Text content */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between gap-2">
          <motion.span
            layoutId={reduceMotion ? undefined : `chat-conversation-context-${conv.id}`}
            transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
            className="truncate text-sm font-medium text-foreground"
          >
            {label}
          </motion.span>
          <span className="shrink-0 text-[10px] text-muted-foreground/80 tabular-nums">
            {timeLabel}
          </span>
        </div>
        <div className="mt-1">
          <span className="block truncate text-xs leading-5 text-muted-foreground">
            {preview}
          </span>
        </div>
      </div>
    </button>
  );
}
