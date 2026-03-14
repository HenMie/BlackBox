import { describe, expect, it, vi } from "vitest";
import { formatChatTimestamp } from "@/lib/chat-timestamp-format";

describe("formatChatTimestamp", () => {
  it("formats time only", () => {
    expect(
      formatChatTimestamp({
        createdAt: "2026-03-15T09:41:00",
        locale: "en",
        format: "time_only",
        now: new Date("2026-03-15T10:00:00"),
      }),
    ).toBe("09:41");
  });

  it("formats time with date", () => {
    expect(
      formatChatTimestamp({
        createdAt: "2026-03-15T09:41:00",
        locale: "en",
        format: "time_with_date",
        now: new Date("2026-03-15T10:00:00"),
      }),
    ).toBe("09:41 26-03-15");
  });

  it("formats relative time", () => {
    vi.setSystemTime(new Date("2026-03-15T10:00:00"));
    expect(
      formatChatTimestamp({
        createdAt: "2026-03-15T09:41:00",
        locale: "en",
        format: "relative",
        now: new Date("2026-03-15T10:00:00"),
      }),
    ).toContain("19");
    vi.useRealTimers();
  });
});
