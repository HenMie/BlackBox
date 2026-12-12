import { describe, expect, it, vi } from "vitest";

import enMessages from "../../messages/en.json";
import zhMessages from "../../messages/zh-CN.json";
import {
  formatAuditActionLabel,
  formatAuditDetail,
  formatTaskTypeLabel,
} from "@/lib/admin-audit-log";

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

  it("localizes model_preset.decrypt action label and detail in en and zh-CN", () => {
    expect(
      formatAuditActionLabel("model_preset.decrypt", enMessages.admin.logTable.actions),
    ).toBe("Model Preset Key Revealed");
    expect(
      formatAuditActionLabel("model_preset.decrypt", zhMessages.admin.logTable.actions),
    ).toBe("查看模型方案密钥");

    expect(
      formatAuditDetail(
        {
          id: "log-decrypt-1",
          admin_id: "550e8400-e29b-41d4-a716-446655440000",
          action: "model_preset.decrypt",
          target_type: "model_preset",
          target_id: "preset-1",
          detail: { provider: "openai" },
          ip_address: "127.0.0.1",
          created_at: "2026-03-18T01:02:03Z",
        },
        {
          labels: {
            targetModelPreset: "Model Preset",
            targetModelTaskDefault: "Task Default",
            targetUser: "User",
            targetGeneric: "Target",
            role: "Role",
            status: "Status",
            name: "Name",
            provider: "Provider",
            baseUrl: "Base URL",
            model: "Model",
            type: "Type",
            apiKey: "API Key",
            taskType: "Task",
            publicRegistration: "Public Registration",
            updated: "Updated",
            unknown: "-",
          },
        },
      ),
    ).toBe("Provider: openai");
  });
});
