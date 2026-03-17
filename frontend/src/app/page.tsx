"use client";

import { useState, useEffect, useCallback } from "react";
import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { ContactList } from "@/components/contact-list";
import { ConversationProfileSelector } from "@/components/chat/conversation-profile-selector";
import { useChatStore } from "@/stores/chat-store";
import { useCharacters } from "@/hooks/use-characters";
import { useAutoTableFill } from "@/hooks/use-auto-table-fill";
import { useMemoryHealth } from "@/hooks/use-memory-health";
import { CharacterSettingsPanel } from "@/components/character-settings-panel";
import { CharacterDialog } from "@/components/character-dialog";
import { Badge } from "@/components/ui/badge";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { AnimatePresence, motion } from "framer-motion";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import {
  ChatOnboardingState,
  DesktopChatView,
  MobileChatView,
  MobileSwipeContainer,
} from "@/components/chat/chat-page-views";

function ChatInputSkeleton() {
  return (
    <div className="paper-divider border-t border-paper-border/70 bg-paper/84 px-4 py-3">
      <div className="h-[52px] rounded-[1.4rem] bg-paper-muted animate-pulse" />
    </div>
  );
}

const ChatInput = dynamic(
  () => import("@/components/chat/chat-input").then((m) => ({ default: m.ChatInput })),
  { ssr: false, loading: () => <ChatInputSkeleton /> },
);

const MemoryDrawer = dynamic(
  () => import("@/components/memory-drawer").then((m) => ({ default: m.MemoryDrawer })),
  { ssr: false },
);

