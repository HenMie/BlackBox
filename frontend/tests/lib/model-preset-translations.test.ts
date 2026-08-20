import { describe, expect, it } from "vitest";
import en from "../../messages/en.json";
import zhCN from "../../messages/zh-CN.json";

describe("model preset translations", () => {
  it.each([
    ["en admin", en.admin.modelPresets],
    ["en settings", en.modelPresets],
    ["zh admin", zhCN.admin.modelPresets],
    ["zh settings", zhCN.modelPresets],
  ])("defines shared pricing labels for %s", (_, messages) => {
    expect(messages.inputPrice).toBeTruthy();
    expect(messages.cacheWriteInputPrice).toBeTruthy();
    expect(messages.cacheReadInputPrice).toBeTruthy();
    expect(messages.outputPrice).toBeTruthy();
    expect(messages.pricingTitle).toBeTruthy();
  });

  it("explains the task-default impact of deleting an admin preset", () => {
    expect(en.admin.modelPresets.deleteConfirmWithDefaults).toContain("task defaults");
    expect(zhCN.admin.modelPresets.deleteConfirmWithDefaults).toContain("任务默认模型");
  });
});
