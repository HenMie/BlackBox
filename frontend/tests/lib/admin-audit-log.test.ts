import { describe, expect, it, vi } from "vitest";

import { formatTaskTypeLabel } from "@/lib/admin-audit-log";

describe("admin audit task type labels", () => {
  it("translates current task types and preserves unknown values", () => {
    const translate = vi.fn((key: string) => {
      if (key !== "main_chat") {
        throw new Error(`MISSING_MESSAGE: settings.taskTypes.${key}`);
      }
      return "Main Chat";
    });

    expect(formatTaskTypeLabel("main_chat", translate)).toBe("Main Chat");
    expect(formatTaskTypeLabel("unknown_task", translate)).toBe("unknown_task");
    expect(translate).toHaveBeenCalledTimes(1);
  });
});
