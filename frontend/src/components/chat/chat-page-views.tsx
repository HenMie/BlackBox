"use client";

import { Children, type ComponentType, type ReactNode } from "react";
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
import type { MemoryHealthSummary } from "@/hooks/use-memory-health";
import { MessageSquare, Settings, PanelLeftClose, PanelLeftOpen, Sparkles, Clock3, Plus } from "lucide-react";
import { motion, useMotionValue, useReducedMotion, useTransform } from "framer-motion";
import type { Conversation } from "@/stores/chat-store";
import type { Character } from "@/hooks/use-characters";

const SHARED_EASE = [0.22, 1, 0.36, 1] as const;

function buildTrustStateSignature({
  conversationId,
  conv,
  character,
  lastTokenUsage,
  showRightPanel,
}: {
  conversationId: string;
  conv: ChatViewProps["conv"];
  character: ChatViewProps["character"];
  lastTokenUsage: ChatViewProps["lastTokenUsage"];
  showRightPanel?: boolean;
}): string {
  return [
    conversationId,
    character?.id ?? "no-character",
    conv?.id ?? "no-conversation",
    String(lastTokenUsage?.completion_tokens ?? 0),
    character?.memory_write_visible_in_chat ? "write" : "no-write",
    character?.memory_recall_visible_in_chat ? "recall" : "no-recall",
    showRightPanel ? "panel-open" : "panel-closed",
  ].join(":");
}

