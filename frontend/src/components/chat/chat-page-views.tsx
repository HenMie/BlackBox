"use client";

import { type ComponentType, type ReactNode, useId } from "react";
import type { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ConversationProfileSelector } from "@/components/chat/conversation-profile-selector";
import { MemoryHUD } from "@/components/memory-hud";
import { MemoryStatusStrip } from "@/components/memory-status-strip";
import { MemoryHealthNotice } from "@/components/chat/memory-health-notice";
import { TokenDisplay } from "@/components/token-display";
import { SchemeModelWarning } from "@/components/chat/scheme-model-warning";
import { MessageList } from "@/components/chat/message-list";
import type { SendMessagePayload, SendMessageReceipt } from "@/stores/chat-store";
import { useChatStore } from "@/stores/chat-store";
import { useCharacters } from "@/hooks/use-characters";
import type { MemoryHealthSummary } from "@/hooks/use-memory-health";
import { MessageSquare, Settings, PanelLeftClose, PanelLeftOpen, Sparkles, Clock3, Plus } from "lucide-react";
import { motion, useMotionValue, useReducedMotion, useTransform } from "framer-motion";
import type { Conversation } from "@/stores/chat-store";
import type { Character } from "@/hooks/use-characters";

const SHARED_EASE = [0.22, 1, 0.36, 1] as const;

