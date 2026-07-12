"use client";

import { useState, useEffect, memo, useRef, useId } from "react";
import { useTranslations } from "next-intl";
import { AlertCircle, ChevronLeft, ChevronRight, GitBranch, RefreshCw } from "lucide-react";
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

function BranchNavigatorAlert({
  title,
  description,
  message,
  actionLabel,
  onAction,
}: {
  title: string;
  description: string;
  message: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  const titleId = useId();
  const descriptionId = useId();
  const messageId = useId();

  return (
    <div
      role="alert"
      aria-live="assertive"
      aria-labelledby={titleId}
      aria-describedby={`${descriptionId} ${messageId}`}
      className="flex max-w-full items-start gap-1.5 rounded-md border border-destructive/25 bg-destructive/10 px-2 py-1.5 text-[11px] text-destructive"
    >
      <AlertCircle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
      <div className="min-w-0 flex-1 space-y-0.5">
        <p id={titleId} className="font-medium leading-4">
          {title}
        </p>
        <p id={descriptionId} className="leading-4 text-destructive/90">
          {description}
        </p>
        <p
          id={messageId}
          title={message}
          className="max-w-[min(24rem,80vw)] whitespace-normal break-words leading-4 text-destructive/90"
        >
          {message}
        </p>
      </div>
      {actionLabel && onAction ? (
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          aria-label={actionLabel}
          title={actionLabel}
          onClick={onAction}
          className="mt-0.5 h-5 w-5 shrink-0 text-destructive hover:bg-destructive/10 hover:text-destructive"
        >
          <RefreshCw className="h-3 w-3" aria-hidden="true" />
        </Button>
      ) : null}
    </div>
  );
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
  const [switchingMessageId, setSwitchingMessageId] = useState<string | null>(null);
  const [retryToken, setRetryToken] = useState(0);
  const switchScopeRef = useRef({ conversationId, parentId, currentMessageId });
  const switchRequestSeqRef = useRef(0);
  const switchingMessageIdRef = useRef<string | null>(null);
  const getBranches = useChatStore((s) => s.getBranches);
  const switchBranch = useChatStore((s) => s.switchBranch);

  useEffect(() => {
    switchScopeRef.current = { conversationId, parentId, currentMessageId };
    switchRequestSeqRef.current += 1;
    switchingMessageIdRef.current = null;
    setSwitchingMessageId(null);
    setSwitchError(null);
    return () => {
      switchRequestSeqRef.current += 1;
      switchingMessageIdRef.current = null;
    };
  }, [conversationId, currentMessageId, parentId]);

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
      <BranchNavigatorAlert
        title={t("branchLoadErrorTitle")}
        description={t("branchLoadErrorDesc")}
        message={loadError}
        actionLabel={t("retryBranchLoad")}
        onAction={() => setRetryToken((value) => value + 1)}
      />
    );
  }

  // 只有超过 1 个分支时才显示
  if (siblings.length <= 1) return null;

  const currentIndex = siblings.findIndex((m) => m.id === currentMessageId);
  const total = siblings.length;
  const previousMessageId = currentIndex > 0 ? siblings[currentIndex - 1]?.id ?? null : null;
  const nextMessageId = currentIndex >= 0 && currentIndex < total - 1
    ? siblings[currentIndex + 1]?.id ?? null
    : null;
  const branchSwitchInProgress = switchingMessageId !== null;
  const branchPositionLabel = t("branchPosition", { current: currentIndex + 1, total });

  function isCurrentSwitchRequest(
    requestSeq: number,
    requestScope: { conversationId: string; parentId: string; currentMessageId: string },
  ) {
    const currentScope = switchScopeRef.current;
    return switchRequestSeqRef.current === requestSeq
      && currentScope.conversationId === requestScope.conversationId
      && currentScope.parentId === requestScope.parentId
      && currentScope.currentMessageId === requestScope.currentMessageId;
  }

  async function switchToBranch(messageId: string) {
    if (switchingMessageIdRef.current) return;
    const requestScope = { conversationId, parentId, currentMessageId };
    const requestSeq = switchRequestSeqRef.current + 1;
    switchRequestSeqRef.current = requestSeq;
    switchingMessageIdRef.current = messageId;
    setSwitchError(null);
    setSwitchingMessageId(messageId);
    try {
      await switchBranch(requestScope.conversationId, messageId, requestScope.parentId);
    } catch (error) {
      if (!isCurrentSwitchRequest(requestSeq, requestScope)) return;
      setSwitchError(resolveBranchErrorMessage(error, branchSwitchFailedText));
    } finally {
      if (isCurrentSwitchRequest(requestSeq, requestScope)) {
        switchingMessageIdRef.current = null;
        setSwitchingMessageId(null);
      }
    }
  }

  async function handlePrev() {
    if (previousMessageId) {
      await switchToBranch(previousMessageId);
    }
  }

  async function handleNext() {
    if (nextMessageId) {
      await switchToBranch(nextMessageId);
    }
  }

  return (
    <div
      className="flex max-w-full flex-col items-start gap-1 text-xs text-muted-foreground"
      aria-busy={branchSwitchInProgress}
    >
      <div className="flex items-center gap-0.5">
        <GitBranch className="mr-1 h-3 w-3" aria-hidden="true" />
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          aria-label={t("previousBranch")}
          title={t("previousBranch")}
          onClick={handlePrev}
          disabled={!previousMessageId || branchSwitchInProgress}
          aria-busy={switchingMessageId === previousMessageId}
        >
          <ChevronLeft className="h-3 w-3" aria-hidden="true" />
        </Button>
        <span
          role="status"
          aria-label={branchPositionLabel}
          title={branchPositionLabel}
          className="min-w-[3ch] text-center"
        >
          {currentIndex + 1}/{total}
        </span>
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          aria-label={t("nextBranch")}
          title={t("nextBranch")}
          onClick={handleNext}
          disabled={!nextMessageId || branchSwitchInProgress}
          aria-busy={switchingMessageId === nextMessageId}
        >
          <ChevronRight className="h-3 w-3" aria-hidden="true" />
        </Button>
      </div>
      {switchError ? (
        <BranchNavigatorAlert
          title={t("branchSwitchErrorTitle")}
          description={t("branchSwitchErrorDesc")}
          message={switchError}
        />
      ) : null}
    </div>
  );
}, (prev, next) => (
  prev.conversationId === next.conversationId &&
  prev.parentId === next.parentId &&
  prev.currentMessageId === next.currentMessageId
));
