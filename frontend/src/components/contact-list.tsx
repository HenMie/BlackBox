"use client";

import { useEffect, useState, useCallback, useMemo, useId } from "react";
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
  const searchInputId = useId();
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
  const [hasAnimated, setHasAnimated] = useState(false);
  const [conversationError, setConversationError] = useState("");

  const [collapsedOverrides, setCollapsedOverrides] = useState<Record<string, boolean>>({});
  // Track which character is showing the profile selector for new conversation
  const [creatingForCharId, setCreatingForCharId] = useState<string | null>(null);
  const [selectedProfileId, setSelectedProfileId] = useState<string>("");

  useEffect(() => {
    let animationTimer: ReturnType<typeof setTimeout> | null = null;
    loadConversations().finally(() => {
      setLoading(false);
      animationTimer = setTimeout(() => {
        setHasAnimated(true);
      }, 500);
    });
    return () => {
      if (animationTimer) {
        clearTimeout(animationTimer);
      }
    };
  }, [loadConversations]);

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
      await selectConversation(convId);
      onSelectConversation?.(convId);
    },
    [selectConversation, onSelectConversation]
  );

  const handleNewConversation = useCallback(
    async (characterId: string, profileId: string) => {
      if (!profileId) return;
      setConversationError("");
      const now = new Date();
      const pad = (n: number) => String(n).padStart(2, "0");
      const charName = charMap.get(characterId)?.name ?? "";
      const title = `${charName} ${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`;
      try {
        const conv = await createConversation(
          characterId,
          title,
          profileId,
        );
        setCollapsedOverrides((prev) => ({
          ...prev,
          [characterId]: false,
        }));
        await selectConversation(conv.id);
        onSelectConversation?.(conv.id);
      } catch (error) {
        setConversationError(
          error instanceof ApiError ? error.message || t("newConversationFailed") : t("newConversationFailed")
        );
      }
      setCreatingForCharId(null);
      setSelectedProfileId(defaultProfile?.id ?? "");
    },
    [charMap, createConversation, selectConversation, onSelectConversation, defaultProfile?.id, t]
  );

  const handleNewChat = useCallback(
    () => setCharDialogOpen(true),
    []
  );

  const handlePrepareFirstConversation = useCallback((characterId: string) => {
    setConversationError("");
    setCreatingForCharId(characterId);
    setSelectedProfileId(defaultProfile?.id ?? "");
  }, [defaultProfile?.id]);

  return (
    <div className={cn("flex h-full flex-col", className)}>
      {/* Header */}
      <div className="flex items-center justify-between px-4 pt-4 pb-2.5">
        <h1 className="text-lg font-semibold tracking-tight text-foreground">{t("title")}</h1>
        <Button
          variant="ghost"
          size="icon"
          onClick={handleNewChat}
          aria-label={t("newChat")}
          title={t("newChat")}
          className="h-9 w-9 rounded-full border border-paper-border/30 bg-paper/90 text-primary shadow-sm transition-colors hover:bg-paper-muted/70"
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
            className="h-10 rounded-2xl border border-paper-border/30 bg-paper/88 pl-9 text-sm shadow-sm transition-colors focus-visible:border-primary/24 focus-visible:ring-1 focus-visible:ring-primary/12"
          />
        </div>
      </div>
      {conversationError ? (
        <div className="px-4 pb-2">
          <p className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
            {conversationError}
          </p>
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
          const latestConversation = item.conversations[0];
          const latestTimeLabel = latestConversation
            ? formatRelativeTimestamp(latestConversation.updated_at)
            : null;
          const latestPreview = latestConversation
            ? latestConversation.last_message_content || latestConversation.user_profile_name || t("lastMessage")
            : t("noConversationsDesc");
          const content = (
              <div key={item.character.id}>
               {/* Character row */}
               <div
                 className={cn(
                   "group/contact mx-2 rounded-[1.25rem] border px-2 py-1 transition-[background-color,border-color,box-shadow]",
                   isExpanded
                     ? "border-paper-border/34 bg-paper/84 shadow-[0_12px_28px_-26px_rgba(15,23,42,0.18)]"
                     : "border-transparent bg-transparent hover:border-paper-border/24 hover:bg-paper-muted/28",
                 )}
               >
                 <button
                   type="button"
                   onClick={() => toggleExpand(item.character.id)}
                   data-testid={`character-row-${item.character.id}`}
                   className="flex min-h-11 min-w-0 flex-1 items-center gap-3 rounded-[1rem] px-2 py-2 text-left"
                   aria-expanded={isExpanded}
                 >
                   <ChevronRight
                     className={cn(
                        "size-4 shrink-0 text-muted-foreground/80 transition-transform duration-200",
                        isExpanded && "rotate-90"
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
                   <div className="min-w-0 flex-1">
                     <div className="flex items-center gap-2">
                       <motion.span
                         layoutId={shouldReduceMotion ? undefined : `chat-character-name-${item.character.id}`}
                         transition={{ duration: 0.34, ease: [0.22, 1, 0.36, 1] }}
                         className="truncate text-sm font-semibold text-foreground"
                       >
                         {item.character.name}
                       </motion.span>
                       {item.conversations.length > 0 && (
                         <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-paper-muted/78 px-1.5 text-[10px] font-medium text-muted-foreground/85">
                           {item.conversations.length}
                         </span>
                       )}
                       {latestTimeLabel ? (
                         <span className="shrink-0 text-[10px] text-muted-foreground/80 tabular-nums">
                           {latestTimeLabel}
                         </span>
                       ) : null}
                     </div>
                     <p className="mt-1 truncate text-xs leading-5 text-muted-foreground">
                       {latestPreview}
                     </p>
                   </div>
                 </button>
                 <button
                   type="button"
                   onClick={() => onEditCharacter?.(item.character.id)}
                   aria-label={tCharacter("editCharacter")}
                   title={tCharacter("editCharacter")}
                   className="shrink-0 rounded-full p-1.5 text-muted-foreground transition-[opacity,background-color,color] hover:bg-paper-muted/52 hover:text-foreground md:opacity-0 md:group-hover/contact:opacity-100"
                 >
                   <Pencil className="size-3.5" />
                 </button>
               </div>

              {/* Conversation sub-items */}
              <AnimatedCollapse open={isExpanded}>
                <div className="pt-1">
                  {item.conversations.map((conv) => (
                    <ConversationSubItem
                      key={conv.id}
                      conv={conv}
                      isActive={conv.id === currentConversationId}
                      fallbackLabel={t("newChat")}
                      noMessageLabel={t("lastMessage")}
                      profiles={profiles}
                      reduceMotion={shouldReduceMotion}
                      onSelect={handleSelectConv}
                    />
                  ))}

                  {/* Inline new conversation button / profile selector */}
                  {creatingForCharId === item.character.id ? (
                    profiles.length > 0 ? (
                      <div className="mx-2 mb-2 flex items-center gap-2.5 rounded-[1.125rem] border border-dashed border-paper-border/30 bg-paper/74 pl-[4.25rem] pr-3 py-2">
                        <Select
                          value={selectedProfileId}
                          onValueChange={setSelectedProfileId}
                        >
                          <SelectTrigger aria-label={t("selectProfile")} className="h-9 flex-1 border-paper-border/28 bg-paper/92 text-xs">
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
                          className="h-9 rounded-full bg-paper-muted/76 px-3 text-xs font-medium text-primary hover:bg-paper-muted/92"
                          onClick={() => handleNewConversation(item.character.id, selectedProfileId)}
                          disabled={!selectedProfileId}
                        >
                          <Plus className="size-3 mr-1" />
                          {t("newChat")}
                        </Button>
                      </div>
                    ) : (
                      <div
                        data-testid={`profile-required-row-${item.character.id}`}
                        className="mx-2 mb-2 rounded-[1.125rem] border border-dashed border-paper-border/30 bg-paper/74 pl-[4.25rem] pr-3 py-2.5"
                      >
                        <p className="text-xs leading-5 text-muted-foreground">
                          {tProfile("noProfiles")}
                        </p>
                        <Link
                          href="/settings?panel=profile"
                          className="mt-1 inline-flex items-center gap-1.5 rounded-full bg-paper-muted/76 px-3 py-1.5 text-xs font-medium text-primary transition-colors hover:bg-paper-muted/92"
                        >
                          <Plus className="size-3" />
                          {t("createProfile")}
                        </Link>
                      </div>
                    )
                  ) : (
                     <button
                       type="button"
                       onClick={() => handlePrepareFirstConversation(item.character.id)}
                       data-testid={`new-conversation-row-${item.character.id}`}
                       className="mx-2 mb-2 flex min-h-11 w-[calc(100%-1rem)] items-center gap-2.5 rounded-[1.125rem] border border-transparent pl-[4.25rem] pr-3 py-2.5 text-left text-primary transition-[background-color,border-color,color] cursor-pointer hover:border-paper-border/26 hover:bg-paper-muted/34 hover:text-primary"
                     >
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-paper-muted/76 ring-1 ring-paper-border/24">
                        <Plus className="size-3.5" />
                      </div>
                      <span className="text-sm font-medium">{t("newConversation")}</span>
                     </button>
                   )}
                 </div>
               </AnimatedCollapse>
            </div>
          );

          return hasAnimated ? (
            <div key={item.character.id}>{content}</div>
          ) : (
            <FadeIn key={item.character.id} delay={i * 0.03}>{content}</FadeIn>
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
        onSaved={() => {
          refreshCharacters();
          loadConversations();
        }}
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
  onSelect,
}: {
  conv: Conversation;
  isActive: boolean;
  fallbackLabel: string;
  noMessageLabel: string;
  profiles: { id: string; username: string; avatar_url: string | null }[];
  reduceMotion: boolean;
  onSelect: (id: string) => void;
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
      onClick={() => onSelect(conv.id)}
      data-testid={`conversation-item-${conv.id}`}
      className={cn(
        "mx-2 mb-1 flex min-h-11 w-[calc(100%-1rem)] items-start gap-2.5 rounded-[1.125rem] border border-transparent pl-[4.25rem] pr-3 py-2.5 text-left transition-[background-color,border-color,box-shadow] cursor-pointer",
        "hover:border-paper-border/24 hover:bg-paper-muted/34 active:bg-paper-muted/46",
        isActive && "border-paper-border/34 bg-paper/88 shadow-[0_12px_24px_-24px_rgba(15,23,42,0.18)]",
      )}
    >
      {/* Profile avatar */}
      <Avatar className="h-8 w-8 shrink-0 ring-1 ring-border/35">
        <AvatarImage src={profile?.avatar_url ?? undefined} />
        <AvatarFallback className="bg-paper-muted/74 text-muted-foreground text-xs">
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

function formatRelativeTimestamp(dateStr: string): string {
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return "";
  const diff = date.getTime() - Date.now();
  const minutes = Math.round(diff / 60000);
  const hours = Math.round(diff / 3600000);
  const days = Math.round(diff / 86400000);
  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });

  if (Math.abs(minutes) < 60) return rtf.format(minutes, "minute");
  if (Math.abs(hours) < 24) return rtf.format(hours, "hour");
  if (Math.abs(days) < 7) return rtf.format(days, "day");
  return date.toLocaleDateString();
}
