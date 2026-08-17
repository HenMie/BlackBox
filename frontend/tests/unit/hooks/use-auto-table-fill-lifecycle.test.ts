import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useAutoTableFill } from "@/hooks/use-auto-table-fill";
import { runSessionResets } from "@/lib/session-reset";
import { useChatStore } from "@/stores/chat-store";
import type { FillResponse } from "@/hooks/use-table-fill";

const apiMock = vi.hoisted(() => vi.fn());
const configByCharacter = vi.hoisted(() => new Map<string, Record<string, unknown>>());
const toastErrorMock = vi.hoisted(() => vi.fn());
const toastWarningMock = vi.hoisted(() => vi.fn());

vi.mock("@/lib/api", () => ({ api: apiMock }));
vi.mock("@/hooks/use-auto-fill-config", () => ({
  useAutoFillConfig: (characterId: string | null) => ({
    config: characterId ? configByCharacter.get(characterId) ?? null : null,
  }),
}));
vi.mock("sonner", () => ({
  toast: {
    error: toastErrorMock,
    warning: toastWarningMock,
  },
}));

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((promiseResolve) => {
    resolve = promiseResolve;
  });
  return { promise, resolve };
}

function enabledConfig() {
  return {
    enabled: true,
    context_depth: 3,
    update_frequency: 1,
    table_configs: {},
    scheme_id: null,
    table_scheme_id: null,
  };
}

function generationResponse(instructionCount = 1): FillResponse {
  return {
    instructions: Array.from({ length: instructionCount }, (_, index) => ({
      op: "insert" as const,
      table: "tasks",
      data: { title: `Task ${index + 1}` },
    })),
    token_usage_recorded: true,
    warnings: [],
  };
}

async function completeMessageExchange() {
  act(() => window.dispatchEvent(new CustomEvent("blackbox:chat-run-complete", {
    detail: { conversationId: useChatStore.getState().currentConversationId },
  })));
  await Promise.resolve();
}

function generationCalls() {
  return apiMock.mock.calls.filter(
    ([path]) => path === "/v1/memory/table-fill/generate",
  );
}

function applyCalls() {
  return apiMock.mock.calls.filter(
    ([path]) => path === "/v1/memory/table-fill/apply",
  );
}

describe("useAutoTableFill lifecycle", () => {
  beforeEach(() => {
    runSessionResets();
    apiMock.mockReset();
    configByCharacter.clear();
    configByCharacter.set("char-a", enabledConfig());
    configByCharacter.set("char-b", enabledConfig());
    toastErrorMock.mockReset();
    toastWarningMock.mockReset();
    useChatStore.setState({
      currentConversationId: "conv-a",
    });
  });

  it("does not apply generation results after the character changes", async () => {
    const generation = createDeferred<FillResponse>();
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/memory/table-fill/generate") return generation.promise;
      if (path === "/v1/memory/table-fill/apply") {
        return Promise.resolve({ status: "ok", results: [], embedding_results: [] });
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    const { rerender } = renderHook(
      ({ characterId }) => useAutoTableFill(characterId),
      { initialProps: { characterId: "char-a" } },
    );

    await completeMessageExchange();
    await waitFor(() => expect(generationCalls()).toHaveLength(1));

    act(() => useChatStore.setState({ currentConversationId: "conv-b" }));
    rerender({ characterId: "char-b" });
    generation.resolve(generationResponse());

    await generation.promise;
    await Promise.resolve();
    expect(applyCalls()).toHaveLength(0);
    expect(toastErrorMock).not.toHaveBeenCalled();
    expect(toastWarningMock).not.toHaveBeenCalled();
  });

  it("keeps the current character lock and drains its queued exchange", async () => {
    const generationA = createDeferred<FillResponse>();
    const generationB = createDeferred<FillResponse>();
    apiMock.mockImplementation((path: string, options?: RequestInit) => {
      if (path !== "/v1/memory/table-fill/generate") {
        throw new Error(`Unexpected API call: ${path}`);
      }
      const characterId = JSON.parse(String(options?.body)).character_id;
      if (characterId === "char-a") return generationA.promise;
      if (generationCalls().length === 2) return generationB.promise;
      return Promise.resolve(generationResponse(0));
    });
    const { rerender } = renderHook(
      ({ characterId }) => useAutoTableFill(characterId),
      { initialProps: { characterId: "char-a" } },
    );

    await completeMessageExchange();
    await waitFor(() => expect(generationCalls()).toHaveLength(1));

    act(() => useChatStore.setState({ currentConversationId: "conv-b" }));
    rerender({ characterId: "char-b" });
    await completeMessageExchange();
    await waitFor(() => expect(generationCalls()).toHaveLength(2));

    generationA.resolve(generationResponse(0));
    await generationA.promise;
    await Promise.resolve();
    await completeMessageExchange();
    expect(generationCalls()).toHaveLength(2);

    generationB.resolve(generationResponse(0));
    await generationB.promise;
    await waitFor(() => expect(generationCalls()).toHaveLength(3));
  });

  it("invalidates an in-flight generation when the session resets", async () => {
    const generation = createDeferred<FillResponse>();
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/memory/table-fill/generate") return generation.promise;
      if (path === "/v1/memory/table-fill/apply") {
        return Promise.resolve({ status: "ok", results: [], embedding_results: [] });
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    renderHook(() => useAutoTableFill("char-a"));

    await completeMessageExchange();
    await waitFor(() => expect(generationCalls()).toHaveLength(1));

    act(() => runSessionResets());
    generation.resolve(generationResponse());

    await generation.promise;
    await Promise.resolve();
    expect(applyCalls()).toHaveLength(0);
    expect(toastErrorMock).not.toHaveBeenCalled();
    expect(toastWarningMock).not.toHaveBeenCalled();
  });

  it("does not publish auto-filled state when every mutation fails", async () => {
    const diagnostic = vi.spyOn(console, "error").mockImplementation(() => {});
    const initialVersion = useChatStore.getState().memoryVersion;
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/memory/table-fill/generate") {
        return Promise.resolve(generationResponse());
      }
      if (path === "/v1/memory/table-fill/apply") {
        return Promise.resolve({
          status: "partial_error",
          results: [{ index: 0, success: false, error: "row locked" }],
          embedding_results: [],
        });
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    renderHook(() => useAutoTableFill("char-a"));

    try {
      await completeMessageExchange();
      await waitFor(() => expect(toastErrorMock).toHaveBeenCalled());

      expect(useChatStore.getState().memoryVersion).toBe(initialVersion);
      expect(useChatStore.getState().memoryStatus.write).toBeUndefined();
    } finally {
      diagnostic.mockRestore();
    }
  });

  it("publishes auto-filled state after a mutation succeeds", async () => {
    const initialVersion = useChatStore.getState().memoryVersion;
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/memory/table-fill/generate") {
        return Promise.resolve(generationResponse());
      }
      if (path === "/v1/memory/table-fill/apply") {
        return Promise.resolve({
          status: "ok",
          results: [{ index: 0, success: true, record_id: "task-1" }],
          embedding_results: [],
        });
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    renderHook(() => useAutoTableFill("char-a"));

    await completeMessageExchange();
    await waitFor(() => {
      expect(useChatStore.getState().memoryVersion).toBe(initialVersion + 1);
    });
    expect(useChatStore.getState().memoryStatus.write?.status).toBe("auto_filled");
  });
});
