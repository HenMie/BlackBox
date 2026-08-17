"use client";

import { useEffect, useRef, useCallback } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { useChatStore } from "@/stores/chat-store";
import { incrementMemoryVersion } from "@/stores/chat-store";
import { useAutoFillConfig } from "@/hooks/use-auto-fill-config";
import { api } from "@/lib/api";
import { registerSessionReset } from "@/lib/session-reset";
import {
  hasSuccessfulTableFillMutation,
  type ApplyResult,
  type FillResponse,
} from "@/hooks/use-table-fill";

export interface AutoTableFillApplyIssues {
  errors: string[];
  warnings: string[];
}

interface AutoTableFillNotificationPort {
  error(title: string, detail: string): void;
  warning(title: string, detail: string): void;
}

interface AutoTableFillDiagnosticPort {
  error(message: string, detail: unknown): void;
  warning(message: string, detail: unknown): void;
}

const toastNotificationPort: AutoTableFillNotificationPort = Object.freeze({
  error: (title: string, detail: string) => toast.error(title, { description: detail }),
  warning: (title: string, detail: string) => toast.warning(title, { description: detail }),
});

const consoleDiagnosticPort: AutoTableFillDiagnosticPort = Object.freeze({
  error: (message: string, detail: unknown) => console.error(message, detail),
  warning: (message: string, detail: unknown) => console.warn(message, detail),
});

export function collectAutoTableFillApplyIssues(
  applyResult: ApplyResult,
): AutoTableFillApplyIssues {
  const mutationErrors = applyResult.results
    .filter((result) => !result.success)
    .map((result) => result.error ?? `table-fill instruction ${result.index} failed`);
  const embeddingErrors = applyResult.embedding_results
    .filter((result) => result.status === "embedding_error")
    .map((result) => result.error ?? `embedding instruction ${result.index} failed`);
  const warnings = applyResult.embedding_results.flatMap((result) => [
    ...(result.status === "skipped" && result.error ? [result.error] : []),
    ...result.warnings,
  ]);

  return { errors: [...mutationErrors, ...embeddingErrors], warnings };
}

export function notifyAutoTableFillApplyIssues(
  issues: AutoTableFillApplyIssues,
  titles: { error: string; warning: string },
  notifications: AutoTableFillNotificationPort = toastNotificationPort,
  diagnostics: AutoTableFillDiagnosticPort = consoleDiagnosticPort,
): void {
  if (issues.errors.length > 0) {
    diagnostics.error("[auto-table-fill] apply completed with errors:", issues.errors);
    notifications.error(titles.error, issues.errors.join("; "));
  }
  if (issues.warnings.length > 0) {
    diagnostics.warning("[auto-table-fill] apply completed with warnings:", issues.warnings);
    notifications.warning(titles.warning, issues.warnings.join("; "));
  }
}

export function notifyAutoTableFillGenerationWarning(
  response: Pick<FillResponse, "token_usage_recorded" | "warnings">,
  labels: { title: string; detail: string },
  notifications: AutoTableFillNotificationPort = toastNotificationPort,
  diagnostics: AutoTableFillDiagnosticPort = consoleDiagnosticPort,
): void {
  if (response.token_usage_recorded) return;

  diagnostics.warning(
    "[auto-table-fill] generation completed without token usage ledger entry:",
    response.warnings,
  );
  notifications.warning(labels.title, labels.detail);
}

export function notifyAutoTableFillFailure(
  error: unknown,
  title: string,
  notifications: AutoTableFillNotificationPort = toastNotificationPort,
  diagnostics: AutoTableFillDiagnosticPort = consoleDiagnosticPort,
): void {
  const detail = error instanceof Error ? error.message : String(error);
  diagnostics.error("[auto-table-fill] failed:", error);
  notifications.error(title, detail);
}

/**
 * Watches the chat store for completed message exchanges and triggers
 * background auto table-fill when configured thresholds are met.
 *
 * Mount this hook in any component that renders during active chat
 * (e.g. the main chat page).
 */
