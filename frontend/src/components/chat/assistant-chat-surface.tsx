"use client";

import { BrainIcon } from "lucide-react";
import { useTranslations } from "next-intl";

import { Thread } from "@/components/assistant-ui/thread";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { BlackBoxAssistantRuntimeProvider } from "@/lib/assistant-ui/runtime";

function Welcome({ name }: { name?: string }) {
  const t = useTranslations("chat");
  return (
    <div className="mx-auto flex w-full max-w-md flex-col items-center px-6 py-12 text-center sm:py-16">
      <div className="mb-5 grid size-14 place-items-center rounded-full bg-primary/10 text-primary shadow-sm">
        <span className="text-xl" aria-hidden="true">✦</span>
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
      className="size-7 rounded-full text-muted-foreground hover:bg-muted-foreground/15 hover:text-foreground"
      tooltip={t("manageMemory")}
      side="bottom"
      aria-label={t("manageMemory")}
    >
      <BrainIcon className="size-4" />
    </TooltipIconButton>
  );
}

export function AssistantChatSurface({
  conversationId,
  assistantName,
  memoryEnabled,
  onMemoryOpen,
}: {
  conversationId: string;
  assistantName?: string;
  memoryEnabled: boolean;
  onMemoryOpen: () => void;
}) {
  return (
    <BlackBoxAssistantRuntimeProvider conversationId={conversationId}>
      <section className="relative min-h-0 flex-1 overflow-hidden bg-[color:var(--chat-canvas)]">
        <Thread
          components={{
            Welcome: () => <Welcome name={assistantName} />,
            ComposerTools: memoryEnabled ? () => <MemoryComposerButton onOpen={onMemoryOpen} /> : undefined,
          }}
        />
      </section>
    </BlackBoxAssistantRuntimeProvider>
  );
}
