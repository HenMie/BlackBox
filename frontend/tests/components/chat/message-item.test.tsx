import { describe, it, expect, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MessageItem } from "@/components/chat/message-item";
import type { Message, MemoryRecallStep } from "@/stores/chat-store";

const mockToastError = vi.hoisted(() => vi.fn());

vi.mock("@/components/motion", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/components/motion")>();
  return {
    ...actual,
    MessageSlideIn: ({ children }: { children: React.ReactNode }) => (
      <div>{children}</div>
    ),
  };
});

vi.mock("@/components/chat/branch-navigator", () => ({
  BranchNavigator: () => <div data-testid="branch-navigator" />,
}));

vi.mock("@/components/chat/content-block", () => ({
  ContentBlock: ({ content, isStreaming }: { content: string; isStreaming?: boolean }) => (
    <div data-testid="content-block" data-streaming={isStreaming ?? false}>{content}</div>
  ),
}));

vi.mock("@/components/chat/thinking-block", () => ({
  ThinkingBlock: ({ thinking, isStreaming }: { thinking: string; isStreaming?: boolean }) => (
    <div data-testid="thinking-block" data-streaming={isStreaming ? "true" : "false"}>
      {thinking}
    </div>
  ),
}));

vi.mock("@/components/chat/memory-recall-progress", () => ({
  MemoryRecallProgress: ({ steps, isComplete }: { steps: MemoryRecallStep[]; isComplete: boolean }) => (
    <div data-testid="memory-recall-progress" data-complete={isComplete ? "true" : "false"}>
      {steps.map((step) => step.step).join(",")}
    </div>
  ),
}));


vi.mock("@/components/settings/display-preferences-provider", () => ({
  useDisplayPreferences: () => ({
    displaySettings: { font_scale: "md", chat_timestamp_format: "time_only" },
    status: "idle_synced",
    lastError: null,
    isReady: true,
    updateDisplaySettings: vi.fn(),
    retrySave: vi.fn(),
  }),
}));

vi.mock("sonner", () => ({
  toast: {
    error: mockToastError,
  },
}));