export function useAutoTableFill(characterId: string | null) {
  const t = useTranslations("memory");
  const conversationId = useChatStore((s) => s.currentConversationId);
  const { config } = useAutoFillConfig(characterId);

  const messageCountRef = useRef(0);
  const lifecycleVersionRef = useRef(0);
  const runningLifecycleRef = useRef<number | null>(null);
  const pendingRef = useRef(false);

  const invalidateLifecycle = useCallback(() => {
    lifecycleVersionRef.current += 1;
    messageCountRef.current = 0;
    runningLifecycleRef.current = null;
    pendingRef.current = false;
  }, []);

  const triggerAutoFill = useCallback(async () => {
    if (!characterId || !config?.enabled) return;
    const lifecycleVersion = lifecycleVersionRef.current;

    // If already running, mark as pending so we retry after the current run
    if (runningLifecycleRef.current === lifecycleVersion) {
      pendingRef.current = true;
      return;
    }

    // Check frequency threshold (use minimum across global and per-table overrides)
    const enabledTables = Object.entries(config.table_configs ?? {})
      .filter(([, cfg]) => cfg.enabled !== false)
      .map(([key]) => key);

    const effectiveFrequency = Math.min(
      config.update_frequency ?? 1,
      ...enabledTables.map((key) => config.table_configs?.[key]?.update_frequency ?? config.update_frequency ?? 1)
    );
    if (messageCountRef.current < effectiveFrequency) return;

    // If no per-table configs set, pass nothing (server uses all tables)
    const tableNames = enabledTables.length > 0 ? enabledTables : undefined;

    const processedMessageCount = messageCountRef.current;
    runningLifecycleRef.current = lifecycleVersion;
    pendingRef.current = false;
    try {
      const payload: Record<string, unknown> = {
        character_id: characterId,
        context_depth: Math.max(
          config.context_depth ?? 3,
          ...enabledTables.map((key) => config.table_configs?.[key]?.context_depth ?? config.context_depth ?? 3)
        ),
      };
      if (conversationId) payload.conversation_id = conversationId;
      if (tableNames) payload.table_names = tableNames;
      if (config.scheme_id) payload.scheme_id = config.scheme_id;
      if (config.table_scheme_id) payload.table_scheme_id = config.table_scheme_id;

      const response = await api<FillResponse>("/v1/memory/table-fill/generate", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (lifecycleVersionRef.current !== lifecycleVersion) return;

      notifyAutoTableFillGenerationWarning(response, {
        title: t("tableFillGenerationWarning"),
        detail: t("tableFillTokenUsageWarning"),
      });

      if (response.instructions?.length > 0 && config?.enabled) {
        const applyResult = await api<ApplyResult>("/v1/memory/table-fill/apply", {
          method: "POST",
          body: JSON.stringify({
            character_id: characterId,
            instructions: response.instructions,
          }),
        });

        if (lifecycleVersionRef.current !== lifecycleVersion) return;

        const issues = collectAutoTableFillApplyIssues(applyResult);
        notifyAutoTableFillApplyIssues(issues, {
          error: t("autoTableFillPartialError"),
          warning: t("autoTableFillWarning"),
        });

        if (hasSuccessfulTableFillMutation(applyResult)) {
          incrementMemoryVersion("auto_filled");
        }
      }

      messageCountRef.current = Math.max(
        0,
        messageCountRef.current - processedMessageCount,
      );
    } catch (err) {
      if (lifecycleVersionRef.current !== lifecycleVersion) return;
      notifyAutoTableFillFailure(err, t("autoTableFillFailed"));
    } finally {
      if (
        lifecycleVersionRef.current !== lifecycleVersion ||
        runningLifecycleRef.current !== lifecycleVersion
      ) {
        return;
      }
      runningLifecycleRef.current = null;
      // If a trigger was queued while we were running, retry now
      if (pendingRef.current) {
        pendingRef.current = false;
        void triggerAutoFill();
      }
    }
  }, [characterId, conversationId, config, t]);

  // assistant-ui owns the run lifecycle and emits one completion event per exchange.
  useEffect(() => {
    const handleRunComplete = (event: Event) => {
      const completedConversationId = (event as CustomEvent<{ conversationId?: string }>).detail
        ?.conversationId;
      if (!conversationId || completedConversationId !== conversationId) return;
      messageCountRef.current += 1;
      void triggerAutoFill();
    };
    window.addEventListener("blackbox:chat-run-complete", handleRunComplete);
    return () => window.removeEventListener("blackbox:chat-run-complete", handleRunComplete);
  }, [conversationId, triggerAutoFill]);

  // Reset counters when character changes
  useEffect(() => {
    invalidateLifecycle();
    return invalidateLifecycle;
  }, [characterId, invalidateLifecycle]);

  useEffect(
    () => registerSessionReset(invalidateLifecycle),
    [invalidateLifecycle],
  );
}
