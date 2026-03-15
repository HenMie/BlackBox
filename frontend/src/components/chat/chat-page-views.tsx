"use client";

import type { ComponentType, ReactNode } from "react";
import type { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ConversationProfileSelector } from "@/components/chat/conversation-profile-selector";
import { MemoryHUD } from "@/components/memory-hud";
import { MemoryStatusStrip } from "@/components/memory-status-strip";
import { MemoryHealthNotice } from "@/components/chat/memory-health-notice";
import { TokenDisplay } from "@/components/token-display";
import { SchemeModelWarning } from "@/components/chat/scheme-model-warning";
import { MessageList } from "@/components/chat/message-list";
import type { SendMessagePayload } from "@/stores/chat-store";
import { useChatStore } from "@/stores/chat-store";
import { useCharacters } from "@/hooks/use-characters";
import { MessageSquare, Settings, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { motion, useMotionValue, useTransform } from "framer-motion";

const HEADER_ICON_BUTTON_CLASSNAME =
  "h-10 w-10 shrink-0 rounded-full transition-[transform,colors,background-color,box-shadow] duration-150 hover:bg-accent/60 active:scale-95 focus-visible:ring-2 focus-visible:ring-primary/40 md:h-8 md:w-8";

export interface ChatViewProps {
  conversationId: string;
  conv: ReturnType<typeof useChatStore.getState>["conversations"][0] | undefined;
  character: ReturnType<typeof useCharacters>["characters"][0] | undefined;
  ChatInputComponent: ComponentType<{
    onSend: (payload: SendMessagePayload) => void;
    disabled?: boolean;
    characterId?: string | null;
    onMemoryOpen?: () => void;
  }>;
  sendMessage: ReturnType<typeof useChatStore.getState>["sendMessage"];
  sending: boolean;
  lastTokenUsage: ReturnType<typeof useChatStore.getState>["lastTokenUsage"];
  t: ReturnType<typeof useTranslations>;
  onMemoryOpen: () => void;
  memoryHealth?: import("@/hooks/use-memory-health").MemoryHealthSummary | null;
  memoryHealthLoading?: boolean;
  memoryHealthError?: string | null;
  onOpenMemoryRebuild?: () => void;
  onMemoryHealthRefresh?: () => Promise<unknown>;
  onOpenSettings?: (characterId?: string) => void;
  showRightPanel?: boolean;
  onToggleLeftPanel?: () => void;
  leftPanelCollapsed?: boolean;
  canToggleLeftPanel?: boolean;
}

export function DesktopChatView({
  conversationId,
  conv,
  character,
  ChatInputComponent,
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
  memoryHealth,
  memoryHealthLoading,
  memoryHealthError,
  onOpenMemoryRebuild,
  onMemoryHealthRefresh,
}: ChatViewProps) {
  return (
    <>
      <div className="flex items-center justify-between border-b border-border px-4 py-2.5 shrink-0 bg-surface-overlay glass-sm">
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            onClick={onToggleLeftPanel}
            disabled={!canToggleLeftPanel}
            aria-label={leftPanelCollapsed ? t("expandPanel") : t("collapsePanel")}
            className={HEADER_ICON_BUTTON_CLASSNAME}
          >
            {leftPanelCollapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
          </Button>
          <button
            onClick={() => onOpenSettings?.(character?.id)}
            className="flex items-center gap-3 rounded-xl px-2 py-1.5 transition-[transform,background-color,box-shadow] duration-150 hover:bg-accent/50 active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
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
                <span
                  aria-hidden="true"
                  className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-background bg-green-500"
                />
              </div>
            )}
            <div>
              <h2 className="text-sm font-semibold">{character?.name || t("newChat")}</h2>
              {character && (
                <p className="text-[10px] leading-tight text-muted-foreground">
                  {conv?.user_profile_name || t("online")}
                </p>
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
            className={HEADER_ICON_BUTTON_CLASSNAME}
          >
            <Settings className="size-4" />
          </Button>
        </div>
      </div>

      {conv && <MemoryHUD characterId={conv.character_id} />}
      {onOpenMemoryRebuild && (memoryHealth?.is_stale || memoryHealthError) ? (
        <MemoryHealthNotice
          health={memoryHealth}
          loading={memoryHealthLoading}
          error={memoryHealthError}
          onOpenRebuild={onOpenMemoryRebuild}
        />
      ) : null}
      {character && <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} />}
      {character && <SchemeModelWarning character={character} onOpenSettings={onOpenSettings} />}
      <MessageList
        conversationId={conversationId}
        recallVisible={character?.memory_recall_visible_in_chat ?? true}
        assistantAvatarUrl={character?.avatar_url ?? undefined}
        assistantDisplayName={character?.name}
        userProfileId={conv?.user_profile_id ?? null}
        userProfileName={conv?.user_profile_name ?? null}
        onMemoryHealthRefresh={onMemoryHealthRefresh}
      />
      <ChatInputComponent
        onSend={sendMessage}
        disabled={sending}
        characterId={conv?.character_id}
        onMemoryOpen={onMemoryOpen}
      />
    </>
  );
}

export function MobileChatView({
  conversationId,
  conv,
  character,
  ChatInputComponent,
  sendMessage,
  sending,
  lastTokenUsage,
  onMemoryOpen,
  onOpenSettings,
  memoryHealth,
  memoryHealthLoading,
  memoryHealthError,
  onOpenMemoryRebuild,
  onMemoryHealthRefresh,
}: ChatViewProps) {
  return (
    <>
      {conv && <MemoryHUD characterId={conv.character_id} />}
      {onOpenMemoryRebuild && (memoryHealth?.is_stale || memoryHealthError) ? (
        <MemoryHealthNotice
          health={memoryHealth}
          loading={memoryHealthLoading}
          error={memoryHealthError}
          onOpenRebuild={onOpenMemoryRebuild}
        />
      ) : null}
      <div className="flex items-center justify-between px-3 py-0.5 shrink-0">
        {character && <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} />}
        <TokenDisplay
          provider={lastTokenUsage?.provider}
          model={lastTokenUsage?.model}
          tokens={lastTokenUsage?.completion_tokens}
        />
      </div>
      {character && <SchemeModelWarning character={character} onOpenSettings={onOpenSettings} />}
      <MessageList
        conversationId={conversationId}
        recallVisible={character?.memory_recall_visible_in_chat ?? true}
        assistantAvatarUrl={character?.avatar_url ?? undefined}
        assistantDisplayName={character?.name}
        userProfileId={conv?.user_profile_id ?? null}
        userProfileName={conv?.user_profile_name ?? null}
        onMemoryHealthRefresh={onMemoryHealthRefresh}
      />
      <ChatInputComponent
        onSend={sendMessage}
        disabled={sending}
        characterId={conv?.character_id}
        onMemoryOpen={onMemoryOpen}
      />
    </>
  );
}

export function MobileSwipeContainer({
  show,
  onSwipeBack,
  children,
}: {
  show: boolean;
  onSwipeBack: () => void;
  children: ReactNode;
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

export function ChatOnboardingState({
  title,
  description,
  actionLabel,
  onAction,
}: {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <div className="flex flex-1 items-center justify-center">
      <div className="text-center space-y-3">
        <div className="flex justify-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10">
            <MessageSquare className="size-8 text-primary/60" />
          </div>
        </div>
        <div className="space-y-1">
          <p className="text-sm font-medium text-foreground">{title}</p>
          <p className="text-muted-foreground text-sm">{description}</p>
        </div>
        {actionLabel && onAction ? (
          <Button type="button" size="sm" onClick={onAction} className="mt-1">
            {actionLabel}
          </Button>
        ) : null}
      </div>
    </div>
  );
}