function TrustSurfaceTray({
  children,
  stateSignature,
}: {
  children: ReactNode;
  stateSignature: string;
}) {
  const items = Children.toArray(children);
  const shouldReduceMotion = useReducedMotion();
  const trayAnimateKey = shouldReduceMotion ? "rest" : stateSignature;

  if (items.length === 0) return null;

  return (
    <motion.div
      initial={false}
      animate={trayAnimateKey}
      variants={{
        rest: { y: 0, opacity: 1 },
        [stateSignature]: { y: [8, 0], opacity: [0.74, 1] },
      }}
      transition={{ duration: 0.42, ease: SHARED_EASE }}
      className="mx-3 mt-1 overflow-hidden rounded-[1.15rem] bg-background/42 px-3 py-1.5 backdrop-blur-sm"
    >
      <div className="flex flex-wrap items-center gap-2">{items}</div>
    </motion.div>
  );
}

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
  memoryHealth?: MemoryHealthSummary | null;
  memoryHealthLoading?: boolean;
  memoryHealthError?: string | null;
  onOpenMemoryRebuild?: () => void;
  onMemoryHealthRefresh?: () => Promise<unknown>;
  onOpenSettings?: (characterId?: string) => void;
  showRightPanel?: boolean;
  onToggleLeftPanel?: () => void;
  leftPanelCollapsed?: boolean;
  canToggleLeftPanel?: boolean;
  reduceMotionOverride?: boolean;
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
  memoryHealth,
  memoryHealthLoading,
  memoryHealthError,
  onOpenMemoryRebuild,
  onMemoryHealthRefresh,
  onOpenSettings,
  showRightPanel,
  onToggleLeftPanel,
  leftPanelCollapsed,
  canToggleLeftPanel,
  reduceMotionOverride,
}: ChatViewProps) {
  const trustStateSignature = buildTrustStateSignature({
    conversationId,
    conv,
    character,
    lastTokenUsage,
    showRightPanel,
  });
  const systemReduceMotion = useReducedMotion();
  const useReducedMotionFlag = reduceMotionOverride ?? systemReduceMotion;

  return (
    <>
      <div className="sticky top-0 z-10 flex shrink-0 items-center justify-between bg-background/78 px-4 py-2.5 shadow-[0_12px_28px_-28px_rgba(15,23,42,0.55)] backdrop-blur-md">
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            onClick={onToggleLeftPanel}
            disabled={!canToggleLeftPanel}
            aria-label={leftPanelCollapsed ? t("expandPanel") : t("collapsePanel")}
            className="h-9 w-9 shrink-0 rounded-full bg-background/72 text-muted-foreground hover:bg-accent/35 hover:text-foreground"
          >
            {leftPanelCollapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
          </Button>
          <button
            type="button"
            onClick={() => onOpenSettings?.(character?.id)}
            className="flex cursor-pointer items-center gap-2.5 rounded-full bg-background/62 px-3 py-1.5 transition-colors hover:bg-accent/30"
          >
            {character && (
              <motion.div
                layoutId={useReducedMotionFlag ? undefined : `chat-character-avatar-${character.id}`}
                transition={useReducedMotionFlag ? undefined : { duration: 0.34, ease: SHARED_EASE }}
                className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 shadow-[inset_0_1px_0_rgba(255,255,255,0.24)]"
              >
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
              </motion.div>
            )}
            <div>
              {character ? (
                <motion.div
                  layoutId={useReducedMotionFlag ? undefined : `chat-character-name-${character.id}`}
                  transition={useReducedMotionFlag ? undefined : { duration: 0.34, ease: SHARED_EASE }}
                >
                  <h2 className="text-sm font-semibold">{character.name}</h2>
                </motion.div>
              ) : (
                <h2 className="text-sm font-semibold">{t("newChat")}</h2>
              )}
              {(conv?.user_profile_name || conv?.title) ? (
                conv?.id ? (
                  <motion.div
                    layoutId={useReducedMotionFlag ? undefined : `chat-conversation-context-${conv.id}`}
                    transition={useReducedMotionFlag ? undefined : { duration: 0.28, ease: SHARED_EASE }}
                  >
                    <p className="max-w-[14rem] truncate text-[11px] leading-tight text-muted-foreground">
                      {conv?.user_profile_name || conv?.title}
                    </p>
                  </motion.div>
                ) : (
                  <p className="max-w-[14rem] truncate text-[11px] leading-tight text-muted-foreground">
                    {conv?.user_profile_name || conv?.title}
                  </p>
                )
              ) : null}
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
          <Button
            variant="ghost"
            size="icon"
            onClick={() => onOpenSettings?.(character?.id)}
            aria-label={t("openSettings")}
            aria-expanded={showRightPanel}
            className="h-9 w-9 rounded-full bg-background/72 text-muted-foreground hover:bg-accent/35 hover:text-foreground"
          >
            <Settings className="size-4" />
          </Button>
        </div>
      </div>

      <TrustSurfaceTray stateSignature={useReducedMotionFlag ? "rest" : trustStateSignature}>
        <TokenDisplay
          provider={lastTokenUsage?.provider}
          model={lastTokenUsage?.model}
          tokens={lastTokenUsage?.completion_tokens}
        />
        {conv ? <MemoryHUD characterId={conv.character_id} /> : null}
        {character ? <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} /> : null}
        {character ? <SchemeModelWarning character={character} onOpenSettings={onOpenSettings} /> : null}
      </TrustSurfaceTray>
      {onOpenMemoryRebuild && (memoryHealth?.is_stale || memoryHealthError) ? (
        <MemoryHealthNotice
          health={memoryHealth}
          loading={memoryHealthLoading}
          error={memoryHealthError}
          onOpenRebuild={onOpenMemoryRebuild}
        />
      ) : null}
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
  memoryHealth,
  memoryHealthLoading,
  memoryHealthError,
  onOpenMemoryRebuild,
  onMemoryHealthRefresh,
  onOpenSettings,
  reduceMotionOverride,
}: ChatViewProps) {
  const trustStateSignature = buildTrustStateSignature({
    conversationId,
    conv,
    character,
    lastTokenUsage,
  });
  const systemReduceMotion = useReducedMotion();
  const useReducedMotionFlag = reduceMotionOverride ?? systemReduceMotion;

  return (
    <>
      <TrustSurfaceTray stateSignature={useReducedMotionFlag ? "rest" : trustStateSignature}>
        {conv ? <MemoryHUD characterId={conv.character_id} /> : null}
        {character ? <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} /> : null}
        <TokenDisplay
          provider={lastTokenUsage?.provider}
          model={lastTokenUsage?.model}
          tokens={lastTokenUsage?.completion_tokens}
        />
        {character ? <SchemeModelWarning character={character} onOpenSettings={onOpenSettings} /> : null}
      </TrustSurfaceTray>
      {onOpenMemoryRebuild && (memoryHealth?.is_stale || memoryHealthError) ? (
        <MemoryHealthNotice
          health={memoryHealth}
          loading={memoryHealthLoading}
          error={memoryHealthError}
          onOpenRebuild={onOpenMemoryRebuild}
        />
      ) : null}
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
  tc,
  hasCharacters,
  latestConversation,
  latestConversationCharacter,
  onResumeLatestConversation,
  onCreateCharacter,
}: {
  title?: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void | Promise<void>;
  tc?: ReturnType<typeof useTranslations>;
  hasCharacters?: boolean;
  latestConversation?: Conversation | null;
  latestConversationCharacter?: Character | undefined;
  onResumeLatestConversation?: () => void | Promise<void>;
  onCreateCharacter?: () => void;
}) {
  if (title || description) {
    return (
      <div className="flex flex-1 items-center justify-center px-6 py-10">
        <div className="w-full max-w-2xl rounded-[2rem] border border-border/60 bg-background/95 p-8 shadow-[0_24px_80px_-48px_rgba(15,23,42,0.45)]">
          <div className="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
            <div className="space-y-4 text-left">
              <div className="inline-flex items-center gap-2 rounded-full border border-border/70 bg-muted/35 px-3 py-1 text-xs font-medium text-muted-foreground">
                <MessageSquare className="size-3.5" />
                {title}
              </div>
              {description ? (
                <p className="max-w-lg text-sm leading-6 text-muted-foreground">{description}</p>
              ) : null}
            </div>
            {actionLabel ? (
              <Button
                size="lg"
                className="h-11 rounded-full px-5"
                onClick={() => void onAction?.()}
              >
                <Plus className="mr-2 size-4" />
                {actionLabel}
              </Button>
            ) : null}
          </div>
        </div>
      </div>
    );
  }

  if (!tc) {
    return null;
  }

  if (!hasCharacters) {
    return (
      <div className="flex flex-1 items-center justify-center px-6 py-10">
        <div className="w-full max-w-xl rounded-[2rem] border border-border/60 bg-background/95 p-8 shadow-[0_24px_80px_-48px_rgba(15,23,42,0.45)]">
          <div className="flex flex-col items-start gap-6 text-left sm:flex-row sm:items-center">
            <div className="flex h-16 w-16 items-center justify-center rounded-3xl bg-primary/10 text-primary shadow-inner">
              <Sparkles className="size-7" />
            </div>
            <div className="space-y-2">
              <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground/80">
                {tc("onboardingEyebrow")}
              </p>
              <div className="space-y-1">
                <h2 className="text-2xl font-semibold tracking-tight text-foreground">
                  {tc("noCharacters")}
                </h2>
                <p className="max-w-md text-sm leading-6 text-muted-foreground">
                  {tc("noCharactersDesc")}
                </p>
              </div>
            </div>
          </div>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
            <Button size="lg" className="h-11 rounded-full px-5" onClick={onCreateCharacter}>
              <Plus className="mr-2 size-4" />
              {tc("createCharacterAction")}
            </Button>
            <p className="text-sm text-muted-foreground">
              {tc("createCharacterHint")}
            </p>
          </div>
        </div>
      </div>
    );
  }

  const resumeTitle = tc("resumeConversationTitle");
  const resumeDescription = tc("resumeConversationDesc");
  const conversationLabel = latestConversation?.title || latestConversation?.user_profile_name || tc("newChat");
  const preview = latestConversation?.last_message_content || tc("resumeConversationFallback");

  return (
    <div className="flex flex-1 items-center justify-center px-6 py-10">
      <div className="w-full max-w-2xl rounded-[2rem] border border-border/60 bg-background/95 p-8 shadow-[0_24px_80px_-48px_rgba(15,23,42,0.45)]">
        <div className="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
          <div className="space-y-4 text-left">
            <div className="inline-flex items-center gap-2 rounded-full border border-border/70 bg-muted/35 px-3 py-1 text-xs font-medium text-muted-foreground">
              <Clock3 className="size-3.5" />
              {tc("recentConversationBadge")}
            </div>
            <div className="space-y-2">
              <h2 className="text-2xl font-semibold tracking-tight text-foreground">{resumeTitle}</h2>
              <p className="max-w-lg text-sm leading-6 text-muted-foreground">{resumeDescription}</p>
            </div>
          </div>
          <Button
            size="lg"
            className="h-11 rounded-full px-5"
            onClick={() => void onResumeLatestConversation?.()}
            disabled={!latestConversation}
          >
            <MessageSquare className="mr-2 size-4" />
            {tc("resumeConversationAction")}
          </Button>
        </div>

        <div className="mt-8 rounded-[1.5rem] border border-border/60 bg-muted/25 p-5">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-primary/10 text-primary">
              {latestConversationCharacter?.avatar_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={latestConversationCharacter.avatar_url}
                  alt={latestConversationCharacter.name}
                  width={48}
                  height={48}
                  className="h-12 w-12 rounded-2xl object-cover"
                />
              ) : (
                <span className="text-base font-semibold">
                  {latestConversationCharacter?.name?.[0]?.toUpperCase() ?? <MessageSquare className="size-5" />}
                </span>
              )}
            </div>
            <div className="min-w-0 flex-1 space-y-2">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <p className="truncate text-base font-semibold text-foreground">{conversationLabel}</p>
                {latestConversationCharacter?.name ? (
                  <span className="text-sm text-muted-foreground">{latestConversationCharacter.name}</span>
                ) : null}
              </div>
              <p className="line-clamp-2 text-sm leading-6 text-muted-foreground">{preview}</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
