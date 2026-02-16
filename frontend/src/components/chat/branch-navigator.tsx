"use client";

import { useState, useEffect, memo } from "react";
import { ChevronLeft, ChevronRight, GitBranch } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useChatStore, type Message } from "@/stores/chat-store";

interface BranchNavigatorProps {
  conversationId: string;
  parentId: string;
  currentMessageId: string;
}

export const BranchNavigator = memo(function BranchNavigator({
  conversationId,
  parentId,
  currentMessageId,
}: BranchNavigatorProps) {
  const [siblings, setSiblings] = useState<Message[]>([]);
  const getBranches = useChatStore((s) => s.getBranches);
  const switchBranch = useChatStore((s) => s.switchBranch);

  useEffect(() => {
    let cancelled = false;
    getBranches(conversationId, parentId).then((data) => {
      if (!cancelled) setSiblings(data);
    });
    return () => { cancelled = true; };
  }, [conversationId, parentId, getBranches]);

  // 只有超过 1 个分支时才显示
  if (siblings.length <= 1) return null;

  const currentIndex = siblings.findIndex((m) => m.id === currentMessageId);
  const total = siblings.length;

  async function handlePrev() {
    if (currentIndex > 0) {
      await switchBranch(conversationId, siblings[currentIndex - 1].id);
    }
  }

  async function handleNext() {
    if (currentIndex < total - 1) {
      await switchBranch(conversationId, siblings[currentIndex + 1].id);
    }
  }

  return (
    <div className="flex items-center gap-0.5 text-xs text-muted-foreground">
      <GitBranch className="mr-1 h-3 w-3" />
      <Button
        size="icon-xs"
        variant="ghost"
        onClick={handlePrev}
        disabled={currentIndex <= 0}
      >
        <ChevronLeft className="h-3 w-3" />
      </Button>
      <span className="min-w-[3ch] text-center">
        {currentIndex + 1}/{total}
      </span>
      <Button
        size="icon-xs"
        variant="ghost"
        onClick={handleNext}
        disabled={currentIndex >= total - 1}
      >
        <ChevronRight className="h-3 w-3" />
      </Button>
    </div>
  );
}, (prev, next) => (
  prev.conversationId === next.conversationId &&
  prev.parentId === next.parentId &&
  prev.currentMessageId === next.currentMessageId
));
