import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { submitSocialGeneration } from "@/lib/social-tasks";
import { advanceSessionEpoch } from "@/lib/session-reset";

vi.mock("@/lib/api", () => ({ api: vi.fn() }));

describe("persistent social generation", () => {
  beforeEach(() => { vi.mocked(api).mockReset(); vi.useFakeTimers(); });
  afterEach(() => vi.useRealTimers());

  it("waits for the existing task and submits exactly once", async () => {
    vi.mocked(api).mockResolvedValueOnce({ id: "task", status: "queued" })
      .mockResolvedValueOnce({ id: "task", status: "running" })
      .mockResolvedValueOnce({ id: "task", status: "completed", result_id: "entry" });
    const result = submitSocialGeneration("diary", { character_id: "character", target_date: "2026-09-07" }, "stable-key");
    await vi.advanceTimersByTimeAsync(2000);
    expect((await result).result_id).toBe("entry");
    expect(vi.mocked(api).mock.calls.filter(([, init]) => init?.method === "POST")).toHaveLength(1);
    expect(api).toHaveBeenCalledWith("/v1/social/tasks/task");
  });

  it("does not present an uncertain task as success", async () => {
    vi.mocked(api).mockResolvedValueOnce({ id: "task", status: "uncertain", error_message: "Result needs reconciliation" });
    await expect(submitSocialGeneration("moment", { character_id: "character" }, "key")).rejects.toThrow("reconciliation");
    expect(api).toHaveBeenCalledTimes(1);
  });

  it("stops polling when the account changes", async () => {
    vi.mocked(api).mockResolvedValueOnce({ id: "task", status: "running" });
    const pending = submitSocialGeneration("moment", { character_id: "character" }, "key");
    const rejected = expect(pending).rejects.toThrow("session changed");
    await vi.advanceTimersByTimeAsync(0);
    advanceSessionEpoch();
    await vi.advanceTimersByTimeAsync(1000);
    await rejected;
    expect(api).toHaveBeenCalledTimes(1);
  });
});
