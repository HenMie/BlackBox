"use client";

import { useState, useEffect, useCallback } from "react";
import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { ContactList } from "@/components/contact-list";
import { MessageList } from "@/components/chat/message-list";
import { ConversationProfileSelector } from "@/components/chat/conversation-profile-selector";
import { MemoryHUD } from "@/components/memory-hud";
import { MemoryStatusStrip } from "@/components/memory-status-strip";
import { TokenDisplay } from "@/components/token-display";
import { SchemeModelWarning } from "@/components/chat/scheme-model-warning";
import { useChatStore } from "@/stores/chat-store";
import { useCharacters } from "@/hooks/use-characters";
import { useAutoTableFill } from "@/hooks/use-auto-table-fill";
import { CharacterSettingsPanel } from "@/components/character-settings-panel";
import { Button } from "@/components/ui/button";
import { MessageSquare, Settings, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { motion, useMotionValue, useTransform, AnimatePresence } from "framer-motion";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";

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
      mobileTitle={currentChar?.name}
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
            sendMessage={sendMessage}
            sending={sending}
            lastTokenUsage={lastTokenUsage}
            t={t}
            onMemoryOpen={() => setMemoryOpen(true)}
            onOpenSettings={openCharacterSettings}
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
              sendMessage={sendMessage}
              sending={sending}
              lastTokenUsage={lastTokenUsage}
              t={t}
              onMemoryOpen={() => setMemoryOpen(true)}
              onOpenSettings={openCharacterSettings}
              showRightPanel={showRightPanel}
              onToggleLeftPanel={toggleLeftPanel}
              leftPanelCollapsed={effectiveLeftCollapsed}
              canToggleLeftPanel={canToggleLeftPanel}
            />
          ) : (
            <EmptyState t={t} />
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
        characterId={currentConv?.character_id ?? null}
        open={memoryOpen}
        onOpenChange={setMemoryOpen}
      />
    </>
  );
}

// ── Chat Views ──────────────────────────────────────────────────

interface ChatViewProps {
  conversationId: string;
  conv: ReturnType<typeof useChatStore.getState>["conversations"][0] | undefined;
  character: ReturnType<typeof useCharacters>["characters"][0] | undefined;
  sendMessage: ReturnType<typeof useChatStore.getState>["sendMessage"];
  sending: boolean;
  lastTokenUsage: ReturnType<typeof useChatStore.getState>["lastTokenUsage"];
  t: ReturnType<typeof useTranslations>;
  onMemoryOpen: () => void;
  onOpenSettings?: (characterId?: string) => void;
  showRightPanel?: boolean;
  onToggleLeftPanel?: () => void;
  leftPanelCollapsed?: boolean;
  canToggleLeftPanel?: boolean;
}

