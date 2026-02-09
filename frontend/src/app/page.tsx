"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { isAuthenticated } from "@/lib/auth";
import { AppLayout } from "@/components/app-layout";
import { PageTransition } from "@/components/motion";
import { MessageList } from "@/components/chat/message-list";
import { ChatInput } from "@/components/chat/chat-input";
import { MemoryHUD } from "@/components/memory-hud";
import { MemoryDrawer } from "@/components/memory-drawer";
import { TokenDisplay } from "@/components/token-display";
import { useChatStore } from "@/stores/chat-store";

export default function Home() {
  const router = useRouter();
  const t = useTranslations("chat");
  const tNav = useTranslations("nav");
  const currentConversationId = useChatStore((s) => s.currentConversationId);
  const sendMessage = useChatStore((s) => s.sendMessage);
  const sending = useChatStore((s) => s.sending);
  const lastTokenUsage = useChatStore((s) => s.lastTokenUsage);
  const conversations = useChatStore((s) => s.conversations);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    }
  }, [router]);

  if (!isAuthenticated()) return null;

  const currentConv = conversations.find((c) => c.id === currentConversationId);

  return (
    <AppLayout>
      <PageTransition>
      {currentConversationId ? (
        <div className="flex h-full flex-col">
          {/* Chat Header */}
          <div className="flex items-center justify-between border-b px-4 py-2 shrink-0">
            <h2 className="text-sm font-medium truncate">
              {currentConv?.title || t("newChat")}
            </h2>
            <div className="flex items-center gap-1">
              <TokenDisplay
                provider={lastTokenUsage?.provider}
                model={lastTokenUsage?.model}
                tokens={lastTokenUsage?.completion_tokens}
              />
              {currentConv && (
                <MemoryDrawer characterId={currentConv.character_id} />
              )}
            </div>
          </div>

          {/* Memory HUD */}
          {currentConv && (
            <MemoryHUD characterId={currentConv.character_id} />
          )}

          {/* Messages */}
          <MessageList conversationId={currentConversationId} />

          {/* Chat Input */}
          <ChatInput onSend={sendMessage} disabled={sending} />
        </div>
      ) : (
        <div className="flex flex-1 items-center justify-center">
          <div className="text-center space-y-2">
            <p className="text-muted-foreground">{t("selectOrStart")}</p>
          </div>
        </div>
      )}
      </PageTransition>
    </AppLayout>
  );
}