export interface ChatViewProps {
  conversationId: string;
  conv: ReturnType<typeof useChatStore.getState>["conversations"][0] | undefined;
  character: ReturnType<typeof useCharacters>["characters"][0] | undefined;
  currentProfileName?: string | null;
  ChatInputComponent: ComponentType<{
    onSend: (payload: SendMessagePayload) => Promise<SendMessageReceipt>;
    onStop?: () => void;
    generating?: boolean;
    stopDisabled?: boolean;
    disabled?: boolean;
    conversationId?: string | null;
    characterId?: string | null;
    onMemoryOpen?: () => void;
  }>;
  sendMessage: ReturnType<typeof useChatStore.getState>["sendMessage"];
  cancelGeneration: ReturnType<typeof useChatStore.getState>["cancelGeneration"];
  canCancelGeneration: boolean;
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
  onEditProfile?: (profileId: string) => void;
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
  currentProfileName,
  ChatInputComponent,
  sendMessage,
  cancelGeneration,
  canCancelGeneration,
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
  onEditProfile,
  onToggleLeftPanel,
  leftPanelCollapsed,
  canToggleLeftPanel,
  reduceMotionOverride,
}: ChatViewProps) {
  const systemReduceMotion = useReducedMotion();
  const useReducedMotionFlag = reduceMotionOverride ?? systemReduceMotion;
  const hasHeaderMeta = Boolean(
    lastTokenUsage?.provider
      || lastTokenUsage?.model
      || conv
      || character,
  );
  const leftPanelToggleLabel = leftPanelCollapsed ? t("expandPanel") : t("collapsePanel");
  const settingsActionLabel = character
    ? `${character.name} - ${t("goToSettings")}`
    : t("goToSettings");

  return (
    <>
      <div
        data-testid="desktop-chat-header-shell"
        className="sticky top-0 z-10 shrink-0 bg-transparent px-4 pb-2 pt-3"
      >
        <div
          data-testid="desktop-chat-header"
          className="theme-chat-header-surface flex flex-col gap-2 rounded-[1.35rem] px-3 py-2 backdrop-blur-xl"
        >
          <div className="flex min-w-0 items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-2.5">
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={onToggleLeftPanel}
                disabled={!canToggleLeftPanel}
                aria-label={leftPanelToggleLabel}
                title={leftPanelToggleLabel}
                className="h-9 w-9 shrink-0 rounded-full bg-background/42 text-muted-foreground hover:bg-background/58 hover:text-foreground"
              >
                {leftPanelCollapsed ? <PanelLeftOpen aria-hidden="true" className="size-4" /> : <PanelLeftClose aria-hidden="true" className="size-4" />}
              </Button>
              <button
                type="button"
                onClick={() => onOpenSettings?.(character?.id)}
                aria-label={settingsActionLabel}
                title={settingsActionLabel}
                className="group flex h-10 min-w-0 cursor-pointer items-center gap-2.5 rounded-full border border-white/10 bg-background/46 px-2.5 pr-3 text-left text-foreground backdrop-blur-xl transition-[border-color,background-color,color] duration-200 hover:border-white/16 hover:bg-background/60 hover:text-foreground"
              >
                {character && (
                  <motion.div
                    layoutId={useReducedMotionFlag ? undefined : `chat-character-avatar-${character.id}`}
                    transition={useReducedMotionFlag ? undefined : { duration: 0.34, ease: SHARED_EASE }}
                    className="flex h-8 w-8 items-center justify-center rounded-full bg-[color:var(--theme-shell-accent-soft)] shadow-[inset_0_1px_0_rgba(255,255,255,0.24)]"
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
                <div className="min-w-0">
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
                </div>
                <Settings aria-hidden="true" className="size-3.5 shrink-0 text-muted-foreground/68 transition-colors group-hover:text-foreground/78" />
              </button>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              {conv && (
                <ConversationProfileSelector
                  conversationId={conv.id}
                  currentProfileId={conv.user_profile_id}
                  currentProfileName={currentProfileName ?? conv.user_profile_name}
                  onEditProfile={onEditProfile}
                />
              )}
            </div>
          </div>
          {hasHeaderMeta ? (
            <div
              data-testid="desktop-archive-status"
              className="theme-archive-status-surface flex items-start justify-between gap-3 px-1 pb-0.5 pt-0.5"
            >
              <div className="flex min-w-0 flex-wrap items-center gap-1.5">
                {conv ? <MemoryHUD characterId={conv.character_id} compact /> : null}
                {character ? <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} compact /> : null}
              </div>
              <TokenDisplay
                provider={lastTokenUsage?.provider}
                model={lastTokenUsage?.model}
                tokens={lastTokenUsage?.completion_tokens}
                className="theme-archive-accent-surface shrink-0 rounded-full border border-transparent bg-transparent px-0.5 py-0.5"
              />
            </div>
          ) : null}
        </div>
      </div>
      {character ? <SchemeModelWarning character={character} onOpenSettings={onOpenSettings} /> : null}
      {memoryHealth?.is_stale || memoryHealthError ? (
        <MemoryHealthNotice
          health={memoryHealth}
          loading={memoryHealthLoading}
          error={memoryHealthError}
          onRetry={onMemoryHealthRefresh}
          onOpenRebuild={onOpenMemoryRebuild}
        />
      ) : null}
      <MessageList
        conversationId={conversationId}
        recallVisible={character?.memory_recall_visible_in_chat ?? true}
        assistantAvatarUrl={character?.avatar_url ?? undefined}
        assistantDisplayName={character?.name}
        userProfileId={conv?.user_profile_id ?? null}
        userProfileName={currentProfileName ?? conv?.user_profile_name ?? null}
        onMemoryHealthRefresh={onMemoryHealthRefresh}
      />
      <ChatInputComponent
        key={conversationId}
        onSend={sendMessage}
        onStop={cancelGeneration}
        generating={sending}
        stopDisabled={!canCancelGeneration}
        disabled={sending}
        conversationId={conversationId}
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
  currentProfileName,
  ChatInputComponent,
  sendMessage,
  cancelGeneration,
  canCancelGeneration,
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
  const systemReduceMotion = useReducedMotion();
  void (reduceMotionOverride ?? systemReduceMotion);

  return (
    <>
      <div
        data-testid="mobile-archive-status"
        className="theme-archive-status-surface mx-3 mb-2 mt-2 flex flex-wrap items-center gap-2 rounded-[1.1rem] border border-white/8 bg-background/48 px-3 py-2.5 backdrop-blur-xl"
      >
        <TokenDisplay
          provider={lastTokenUsage?.provider}
          model={lastTokenUsage?.model}
          tokens={lastTokenUsage?.completion_tokens}
          className="theme-archive-accent-surface rounded-full border border-transparent bg-transparent px-0.5 py-0.5"
        />
        {conv ? <MemoryHUD characterId={conv.character_id} compact /> : null}
        {character ? <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} compact /> : null}
      </div>
      {character ? <SchemeModelWarning character={character} onOpenSettings={onOpenSettings} /> : null}
      {memoryHealth?.is_stale || memoryHealthError ? (
        <MemoryHealthNotice
          health={memoryHealth}
          loading={memoryHealthLoading}
          error={memoryHealthError}
          onRetry={onMemoryHealthRefresh}
          onOpenRebuild={onOpenMemoryRebuild}
        />
      ) : null}
      <MessageList
        conversationId={conversationId}
        recallVisible={character?.memory_recall_visible_in_chat ?? true}
        assistantAvatarUrl={character?.avatar_url ?? undefined}
        assistantDisplayName={character?.name}
        userProfileId={conv?.user_profile_id ?? null}
        userProfileName={currentProfileName ?? conv?.user_profile_name ?? null}
        onMemoryHealthRefresh={onMemoryHealthRefresh}
      />
      <ChatInputComponent
        key={conversationId}
        onSend={sendMessage}
        onStop={cancelGeneration}
        generating={sending}
        stopDisabled={!canCancelGeneration}
        disabled={sending}
        conversationId={conversationId}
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
  resumeError,
  resumingLatestConversation = false,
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
  resumeError?: string;
  resumingLatestConversation?: boolean;
  onResumeLatestConversation?: () => void | Promise<void>;
  onCreateCharacter?: () => void;
}) {
  const resumeTitleId = useId();
  const resumeErrorId = useId();

  if (title || description) {
    return (
      <div className="flex flex-1 items-center justify-center px-6 py-10">
        <div className="w-full max-w-2xl rounded-[2rem] border border-white/10 bg-background/66 p-8 shadow-[0_28px_72px_-44px_rgba(15,23,42,0.3)] backdrop-blur-2xl">
          <div className="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
            <div className="space-y-4 text-left">
              <div className="inline-flex items-center gap-2 rounded-full border border-white/8 bg-[color:var(--theme-shell-accent-soft)] px-3 py-1 text-xs font-medium text-[color:var(--theme-shell-accent)] backdrop-blur-sm">
                <MessageSquare aria-hidden="true" className="size-3.5" />
                {title}
              </div>
              {description ? (
                <p className="max-w-lg text-sm leading-6 text-muted-foreground">{description}</p>
              ) : null}
            </div>
            {actionLabel ? (
              <Button
                type="button"
                size="lg"
                title={actionLabel}
                className="h-11 rounded-full px-5"
                onClick={() => void onAction?.()}
              >
                <Plus aria-hidden="true" className="mr-2 size-4" />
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
        <div className="w-full max-w-xl rounded-[2rem] border border-white/10 bg-background/66 p-8 shadow-[0_28px_72px_-44px_rgba(15,23,42,0.3)] backdrop-blur-2xl">
          <div className="flex flex-col items-start gap-6 text-left sm:flex-row sm:items-center">
            <div className="flex h-16 w-16 items-center justify-center rounded-3xl border border-white/8 bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)] shadow-[inset_0_1px_0_rgba(255,255,255,0.24)]">
              <Sparkles aria-hidden="true" className="size-7" />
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
            <Button
              type="button"
              size="lg"
              title={tc("createCharacterAction")}
              className="h-11 rounded-full px-5"
              onClick={onCreateCharacter}
            >
              <Plus aria-hidden="true" className="mr-2 size-4" />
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

  if (!latestConversation) {
    return (
      <div className="flex flex-1 items-center justify-center px-6 py-10">
        <div className="w-full max-w-xl rounded-[2rem] border border-white/10 bg-background/66 p-8 shadow-[0_28px_72px_-44px_rgba(15,23,42,0.3)] backdrop-blur-2xl">
          <div className="flex flex-col items-start gap-6 text-left sm:flex-row sm:items-center">
            <div className="flex h-16 w-16 items-center justify-center rounded-3xl border border-white/8 bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)] shadow-[inset_0_1px_0_rgba(255,255,255,0.24)]">
              <MessageSquare aria-hidden="true" className="size-7" />
            </div>
            <div className="space-y-2">
              <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground/80">
                {tc("onboardingEyebrow")}
              </p>
              <div className="space-y-1">
                <h2 className="text-2xl font-semibold tracking-tight text-foreground">
                  {tc("noConversations")}
                </h2>
                <p className="max-w-md text-sm leading-6 text-muted-foreground">
                  {tc("noConversationsDesc")}
                </p>
              </div>
            </div>
          </div>
          {onCreateCharacter ? (
            <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
              <Button
                type="button"
                variant="outline"
                size="lg"
                title={tc("createCharacter")}
                className="h-11 rounded-full px-5"
                onClick={onCreateCharacter}
              >
                <Plus aria-hidden="true" className="mr-2 size-4" />
                {tc("createCharacter")}
              </Button>
              <p className="text-sm text-muted-foreground">
                {tc("firstConversationHint")}
              </p>
            </div>
          ) : null}
        </div>
      </div>
    );
  }

  const resumeTitle = tc("resumeConversationTitle");
  const resumeDescription = tc("resumeConversationDesc");
  const conversationLabel = latestConversation.title || latestConversation.user_profile_name || tc("newChat");
  const preview = latestConversation.last_message_content || tc("resumeConversationFallback");

  return (
    <div className="flex flex-1 items-center justify-center px-6 py-10">
      <div className="w-full max-w-2xl rounded-[2rem] border border-white/10 bg-background/66 p-8 shadow-[0_28px_72px_-44px_rgba(15,23,42,0.3)] backdrop-blur-2xl">
        <div className="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
          <div className="space-y-4 text-left">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/8 bg-[color:var(--theme-shell-accent-soft)] px-3 py-1 text-xs font-medium text-[color:var(--theme-shell-accent)] backdrop-blur-sm">
              <Clock3 aria-hidden="true" className="size-3.5" />
              {tc("recentConversationBadge")}
            </div>
            <div className="space-y-2">
              <h2 id={resumeTitleId} className="text-2xl font-semibold tracking-tight text-foreground">{resumeTitle}</h2>
              <p className="max-w-lg text-sm leading-6 text-muted-foreground">{resumeDescription}</p>
            </div>
          </div>
          <Button
            type="button"
            size="lg"
            className="h-11 rounded-full px-5"
            disabled={resumingLatestConversation}
            aria-busy={resumingLatestConversation}
            title={resumingLatestConversation ? tc("resumingConversation") : tc("resumeConversationAction")}
            onClick={() => void onResumeLatestConversation?.()}
          >
            <MessageSquare aria-hidden="true" className="mr-2 size-4" />
            {resumingLatestConversation ? tc("resumingConversation") : tc("resumeConversationAction")}
          </Button>
        </div>

        {resumeError ? (
          <div
            role="alert"
            aria-labelledby={resumeTitleId}
            aria-describedby={resumeErrorId}
            className="mt-5 rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
          >
            <p id={resumeErrorId}>{resumeError}</p>
          </div>
        ) : null}

        <div className="mt-8 rounded-[1.5rem] border border-white/8 bg-background/42 p-5 backdrop-blur-xl">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border border-white/8 bg-[color:var(--theme-shell-accent-soft)] text-[color:var(--theme-shell-accent)] shadow-[inset_0_1px_0_rgba(255,255,255,0.24)]">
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
                  {latestConversationCharacter?.name?.[0]?.toUpperCase() ?? <MessageSquare aria-hidden="true" className="size-5" />}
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