export default function Home() {
  const t = useTranslations("chat");
  const tc = useTranslations("contacts");
  const currentConversationId = useChatStore((s) => s.currentConversationId);
  const sendMessage = useChatStore((s) => s.sendMessage);
  const sending = useChatStore((s) => s.sending);
  const lastTokenUsage = useChatStore((s) => s.lastTokenUsage);
  const conversations = useChatStore((s) => s.conversations);
  const setMemoryVisibility = useChatStore((s) => s.setMemoryVisibility);
  const { characters, refresh: refreshCharacters } = useCharacters();

  const _currentConv = conversations.find((c) => c.id === currentConversationId);
  useAutoTableFill(_currentConv?.character_id ?? null);

  const [mobileShowChat, setMobileShowChat] = useState(false);
  const [memoryOpen, setMemoryOpen] = useState(false);
  const [memoryDrawerView, setMemoryDrawerView] = useState<string | null>(null);
  const [createCharacterOpen, setCreateCharacterOpen] = useState(false);
  const [showRightPanel, setShowRightPanel] = useState(false);
  const [editingCharacterId, setEditingCharacterId] = useState<string | null>(null);
  const [leftCollapsed, setLeftCollapsed] = useState(() => {
    if (typeof window === "undefined") return false;
    return localStorage.getItem("bb-left-collapsed") === "true";
  });
  const [autoCollapsed, setAutoCollapsed] = useState(false);
  const [isMediumScreen, setIsMediumScreen] = useState(false);
  const [isNarrowDesktop, setIsNarrowDesktop] = useState(false);

  const authed = useAuthGuard();

  useEffect(() => {
    if (typeof requestIdleCallback !== "undefined") {
      const id = requestIdleCallback(() => {
        import("@/components/chat/chat-input");
      });
      return () => cancelIdleCallback(id);
    }
    const id = setTimeout(() => {
      import("@/components/chat/chat-input");
    }, 1);
    return () => clearTimeout(id);
  }, []);

  const currentConv = conversations.find((c) => c.id === currentConversationId);
  const currentChar = characters.find((c) => c.id === currentConv?.character_id);
  const { health: memoryHealth, loading: memoryHealthLoading, error: memoryHealthError, fetchHealth } = useMemoryHealth(currentConv?.character_id ?? null);
  const hasCharacters = characters.length > 0;
  const hasConversations = conversations.length > 0;

  const emptyStateTitle = !hasCharacters
    ? tc("noCharacters")
    : hasConversations
      ? tc("selectConversation")
      : tc("noConversations");
  const emptyStateDescription = !hasCharacters
    ? tc("noCharactersDesc")
    : hasConversations
      ? tc("selectConversationDesc")
      : tc("noConversationsDesc");

  useEffect(() => {
    const mqMedium = window.matchMedia("(max-width: 1023px)");
    const mqNarrow = window.matchMedia("(max-width: 1439px)");
    const handleMedium = (e: MediaQueryListEvent) => setIsMediumScreen(e.matches);
    const handleNarrow = (e: MediaQueryListEvent) => setIsNarrowDesktop(e.matches);
    setIsMediumScreen(mqMedium.matches);
    setIsNarrowDesktop(mqNarrow.matches);
    mqMedium.addEventListener("change", handleMedium);
    mqNarrow.addEventListener("change", handleNarrow);
    return () => {
      mqMedium.removeEventListener("change", handleMedium);
      mqNarrow.removeEventListener("change", handleNarrow);
    };
  }, []);

  useEffect(() => {
    if (showRightPanel && isNarrowDesktop) {
      setAutoCollapsed(true);
    } else {
      setAutoCollapsed(false);
    }
  }, [showRightPanel, isNarrowDesktop]);

  const effectiveLeftCollapsed = leftCollapsed || autoCollapsed;
  const canToggleLeftPanel = !autoCollapsed;

  const toggleLeftPanel = useCallback(() => {
    if (autoCollapsed) return;
    setLeftCollapsed((prev) => {
      const next = !prev;
      localStorage.setItem("bb-left-collapsed", String(next));
      return next;
    });
  }, [autoCollapsed]);

  const closeCharacterSettings = useCallback(() => {
    setShowRightPanel(false);
    setEditingCharacterId(null);
  }, []);

  const openCharacterSettings = useCallback((characterId?: string) => {
    const targetId = characterId ?? currentConv?.character_id ?? null;
    if (!targetId) return;
    setEditingCharacterId(targetId);
    setShowRightPanel(true);
  }, [currentConv?.character_id]);

  const handleRightPanelOpenChange = useCallback((open: boolean) => {
    setShowRightPanel(open);
    if (!open) {
      setEditingCharacterId(null);
    }
  }, []);

  useEffect(() => {
    setMemoryVisibility({
      recallVisible: currentChar?.memory_recall_visible_in_chat ?? true,
      writeVisible: currentChar?.memory_write_visible_in_chat ?? true,
    });
  }, [
    currentChar?.id,
    currentChar?.memory_recall_visible_in_chat,
    currentChar?.memory_write_visible_in_chat,
    setMemoryVisibility,
  ]);

  if (!authed) return null;

  const handleSelectConversation = () => {
    setMobileShowChat(true);
  };

  const handleMobileBack = () => {
    setMobileShowChat(false);
  };

  const handleOpenMemoryDrawer = (view?: string) => {
    setMemoryDrawerView(view ?? null);
    setMemoryOpen(true);
  };

  const handleMemoryDrawerOpenChange = (open: boolean) => {
    setMemoryOpen(open);
    if (!open) {
      setMemoryDrawerView(null);
    }
  };

  return (
    <>
      <AppLayout
        leftPanel={
          <ContactList
            characters={characters}
            refreshCharacters={refreshCharacters}
            onSelectConversation={handleSelectConversation}
            onEditCharacter={openCharacterSettings}
          />
        }
        leftPanelCollapsed={effectiveLeftCollapsed}
        mobileShowChat={mobileShowChat}
        mobileShowBack={mobileShowChat}
        onMobileBack={handleMobileBack}
        mobileTitle={currentChar?.name ?? (mobileShowChat ? t("newChat") : undefined)}
        mobileAvatar={
          currentChar
            ? {
                src: currentChar.avatar_url ?? undefined,
                fallback: currentChar.name[0]?.toUpperCase() || "?",
              }
            : undefined
        }
        hideBottomNav={mobileShowChat}
        mobileHeaderExtra={
          mobileShowChat && currentConv && currentChar ? (
            <div className="ml-auto">
              <ConversationProfileSelector
                conversationId={currentConv.id}
                currentProfileId={currentConv.user_profile_id}
                currentProfileName={currentConv.user_profile_name}
              />
            </div>
          ) : undefined
        }
      >
        <MobileSwipeContainer show={mobileShowChat} onSwipeBack={handleMobileBack}>
          {mobileShowChat && currentConversationId && (
            <MobileChatView
              conversationId={currentConversationId}
              conv={currentConv}
              character={currentChar}
              ChatInputComponent={ChatInput}
              sendMessage={sendMessage}
              sending={sending}
              lastTokenUsage={lastTokenUsage}
              t={t}
              onMemoryOpen={() => handleOpenMemoryDrawer()}
              onOpenSettings={openCharacterSettings}
              memoryHealth={memoryHealth}
              memoryHealthLoading={memoryHealthLoading}
              memoryHealthError={memoryHealthError}
              onOpenMemoryRebuild={() => handleOpenMemoryDrawer("rebuild")}
              onMemoryHealthRefresh={fetchHealth}
            />
          )}
        </MobileSwipeContainer>

        <div className="hidden h-full md:flex">
          <div className="flex min-w-0 flex-1 flex-col">
            <div className="paper-divider border-b border-paper-border/70 px-5 py-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-2">
                  <div className="flex items-center gap-2">
                    <Badge variant="outline">Chat workspace / Batch 2</Badge>
                    <span className="paper-eyebrow text-[10px] font-medium">Conversation atelier</span>
                  </div>
                  <h1 className="text-2xl font-semibold tracking-tight text-foreground">把联系人、会话、记忆状态和角色档案收进同一张工作台。</h1>
                  <p className="max-w-2xl text-sm leading-7 text-muted-foreground">
                    左栏负责进入与新建，中间纸页负责阅读和发送，右栏保留角色档案，记忆抽屉继续作为独立的档案柜入口。
                  </p>
                </div>
              </div>
            </div>
            {currentConversationId ? (
              <DesktopChatView
                conversationId={currentConversationId}
                conv={currentConv}
                character={currentChar}
                ChatInputComponent={ChatInput}
                sendMessage={sendMessage}
                sending={sending}
                lastTokenUsage={lastTokenUsage}
                t={t}
                onMemoryOpen={() => handleOpenMemoryDrawer()}
                onOpenSettings={openCharacterSettings}
                showRightPanel={showRightPanel}
                memoryHealth={memoryHealth}
                memoryHealthLoading={memoryHealthLoading}
                memoryHealthError={memoryHealthError}
                onOpenMemoryRebuild={() => handleOpenMemoryDrawer("rebuild")}
                onMemoryHealthRefresh={fetchHealth}
                onToggleLeftPanel={toggleLeftPanel}
                leftPanelCollapsed={effectiveLeftCollapsed}
                canToggleLeftPanel={canToggleLeftPanel}
              />
            ) : (
              <ChatOnboardingState
                title={emptyStateTitle}
                description={emptyStateDescription}
                actionLabel={!hasCharacters ? tc("createCharacter") : undefined}
                onAction={!hasCharacters ? () => setCreateCharacterOpen(true) : undefined}
              />
            )}
          </div>

          <AnimatePresence>
            {showRightPanel && editingCharacterId && !isMediumScreen && (
              <motion.section
                initial={{ width: 0, opacity: 0 }}
                animate={{ width: 340, opacity: 1 }}
                exit={{ width: 0, opacity: 0 }}
                transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
                aria-label="character-settings"
                className="paper-divider shrink-0 overflow-hidden border-l border-paper-border/70 bg-paper/76 shadow-[inset_1px_0_0_oklch(1_0_0/0.18)]"
              >
                <CharacterSettingsPanel
                  characterId={editingCharacterId}
                  onClose={closeCharacterSettings}
                  onSaved={refreshCharacters}
                />
              </motion.section>
            )}
          </AnimatePresence>
        </div>

        {isMediumScreen && (
          <Sheet open={showRightPanel && !!editingCharacterId} onOpenChange={handleRightPanelOpenChange}>
            <SheetContent side="right" className="w-80 p-0">
              <SheetHeader className="sr-only">
                <SheetTitle>{t("characterSettings")}</SheetTitle>
              </SheetHeader>
              {editingCharacterId && (
                <CharacterSettingsPanel
                  characterId={editingCharacterId}
                  onClose={closeCharacterSettings}
                  onSaved={refreshCharacters}
                />
              )}
            </SheetContent>
          </Sheet>
        )}
      </AppLayout>

      <MemoryDrawer
        key={`${currentConv?.character_id ?? "none"}:${memoryDrawerView ?? "default"}`}
        characterId={currentConv?.character_id ?? null}
        open={memoryOpen}
        initialView={memoryDrawerView}
        onOpenChange={handleMemoryDrawerOpenChange}
      />
      <CharacterDialog
        open={createCharacterOpen}
        onOpenChange={setCreateCharacterOpen}
        character={null}
        onSaved={refreshCharacters}
        onOpenCharacterSettings={openCharacterSettings}
      />
    </>
  );
}
