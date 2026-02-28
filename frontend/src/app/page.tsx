"use client";

import { useState, useEffect } from "react";
import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import { useAuthGuard } from "@/hooks/use-auth-guard";
import { AppLayout } from "@/components/app-layout";
import { ContactList } from "@/components/contact-list";
import { MessageList } from "@/components/chat/message-list";
import { ConversationSwitcher } from "@/components/chat/conversation-switcher";
import { ConversationProfileSelector } from "@/components/chat/conversation-profile-selector";
import { MemoryHUD } from "@/components/memory-hud";
import { MemoryStatusStrip } from "@/components/memory-status-strip";
import { TokenDisplay } from "@/components/token-display";
import { SchemeModelWarning } from "@/components/chat/scheme-model-warning";
import { useChatStore } from "@/stores/chat-store";
import { useCharacters } from "@/hooks/use-characters";
import { useAutoTableFill } from "@/hooks/use-auto-table-fill";
import { MessageSquare } from "lucide-react";
import Link from "next/link";
import { motion, useMotionValue, useTransform } from "framer-motion";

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
        <ContactList characters={characters} refreshCharacters={refreshCharacters} onSelectConversation={handleSelectConversation} />
      }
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
          <>
            <ConversationSwitcher
              characterId={currentChar.id}
              characterName={currentChar.name}
              currentConversationId={currentConv.id}
            />
            <div className="ml-auto">
              <ConversationProfileSelector
                conversationId={currentConv.id}
                currentProfileId={currentConv.user_profile_id}
                currentProfileName={currentConv.user_profile_name}
              />
            </div>
          </>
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
          />
        )}
      </MobileSwipeContainer>

      {/* Desktop: always show chat panel */}
      <div className="hidden md:flex h-full flex-col">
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
          />
        ) : (
          <EmptyState t={t} />
        )}
      </div>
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
}

function DesktopChatView({ conversationId, conv, character, sendMessage, sending, lastTokenUsage, t, onMemoryOpen }: ChatViewProps) {
  return (
    <>
      {/* Chat Header — Glass */}
      <div className="flex items-center justify-between border-b border-border px-4 py-2.5 shrink-0 bg-surface-overlay glass-sm">
        <Link
          href={character ? `/settings/characters/${character.id}` : "#"}
          className="flex items-center gap-3 rounded-lg px-2 py-1 -mx-2 -my-1 transition-colors hover:bg-accent/50 cursor-pointer"
        >
          {character && (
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
          )}
          <div>
            <h2 className="text-sm font-semibold">
              {character?.name || t("newChat")}
            </h2>
          </div>
        </Link>
        {conv && character && (
          <ConversationSwitcher
            characterId={character.id}
            characterName={character.name}
            currentConversationId={conv.id}
          />
        )}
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
        </div>
      </div>

      {/* Memory HUD */}
      {conv && <MemoryHUD characterId={conv.character_id} />}
      {character && (
        <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} />
      )}

      {/* Scheme model preset warning */}
      {character && <SchemeModelWarning character={character} />}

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

function MobileChatView({ conversationId, conv, character, sendMessage, sending, lastTokenUsage, onMemoryOpen }: ChatViewProps) {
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
      {character && <SchemeModelWarning character={character} />}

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
