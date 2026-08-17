import { describe, expect, it } from "vitest";

import {
  buildRunCreatePayload,
  createServerMessageIdResolver,
} from "@/lib/assistant-ui/runtime";

const textMessage = (id: string, role: "user" | "assistant", text: string) => ({
  id,
  role,
  content: [{ type: "text" as const, text }],
});

describe("buildRunCreatePayload", () => {
  it("maps the assistant-ui user parent to the previous branch message", () => {
    const payload = buildRunCreatePayload(
      [
        textMessage("assistant-previous", "assistant", "Earlier reply"),
        textMessage("user-current", "user", "Continue"),
      ],
      "user-current",
      "assistant-current",
      (messageId) => messageId,
    );

    expect(payload).toEqual({
      parent_id: "assistant-previous",
      user_message_id: "user-current",
      assistant_message_id: "assistant-current",
      parts: [{ type: "text", text: "Continue" }],
      memory_enabled: true,
    });
  });

  it("uses a null parent for the first user message", () => {
    expect(
      buildRunCreatePayload(
        [textMessage("user-first", "user", "Hello")],
        "user-first",
        "assistant-first",
        (messageId) => messageId,
      ).parent_id,
    ).toBeNull();
  });

  it("rejects a run parent that is not the target user message", () => {
    expect(() =>
      buildRunCreatePayload(
        [textMessage("assistant-previous", "assistant", "Earlier reply")],
        "assistant-previous",
        "assistant-current",
        (messageId) => messageId,
      ),
    ).toThrow("run parent must be a user message");
  });

  it("maps assistant-ui local ids to stable UUIDs without rewriting server ids", () => {
    const generated = [
      "11111111-1111-4111-8111-111111111111",
      "22222222-2222-4222-8222-222222222222",
    ];
    const resolve = createServerMessageIdResolver(
      "conversation-1",
      () => generated.shift()!,
    );
    const serverId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";

    expect(resolve("local-user")).toBe("11111111-1111-4111-8111-111111111111");
    expect(resolve("local-user")).toBe("11111111-1111-4111-8111-111111111111");
    expect(resolve("local-assistant")).toBe(
      "22222222-2222-4222-8222-222222222222",
    );
    expect(resolve(serverId)).toBe(serverId);
  });
});
