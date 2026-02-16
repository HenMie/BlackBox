"use client";

import { useEffect, useRef, useState, useCallback, useMemo } from "react";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { Plus, Search, MessageSquare, Pencil } from "lucide-react";
import { cn } from "@/lib/utils";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { CharacterDialog } from "@/components/character-dialog";
import { EmptyState } from "@/components/empty-state";
import type { Character } from "@/hooks/use-characters";
import { useChatStore, type Conversation } from "@/stores/chat-store";
import { FadeIn } from "@/components/motion";

interface ContactListProps {
  characters: Character[];
  refreshCharacters: () => void;
  onSelectConversation?: (conversationId: string) => void;
  className?: string;
}

export function ContactList({ characters, refreshCharacters, onSelectConversation, className }: ContactListProps) {
  const t = useTranslations("contacts");
  const locale = useLocale();
  const router = useRouter();
  const conversations = useChatStore((s) => s.conversations);
  const currentConversationId = useChatStore((s) => s.currentConversationId);
  const loadConversations = useChatStore((s) => s.loadConversations);
  const selectConversation = useChatStore((s) => s.selectConversation);
  const createConversation = useChatStore((s) => s.createConversation);
  const [charDialogOpen, setCharDialogOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const hasAnimatedRef = useRef(false);

  useEffect(() => {
    loadConversations().finally(() => {
      setLoading(false);
      // Mark that initial animation has played after a short delay
      setTimeout(() => { hasAnimatedRef.current = true; }, 500);
    });
  }, [loadConversations]);

  // Build character lookup
  const charMap = useMemo(() => {
    const map = new Map<string, Character>();
    characters.forEach((c) => map.set(c.id, c));
    return map;
  }, [characters]);

  // Group conversations by character, show latest per character
  const contactItems = useMemo(() => {
    // Group conversations by character_id, get latest for each
    const grouped = new Map<string, Conversation[]>();
    conversations.forEach((conv) => {
      const existing = grouped.get(conv.character_id) || [];
      existing.push(conv);
      grouped.set(conv.character_id, existing);
    });

    // Build contact items: characters with conversations
    const items: Array<{
      character: Character;
      latestConv: Conversation;
      convCount: number;
    }> = [];

    grouped.forEach((convs, charId) => {
      const char = charMap.get(charId);
      if (!char) return;
      // Sort by updated_at desc
      const sorted = [...convs].sort(
        (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
      );
      items.push({
        character: char,
        latestConv: sorted[0],
        convCount: sorted.length,
      });
    });

    // Also add characters without conversations
    characters.forEach((char) => {
      if (!grouped.has(char.id)) {
        items.push({
          character: char,
          latestConv: null as unknown as Conversation,
          convCount: 0,
        });
      }
    });

    // Sort: characters with recent conversations first, then by name
    items.sort((a, b) => {
      if (a.latestConv && b.latestConv) {
        return new Date(b.latestConv.updated_at).getTime() - new Date(a.latestConv.updated_at).getTime();
      }
      if (a.latestConv) return -1;
      if (b.latestConv) return 1;
      return a.character.name.localeCompare(b.character.name);
    });

    return items;
  }, [conversations, characters, charMap]);

  // Filter by search
  const filteredItems = useMemo(() => {
    if (!search.trim()) return contactItems;
    const q = search.toLowerCase();
    return contactItems.filter((item) => item.character.name.toLowerCase().includes(q));
  }, [contactItems, search]);

  const handleSelect = useCallback(
    async (item: (typeof contactItems)[0]) => {
      if (item.latestConv) {
        await selectConversation(item.latestConv.id);
        onSelectConversation?.(item.latestConv.id);
      } else {
        // Create new conversation for this character
        const conv = await createConversation(item.character.id);
        onSelectConversation?.(conv.id);
      }
    },
    [selectConversation, createConversation, onSelectConversation]
  );

  const handleNewChat = useCallback(
    () => setCharDialogOpen(true),
    []
  );

  function formatTime(dateStr: string): string {
    const date = new Date(dateStr);
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    const dayMs = 86400000;

    if (diff < dayMs) {
      return date.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
    }
    if (diff < 7 * dayMs) {
      return date.toLocaleDateString(locale, { weekday: "short" });
    }
    return date.toLocaleDateString(locale, { month: "short", day: "numeric" });
  }

  return (
    <div className={cn("flex h-full flex-col", className)}>
      {/* Header */}
      <div className="flex items-center justify-between px-4 pt-4 pb-2">
        <h1 className="text-xl font-bold">{t("title")}</h1>
        <Button
          variant="ghost"
          size="icon"
          onClick={handleNewChat}
          aria-label="New chat"
          className="h-9 w-9 rounded-full text-primary"
        >
          <Plus className="size-5" />
        </Button>
      </div>

      {/* Search */}
      <div className="px-4 pb-3">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 size-4 [transform:translateY(-50%)] text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("searchPlaceholder")}
            className="h-9 rounded-full border-none bg-muted pl-9 text-sm"
          />
        </div>
      </div>

      {/* Contact List */}
      <div className="flex-1 overflow-y-auto">
        {loading && filteredItems.length === 0 && (
          <div className="space-y-1">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="flex items-center gap-3 px-4 py-3">
                <Skeleton className="h-12 w-12 rounded-full shrink-0" />
                <div className="flex-1 space-y-2">
                  <Skeleton className="h-4 w-24" />
                  <Skeleton className="h-3 w-40" />
                </div>
              </div>
            ))}
          </div>
        )}

        {!loading && filteredItems.length === 0 && (
          <EmptyState
            icon={MessageSquare}
            title={characters.length === 0 ? t("noCharacters") : t("noConversations")}
          />
        )}

        {filteredItems.map((item, i) => {
          const isActive = item.latestConv?.id === currentConversationId;
          const content = (
            <div
              onClick={() => handleSelect(item)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); handleSelect(item); }}}
              aria-selected={isActive}
              className={cn(
                "group/contact flex w-full items-center gap-3 px-4 py-3 transition-colors cursor-pointer",
                "hover:bg-accent/50 active:bg-accent",
                isActive && "bg-accent"
              )}
            >
              {/* Avatar */}
              <div className="relative shrink-0">
                <Avatar className="h-12 w-12">
                  <AvatarImage src={item.character.avatar_url ?? undefined} />
                  <AvatarFallback className="bg-primary/10 text-primary text-sm font-semibold">
                    {item.character.name[0]?.toUpperCase()}
                  </AvatarFallback>
                </Avatar>
                {/* Online indicator */}
                <span aria-hidden="true" className="absolute bottom-0 right-0 h-3 w-3 rounded-full border-2 border-background bg-green-500" />
              </div>

              {/* Content */}
              <div className="flex flex-1 flex-col items-start overflow-hidden">
                <div className="flex w-full items-center justify-between gap-2">
                  <span className="text-sm font-semibold truncate">
                    {item.character.name}
                  </span>
                  {item.latestConv && (
                    <span className="text-xs text-muted-foreground shrink-0">
                      {formatTime(item.latestConv.updated_at)}
                    </span>
                  )}
                </div>
                <p className="w-full text-left text-xs text-muted-foreground truncate mt-0.5">
                  {item.latestConv
                    ? (item.latestConv.last_message_content || item.latestConv.title || t("newChat"))
                    : t("lastMessage")}
                </p>
              </div>

              {/* Conversation count badge */}
              {item.convCount > 1 && (
                <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-primary/15 px-1.5 text-[10px] font-medium text-primary">
                  {item.convCount}
                </span>
              )}

              {/* Edit character button */}
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  router.push(`/settings/characters/${item.character.id}`);
                }}
                aria-label="Edit character"
                className="shrink-0 rounded-full p-1.5 text-muted-foreground md:opacity-0 transition-opacity hover:bg-accent hover:text-foreground md:group-hover/contact:opacity-100"
              >
                <Pencil className="size-3.5" />
              </button>
            </div>
          );

          return hasAnimatedRef.current ? (
            <div key={item.character.id}>{content}</div>
          ) : (
            <FadeIn key={item.character.id} delay={i * 0.03}>{content}</FadeIn>
          );
        })}
      </div>

      <CharacterDialog
        open={charDialogOpen}
        onOpenChange={setCharDialogOpen}
        character={null}
        onSaved={() => {
          refreshCharacters();
          loadConversations();
        }}
      />
    </div>
  );
}
