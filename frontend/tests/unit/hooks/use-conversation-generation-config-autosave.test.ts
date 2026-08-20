import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { NormalizedModelPreset } from "@/hooks/use-model-presets";
import type { GenerationConfig } from "@/hooks/use-providers";
import { useConversationGenerationConfigAutosave } from "@/hooks/use-conversation-generation-config-autosave";

const preset: NormalizedModelPreset = {
  id: "preset-1",
  name: "Configurable",
  provider: "openai",
  base_url: null,
  key_hint: null,
  model_name: "gpt-configurable",
  context_window: 128_000,
  max_output_tokens: 16_000,
  capabilities: {
    temperature: true,
    top_p: true,
    reasoning: true,
    thinking: true,
    reasoning_efforts: ["low", "high"],
  },
  reasoning_efforts: ["low", "high"],
  is_enabled: true,
  catalog_available: true,
  preset_type: "text",
  input_price_per_million: 1,
  cache_write_input_price_per_million: 0,
  cache_read_input_price_per_million: 0,
  output_price_per_million: 2,
  is_valid: true,
  created_at: "2026-08-20T00:00:00Z",
  updated_at: "2026-08-20T00:00:00Z",
};

function config(temperature: number): GenerationConfig {
  return {
    temperature,
    top_p: null,
    max_tokens: 8_000,
    reasoning_effort: null,
    thinking_mode: "auto",
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}

describe("useConversationGenerationConfigAutosave", () => {
  it("keeps one request in flight and submits only the latest pending snapshot", async () => {
    const first = deferred<unknown>();
    const updateConversation = vi.fn()
      .mockReturnValueOnce(first.promise)
      .mockResolvedValueOnce({});
    const { result } = renderHook(() => useConversationGenerationConfigAutosave({
      conversationId: "conversation-1",
      preset,
      updateConversation,
    }));

    act(() => {
      result.current.save(config(0.2));
      result.current.save(config(0.4));
      result.current.save(config(0.8));
    });

    expect(updateConversation).toHaveBeenCalledTimes(1);
    expect(updateConversation).toHaveBeenNthCalledWith(1, "conversation-1", {
      generation_config: config(0.2),
    });

    first.resolve({});
    await waitFor(() => expect(updateConversation).toHaveBeenCalledTimes(2));
    expect(updateConversation).toHaveBeenNthCalledWith(2, "conversation-1", {
      generation_config: config(0.8),
    });
    await waitFor(() => expect(result.current.status).toBe("saved"));
  });

  it("retains the latest draft after failure and retries that snapshot", async () => {
    const first = deferred<unknown>();
    const updateConversation = vi.fn()
      .mockReturnValueOnce(first.promise)
      .mockResolvedValueOnce({});
    const { result } = renderHook(() => useConversationGenerationConfigAutosave({
      conversationId: "conversation-1",
      preset,
      updateConversation,
    }));

    act(() => {
      result.current.save(config(0.2));
      result.current.save(config(0.9));
    });
    first.reject(new Error("Failed to update conversation"));

    await waitFor(() => expect(result.current.status).toBe("error"));
    expect(result.current.error).toBe("Failed to update conversation");

    act(() => result.current.retry());
    await waitFor(() => expect(updateConversation).toHaveBeenCalledTimes(2));
    expect(updateConversation).toHaveBeenNthCalledWith(2, "conversation-1", {
      generation_config: config(0.9),
    });
    await waitFor(() => expect(result.current.status).toBe("saved"));
  });

  it("attributes queued work to the new conversation when the id changes in flight", async () => {
    const first = deferred<unknown>();
    const updateConversation = vi.fn()
      .mockReturnValueOnce(first.promise)
      .mockResolvedValueOnce({});
    const { result, rerender } = renderHook(
      ({ conversationId }) => useConversationGenerationConfigAutosave({
        conversationId,
        preset,
        updateConversation,
      }),
      { initialProps: { conversationId: "conversation-1" } },
    );

    act(() => result.current.save(config(0.2)));
    rerender({ conversationId: "conversation-2" });
    act(() => result.current.save(config(0.7)));

    first.resolve({});
    await waitFor(() => expect(updateConversation).toHaveBeenCalledTimes(2));
    expect(updateConversation).toHaveBeenNthCalledWith(2, "conversation-2", {
      generation_config: config(0.7),
    });
    await waitFor(() => expect(result.current.status).toBe("saved"));
  });
});