function makeMessage(overrides: Partial<Message> = {}): Message {
  return {
    id: "msg-1",
    conversation_id: "conv-1",
    parent_id: null,
    regen_group_id: null,
    role: "user",
    content: "Hello world",
    is_active: true,
    is_deleted: false,
    metadata: null,
    media: [],
    created_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

describe("MessageItem", () => {
  it("renders user message with correct alignment", () => {
    const msg = makeMessage({ role: "user", content: "Hi from user" });
    render(<MessageItem message={msg} conversationId="conv-1" />);

    expect(screen.getByText("U")).toBeInTheDocument();
    expect(screen.getByText("Hi from user")).toBeInTheDocument();

    const group = screen.getByText("U").closest(".group");
    expect(group?.className).toContain("flex-row-reverse");
  });

  it("renders assistant message differently", () => {
    const msg = makeMessage({ role: "assistant", content: "Hi from AI" });
    render(<MessageItem message={msg} conversationId="conv-1" />);

    expect(screen.getByText("AI")).toBeInTheDocument();
    expect(screen.getByText("Hi from AI")).toBeInTheDocument();

    const group = screen.getByText("AI").closest(".group");
    expect(group?.className).toContain("flex-row");
    expect(group?.className).not.toContain("flex-row-reverse");
  });

  it("uses assistant display name fallback for avatar", () => {
    const msg = makeMessage({ role: "assistant", content: "Assistant reply" });
    render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        assistantDisplayName="小黑"
      />,
    );

    expect(screen.getByText("小")).toBeInTheDocument();
  });

  it("uses bound user profile name for avatar fallback when image is unavailable", () => {
    const msg = makeMessage({ role: "user", content: "Hello" });
    render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        userDisplayName="Alice"
        userAvatarUrl="https://example.com/alice.png"
      />,
    );

    expect(screen.getByText("A")).toBeInTheDocument();
    expect(screen.queryByText("U")).not.toBeInTheDocument();
  });

  it("passes isStreaming to ContentBlock", () => {
    const msg = makeMessage({ role: "assistant", content: "streaming..." });
    render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        isStreaming={true}
        streamingContent="streaming..."
      />,
    );

    const contentBlock = screen.getByTestId("content-block");
    expect(contentBlock).toHaveAttribute("data-streaming", "true");
  });

  it("keeps thinking block streaming before content starts", () => {
    const msg = makeMessage({ role: "assistant", content: "" });
    render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        isStreaming={true}
        streamingThinking="thinking..."
        streamingContent=""
      />,
    );

    const thinkingBlock = screen.getByTestId("thinking-block");
    expect(thinkingBlock).toHaveAttribute("data-streaming", "true");
  });

  it("collapses thinking block stream-state when content starts", () => {
    const msg = makeMessage({ role: "assistant", content: "" });
    render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        isStreaming={true}
        streamingThinking="thinking..."
        streamingContent="final answer"
      />,
    );

    const thinkingBlock = screen.getByTestId("thinking-block");
    expect(thinkingBlock).toHaveAttribute("data-streaming", "false");
  });

  it("shows action buttons (copy, edit, regenerate, delete)", () => {
    const onEdit = vi.fn();
    const onRegenerate = vi.fn();
    const onDelete = vi.fn();
    const onDeleteFromHere = vi.fn();

    const userMsg = makeMessage({ role: "user", content: "test" });
    const { unmount } = render(
      <MessageItem
        message={userMsg}
        conversationId="conv-1"
        onEdit={onEdit}
        onDelete={onDelete}
        onDeleteFromHere={onDeleteFromHere}
      />,
    );

    let actions = screen.getByRole("group", { name: "messageActionsFor" });
    expect(within(actions).getByRole("button", { name: "copyMessage" })).toBeInTheDocument();
    expect(within(actions).getByRole("button", { name: "editMessage" })).toBeInTheDocument();
    expect(within(actions).getByRole("button", { name: "deleteMessage" })).toBeInTheDocument();
    expect(within(actions).getByRole("button", { name: "deleteFromHereMessage" })).toBeInTheDocument();

    unmount();

    const aiMsg = makeMessage({ role: "assistant", content: "response" });
    render(
      <MessageItem
        message={aiMsg}
        conversationId="conv-1"
        onEdit={onEdit}
        onRegenerate={onRegenerate}
        onDelete={onDelete}
        onDeleteFromHere={onDeleteFromHere}
        promptInspectData={{
          model_info: {
            provider: "openai",
            model: "gpt-4.1",
            temperature: 0.7,
            max_tokens: 1000,
            top_p: 1,
          },
          sections: [],
          messages: [],
          total_token_estimate: 0,
        }}
      />,
    );

    actions = screen.getByRole("group", { name: "messageActionsFor" });
    for (const label of [
      "copyMessage",
      "viewPromptForMessage",
      "editMessage",
      "regenerateMessage",
      "deleteMessage",
      "deleteFromHereMessage",
    ]) {
      const button = within(actions).getByRole("button", { name: label });
      expect(button).toHaveAttribute("type", "button");
      expect(button).toHaveAttribute("title", label);
    }
  });

  it("edit mode shows textarea", async () => {
    const user = userEvent.setup();
    const onEdit = vi.fn();

    const msg = makeMessage({ role: "user", content: "original text" });
    render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        onEdit={onEdit}
      />,
    );

    await user.click(screen.getByRole("button", { name: "editMessage" }));

    const textarea = screen.getByRole("textbox", { name: "editMessageContent" });
    expect(textarea).toBeInTheDocument();
    expect(textarea).toHaveValue("original text");

    expect(
      screen.getByRole("button", { name: "saveEditedMessage" }),
    ).toHaveAttribute("title", "saveEditedMessage");
    expect(
      screen.getByRole("button", { name: "saveEditedMessage" }),
    ).toHaveAttribute("type", "button");
    expect(
      screen.getByRole("button", { name: "cancelEditMessage" }),
    ).toHaveAttribute("title", "cancelEditMessage");
    expect(
      screen.getByRole("button", { name: "cancelEditMessage" }),
    ).toHaveAttribute("type", "button");
  });

  it("renders ThinkingBlock when assistant message has thinking", () => {
    const msg = makeMessage({
      role: "assistant",
      content: "Final answer",
      thinking: "Step-by-step thinking",
    });

    render(<MessageItem message={msg} conversationId="conv-1" />);

    const thinking = screen.getByTestId("thinking-block");
    expect(thinking).toHaveTextContent("Step-by-step thinking");
    expect(thinking).toHaveAttribute("data-streaming", "false");
  });

  it("renders formatted timestamp label", () => {
    const msg = makeMessage({ role: "assistant", created_at: "2026-03-15T09:41:00Z" });
    render(<MessageItem message={msg} conversationId="conv-1" />);

    const timestamp = screen.getByText(/09:41|17:41/);
    expect(timestamp).toBeInTheDocument();
    expect(timestamp).toHaveClass("chat-message-time");
    expect(timestamp.className).toContain("[font-size:var(--font-size-timestamp)]");
    expect(timestamp.closest("[data-testid^='message-bubble-']")).toBeInTheDocument();
  });

  it("exposes stable hooks for polished bubble and action chrome", () => {
    const msg = makeMessage({ role: "assistant", content: "UI hooks" });
    render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        onDelete={vi.fn()}
      />,
    );

    expect(screen.getByTestId("message-row-msg-1")).toBeInTheDocument();
    expect(screen.getByTestId("message-bubble-msg-1")).toBeInTheDocument();
    expect(screen.getByTestId("message-actions-msg-1")).toBeInTheDocument();
  });

  it("uses cool neutral bubble chrome for user and assistant messages", () => {
    const { rerender } = render(
      <MessageItem
        message={makeMessage({ role: "user", content: "User bubble" })}
        conversationId="conv-1"
      />,
    );

    const userBubble = screen.getByTestId("message-bubble-msg-1");
    expect(userBubble).toHaveClass("bubble-user", "chat-message-bubble", "rounded-xl");
    expect(userBubble.className).toContain("rounded-tr-[4px]");
    expect(userBubble.className).not.toContain("border-paper-border/30");

    rerender(
      <MessageItem
        message={makeMessage({ role: "assistant", content: "Assistant bubble" })}
        conversationId="conv-1"
      />,
    );

    const assistantBubble = screen.getByTestId("message-bubble-msg-1");
    expect(assistantBubble).toHaveClass("bubble-ai", "chat-message-bubble", "rounded-xl");
    expect(assistantBubble.className).toContain("rounded-tl-[4px]");
    expect(assistantBubble.className).not.toContain("border-paper-border/24");
  });

  it("exposes semantic article and time elements for accessibility", () => {
    const msg = makeMessage({ role: "assistant", content: "Semantic reply" });
    const { container } = render(<MessageItem message={msg} conversationId="conv-1" />);

    expect(screen.getByLabelText("promptInspector.assistant").tagName).toBe("ARTICLE");
    expect(container.querySelector(`time[datetime="${msg.created_at}"]`)).not.toBeNull();
  });

  it("adds an accessible label to selection checkbox", () => {
    const msg = makeMessage({ role: "assistant", content: "Selectable" });
    render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        selectMode={true}
        isSelected={false}
        onToggleSelect={vi.fn()}
      />,
    );

    expect(screen.getByRole("checkbox", { name: "select" })).toBeInTheDocument();
  });

  it("re-renders recall progress when recall props change", () => {
    const msg = makeMessage({ role: "assistant", content: "Answer" });
    const { rerender } = render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        showRecall={false}
      />,
    );

    expect(screen.queryByTestId("memory-recall-progress")).not.toBeInTheDocument();

    rerender(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        showRecall={true}
        recallSteps={[
          {
            step: "embedding",
            status: "running",
            timestamp: "2026-01-01T00:00:00Z",
          },
        ]}
        recallComplete={false}
      />,
    );

    expect(screen.getByTestId("memory-recall-progress")).toHaveTextContent("embedding");
  });

  it("triggers single delete and range delete actions separately", async () => {
    const user = userEvent.setup();
    const onDelete = vi.fn();
    const onDeleteFromHere = vi.fn();

    const msg = makeMessage({ role: "assistant", content: "delete me" });
    render(
      <MessageItem
        message={msg}
        conversationId="conv-1"
        onDelete={onDelete}
        onDeleteFromHere={onDeleteFromHere}
      />,
    );

    const actions = screen.getByRole("group", { name: "messageActionsFor" });
    await user.click(within(actions).getByRole("button", { name: "deleteMessage" }));
    expect(onDelete).toHaveBeenCalledWith("msg-1");
    expect(onDeleteFromHere).not.toHaveBeenCalled();

    await user.click(within(actions).getByRole("button", { name: "deleteFromHereMessage" }));
    expect(onDeleteFromHere).toHaveBeenCalledWith("msg-1");
  });

  it("shows a toast when clipboard copy fails", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockRejectedValue(new Error("clipboard denied"));
    vi.stubGlobal("navigator", {
      ...globalThis.navigator,
      clipboard: { writeText },
    });

    render(<MessageItem message={makeMessage({ role: "assistant", content: "copy me" })} conversationId="conv-1" />);

    await user.click(screen.getByRole("button", { name: "copyMessage" }));

    expect(writeText).toHaveBeenCalledWith("copy me");
    expect(mockToastError).toHaveBeenCalledWith("clipboard denied");
    vi.unstubAllGlobals();
  });

  it("names the copied state after clipboard copy succeeds", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", {
      ...globalThis.navigator,
      clipboard: { writeText },
    });

    render(<MessageItem message={makeMessage({ role: "assistant", content: "copy me" })} conversationId="conv-1" />);

    await user.click(screen.getByRole("button", { name: "copyMessage" }));

    expect(writeText).toHaveBeenCalledWith("copy me");
    expect(await screen.findByRole("button", { name: "copiedMessage" })).toHaveAttribute(
      "title",
      "copiedMessage",
    );
    vi.unstubAllGlobals();
  });

});
