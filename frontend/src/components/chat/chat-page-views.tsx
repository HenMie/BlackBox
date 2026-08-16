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
import { motion, useMotionValue, useTransform } from "framer-motion";
import type { Conversation } from "@/stores/chat-store";
import type { Character } from "@/hooks/use-characters";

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
}: ChatViewProps) {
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
      <header
        data-testid="desktop-chat-header-shell"
        className="chat-header-dock z-10 shrink-0 px-2 pt-2"
      >
        <div
          data-testid="desktop-chat-header"
          className="chat-header-surface flex min-h-[68px] min-w-0 items-center gap-2 rounded-2xl px-3 py-2 lg:px-4"
        >
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={onToggleLeftPanel}
            disabled={!canToggleLeftPanel}
            aria-label={leftPanelToggleLabel}
            title={leftPanelToggleLabel}
            className="h-10 w-10 shrink-0 rounded-xl text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
          >
            {leftPanelCollapsed ? <PanelLeftOpen aria-hidden="true" className="size-[18px]" /> : <PanelLeftClose aria-hidden="true" className="size-[18px]" />}
          </Button>

          <div className="flex min-w-0 flex-1 items-center gap-3 px-1.5 py-1">
            {character && (
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[color:var(--chat-selected)]">
                {character.avatar_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={character.avatar_url}
                    alt={character.name}
                    width={40}
                    height={40}
                    className="h-10 w-10 rounded-full object-cover"
                  />
                ) : (
                  <span className="text-sm font-semibold text-[color:var(--chat-accent-strong)]">
                    {character.name[0]?.toUpperCase()}
                  </span>
                )}
              </div>
            )}
            <div className="min-w-0 flex-1">
              <button
                type="button"
                onClick={() => onOpenSettings?.(character?.id)}
                aria-label={settingsActionLabel}
                title={settingsActionLabel}
                className="group flex w-full min-w-0 cursor-pointer items-center gap-2 rounded-lg text-left text-foreground transition-colors hover:text-[color:var(--chat-accent-strong)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[color:var(--chat-accent)]"
              >
                {character ? (
                  <div className="min-w-0 flex-1">
                    <h2 className="truncate text-sm font-semibold">{character.name}</h2>
                  </div>
                ) : (
                  <h2 className="min-w-0 flex-1 truncate text-sm font-semibold">{t("newChat")}</h2>
                )}
                <Settings aria-hidden="true" className="size-4 shrink-0 text-muted-foreground transition-colors group-hover:text-current" />
              </button>
              {hasHeaderMeta ? (
                <div
                  data-testid="desktop-archive-status"
                  className="theme-archive-status-surface mt-0.5 flex min-w-0 items-center gap-1.5 overflow-hidden"
                >
                  {conv ? <MemoryHUD characterId={conv.character_id} compact /> : null}
                  {character ? <MemoryStatusStrip writeVisible={character.memory_write_visible_in_chat} compact /> : null}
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

          {conv && (
            <div className="max-w-[14rem] shrink-0">
              <ConversationProfileSelector
                conversationId={conv.id}
                currentProfileId={conv.user_profile_id}
                currentProfileName={currentProfileName ?? conv.user_profile_name}
                onEditProfile={onEditProfile}
              />
            </div>
          )}
        </div>
      </header>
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
}: ChatViewProps) {
  return (
    <>
      <div
        data-testid="mobile-archive-status"
        className="theme-archive-status-surface flex min-h-9 shrink-0 items-center gap-2 overflow-x-auto bg-[color:var(--chat-header-surface)] px-3 py-1.5 shadow-[0_1px_0_color-mix(in_oklab,var(--chat-divider)_72%,transparent)] scrollbar-none"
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
      style={{ x, opacity, touchAction: "pan-y" }}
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
        <div className="w-full max-w-2xl px-2 py-6 sm:px-6">
          <div className="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
            <div className="space-y-4 text-left">
              <div className="inline-flex items-center gap-2 rounded-lg bg-[color:var(--chat-selected)] px-3 py-1.5 text-xs font-medium text-[color:var(--chat-accent-strong)]">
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
                className="h-11 rounded-xl border-0 bg-[color:var(--chat-accent)] px-5 text-[color:var(--chat-accent-foreground)] hover:bg-[color:var(--chat-accent-strong)]"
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
        <div className="w-full max-w-xl px-2 py-6 sm:px-6">
          <div className="flex flex-col items-start gap-6 text-left sm:flex-row sm:items-center">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[color:var(--chat-selected)] text-[color:var(--chat-accent-strong)]">
              <Sparkles aria-hidden="true" className="size-7" />
            </div>
            <div className="space-y-2">
              <p className="text-sm font-medium text-muted-foreground">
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
              className="h-11 rounded-xl border-0 bg-[color:var(--chat-accent)] px-5 text-[color:var(--chat-accent-foreground)] hover:bg-[color:var(--chat-accent-strong)]"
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
        <div className="w-full max-w-xl px-2 py-6 sm:px-6">
          <div className="flex flex-col items-start gap-6 text-left sm:flex-row sm:items-center">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[color:var(--chat-selected)] text-[color:var(--chat-accent-strong)]">
              <MessageSquare aria-hidden="true" className="size-7" />
            </div>
            <div className="space-y-2">
              <p className="text-sm font-medium text-muted-foreground">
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
                className="h-11 rounded-xl px-5"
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
      <div className="w-full max-w-2xl px-2 py-6 sm:px-6">
        <div className="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
          <div className="space-y-4 text-left">
            <div className="inline-flex items-center gap-2 rounded-lg bg-[color:var(--chat-selected)] px-3 py-1.5 text-xs font-medium text-[color:var(--chat-accent-strong)]">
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
            className="h-11 rounded-xl border-0 bg-[color:var(--chat-accent)] px-5 text-[color:var(--chat-accent-foreground)] hover:bg-[color:var(--chat-accent-strong)]"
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

        <div className="mt-8 rounded-xl bg-[color:var(--chat-header-surface)] p-4 shadow-[0_1px_3px_oklch(0.28_0.02_235/0.12)]">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-[color:var(--chat-selected)] text-[color:var(--chat-accent-strong)]">
              {latestConversationCharacter?.avatar_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={latestConversationCharacter.avatar_url}
                  alt={latestConversationCharacter.name}
                  width={48}
                  height={48}
                  className="h-12 w-12 rounded-full object-cover"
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
