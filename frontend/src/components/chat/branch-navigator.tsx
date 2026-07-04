"use client";

import { useState, useEffect, memo } from "react";
import { useTranslations } from "next-intl";
import { ChevronLeft, ChevronRight, GitBranch, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useChatStore, type Message } from "@/stores/chat-store";

interface BranchNavigatorProps {
  conversationId: string;
  parentId: string;
  currentMessageId: string;
}

function resolveBranchErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

export const BranchNavigator = memo(function BranchNavigator({
  conversationId,
  parentId,
  currentMessageId,
}: BranchNavigatorProps) {
  const t = useTranslations("chat");
  const branchLoadFailedText = t("branchLoadFailed");
  const branchSwitchFailedText = t("branchSwitchFailed");
  const [siblings, setSiblings] = useState<Message[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [switchError, setSwitchError] = useState<string | null>(null);
  const [retryToken, setRetryToken] = useState(0);
  const getBranches = useChatStore((s) => s.getBranches);
  const switchBranch = useChatStore((s) => s.switchBranch);

  useEffect(() => {
    let cancelled = false;
    getBranches(conversationId, parentId)
      .then((data) => {
        if (!cancelled) {
          setSiblings(data);
          setLoadError(null);
          setSwitchError(null);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setSiblings([]);
          setLoadError(resolveBranchErrorMessage(error, branchLoadFailedText));
        }
      });
    return () => { cancelled = true; };
  }, [branchLoadFailedText, conversationId, parentId, getBranches, retryToken]);

  if (loadError) {
    return (
      <div
        role="alert"
        className="flex max-w-full items-center gap-1 rounded-md border border-destructive/25 bg-destructive/10 px-1.5 py-1 text-[11px] text-destructive"
      >
        <GitBranch className="h-3 w-3 shrink-0" aria-hidden="true" />
        <span className="max-w-[12rem] truncate">{loadError}</span>
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          aria-label={t("retryBranchLoad")}
          title={t("retryBranchLoad")}
          onClick={() => setRetryToken((value) => value + 1)}
          className="h-5 w-5 shrink-0 text-destructive hover:bg-destructive/10 hover:text-destructive"
        >
          <RefreshCw className="h-3 w-3" aria-hidden="true" />
        </Button>
      </div>
    );
  }

  // 只有超过 1 个分支时才显示
  if (siblings.length <= 1) return null;

  const currentIndex = siblings.findIndex((m) => m.id === currentMessageId);
  const total = siblings.length;

  async function switchToBranch(messageId: string) {
    setSwitchError(null);
    try {
      await switchBranch(conversationId, messageId);
    } catch (error) {
      setSwitchError(resolveBranchErrorMessage(error, branchSwitchFailedText));
    }
  }

  async function handlePrev() {
    if (currentIndex > 0) {
      await switchToBranch(siblings[currentIndex - 1].id);
    }
  }

  async function handleNext() {
    if (currentIndex < total - 1) {
      await switchToBranch(siblings[currentIndex + 1].id);
    }
  }

  return (
    <div className="flex max-w-full flex-col items-start gap-1 text-xs text-muted-foreground">
      <div className="flex items-center gap-0.5">
        <GitBranch className="mr-1 h-3 w-3" aria-hidden="true" />
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          aria-label={t("previousBranch")}
          title={t("previousBranch")}
          onClick={handlePrev}
          disabled={currentIndex <= 0}
        >
          <ChevronLeft className="h-3 w-3" aria-hidden="true" />
        </Button>
        <span className="min-w-[3ch] text-center">
          {currentIndex + 1}/{total}
        </span>
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          aria-label={t("nextBranch")}
          title={t("nextBranch")}
          onClick={handleNext}
          disabled={currentIndex >= total - 1}
        >
          <ChevronRight className="h-3 w-3" aria-hidden="true" />
        </Button>
      </div>
      {switchError ? (
        <p role="alert" className="max-w-[12rem] truncate rounded-md border border-destructive/25 bg-destructive/10 px-1.5 py-1 text-[11px] text-destructive">
          {switchError}
        </p>
      ) : null}
    </div>
  );
}, (prev, next) => (
  prev.conversationId === next.conversationId &&
  prev.parentId === next.parentId &&
  prev.currentMessageId === next.currentMessageId
));
