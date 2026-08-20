import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Conversation } from "@/stores/chat-store";

const mocks = vi.hoisted(() => ({
  updateConversation: vi.fn(),
  lastContextUsage: {
    system_tokens: 1_200,
    tools_tokens: 0,
    messages_tokens: 3_400,
    total_prompt_tokens: 4_600,
    estimation_mode: "rust_prompt_whitespace_estimate",
  },
  presets: [
    {
      id: "preset-reasoning",
      name: "Reasoning Model",
      provider: "openai",
      base_url: null,
      key_hint: null,
      model_name: "gpt-reasoning",
      context_window: 200_000,
      max_output_tokens: 128_000,
      capabilities: {
        temperature: false,
        top_p: false,
        reasoning: true,
        thinking: false,
        reasoning_efforts: ["low", "medium", "high"],
      },
      reasoning_efforts: ["low", "medium", "high"],
      is_enabled: true,
      catalog_available: true,
      preset_type: "text",
      input_price_per_million: 0,
      cache_write_input_price_per_million: 0,
      cache_read_input_price_per_million: 0,
      output_price_per_million: 0,
      is_valid: true,
      created_at: "2026-08-19T00:00:00Z",
      updated_at: "2026-08-19T00:00:00Z",
    },
    {
      id: "preset-fast",
      name: "Fast Model",
      provider: "openai",
      base_url: null,
      key_hint: null,
      model_name: "gpt-fast",
      context_window: 128_000,
      max_output_tokens: 32_000,
      capabilities: {
        temperature: true,
        top_p: true,
        reasoning: false,
        thinking: false,
      },
      reasoning_efforts: [],
      is_enabled: true,
      catalog_available: true,
      preset_type: "text",
      input_price_per_million: 0,
      cache_write_input_price_per_million: 0,
      cache_read_input_price_per_million: 0,
      output_price_per_million: 0,
      is_valid: true,
      created_at: "2026-08-19T00:00:00Z",
      updated_at: "2026-08-19T00:00:00Z",
    },
  ],
}));

vi.mock("@/components/assistant-ui/thread", () => ({
  Thread: ({
    components,
  }: {
    components: {
      ComposerTools?: () => React.ReactNode;
      ComposerModelControl?: () => React.ReactNode;
      ComposerContextControl?: () => React.ReactNode;
    };
  }) => (
    <div>
      {components.ComposerModelControl?.()}
      {components.ComposerContextControl?.()}
      {components.ComposerTools?.()}
    </div>
  ),
}));

vi.mock("@/lib/assistant-ui/runtime", () => ({
  BlackBoxAssistantRuntimeProvider: ({ children }: { children: React.ReactNode }) => children,
}));

vi.mock("@/hooks/use-model-presets", () => ({
  useModelPresets: () => ({ presets: mocks.presets, loading: false, error: null }),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (
    selector: (state: {
      updateConversation: typeof mocks.updateConversation;
      lastContextUsage: typeof mocks.lastContextUsage;
    }) => unknown,
  ) => selector({
    updateConversation: mocks.updateConversation,
    lastContextUsage: mocks.lastContextUsage,
  }),
}));

import { AssistantChatSurface } from "@/components/chat/assistant-chat-surface";

const conversation: Conversation = {
  id: "conversation-1",
  character_id: "character-1",
  title: "Legacy generation settings",
  status: "active",
  last_message_content: null,
  message_count: 0,
  user_profile_id: "profile-1",
  user_profile_name: "Profile",
  model_preset_id: "preset-reasoning",
  preset_name: "Reasoning Model",
  provider: "openai",
  model: "gpt-reasoning",
  generation_config: {
    temperature: 0.85,
    top_p: 0.95,
    max_tokens: 65_535,
    reasoning_effort: "medium",
    thinking_mode: "enabled",
  },
  model_configuration_invalidated_at: null,
  model_available: true,
  created_at: "2026-08-19T00:00:00Z",
  updated_at: "2026-08-19T00:00:00Z",
};

describe("AssistantChatSurface model settings", () => {
  beforeEach(() => {
    mocks.updateConversation.mockReset().mockResolvedValue(conversation);
  });

  it("clears legacy overrides that the selected model no longer supports", async () => {
    const user = userEvent.setup();
    render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={conversation}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "configureModel" }));

    const temperature = screen.getByRole("spinbutton", { name: "temperature" });
    const topP = screen.getByRole("spinbutton", { name: "topP" });
    expect(temperature).toBeDisabled();
    expect(temperature).toHaveValue(null);
    expect(topP).toBeDisabled();
    expect(topP).toHaveValue(null);

    await user.click(screen.getByRole("button", { name: "applyModelSettings" }));

    await waitFor(() => expect(mocks.updateConversation).toHaveBeenCalledTimes(1));
    expect(mocks.updateConversation).toHaveBeenCalledWith(conversation.id, {
      model_preset_id: "preset-reasoning",
      generation_config: {
        temperature: null,
        top_p: null,
        max_tokens: 65_535,
        reasoning_effort: "medium",
        thinking_mode: "auto",
      },
    });
  });

  it("uses the Composer model picker and persists a model switch", async () => {
    const user = userEvent.setup();
    render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={conversation}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "selectModel" }));
    await user.click(screen.getByRole("option", { name: "Fast Model" }));

    await waitFor(() => expect(mocks.updateConversation).toHaveBeenCalledTimes(1));
    expect(mocks.updateConversation).toHaveBeenCalledWith(conversation.id, {
      model_preset_id: "preset-fast",
      generation_config: {
        temperature: null,
        top_p: null,
        max_tokens: 32_000,
        reasoning_effort: null,
        thinking_mode: "auto",
      },
    });
  });

  it("renders the Composer context component from the real context contract", () => {
    render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={conversation}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "contextUsage" })).toBeInTheDocument();
    expect(screen.getByText("4.6k / 200k")).toBeInTheDocument();
  });
});
