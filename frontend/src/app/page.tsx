"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { isAuthenticated } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { ContactList } from "@/components/contact-list";
import { MessageList } from "@/components/chat/message-list";
import { ChatInput } from "@/components/chat/chat-input";
import { MemoryHUD } from "@/components/memory-hud";
import { MemoryStatusStrip } from "@/components/memory-status-strip";
import { TokenDisplay } from "@/components/token-display";
import { useChatStore } from "@/stores/chat-store";
import { useCharacters } from "@/hooks/use-characters";
import { MessageSquare } from "lucide-react";
import Link from "next/link";

export default function Home() {
  const router = useRouter();
  const t = useTranslations("chat");
  const currentConversationId = useChatStore((s) => s.currentConversationId);
  const sendMessage = useChatStore((s) => s.sendMessage);
  const sending = useChatStore((s) => s.sending);
  const lastTokenUsage = useChatStore((s) => s.lastTokenUsage);
  const conversations = useChatStore((s) => s.conversations);
  const { characters } = useCharacters();

  // Mobile: track whether to show chat or contact list
  const [mobileShowChat, setMobileShowChat] = useState(false);
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    } else {
      setAuthed(true);
    }
  }, [router]);

  if (!authed) return null;

  const currentConv = conversations.find((c) => c.id === currentConversationId);
  const currentChar = characters.find((c) => c.id === currentConv?.character_id);

  const handleSelectConversation = () => {
    setMobileShowChat(true);
  };

  const handleMobileBack = () => {
    setMobileShowChat(false);
  };

  return (
    <AppLayout
      leftPanel={
        <ContactList onSelectConversation={handleSelectConversation} />
      }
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
    >
      {/* Mobile: show contact list or chat */}
      <div className="flex h-full flex-col md:hidden">
        {mobileShowChat && currentConversationId ? (
          <MobileChatView
            conversationId={currentConversationId}
            conv={currentConv}
            character={currentChar}
            sendMessage={sendMessage}
            sending={sending}
            lastTokenUsage={lastTokenUsage}
            t={t}
          />
        ) : (
          <ContactList
            onSelectConversation={handleSelectConversation}
          />
        )}
      </div>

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
          />
        ) : (
          <EmptyState t={t} />
        )}
      </div>
    </AppLayout>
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
}

function DesktopChatView({ conversationId, conv, character, sendMessage, sending, lastTokenUsage, t }: ChatViewProps) {
  return (
    <>
      {/* Chat Header — Glass */}
      <div className="flex items-center justify-between border-b border-border px-4 py-2.5 shrink-0 bg-background/60 glass-sm">
        <Link
          href={character ? `/settings/characters/${character.id}` : "#"}
          className="flex items-center gap-3 rounded-lg px-2 py-1 -mx-2 -my-1 transition-colors hover:bg-accent/50 cursor-pointer"
        >
          {character && (
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10">
              {character.avatar_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={character.avatar_url} alt="" className="h-8 w-8 rounded-full object-cover" />
              ) : (
                <span className="text-sm font-semibold text-primary">
                  {character.name[0]?.toUpperCase()}
                </span>
              )}
            </div>
          )}
          <div>
            <h2 className="text-sm font-semibold">
              {character?.name || conv?.title || t("newChat")}
            </h2>
            {conv?.title && character?.name && conv.title !== character.name && (
              <p className="text-xs text-muted-foreground truncate max-w-[200px]">
                {conv.title}
              </p>
            )}
          </div>
        </Link>
        <div className="flex items-center gap-1">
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
        <MemoryStatusStrip
          recallVisible={character.memory_recall_visible_in_chat}
          writeVisible={character.memory_write_visible_in_chat}
        />
      )}

      {/* Messages */}
      <MessageList conversationId={conversationId} />

      {/* Chat Input */}
      <ChatInput onSend={sendMessage} disabled={sending} characterId={conv?.character_id} />
    </>
  );
}

function MobileChatView({ conversationId, conv, character, sendMessage, sending, lastTokenUsage }: ChatViewProps) {
  return (
    <>
      {/* Memory HUD */}
      {conv && <MemoryHUD characterId={conv.character_id} />}
      {character && (
        <MemoryStatusStrip
          recallVisible={character.memory_recall_visible_in_chat}
          writeVisible={character.memory_write_visible_in_chat}
        />
      )}

      {/* Token display */}
      <div className="flex items-center justify-end gap-1 px-3 py-1 shrink-0">
        <TokenDisplay
          provider={lastTokenUsage?.provider}
          model={lastTokenUsage?.model}
          tokens={lastTokenUsage?.completion_tokens}
        />
      </div>

      {/* Messages */}
      <MessageList conversationId={conversationId} />

      {/* Chat Input */}
      <ChatInput onSend={sendMessage} disabled={sending} characterId={conv?.character_id} />
    </>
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
