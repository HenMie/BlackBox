import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Conversation } from "@/stores/chat-store";

const mocks = vi.hoisted(() => ({
  updateConversation: vi.fn(),
  catalogMode: "ready" as "ready" | "loading" | "empty" | "error",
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
    {
      id: "preset-thinking",
      name: "Thinking Model",
      provider: "claude",
      base_url: null,
      key_hint: null,
      model_name: "claude-thinking",
      context_window: 200_000,
      max_output_tokens: 64_000,
      capabilities: {
        temperature: false,
        top_p: false,
        reasoning: false,
        thinking: true,
      },
      reasoning_efforts: [],
      is_enabled: true,
      catalog_available: true,
      preset_type: "text",
      input_price_per_million: 3,
      cache_write_input_price_per_million: 0,
      cache_read_input_price_per_million: 0,
      output_price_per_million: 15,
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

vi.mock("@/hooks/use-model-presets", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/hooks/use-model-presets")>();
  return {
    ...actual,
    useModelPresets: () => ({
      presets: mocks.catalogMode === "empty" ? [] : mocks.presets,
      loading: mocks.catalogMode === "loading",
      error: mocks.catalogMode === "error" ? "Catalog unavailable" : null,
    }),
  };
});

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
    mocks.catalogMode = "ready";
    mocks.updateConversation.mockReset().mockResolvedValue(conversation);
  });

  it("hides unsupported settings and keeps the exact max-output control", async () => {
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

    expect(screen.queryByRole("spinbutton", { name: "temperature" })).not.toBeInTheDocument();
    expect(screen.queryByRole("spinbutton", { name: "topP" })).not.toBeInTheDocument();
    expect(screen.getByRole("spinbutton", { name: "maxTokens" })).toHaveValue(65_535);
    expect(screen.queryByText("applyModelSettings")).not.toBeInTheDocument();
    expect(mocks.updateConversation).not.toHaveBeenCalled();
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

    await user.click(screen.getByRole("combobox", { name: "selectModel" }));
    expect(screen.getByRole("combobox", { name: "modelSearchPlaceholder" })).toBeInTheDocument();
    expect(screen.queryByRole("radiogroup", { name: "reasoningEffort" })).not.toBeInTheDocument();
    expect(screen.getByText("gpt-fast")).toBeInTheDocument();
    expect(screen.getByText("128K contextWindowShort")).toBeInTheDocument();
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

  it("keeps the picker open and exposes the concrete model selection failure", async () => {
    const user = userEvent.setup();
    mocks.updateConversation.mockRejectedValueOnce(new Error("Model Preset not found"));
    render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={conversation}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    const trigger = screen.getByRole("combobox", { name: "selectModel" });
    await user.click(trigger);
    await user.click(screen.getByRole("option", { name: "Fast Model" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Model Preset not found");
    expect(trigger).toHaveAttribute("aria-expanded", "true");
  });

  it.each([
    ["loading", "modelCatalogLoading"],
    ["empty", "modelCatalogEmpty"],
    ["error", "Catalog unavailable"],
  ] as const)("renders the %s model catalog state", async (mode, message) => {
    const user = userEvent.setup();
    mocks.catalogMode = mode;
    render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={conversation}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("combobox", { name: "selectModel" }));
    expect(screen.getByText(message)).toBeInTheDocument();
  });

  it("filters detailed models by provider and model identifier", async () => {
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

    await user.click(screen.getByRole("combobox", { name: "selectModel" }));
    const search = screen.getByRole("combobox", { name: "modelSearchPlaceholder" });
    await user.type(search, "gpt-fast");

    expect(screen.getByRole("option", { name: "Fast Model" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Reasoning Model" })).not.toBeInTheDocument();

    await user.clear(search);
    await user.type(search, "missing-provider");
    expect(screen.getByText("modelSearchEmpty")).toBeInTheDocument();
  });

  it("maps the reasoning Auto option to null and saves immediately", async () => {
    const user = userEvent.setup();
    const { rerender } = render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={conversation}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "configureModel" }));
    expect(screen.getByRole("radiogroup", { name: "reasoningEffort" })).toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: "modelAuto" }));

    await waitFor(() => expect(mocks.updateConversation).toHaveBeenCalledTimes(1));
    expect(mocks.updateConversation).toHaveBeenCalledWith(conversation.id, {
      generation_config: {
        temperature: null,
        top_p: null,
        max_tokens: 65_535,
        reasoning_effort: null,
        thinking_mode: "auto",
      },
    });

    rerender(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={{
          ...conversation,
          generation_config: {
            ...conversation.generation_config,
            reasoning_effort: null,
          },
        }}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "configureModel" })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("radio", { name: "modelAuto" })).toBeChecked();
  });

  it("debounces numeric generation settings and reports the saved state", async () => {
    const user = userEvent.setup();
    render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={{
          ...conversation,
          model_preset_id: "preset-fast",
          preset_name: "Fast Model",
          model: "gpt-fast",
          generation_config: {
            temperature: null,
            top_p: null,
            max_tokens: 32_000,
            reasoning_effort: null,
            thinking_mode: "auto",
          },
        }}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "configureModel" }));
    const temperature = screen.getByRole("spinbutton", { name: "temperature" });
    expect(screen.getByRole("spinbutton", { name: "maxTokens" })).toHaveAttribute("max", "32000");
    expect(screen.queryByRole("radiogroup", { name: "reasoningEffort" })).not.toBeInTheDocument();
    await user.type(temperature, "0.7");

    expect(mocks.updateConversation).not.toHaveBeenCalled();
    await waitFor(() => expect(mocks.updateConversation).toHaveBeenCalledTimes(1), {
      timeout: 1_000,
    });
    expect(mocks.updateConversation).toHaveBeenLastCalledWith(conversation.id, {
      generation_config: {
        temperature: 0.7,
        top_p: null,
        max_tokens: 32_000,
        reasoning_effort: null,
        thinking_mode: "auto",
      },
    });
    expect(await screen.findByText("modelSettingsSaved")).toBeInTheDocument();
  });

  it("saves the thinking-mode segmented control immediately", async () => {
    const user = userEvent.setup();
    render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={{
          ...conversation,
          model_preset_id: "preset-thinking",
          preset_name: "Thinking Model",
          provider: "claude",
          model: "claude-thinking",
          generation_config: {
            temperature: null,
            top_p: null,
            max_tokens: 64_000,
            reasoning_effort: null,
            thinking_mode: "auto",
          },
        }}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "configureModel" }));
    await user.click(screen.getByRole("radio", { name: "thinkingEnabled" }));

    await waitFor(() => expect(mocks.updateConversation).toHaveBeenCalledTimes(1));
    expect(mocks.updateConversation).toHaveBeenCalledWith(conversation.id, {
      generation_config: {
        temperature: null,
        top_p: null,
        max_tokens: 64_000,
        reasoning_effort: null,
        thinking_mode: "enabled",
      },
    });
  });

  it("automatically persists the first available model when none is selected", async () => {
    render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={{
          ...conversation,
          model_preset_id: null,
          preset_name: null,
          provider: null,
          model: null,
          generation_config: null,
          model_available: null,
        }}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    await waitFor(() => expect(mocks.updateConversation).toHaveBeenCalledTimes(1));
    expect(mocks.updateConversation).toHaveBeenCalledWith(conversation.id, {
      model_preset_id: "preset-reasoning",
      generation_config: {
        temperature: null,
        top_p: null,
        max_tokens: 65_535,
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

  it("rebuilds the settings draft when switching conversations on the same preset", async () => {
    const user = userEvent.setup();
    const { rerender } = render(
      <AssistantChatSurface
        conversationId={conversation.id}
        conversation={conversation}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "configureModel" }));
    expect(screen.getByRole("spinbutton", { name: "maxTokens" })).toHaveValue(65_535);

    rerender(
      <AssistantChatSurface
        conversationId="conversation-2"
        conversation={{
          ...conversation,
          id: "conversation-2",
          generation_config: {
            ...conversation.generation_config,
            max_tokens: 12_345,
          },
        }}
        assistantName="Alice"
        memoryEnabled={false}
        onMemoryOpen={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "configureModel" }));
    expect(screen.getByRole("spinbutton", { name: "maxTokens" })).toHaveValue(12_345);
  });
});
