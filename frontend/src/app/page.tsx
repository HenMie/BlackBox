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
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { AnimatePresence, motion } from "framer-motion";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import {
  ChatOnboardingState,
  DesktopChatView,
  MobileChatView,
  MobileSwipeContainer,
} from "@/components/chat/chat-page-views";

// Dynamic imports for code splitting
function ChatInputSkeleton() {
  return (
    <div className="border-t bg-background px-4 py-3">
      <div className="h-[52px] rounded-xl bg-muted animate-pulse" />
    </div>
  );
}

const ChatInput = dynamic(
  () => import("@/components/chat/chat-input").then(m => ({ default: m.ChatInput })),
  { ssr: false, loading: () => <ChatInputSkeleton /> }
);

const MemoryDrawer = dynamic(
  () => import("@/components/memory-drawer").then(m => ({ default: m.MemoryDrawer })),
  { ssr: false }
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

  // Derive characterId for auto-fill hook (hooks must be called before early returns)
  const _currentConv = conversations.find((c) => c.id === currentConversationId);
  useAutoTableFill(_currentConv?.character_id ?? null);

  // Mobile: track whether to show chat or contact list
  const [mobileShowChat, setMobileShowChat] = useState(false);
  const [memoryOpen, setMemoryOpen] = useState(false);
  const [memoryDrawerView, setMemoryDrawerView] = useState<string | null>(null);
  const [createCharacterOpen, setCreateCharacterOpen] = useState(false);

  // Right panel state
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

  // Idle preload ChatInput
  useEffect(() => {
    if (typeof requestIdleCallback !== "undefined") {
      const id = requestIdleCallback(() => {
        import("@/components/chat/chat-input");
      });
      return () => cancelIdleCallback(id);
    } else {
      const id = setTimeout(() => {
        import("@/components/chat/chat-input");
      }, 1);
      return () => clearTimeout(id);
    }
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

  // Viewport detection for right panel behavior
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

  // Auto-collapse left panel when right panel opens on narrow desktop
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
      {/* Mobile: chat view (contact list is rendered via AppLayout leftPanel) */}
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

      {/* Desktop: three-column layout */}
      <div className="hidden md:flex h-full">
        {/* Center: chat area */}
        <div className="flex-1 flex flex-col min-w-0">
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

        {/* Right: character settings panel (desktop inline, >= 1024px) */}
        <AnimatePresence>
        {showRightPanel && editingCharacterId && !isMediumScreen && (
          <motion.section
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: 320, opacity: 1 }}
            exit={{ width: 0, opacity: 0 }}
            transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
            aria-label="character-settings"
            className="border-l border-sidebar-border shrink-0 bg-sidebar glass overflow-hidden"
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

      {/* Right panel — medium screen Sheet fallback (< 1024px) */}
      {isMediumScreen && (
        <Sheet
          open={showRightPanel && !!editingCharacterId}
          onOpenChange={handleRightPanelOpenChange}
        >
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

      {/* Memory drawer rendered at page level to avoid CSS context issues */}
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
