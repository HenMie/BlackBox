import { describe, expect, it, vi } from "vitest";

import enMessages from "../../messages/en.json";
import zhMessages from "../../messages/zh-CN.json";
import {
  formatAuditActionLabel,
  formatAuditDetail,
  formatAuditTarget,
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

  it("localizes user.update action label and formats username-only and combined user edits", () => {
    expect(
      formatAuditActionLabel("user.update", enMessages.admin.logTable.actions),
    ).toBe("User Updated");
    expect(
      formatAuditActionLabel("user.update", zhMessages.admin.logTable.actions),
    ).toBe("更新用户");

    const options = {
      labels: {
        targetModelPreset: "Model Preset",
        targetModelTaskDefault: "Task Default",
        targetUser: "User",
        targetGeneric: "Target",
        role: "Role",
        status: "Status",
        username: "Username",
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
      joiner: " · ",
      mapRole: (v: string) => (v === "admin" ? "Admin" : v === "user" ? "User" : v),
      mapStatus: (v: string) => (v === "disabled" ? "Disabled" : v === "active" ? "Active" : v),
    };

    const userUpdateLog = {
      id: "log-user-update-1",
      admin_id: "550e8400-e29b-41d4-a716-446655440000",
      action: "user.update",
      target_type: "user",
      target_id: "user-1",
      detail: {
        email: "alice@example.com",
        username: { from: "Alice", to: "Alice Chen" },
      },
      ip_address: "127.0.0.1",
      created_at: "2026-03-18T01:02:03Z",
    };

    expect(formatAuditTarget(userUpdateLog, options)).toBe("alice@example.com");
    expect(formatAuditDetail(userUpdateLog, options)).toBe(
      "Username: Alice -> Alice Chen",
    );

    expect(
      formatAuditDetail(
        {
          id: "log-user-combined-1",
          admin_id: "550e8400-e29b-41d4-a716-446655440000",
          action: "user.role_change",
          target_type: "user",
          target_id: "user-1",
          detail: {
            role: { from: "user", to: "admin" },
            username: { from: "Alice", to: "Admin Alice" },
          },
          ip_address: "127.0.0.1",
          created_at: "2026-03-18T01:02:03Z",
        },
        options,
      ),
    ).toBe("Role: User -> Admin · Username: Alice -> Admin Alice");
  });
});
