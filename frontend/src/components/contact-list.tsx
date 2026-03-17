"use client";

import { useEffect, useState, useCallback, useMemo } from "react";
import { useTranslations } from "next-intl";
import { BookOpenText, Plus, Search, MessageSquare, Pencil, ChevronRight, User } from "lucide-react";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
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
import { AnimatePresence, motion } from "framer-motion";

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
  const t = useTranslations("contacts");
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
  const [collapsedCharacters, setCollapsedCharacters] = useState<Set<string>>(new Set());
  const [creatingForCharId, setCreatingForCharId] = useState<string | null>(null);
  const [selectedProfileId, setSelectedProfileId] = useState("");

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

  const charMap = useMemo(() => {
    const map = new Map<string, Character>();
    characters.forEach((c) => map.set(c.id, c));
    return map;
  }, [characters]);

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

    grouped.forEach((convs, charId) => {
      const char = charMap.get(charId);
      if (!char) return;
      const sorted = [...convs].sort(
        (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime(),
      );
      items.push({ character: char, conversations: sorted });
    });

    characters.forEach((char) => {
      if (!grouped.has(char.id)) {
        items.push({ character: char, conversations: [] });
      }
    });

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

  const filteredItems = useMemo(() => {
    if (!search.trim()) return treeItems;
    const q = search.toLowerCase();
    return treeItems
      .map((item) => {
        const charMatch = item.character.name.toLowerCase().includes(q);
        if (charMatch) return item;
        const matchedConvs = item.conversations.filter((conv) => conv.user_profile_name?.toLowerCase().includes(q));
        if (matchedConvs.length > 0) {
          return { ...item, conversations: matchedConvs };
        }
        return null;
      })
      .filter(Boolean) as typeof treeItems;
  }, [treeItems, search]);

  const toggleExpand = useCallback((charId: string) => {
    setCollapsedCharacters((prev) => {
      const next = new Set(prev);
      if (next.has(charId)) {
        next.delete(charId);
      } else {
        next.add(charId);
      }
      return next;
    });
  }, []);

  const handleSelectConv = useCallback(
    async (convId: string) => {
      await selectConversation(convId);
      onSelectConversation?.(convId);
    },
    [selectConversation, onSelectConversation],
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
        const conv = await createConversation(characterId, title, profileId);
        await selectConversation(conv.id);
        onSelectConversation?.(conv.id);
      } catch (error) {
        setConversationError(
          error instanceof ApiError ? error.message || t("newConversationFailed") : t("newConversationFailed"),
        );
      }
      setCreatingForCharId(null);
      setSelectedProfileId(defaultProfile?.id ?? "");
    },
    [charMap, createConversation, selectConversation, onSelectConversation, defaultProfile?.id, t],
  );

  const handleNewChat = useCallback(() => setCharDialogOpen(true), []);

  const handlePrepareFirstConversation = useCallback(
    (characterId: string) => {
      setConversationError("");
      setCreatingForCharId(characterId);
      setSelectedProfileId(defaultProfile?.id ?? "");
    },
    [defaultProfile?.id],
  );

  const totalConversations = conversations.length;

  return (
    <div className={cn("flex h-full flex-col bg-transparent", className)}>
      <div className="paper-divider border-b border-paper-border/70 px-4 pb-4 pt-5">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <Badge variant="outline">Contact ledger</Badge>
              <span className="paper-eyebrow text-[10px] font-medium">Chat workspace</span>
            </div>
            <h1 className="text-xl font-semibold tracking-tight">{t("title")}</h1>
            <p className="max-w-sm text-sm leading-6 text-muted-foreground">
              把角色、档案与最近会话放在同一列里，进入后直接回到正在进行的那一页。
            </p>
          </div>
          <Button
            variant="outline"
            size="icon"
            onClick={handleNewChat}
            aria-label={t("newChat")}
            className="h-10 w-10"
          >
            <Plus className="size-5" />
          </Button>
        </div>

        <div className="mt-4 grid gap-3">
          <div className="paper-note rounded-[1.5rem] px-4 py-3">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="paper-eyebrow text-[10px] font-medium">Desk status</p>
                <p className="mt-1 text-sm text-foreground">{characters.length} 个角色 · {totalConversations} 段对话</p>
                <p className="mt-1 text-xs leading-5 text-muted-foreground">搜索角色、展开分组、为当前档案直接续写。</p>
              </div>
              <BookOpenText className="size-4 text-primary" />
            </div>
          </div>
          <div className="relative">
            <Search className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t("searchPlaceholder")}
              className="h-11 rounded-full pl-11"
            />
          </div>
        </div>
      </div>

      {conversationError ? (
        <div className="px-4 pb-2 pt-3">
          <p className="rounded-[1.25rem] border border-destructive/20 bg-destructive/10 px-4 py-3 text-xs leading-5 text-destructive">
            {conversationError}
          </p>
        </div>
      ) : null}

      <div className="flex-1 overflow-y-auto px-2 pb-3 pt-3 md:px-3">
        <AnimatePresence mode="wait">
          {loading && filteredItems.length === 0 ? (
            <motion.div
              key="skeleton"
              variants={fadeVariants}
              initial="initial"
              animate="animate"
              exit="exit"
              transition={{ duration: MOTION_DURATION.fast }}
              className="space-y-3"
            >
              {Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="paper-card rounded-[1.5rem] px-4 py-4">
                  <div className="flex items-center gap-3">
                    <Skeleton className="h-11 w-11 rounded-[1rem] shrink-0" />
                    <div className="flex-1 space-y-2">
                      <Skeleton className="h-4 w-24" />
                      <Skeleton className="h-3 w-40" />
                    </div>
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
            <motion.div key="content" variants={fadeVariants} initial="initial" animate="animate" exit="exit" transition={{ duration: MOTION_DURATION.fast }} className="space-y-3">
              {filteredItems.map((item, i) => {
                const isExpanded = !collapsedCharacters.has(item.character.id);
                const content = (
                  <div key={item.character.id} className="paper-card rounded-[1.6rem] px-3 py-3">
                    <div className="group/contact flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => toggleExpand(item.character.id)}
                        className="flex min-w-0 flex-1 items-center gap-3 rounded-[1.2rem] px-2 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 hover:bg-accent/40"
                        aria-expanded={isExpanded}
                      >
                        <ChevronRight
                          className={cn(
                            "size-4 shrink-0 text-muted-foreground transition-transform duration-200",
                            isExpanded && "rotate-90",
                          )}
                        />
                        <div className="relative shrink-0">
                          <Avatar className="h-11 w-11 border border-paper-border/70 shadow-sm">
                            <AvatarImage src={item.character.avatar_url ?? undefined} />
                            <AvatarFallback className="bg-primary/10 text-primary text-sm font-semibold">
                              {item.character.name[0]?.toUpperCase()}
                            </AvatarFallback>
                          </Avatar>
                          <span aria-hidden="true" className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-paper bg-emerald-500" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2">
                            <span className="truncate text-sm font-semibold">{item.character.name}</span>
                            {item.character.is_default ? <Badge variant="outline">Default</Badge> : null}
                          </div>
                          <p className="mt-1 text-xs leading-5 text-muted-foreground">
                            {item.conversations.length > 0 ? `${item.conversations.length} 段会话待续写` : "还没有会话，可直接用当前档案开启第一段。"}
                          </p>
                        </div>
                        {item.conversations.length > 0 && (
                          <span className="paper-chip inline-flex h-6 min-w-6 items-center justify-center rounded-full px-2 text-[10px] font-medium">
                            {item.conversations.length}
                          </span>
                        )}
                      </button>
                      <button
                        type="button"
                        onClick={() => onEditCharacter?.(item.character.id)}
                        aria-label={t("editCharacter")}
                        className="shrink-0 rounded-full p-2 text-muted-foreground transition-[transform,colors,background-color,opacity] duration-150 hover:bg-gold-soft hover:text-foreground active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 md:opacity-0 md:group-hover/contact:opacity-100 md:group-focus-within/contact:opacity-100"
                      >
                        <Pencil className="size-3.5" />
                      </button>
                    </div>

                    <AnimatedCollapse open={isExpanded}>
                      <div className="space-y-2 pb-1 pt-2">
                        {item.conversations.map((conv) => (
                          <ConversationSubItem
                            key={conv.id}
                            conv={conv}
                            isActive={conv.id === currentConversationId}
                            fallbackLabel={t("newChat")}
                            noMessageLabel={t("lastMessage")}
                            profiles={profiles}
                            onSelect={handleSelectConv}
                          />
                        ))}

                        {creatingForCharId === item.character.id ? (
                          <div className="paper-note ml-[3.3rem] flex items-center gap-2 rounded-[1.25rem] px-3 py-2.5">
                            <Select value={selectedProfileId} onValueChange={setSelectedProfileId}>
                              <SelectTrigger className="h-8 flex-1 rounded-full border-paper-border bg-paper text-xs">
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
                              variant="outline"
                              className="h-8 px-3 text-xs"
                              onClick={() => handleNewConversation(item.character.id, selectedProfileId)}
                              disabled={!selectedProfileId}
                            >
                              <Plus className="size-3 mr-1" />
                              {t("newChat")}
                            </Button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handlePrepareFirstConversation(item.character.id)}
                            className="paper-note ml-[3.3rem] flex w-[calc(100%-3.3rem)] items-center gap-3 rounded-[1.25rem] px-3 py-2.5 text-left text-primary transition-[transform,colors,background-color] duration-150 hover:bg-gold-soft/70 active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
                          >
                            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-dashed border-primary/30 bg-paper">
                              <Plus className="size-3.5" />
                            </div>
                            <span className="text-sm">继续写新一页</span>
                          </button>
                        )}
                      </div>
                    </AnimatedCollapse>
                  </div>
                );

                return hasAnimated ? <div key={item.character.id}>{content}</div> : <FadeIn key={item.character.id} delay={i * 0.03}>{content}</FadeIn>;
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

function ConversationSubItem({
  conv,
  isActive,
  fallbackLabel,
  noMessageLabel,
  profiles,
  onSelect,
}: {
  conv: Conversation;
  isActive: boolean;
  fallbackLabel: string;
  noMessageLabel: string;
  profiles: { id: string; username: string; avatar_url: string | null }[];
  onSelect: (id: string) => void;
}) {
  const timeLabel = useRelativeTime(conv.updated_at);
  const profile = conv.user_profile_id ? profiles.find((p) => p.id === conv.user_profile_id) : undefined;
  const label = conv.user_profile_name || conv.title || fallbackLabel;
  const preview = conv.last_message_content || conv.title || noMessageLabel;

  return (
    <button
      type="button"
      onClick={() => onSelect(conv.id)}
      className={cn(
        "ml-[3.3rem] flex w-[calc(100%-3.3rem)] items-start gap-2.5 rounded-[1.2rem] px-3 py-2.5 text-left transition-colors cursor-pointer",
        "hover:bg-accent/50 active:bg-accent",
        isActive ? "bg-gold-soft/70 border border-paper-border/70" : "border border-transparent",
      )}
    >
      <Avatar className="h-8 w-8 shrink-0 border border-paper-border/60">
        <AvatarImage src={profile?.avatar_url ?? undefined} />
        <AvatarFallback className="bg-paper-muted text-muted-foreground text-xs">
          {profile ? profile.username[0]?.toUpperCase() : <User className="size-3.5" />}
        </AvatarFallback>
      </Avatar>

      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-2">
          <span className="truncate text-sm font-medium">{label}</span>
          <span className="shrink-0 text-[11px] text-muted-foreground tabular-nums">{timeLabel}</span>
        </div>
        <div className="mt-0.5">
          <span className="block truncate text-xs text-muted-foreground">{preview}</span>
        </div>
      </div>
    </button>
  );
}
