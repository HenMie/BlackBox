"use client";

import { type ReactNode, useId } from "react";
import type { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ConversationProfileSelector } from "@/components/chat/conversation-profile-selector";
import { TokenDisplay } from "@/components/token-display";
import { AssistantChatSurface } from "@/components/chat/assistant-chat-surface";
import { useChatStore } from "@/stores/chat-store";
import { useCharacters } from "@/hooks/use-characters";
import { MessageSquare, Settings, Sparkles, Clock3, MoreHorizontal, Plus } from "lucide-react";
import { motion, useMotionValue, useTransform } from "framer-motion";
import type { Conversation } from "@/stores/chat-store";
import type { Character } from "@/hooks/use-characters";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Separator } from "@/components/ui/separator";

export interface ChatViewProps {
  conversationId: string;
  conv: ReturnType<typeof useChatStore.getState>["conversations"][0] | undefined;
  character: ReturnType<typeof useCharacters>["characters"][0] | undefined;
  currentProfileName?: string | null;
  lastTokenUsage: ReturnType<typeof useChatStore.getState>["lastTokenUsage"];
  t: ReturnType<typeof useTranslations>;
  onMemoryOpen: () => void;
  onOpenSettings?: (characterId?: string) => void;
  onEditProfile?: (profileId: string) => void;
}

export function DesktopChatView({
  conversationId,
  conv,
  character,
  currentProfileName,
  lastTokenUsage,
  t,
  onMemoryOpen,
  onOpenSettings,
  onEditProfile,
}: ChatViewProps) {
  const title = conv?.title || character?.name || t("newChat");

  return (
    <>
      <header
        data-testid="desktop-chat-header-shell"
        className="chat-header-dock chat-header-surface z-10 flex min-h-24 shrink-0 items-center border-b px-8 py-5"
      >
        <div
          data-testid="desktop-chat-header"
          className="flex min-w-0 flex-1 items-center justify-between gap-4"
        >
          <h2 className="truncate text-[22px] font-semibold leading-8 text-[color:var(--chat-accent-strong)]">
            {title}
          </h2>
          <ChatHeaderMenu
            conv={conv}
            character={character}
            currentProfileName={currentProfileName}
            lastTokenUsage={lastTokenUsage}
            t={t}
            onOpenSettings={onOpenSettings}
            onEditProfile={onEditProfile}
          />
        </div>
      </header>
      <AssistantChatSurface
        conversationId={conversationId}
        conversation={conv}
        assistantName={character?.name}
        memoryEnabled={character?.memory_enabled ?? false}
        onMemoryOpen={onMemoryOpen}
      />
    </>
  );
}

export function MobileChatView({
  conversationId,
  character,
  onMemoryOpen,
}: ChatViewProps) {
  const conversation = useChatStore((state) => state.currentConversation);
  return (
    <AssistantChatSurface
      conversationId={conversationId}
      conversation={conversation}
      assistantName={character?.name}
      memoryEnabled={character?.memory_enabled ?? false}
      onMemoryOpen={onMemoryOpen}
    />
  );
}

export function ChatHeaderMenu({
  conv,
  character,
  currentProfileName,
  lastTokenUsage,
  t,
  onOpenSettings,
  onEditProfile,
}: Pick<ChatViewProps, "conv" | "character" | "currentProfileName" | "lastTokenUsage" | "t" | "onOpenSettings" | "onEditProfile">) {
  const settingsActionLabel = character
    ? `${character.name} - ${t("goToSettings")}`
    : t("goToSettings");

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="h-10 w-10 shrink-0 rounded-full text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
          aria-label={t("conversationMenu")}
          title={t("conversationMenu")}
        >
          <MoreHorizontal aria-hidden="true" className="size-5" />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-[min(19rem,calc(100vw-1rem))] space-y-3 p-3">
        {conv ? (
          <div className="space-y-2">
            <p className="px-1 text-xs font-medium text-muted-foreground">{t("conversationProfile")}</p>
            <ConversationProfileSelector
              conversationId={conv.id}
              currentProfileId={conv.user_profile_id}
              currentProfileName={currentProfileName ?? conv.user_profile_name}
              onEditProfile={onEditProfile}
            />
          </div>
        ) : null}
        {lastTokenUsage?.provider || lastTokenUsage?.model ? (
          <>
            <Separator />
            <div className="px-1" data-testid="desktop-archive-status">
              <TokenDisplay
                provider={lastTokenUsage?.provider}
                model={lastTokenUsage?.model}
                tokens={lastTokenUsage?.completion_tokens}
                className="rounded-full border-0 bg-transparent px-0 py-0.5"
              />
            </div>
          </>
        ) : null}
        {character ? (
          <>
            <Separator />
            <Button
              type="button"
              variant="ghost"
              className="w-full justify-start gap-2"
              onClick={() => onOpenSettings?.(character.id)}
              aria-label={settingsActionLabel}
              title={settingsActionLabel}
            >
              <Settings aria-hidden="true" className="size-4" />
              {t("characterSettings")}
            </Button>
          </>
        ) : null}
      </PopoverContent>
    </Popover>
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
      className="flex h-full flex-col lg:hidden"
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
