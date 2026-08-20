import { describe, expect, it } from "vitest";

import {
  BLACKBOX_MESSAGE_FORMAT_VERSION,
  isBlackBoxDataPart,
  isBlackBoxMessageStatus,
  reasoningFromParts,
  textFromParts,
  type BlackBoxMessagePart,
  type BlackBoxStoredMessage,
} from "@/lib/assistant-ui/protocol";

describe("assistant-ui protocol", () => {
  it("narrows persisted assistant data parts", () => {
    const part: BlackBoxMessagePart = {
      type: "data-prompt-inspect",
      data: { total_token_estimate: 10 },
    };

    expect(isBlackBoxDataPart(part)).toBe(true);
    if (isBlackBoxDataPart(part)) {
      expect(part.data).toEqual({ total_token_estimate: 10 });
    }
  });

  it("keeps text and reasoning as separate ordered parts", () => {
    const parts: readonly BlackBoxMessagePart[] = [
      { type: "reasoning", text: "first" },
      { type: "text", text: "hello" },
      { type: "data-memory-recall", data: { status: "completed" } },
      { type: "text", text: " world" },
    ];

    expect(textFromParts(parts)).toBe("hello world");
    expect(reasoningFromParts(parts)).toBe("first");
  });

  it("recognizes only explicit persisted statuses", () => {
    expect(isBlackBoxMessageStatus("complete")).toBe(true);
    expect(isBlackBoxMessageStatus("cancelled")).toBe(true);
    expect(isBlackBoxMessageStatus("pending")).toBe(false);
    expect(isBlackBoxMessageStatus(null)).toBe(false);
  });

  it("requires the canonical format version on stored messages", () => {
    const message: BlackBoxStoredMessage = {
      id: "message-id",
      conversation_id: "conversation-id",
      parent_id: null,
      role: "user",
      parts: [{ type: "text", text: "hello" }],
      metadata: {},
      status: "complete",
      format_version: BLACKBOX_MESSAGE_FORMAT_VERSION,
      created_at: "2026-08-16T00:00:00Z",
      updated_at: "2026-08-16T00:00:00Z",
    };

    expect(message.format_version).toBe(1);
  });
});
