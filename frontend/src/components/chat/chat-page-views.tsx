"use client";

import type { ComponentType, ReactNode } from "react";
import type { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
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
import { BookOpenText, MessageSquare, PanelLeftClose, PanelLeftOpen, Settings, Sparkles } from "lucide-react";
import { motion, useMotionValue, useTransform } from "framer-motion";

const HEADER_ICON_BUTTON_CLASSNAME =
  "h-10 w-10 shrink-0 rounded-full transition-[transform,colors,background-color,box-shadow] duration-150 hover:bg-gold-soft active:scale-95 focus-visible:ring-2 focus-visible:ring-primary/40 md:h-9 md:w-9";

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
      <div className="paper-divider flex items-center justify-between border-b border-paper-border/70 bg-surface-overlay/85 px-4 py-3 shrink-0 backdrop-blur-xl">
        <div className="flex min-w-0 items-center gap-2.5">
          <Button
            variant="outline"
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
            className="paper-note flex min-w-0 items-center gap-3 rounded-[1.4rem] px-3 py-2 text-left transition-[transform,background-color,box-shadow] duration-150 hover:bg-gold-soft/55 active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
          >
            {character && (
              <div className="relative">
                <div className="flex h-10 w-10 items-center justify-center rounded-[1rem] border border-paper-border/70 bg-primary/10 shadow-sm">
                  {character.avatar_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={character.avatar_url}
                      alt={character.name}
                      width={40}
                      height={40}
                      className="h-10 w-10 rounded-[1rem] object-cover"
                    />
                  ) : (
                    <span className="text-sm font-semibold text-primary">
                      {character.name[0]?.toUpperCase()}
                    </span>
                  )}
                </div>
                <span aria-hidden="true" className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-paper bg-green-500" />
              </div>
            )}
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <Badge variant="outline">Current thread</Badge>
                <span className="paper-eyebrow text-[10px] font-medium">Messages</span>
              </div>
              <h2 className="mt-1 truncate text-sm font-semibold">{character?.name || t("newChat")}</h2>
              <p className="truncate text-[11px] leading-5 text-muted-foreground">
                {conv?.user_profile_name || t("online")}
              </p>
            </div>
          </button>
        </div>
        <div className="flex items-center gap-1.5">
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
            variant="outline"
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
  t,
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
      <div className="paper-divider flex items-center justify-between gap-3 border-b border-paper-border/60 px-3 py-2.5 shrink-0">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <Badge variant="outline">Thread</Badge>
            <span className="paper-eyebrow text-[10px] font-medium">Workspace</span>
          </div>
          <p className="mt-1 truncate text-sm font-semibold text-foreground">
            {conv?.user_profile_name || character?.name || t("newChat")}
          </p>
        </div>
        <TokenDisplay provider={lastTokenUsage?.provider} model={lastTokenUsage?.model} tokens={lastTokenUsage?.completion_tokens} />
      </div>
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
    <div className="flex flex-1 items-center justify-center p-4 md:p-8">
      <div className="paper-note flex max-w-xl flex-col items-center gap-4 rounded-[2rem] px-6 py-10 text-center md:px-10">
        <Badge variant="outline">Message workspace</Badge>
        <div className="flex h-16 w-16 items-center justify-center rounded-[1.4rem] border border-paper-border/80 bg-gold-soft text-primary shadow-sm">
          <MessageSquare className="size-8" />
        </div>
        <div className="space-y-2">
          <p className="text-lg font-semibold text-foreground">{title}</p>
          <p className="max-w-md text-sm leading-7 text-muted-foreground">{description}</p>
        </div>
        <div className="paper-note flex flex-wrap items-center justify-center gap-2 rounded-full px-4 py-2 text-xs text-muted-foreground">
          <BookOpenText className="size-3.5 text-primary" />
          <span>先选角色与会话，再继续阅读、删除或重建记忆。</span>
        </div>
        {actionLabel && onAction ? (
          <Button type="button" size="sm" onClick={onAction} className="mt-1">
            <Sparkles className="size-4" />
            {actionLabel}
          </Button>
        ) : null}
      </div>
    </div>
  );
}
