import { beforeEach, describe, expect, it } from "vitest";

import {
  ingestAssistantDataPart,
  useChatStore,
} from "@/stores/chat-store";

describe("chat presentation data", () => {
  beforeEach(() => {
    useChatStore.setState({
      currentConversationId: "conversation-1",
      lastContextUsage: null,
    });
  });

  it("stores the real prompt context breakdown for the active conversation", () => {
    ingestAssistantDataPart(
      "prompt-inspect",
      {
        context_usage: {
          system_tokens: 1200,
          tools_tokens: 0,
          messages_tokens: 3400,
          total_prompt_tokens: 4600,
          estimation_mode: "rust_prompt_whitespace_estimate",
        },
      },
      "conversation-1",
    );

    expect(useChatStore.getState().lastContextUsage).toEqual({
      system_tokens: 1200,
      tools_tokens: 0,
      messages_tokens: 3400,
      total_prompt_tokens: 4600,
      estimation_mode: "rust_prompt_whitespace_estimate",
    });
  });

  it("ignores a delayed context update from another conversation", () => {
    ingestAssistantDataPart(
      "prompt-inspect",
      {
        context_usage: {
          system_tokens: 1,
          tools_tokens: 2,
          messages_tokens: 3,
          total_prompt_tokens: 6,
          estimation_mode: "test",
        },
      },
      "conversation-2",
    );

    expect(useChatStore.getState().lastContextUsage).toBeNull();
  });
});
