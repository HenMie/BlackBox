import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import { useWritebackStatus } from "@/hooks/use-writeback-status";

const { apiMock } = vi.hoisted(() => ({
  apiMock: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  api: apiMock,
}));

async function advance(ms: number) {
  await act(async () => {
    vi.advanceTimersByTime(ms);
    await Promise.resolve();
  });
}

describe("useWritebackStatus", () => {
  beforeEach(() => {
    apiMock.mockReset();
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("polls the normalized writeback endpoint and stops when done", async () => {
    apiMock
      .mockResolvedValueOnce({ step: "embedding", status: "running", detail: {} })
      .mockResolvedValueOnce({ step: "done", status: "completed", detail: {} });

    const { result } = renderHook(() =>
      useWritebackStatus({ messageId: "msg-1", enabled: true }),
    );

    await advance(2000);

    expect(apiMock).toHaveBeenCalledWith("/v1/memory/writeback-status/msg-1");
    expect(result.current.currentStep?.step).toBe("embedding");
    expect(result.current.isDone).toBe(false);

    await advance(2000);

    expect(result.current.isDone).toBe(true);
  });

  it("resets state when messageId changes", async () => {
    apiMock.mockResolvedValue({ step: "chunking", status: "running", detail: {} });

    const { result, rerender } = renderHook(
      ({ messageId, enabled }: { messageId: string | null; enabled: boolean }) =>
        useWritebackStatus({ messageId, enabled }),
      {
        initialProps: { messageId: "msg-1", enabled: true },
      },
    );

    await advance(2000);

    expect(result.current.pollCount).toBe(1);
    expect(result.current.currentStep?.step).toBe("chunking");

    rerender({ messageId: "msg-2", enabled: true });

    expect(result.current.pollCount).toBe(0);
    expect(result.current.currentStep).toBeNull();
    expect(result.current.isDone).toBe(false);

    await advance(2000);

    expect(apiMock).toHaveBeenLastCalledWith("/v1/memory/writeback-status/msg-2");
  });

  it("uses 2s interval for first 10 polls, then backs off to 5s", async () => {
    apiMock.mockRejectedValue(new Error("not ready"));

    const { result } = renderHook(() =>
      useWritebackStatus({ messageId: "msg-backoff", enabled: true }),
    );

    for (let i = 0; i < 10; i += 1) {
      await advance(2000);
    }

    expect(result.current.pollCount).toBe(10);
    expect(apiMock).toHaveBeenCalledTimes(10);

    await advance(2000);
    expect(apiMock).toHaveBeenCalledTimes(10);

    await advance(3000);
    expect(apiMock).toHaveBeenCalledTimes(11);
  });

  it("stops after 30 polls and reports timeout", async () => {
    apiMock.mockRejectedValue(new Error("still pending"));

    const { result } = renderHook(() =>
      useWritebackStatus({ messageId: "msg-timeout", enabled: true }),
    );

    for (let i = 0; i < 30; i += 1) {
      await advance(i < 10 ? 2000 : 5000);
    }

    expect(result.current.pollCount).toBe(30);
    expect(result.current.isTimeout).toBe(true);
    expect(apiMock).toHaveBeenCalledTimes(30);

    await advance(5000);
    expect(apiMock).toHaveBeenCalledTimes(30);
  });
});
