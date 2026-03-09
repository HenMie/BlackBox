import { describe, expect, it } from "vitest";
import en from "../../messages/en.json";
import zhCN from "../../messages/zh-CN.json";

describe("model preset translations", () => {
  it.each([
    ["en admin", en.admin.modelPresets.priceSummary],
    ["en settings", en.modelPresets.priceSummary],
    ["zh admin", zhCN.admin.modelPresets.priceSummary],
    ["zh settings", zhCN.modelPresets.priceSummary],
  ])("uses ICU placeholders for %s", (_, message) => {
    expect(message).toContain("{input}");
    expect(message).toContain("{cached}");
    expect(message).toContain("{output}");
    expect(message).not.toContain("${input}");
    expect(message).not.toContain("${cached}");
    expect(message).not.toContain("${output}");
  });
});
