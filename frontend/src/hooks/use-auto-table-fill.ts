"use client";

import { useEffect, useRef, useCallback } from "react";
import { useChatStore } from "@/stores/chat-store";
import { incrementMemoryVersion } from "@/stores/chat-store";
import { useAutoFillConfig } from "@/hooks/use-auto-fill-config";
import { api } from "@/lib/api";

/**
 * Watches the chat store for completed message exchanges and triggers
 * background auto table-fill when configured thresholds are met.
 *
 * Mount this hook in any component that renders during active chat
 * (e.g. the main chat page).
 */
export function useAutoTableFill(characterId: string | null) {
  const sending = useChatStore((s) => s.sending);
  const conversationId = useChatStore((s) => s.currentConversationId);
  const { config } = useAutoFillConfig(characterId);

  const messageCountRef = useRef(0);
  const runningRef = useRef(false);
  const pendingRef = useRef(false);
  const prevSendingRef = useRef(false);
  const abortedCharRef = useRef<string | null>(null);

  const triggerAutoFill = useCallback(async () => {
    if (!characterId || !config?.enabled) return;

    // If already running, mark as pending so we retry after the current run
    if (runningRef.current) {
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

    const currentChar = characterId;
    runningRef.current = true;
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

      const response = await api<{
        instructions: Array<{
          op: string;
          table: string;
          record_id?: string;
          data?: Record<string, unknown>;
        }>;
      }>("/v1/memory/table-fill/generate", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      // Abort if character changed during the request
      if (abortedCharRef.current === currentChar) return;

      if (response.instructions?.length > 0 && config?.enabled) {
        await api("/v1/memory/table-fill/apply", {
          method: "POST",
          body: JSON.stringify({
            character_id: characterId,
            instructions: response.instructions,
          }),
        });

        // Notify memory-displaying components (e.g. MemoryHUD) to refresh
        incrementMemoryVersion("auto_filled");
      }

      // Only update counters if still on the same character
      if (abortedCharRef.current !== currentChar) {
        messageCountRef.current = 0;
      }
    } catch (err) {
      if (process.env.NODE_ENV === "development") {
        console.warn("[auto-table-fill] failed:", err);
      }
    } finally {
      runningRef.current = false;
      // If a trigger was queued while we were running, retry now
      if (pendingRef.current) {
        pendingRef.current = false;
        triggerAutoFill();
      }
    }
  }, [characterId, conversationId, config]);

  // Watch for sending transitions: true -> false means a message exchange completed
  useEffect(() => {
    const wasSending = prevSendingRef.current;
    prevSendingRef.current = sending;

    if (wasSending && !sending) {
      messageCountRef.current += 1;
      triggerAutoFill();
    }
  }, [sending, triggerAutoFill]);

  // Reset counters when character changes
  useEffect(() => {
    abortedCharRef.current = characterId;
    messageCountRef.current = 0;
    runningRef.current = false;
    pendingRef.current = false;
    // Clear abort marker after a tick so new requests for this character proceed
    const id = setTimeout(() => {
      abortedCharRef.current = null;
    }, 0);
    return () => clearTimeout(id);
  }, [characterId]);
}
