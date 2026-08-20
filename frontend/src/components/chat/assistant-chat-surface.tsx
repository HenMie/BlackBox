"use client";

import { createContext, useContext } from "react";
import { BrainIcon, Sparkles } from "lucide-react";
import { useTranslations } from "next-intl";

import { Thread } from "@/components/assistant-ui/thread";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { ConversationModelControls } from "@/components/chat/conversation-model-controls";
import { ComposerContext } from "@/components/elements/composer";
import { BlackBoxAssistantRuntimeProvider } from "@/lib/assistant-ui/runtime";
import { useModelPresets, type NormalizedModelPreset } from "@/hooks/use-model-presets";
import { useChatStore, type Conversation } from "@/stores/chat-store";

function Welcome({ name }: { name?: string }) {
  const t = useTranslations("chat");
  return (
    <div className="mx-auto flex w-full max-w-md flex-col items-center px-6 py-12 text-center sm:py-16">
      <div className="mb-5 grid size-14 place-items-center rounded-full bg-primary/10 text-primary shadow-sm">
        <Sparkles aria-hidden="true" className="size-6" />
      </div>
      <h2 className="max-w-full text-balance text-lg font-semibold tracking-tight sm:text-xl">
        {name ? t("welcomeTitle", { name }) : t("welcomeTitleGeneric")}
      </h2>
      <p className="mt-2 text-pretty text-sm leading-6 text-muted-foreground">
        {t("welcomeDescription")}
      </p>
    </div>
  );
}

function MemoryComposerButton({ onOpen }: { onOpen: () => void }) {
  const t = useTranslations("memory");
  return (
    <TooltipIconButton
      type="button"
      variant="ghost"
      size="icon"
      onClick={onOpen}
      className="size-9 rounded-full text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
      tooltip={t("manageMemory")}
      side="bottom"
      aria-label={t("manageMemory")}
    >
      <BrainIcon className="size-4" />
    </TooltipIconButton>
  );
}

function ContextComposerControl({
  conversation,
  presets,
}: {
  conversation: Conversation | null | undefined;
  presets: readonly NormalizedModelPreset[];
}) {
  const t = useTranslations("chat");
  const usage = useChatStore((state) => state.lastContextUsage);
  const preset = presets.find((item) => item.id === conversation?.model_preset_id);
  if (!preset?.context_window || preset.context_window <= 0) return null;

  return (
    <ComposerContext
      available={usage !== null}
      usage={{
        system: (usage?.system_tokens ?? 0) / 1_000,
        tools: (usage?.tools_tokens ?? 0) / 1_000,
        messages: (usage?.messages_tokens ?? 0) / 1_000,
        total: preset.context_window / 1_000,
      }}
      labels={{
        ariaLabel: t("contextUsage"),
        context: t("contextEstimate"),
        system: t("contextSystem"),
        tools: t("contextTools"),
        messages: t("contextMessages"),
        total: t("contextTotal"),
        unavailable: t("contextUnavailable"),
      }}
    />
  );
}

type ComposerModelControlContextValue = {
  conversation: Conversation | null | undefined;
  presets: readonly NormalizedModelPreset[];
  loading: boolean;
  error: string;
};

const ComposerModelControlContext = createContext<ComposerModelControlContextValue | null>(null);

function ComposerModelControlSlot() {
  const value = useContext(ComposerModelControlContext);
  if (!value) return null;
  return (
    <ConversationModelControls
      key={`${value.conversation?.id ?? "none"}:${value.conversation?.model_preset_id ?? "none"}`}
      conversation={value.conversation}
      presets={value.presets}
      loading={value.loading}
      error={value.error}
    />
  );
}

export function AssistantChatSurface({
  conversationId,
  conversation,
  assistantName,
  memoryEnabled,
  onMemoryOpen,
}: {
  conversationId: string;
  conversation?: Conversation | null;
  assistantName?: string;
  memoryEnabled: boolean;
  onMemoryOpen: () => void;
}) {
  const t = useTranslations("chat");
  const { presets, loading, error } = useModelPresets();
  const composerBlockedReason = !conversation?.model_preset_id
    ? t("modelNotConfiguredSendBlocked")
    : conversation.model_configuration_invalidated_at || conversation.model_available === false
      ? t("modelInvalidatedSendBlocked")
      : undefined;
  return (
    <BlackBoxAssistantRuntimeProvider conversationId={conversationId}>
      <ComposerModelControlContext.Provider value={{ conversation, presets, loading, error }}>
        <section className="relative min-h-0 flex-1 overflow-hidden bg-[color:var(--chat-canvas-surface)]">
          <Thread
            components={{
              Welcome: () => <Welcome name={assistantName} />,
              composerBlockedReason,
              ComposerModelControl: ComposerModelControlSlot,
              ComposerContextControl: () => (
                <ContextComposerControl conversation={conversation} presets={presets} />
              ),
              ComposerTools: () => (
                memoryEnabled ? <MemoryComposerButton onOpen={onMemoryOpen} /> : null
              ),
            }}
          />
        </section>
      </ComposerModelControlContext.Provider>
    </BlackBoxAssistantRuntimeProvider>
  );
}