function DesktopChatView({
  conversationId,
  conv,
  character,
  sendMessage,
  sending,
  lastTokenUsage,
  t,
  onMemoryOpen,
  onOpenSettings,
  showRightPanel,
  onToggleLeftPanel,
  leftPanelCollapsed,
  canToggleLeftPanel,
}: ChatViewProps) {
  return (
    <>
      {/* Chat Header — Glass */}
      <div className="flex items-center justify-between border-b border-border px-4 py-2.5 shrink-0 bg-surface-overlay glass-sm">
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            onClick={onToggleLeftPanel}
            disabled={!canToggleLeftPanel}
            aria-label={leftPanelCollapsed ? t("expandPanel") : t("collapsePanel")}
            className="h-8 w-8 shrink-0"
          >
            {leftPanelCollapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
          </Button>
          <button
            onClick={() => onOpenSettings?.(character?.id)}
            className="flex items-center gap-3 rounded-lg px-2 py-1 transition-colors hover:bg-accent/50 cursor-pointer"
          >
          {character && (
            <div className="relative">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10">
                {character.avatar_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={character.avatar_url}
                    alt={character.name}
                    width={32}
                    height={32}
                    className="h-8 w-8 rounded-full object-cover"
                  />
                ) : (
                  <span className="text-sm font-semibold text-primary">
                    {character.name[0]?.toUpperCase()}
                  </span>
                )}
              </div>
              <span aria-hidden="true" className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-background bg-green-500" />
            </div>
          )}
          <div>
            <h2 className="text-sm font-semibold">
              {character?.name || t("newChat")}
            </h2>
            {character && (
              <p className="text-[10px] text-green-500 leading-tight">{t("online")}</p>
            )}
          </div>
        </button>
        </div>
        <div className="flex items-center gap-1">
          {conv && (
            <ConversationProfileSelector
              conversationId={conv.id}
              currentProfileId={conv.user_profile_id}
              currentProfileName={conv.user_profile_name}
            />
          )}
          <TokenDisplay
            provider={lastTokenUsage?.provider}
            model={lastTokenUsage?.model}
            tokens={lastTokenUsage?.completion_tokens}
          />
          <Button
            variant="ghost"
            size="icon"
            onClick={() => onOpenSettings?.(character?.id)}
            aria-label={t("openSettings")}
            aria-expanded={showRightPanel}
            className="h-8 w-8"
          >
            <Settings className="size-4" />
          </Button>
        </div>
      </div>

      {/* Memory HUD */}
      {conv && <MemoryHUD characterId={conv.character_id} />}
      {character && (
        <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} />
      )}

      {/* Scheme model preset warning */}
      {character && (
        <SchemeModelWarning
          character={character}
          onOpenSettings={onOpenSettings}
        />
      )}

      {/* Messages */}
      <MessageList
        conversationId={conversationId}
        recallVisible={character?.memory_recall_visible_in_chat ?? true}
        assistantAvatarUrl={character?.avatar_url ?? undefined}
        assistantDisplayName={character?.name}
        userProfileId={conv?.user_profile_id ?? null}
        userProfileName={conv?.user_profile_name ?? null}
      />

      {/* Chat Input */}
      <ChatInput onSend={sendMessage} disabled={sending} characterId={conv?.character_id} onMemoryOpen={onMemoryOpen} />
    </>
  );
}

function MobileChatView({
  conversationId,
  conv,
  character,
  sendMessage,
  sending,
  lastTokenUsage,
  onMemoryOpen,
  onOpenSettings,
}: ChatViewProps) {
  return (
    <>
      {/* Memory HUD */}
      {conv && <MemoryHUD characterId={conv.character_id} />}
      <div className="flex items-center justify-between px-3 py-0.5 shrink-0">
        {character && (
          <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} />
        )}
        <TokenDisplay
          provider={lastTokenUsage?.provider}
          model={lastTokenUsage?.model}
          tokens={lastTokenUsage?.completion_tokens}
        />
      </div>

      {/* Scheme model preset warning */}
      {character && (
        <SchemeModelWarning
          character={character}
          onOpenSettings={onOpenSettings}
        />
      )}

      {/* Messages */}
      <MessageList
        conversationId={conversationId}
        recallVisible={character?.memory_recall_visible_in_chat ?? true}
        assistantAvatarUrl={character?.avatar_url ?? undefined}
        assistantDisplayName={character?.name}
        userProfileId={conv?.user_profile_id ?? null}
        userProfileName={conv?.user_profile_name ?? null}
      />

      {/* Chat Input */}
      <ChatInput onSend={sendMessage} disabled={sending} characterId={conv?.character_id} onMemoryOpen={onMemoryOpen} />
    </>
  );
}

function MobileSwipeContainer({
  show,
  onSwipeBack,
  children,
}: {
  show: boolean;
  onSwipeBack: () => void;
  children: React.ReactNode;
}) {
  const x = useMotionValue(0);
  const opacity = useTransform(x, [0, 150], [1, 0.5]);

  return (
    <motion.div
      className="flex h-full flex-col md:hidden"
      style={{ x, opacity }}
      drag={show ? "x" : false}
      dragConstraints={{ left: 0, right: 0 }}
      dragElastic={{ left: 0, right: 0.5 }}
      onDragEnd={(_, info) => {
        if (info.offset.x > 100 || info.velocity.x > 500) {
          onSwipeBack();
        }
      }}
    >
      {children}
    </motion.div>
  );
}

function EmptyState({ t }: { t: ReturnType<typeof useTranslations> }) {
  return (
    <div className="flex flex-1 items-center justify-center">
      <div className="text-center space-y-3">
        <div className="flex justify-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10">
            <MessageSquare className="size-8 text-primary/60" />
          </div>
        </div>
        <p className="text-muted-foreground text-sm">{t("selectOrStart")}</p>
      </div>
    </div>
  );
}
