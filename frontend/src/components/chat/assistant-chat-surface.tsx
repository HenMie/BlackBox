"use client";

import { BrainIcon } from "lucide-react";

import { Thread } from "@/components/assistant-ui/thread";
import { Button } from "@/components/ui/button";
import { BlackBoxAssistantRuntimeProvider } from "@/lib/assistant-ui/runtime";

function Welcome({ name }: { name?: string }) {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center px-6 py-16 text-center">
      <div className="mb-5 grid size-14 place-items-center rounded-full bg-primary/10 text-primary shadow-sm">
        <span className="text-xl" aria-hidden="true">✦</span>
      </div>
      <h2 className="text-balance text-xl font-semibold tracking-tight">
        {name ? `和 ${name} 开始对话` : "开始一段新对话"}
      </h2>
      <p className="mt-2 text-pretty text-sm leading-6 text-muted-foreground">
        消息、记忆与附件会保存在当前关系上下文中。
      </p>
    </div>
  );
}

export function AssistantChatSurface({
  conversationId,
  assistantName,
  onMemoryOpen,
}: {
  conversationId: string;
  assistantName?: string;
  onMemoryOpen: () => void;
}) {
  return (
    <BlackBoxAssistantRuntimeProvider conversationId={conversationId}>
      <section className="relative min-h-0 flex-1 overflow-hidden bg-[color:var(--chat-canvas)]">
        <Thread components={{ Welcome: () => <Welcome name={assistantName} /> }} />
        <Button
          type="button"
          variant="ghost"
          size="icon"
          onClick={onMemoryOpen}
          className="absolute bottom-[1.65rem] left-[max(1rem,calc(50%-22rem))] z-20 size-9 rounded-full text-muted-foreground hover:bg-primary/10 hover:text-primary"
          aria-label="打开记忆"
          title="打开记忆"
        >
          <BrainIcon className="size-4" />
        </Button>
      </section>
    </BlackBoxAssistantRuntimeProvider>
  );
}
