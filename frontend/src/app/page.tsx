"use client";

import { useState, useEffect, useCallback, useMemo } from "react";
import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import { ApiError } from "@/lib/api";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { ConversationProfileEditor } from "@/components/chat/conversation-profile-editor";
import { ContactList } from "@/components/contact-list";
import { ConversationProfileSelector } from "@/components/chat/conversation-profile-selector";
import { useChatStore } from "@/stores/chat-store";
import { useCharacters } from "@/hooks/use-characters";
import { useUserProfiles } from "@/hooks/use-user-profiles";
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

function ChatInputSkeleton() {
  return (
    <div className="paper-divider bg-paper/84 px-4 py-3">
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

function resolveHomeConversationErrorMessage(error: unknown, fallback: string) {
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

export default function Home() {
  const t = useTranslations("chat");
  const tc = useTranslations("contacts");
  const currentConversationId = useChatStore((s) => s.currentConversationId);
  const sendMessage = useChatStore((s) => s.sendMessage);
  const cancelGeneration = useChatStore((s) => s.cancelGeneration);
  const canCancelGeneration = useChatStore((s) => s.abortController !== null);
  const selectConversation = useChatStore((s) => s.selectConversation);
  const sending = useChatStore((s) => s.sending);
  const lastTokenUsage = useChatStore((s) => s.lastTokenUsage);
  const conversations = useChatStore((s) => s.conversations);
  const setMemoryVisibility = useChatStore((s) => s.setMemoryVisibility);
  const { characters, refresh: refreshCharacters } = useCharacters();
  const { profiles: userProfiles } = useUserProfiles();

  const _currentConv = conversations.find((c) => c.id === currentConversationId);
  useAutoTableFill(_currentConv?.character_id ?? null);

  const [mobileShowChat, setMobileShowChat] = useState(false);
  const [memoryOpen, setMemoryOpen] = useState(false);
  const [memoryDrawerView, setMemoryDrawerView] = useState<string | null>(null);
  const [createCharacterOpen, setCreateCharacterOpen] = useState(false);
  const [showRightPanel, setShowRightPanel] = useState(false);
  const [editingCharacterId, setEditingCharacterId] = useState<string | null>(null);
  const [editingProfileId, setEditingProfileId] = useState<string | null>(null);
  const [leftCollapsed, setLeftCollapsed] = useState(() => {
    if (typeof window === "undefined") return false;
    return localStorage.getItem("bb-left-collapsed") === "true";
  });
  const [autoCollapsed, setAutoCollapsed] = useState(false);
  const [isMediumScreen, setIsMediumScreen] = useState(false);
  const [isNarrowDesktop, setIsNarrowDesktop] = useState(false);
  const [resumeConversationError, setResumeConversationError] = useState("");
  const [resumingLatestConversation, setResumingLatestConversation] = useState(false);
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
  const currentUserProfile = useMemo(() => {
    if (!currentConv?.user_profile_id) {
      return null;
    }

    return userProfiles.find((profile) => profile.id === currentConv.user_profile_id) ?? null;
  }, [currentConv?.user_profile_id, userProfiles]);
  const resolvedCurrentProfileName = currentUserProfile?.username ?? currentConv?.user_profile_name ?? null;
  const { health: memoryHealth, loading: memoryHealthLoading, error: memoryHealthError, fetchHealth } = useMemoryHealth(currentConv?.character_id ?? null);
  const hasCharacters = characters.length > 0;

  const latestConversation = useMemo(() => {
    if (conversations.length === 0) return null;
    return [...conversations].sort(
      (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime(),
    )[0] ?? null;
  }, [conversations]);

  const latestConversationCharacter = useMemo(() => {
    if (!latestConversation) return undefined;
    return characters.find((character) => character.id === latestConversation.character_id);
  }, [characters, latestConversation]);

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

  const closeProfileEditor = useCallback(() => {
    setEditingProfileId(null);
  }, []);

  const openProfileEditor = useCallback((profileId: string) => {
    setEditingProfileId(profileId);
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
    if (isMediumScreen || !showRightPanel || editingCharacterId) {
      return;
    }

    if (currentChar?.id) {
      setEditingCharacterId(currentChar.id);
      return;
    }

    setShowRightPanel(false);
  }, [currentChar?.id, editingCharacterId, isMediumScreen, showRightPanel]);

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

  const handleContactConversationSelected = () => {
    setResumeConversationError("");
    setMobileShowChat(true);
  };

  const handleResumeLatestConversation = async () => {
    if (!latestConversation || resumingLatestConversation) return;
    setResumeConversationError("");
    setResumingLatestConversation(true);
    try {
      const result = await selectConversation(latestConversation.id);
      if (result !== "applied") return;
      setMobileShowChat(true);
    } catch (error) {
      setResumeConversationError(resolveHomeConversationErrorMessage(error, tc("selectConversationFailed")));
    } finally {
      setResumingLatestConversation(false);
    }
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
            onSelectConversation={handleContactConversationSelected}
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
            <div className="ml-auto min-w-0">
              <ConversationProfileSelector
                conversationId={currentConv.id}
                currentProfileId={currentConv.user_profile_id}
                currentProfileName={resolvedCurrentProfileName}
                onEditProfile={openProfileEditor}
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
              currentProfileName={resolvedCurrentProfileName}
              ChatInputComponent={ChatInput}
              sendMessage={sendMessage}
              cancelGeneration={cancelGeneration}
              canCancelGeneration={canCancelGeneration}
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
              onEditProfile={openProfileEditor}
            />
          )}
        </MobileSwipeContainer>

        <div className="hidden h-full md:flex">
          <div className="flex min-w-0 flex-1 flex-col">
            {currentConversationId ? (
              <DesktopChatView
                conversationId={currentConversationId}
                conv={currentConv}
                character={currentChar}
                currentProfileName={resolvedCurrentProfileName}
                ChatInputComponent={ChatInput}
                sendMessage={sendMessage}
                cancelGeneration={cancelGeneration}
                canCancelGeneration={canCancelGeneration}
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
                onEditProfile={openProfileEditor}
                onToggleLeftPanel={toggleLeftPanel}
                leftPanelCollapsed={effectiveLeftCollapsed}
                canToggleLeftPanel={canToggleLeftPanel}
              />
            ) : (
              <ChatOnboardingState
                tc={tc}
                hasCharacters={hasCharacters}
                latestConversation={latestConversation}
                latestConversationCharacter={latestConversationCharacter}
                resumeError={resumeConversationError}
                resumingLatestConversation={resumingLatestConversation}
                onResumeLatestConversation={
                  latestConversation
                    ? handleResumeLatestConversation
                    : undefined
                }
                onCreateCharacter={() => setCreateCharacterOpen(true)}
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
                aria-label={t("characterSettings")}
                className="shrink-0 overflow-hidden border-l border-paper-border/14 bg-paper/92 shadow-none"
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
            <SheetContent side="right" className="w-80 border-l border-paper-border/14 bg-paper/96 p-0 shadow-none">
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
      <ConversationProfileEditor
        profileId={editingProfileId}
        open={editingProfileId !== null}
        onOpenChange={(open) => {
          if (!open) {
            closeProfileEditor();
          }
        }}
      />
    </>
  );
}
