import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import { useWritebackStatus } from "@/hooks/use-writeback-status";

// --- mock subscribeSSE -------------------------------------------------------
let capturedOptions: {
  onEvent: (event: { event: string; data: Record<string, unknown> }) => void;
  onError: () => void;
  onClose: () => void;
} | null = null;

const abortMock = vi.fn();
const fakeController = { abort: abortMock } as unknown as AbortController;

const { subscribeSSEMock } = vi.hoisted(() => ({
  subscribeSSEMock: vi.fn(),
}));

vi.mock("@/lib/sse", () => ({
  subscribeSSE: subscribeSSEMock,
}));

// Helper: emit an SSE event through the captured handler
function emitEvent(step: string, status: string, detail: Record<string, unknown> = {}) {
  capturedOptions?.onEvent({
    event: "writeback_progress",
    data: { step, status, detail },
  });
}

describe("useWritebackStatus", () => {
  beforeEach(() => {
    capturedOptions = null;
    abortMock.mockReset();
    subscribeSSEMock.mockReset();
    subscribeSSEMock.mockImplementation(
      async (_path: string, opts: typeof capturedOptions) => {
        capturedOptions = opts;
        return fakeController;
      },
    );
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("subscribes to the SSE endpoint and processes events", async () => {
    const { result } = renderHook(() =>
      useWritebackStatus({ messageId: "msg-1", enabled: true }),
    );

    // Let the async subscribeSSE promise resolve
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(subscribeSSEMock).toHaveBeenCalledWith(
      "/v1/memory/writeback-progress/msg-1",
      expect.objectContaining({
        onEvent: expect.any(Function),
        onError: expect.any(Function),
        onClose: expect.any(Function),
      }),
    );

    // Emit first step
    await act(async () => {
      emitEvent("embedding", "running");
    });

    expect(result.current.steps).toHaveLength(1);
    expect(result.current.currentStep?.step).toBe("embedding");
    expect(result.current.isDone).toBe(false);

    // Emit second step
    await act(async () => {
      emitEvent("storing", "running");
    });

    expect(result.current.steps).toHaveLength(2);
    expect(result.current.currentStep?.step).toBe("storing");

    // Complete
    await act(async () => {
      emitEvent("done", "completed");
    });

    expect(result.current.isDone).toBe(true);
    expect(result.current.steps).toHaveLength(3);
  });

  it("deduplicates steps by step name", async () => {
    const { result } = renderHook(() =>
      useWritebackStatus({ messageId: "msg-2", enabled: true }),
    );

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    await act(async () => {
      emitEvent("embedding", "running");
    });

    expect(result.current.steps).toHaveLength(1);
    expect(result.current.steps[0].status).toBe("running");

    // Same step name, updated status -> should replace, not append
    await act(async () => {
      emitEvent("embedding", "completed");
    });

    expect(result.current.steps).toHaveLength(1);
    expect(result.current.steps[0].status).toBe("completed");
  });

  it("resets state when messageId changes", async () => {
    const { result, rerender } = renderHook(
      ({ messageId, enabled }: { messageId: string | null; enabled: boolean }) =>
        useWritebackStatus({ messageId, enabled }),
      { initialProps: { messageId: "msg-1", enabled: true } },
    );

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    await act(async () => {
      emitEvent("chunking", "running");
    });

    expect(result.current.steps).toHaveLength(1);

    // Change messageId → state resets
    rerender({ messageId: "msg-2", enabled: true });

    expect(result.current.steps).toHaveLength(0);
    expect(result.current.currentStep).toBeNull();
    expect(result.current.isDone).toBe(false);
    expect(result.current.hasError).toBe(false);
  });

  it("sets hasError on error status", async () => {
    const { result } = renderHook(() =>
      useWritebackStatus({ messageId: "msg-err", enabled: true }),
    );

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    await act(async () => {
      emitEvent("embedding", "error");
    });

    expect(result.current.hasError).toBe(true);
  });

  it("sets hasError when SSE connection fails", async () => {
    const { result } = renderHook(() =>
      useWritebackStatus({ messageId: "msg-fail", enabled: true }),
    );

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    await act(async () => {
      capturedOptions?.onError();
    });

    expect(result.current.hasError).toBe(true);
  });

  it("sets hasError when SSE subscription setup rejects", async () => {
    subscribeSSEMock.mockRejectedValueOnce(new Error("subscription setup failed"));

    const { result } = renderHook(() =>
      useWritebackStatus({ messageId: "msg-reject", enabled: true }),
    );

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.hasError).toBe(true);
    expect(result.current.steps).toHaveLength(0);
  });

  it("does not subscribe when disabled", async () => {
    renderHook(() =>
      useWritebackStatus({ messageId: "msg-disabled", enabled: false }),
    );

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(subscribeSSEMock).not.toHaveBeenCalled();
  });
});
