"use client";

import { useState, useEffect, useCallback, useMemo } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { ApiError } from "@/lib/api";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { ConversationProfileEditor } from "@/components/chat/conversation-profile-editor";
import { ContactList } from "@/components/contact-list";
import { useChatStore } from "@/stores/chat-store";
import { useCharacters } from "@/hooks/use-characters";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { CharacterSettingsPanel } from "@/components/character-settings-panel";
import { CharacterDialog } from "@/components/character-dialog";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { MEDIUM_VIEWPORT_QUERY, useMediaQuery } from "@/hooks/use-media-query";
import {
  ChatOnboardingState,
  ChatHeaderMenu,
  DesktopChatView,
  MobileChatView,
  MobileSwipeContainer,
} from "@/components/chat/chat-page-views";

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
  const router = useRouter();
  const currentConversationId = useChatStore((s) => s.currentConversationId);
  const selectConversation = useChatStore((s) => s.selectConversation);
  const lastTokenUsage = useChatStore((s) => s.lastTokenUsage);
  const conversations = useChatStore((s) => s.conversations);
  const currentConversation = useChatStore((s) => s.currentConversation);
  const { characters, refresh: refreshCharacters } = useCharacters();
  const { profiles: userProfiles } = useUserProfiles();

  const [mobileShowChat, setMobileShowChat] = useState(false);
  const [createCharacterOpen, setCreateCharacterOpen] = useState(false);
  const [showRightPanel, setShowRightPanel] = useState(false);
  const [editingCharacterId, setEditingCharacterId] = useState<string | null>(null);
  const [editingProfileId, setEditingProfileId] = useState<string | null>(null);
  const isCompactViewport = useMediaQuery(MEDIUM_VIEWPORT_QUERY);
  const [resumeConversationError, setResumeConversationError] = useState("");
  const [resumingLatestConversation, setResumingLatestConversation] = useState(false);
  const authed = useAuthGuard();

  const currentConv = currentConversation;
  const currentChar = characters.find((c) => c.id === currentConv?.character_id);
  const currentUserProfile = useMemo(() => {
    if (!currentConv?.user_profile_id) {
      return null;
    }

    return userProfiles.find((profile) => profile.id === currentConv.user_profile_id) ?? null;
  }, [currentConv?.user_profile_id, userProfiles]);
  const resolvedCurrentProfileName = currentUserProfile?.username ?? currentConv?.user_profile_name ?? null;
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
    if (!showRightPanel || editingCharacterId) {
      return;
    }

    if (currentChar?.id) {
      setEditingCharacterId(currentChar.id);
      return;
    }

    setShowRightPanel(false);
  }, [currentChar?.id, editingCharacterId, showRightPanel]);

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

  const handleOpenMemory = () => {
    const characterId = currentConv?.character_id;
    router.push(characterId ? `/memory?character=${characterId}` : "/memory");
  };

  return (
    <>
      <AppLayout
        leftPanel={
          <ContactList
            characters={characters}
            refreshCharacters={refreshCharacters}
            onSelectConversation={handleContactConversationSelected}
          />
        }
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
          mobileShowChat && currentConv ? (
            <ChatHeaderMenu
              conv={currentConv}
              character={currentChar}
              currentProfileName={resolvedCurrentProfileName}
              lastTokenUsage={lastTokenUsage}
              t={t}
              onOpenSettings={openCharacterSettings}
              onEditProfile={openProfileEditor}
            />
          ) : undefined
        }
      >
        <MobileSwipeContainer show={mobileShowChat} onSwipeBack={handleMobileBack}>
          {isCompactViewport && mobileShowChat && currentConversationId && (
            <MobileChatView
              conversationId={currentConversationId}
              conv={currentConv ?? undefined}
              character={currentChar}
              currentProfileName={resolvedCurrentProfileName}
              lastTokenUsage={lastTokenUsage}
              t={t}
              onMemoryOpen={handleOpenMemory}
              onOpenSettings={openCharacterSettings}
              onEditProfile={openProfileEditor}
            />
          )}
        </MobileSwipeContainer>

        {!isCompactViewport ? (
          <div className="flex h-full">
            <div className="flex min-w-0 flex-1 flex-col">
              {currentConversationId ? (
                <DesktopChatView
                  conversationId={currentConversationId}
                  conv={currentConv ?? undefined}
                  character={currentChar}
                  currentProfileName={resolvedCurrentProfileName}
                  lastTokenUsage={lastTokenUsage}
                  t={t}
                  onMemoryOpen={handleOpenMemory}
                  onOpenSettings={openCharacterSettings}
                  onEditProfile={openProfileEditor}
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
          </div>
        ) : null}

        <Sheet open={showRightPanel && !!editingCharacterId} onOpenChange={handleRightPanelOpenChange}>
          <SheetContent side="right" className="chat-detail-panel w-[min(24rem,92vw)] border-l p-0 sm:max-w-none">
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
      </AppLayout>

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
