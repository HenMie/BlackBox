import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MessageItem } from "@/components/chat/message-item";
import type { Message } from "@/stores/chat-store";

// Mock framer-motion (MessageSlideIn uses motion.div)
vi.mock("@/components/motion", () => ({
  MessageSlideIn: ({ children }: { children: React.ReactNode }) => (
    <div>{children}</div>
  ),
}));

// Mock BranchNavigator (loaded lazily from chat store)
vi.mock("@/components/chat/branch-navigator", () => ({
  BranchNavigator: () => <div data-testid="branch-navigator" />,
}));

// Mock ContentBlock to capture props
vi.mock("@/components/chat/content-block", () => ({
  ContentBlock: ({ content, isStreaming }: { content: string; isStreaming?: boolean }) => (
    <div data-testid="content-block" data-streaming={isStreaming ?? false}>{content}</div>
  ),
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
    render(
      <MessageItem message={msg} conversationId="conv-1" />,
    );

    // User avatar shows "U"
    expect(screen.getByText("U")).toBeInTheDocument();
    // Content is rendered
    expect(screen.getByText("Hi from user")).toBeInTheDocument();
    // The outer flex container should have flex-row-reverse for user messages
    const group = screen.getByText("U").closest(".group");
    expect(group?.className).toContain("flex-row-reverse");
  });

  it("renders assistant message differently", () => {
    const msg = makeMessage({ role: "assistant", content: "Hi from AI" });
    render(
      <MessageItem message={msg} conversationId="conv-1" />,
    );

    // Assistant avatar shows "AI"
    expect(screen.getByText("AI")).toBeInTheDocument();
    expect(screen.getByText("Hi from AI")).toBeInTheDocument();
    // The outer flex container should have flex-row (not reversed) for assistant
    const group = screen.getByText("AI").closest(".group");
    expect(group?.className).toContain("flex-row");
    expect(group?.className).not.toContain("flex-row-reverse");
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

  it("shows action buttons (copy, edit, regenerate, delete)", () => {
    const onEdit = vi.fn();
    const onRegenerate = vi.fn();
    const onDelete = vi.fn();

    // For user messages: copy + edit + delete are shown (regenerate only for assistant)
    const userMsg = makeMessage({ role: "user", content: "test" });
    const { unmount } = render(
      <MessageItem
        message={userMsg}
        conversationId="conv-1"
        onEdit={onEdit}
        onDelete={onDelete}
      />,
    );

    // Copy button always present (title = t("copy") => "copy")
    expect(screen.getByTitle("copy")).toBeInTheDocument();
    // Edit button for user messages
    expect(screen.getByTitle("edit")).toBeInTheDocument();
    // Delete button
    expect(screen.getByTitle("deleteFromHere")).toBeInTheDocument();

    unmount();

    // For assistant messages: copy + edit + regenerate + delete
    const aiMsg = makeMessage({ role: "assistant", content: "response" });
    render(
      <MessageItem
        message={aiMsg}
        conversationId="conv-1"
        onEdit={onEdit}
        onRegenerate={onRegenerate}
        onDelete={onDelete}
      />,
    );

    expect(screen.getByTitle("copy")).toBeInTheDocument();
    expect(screen.getByTitle("edit")).toBeInTheDocument();
    expect(screen.getByTitle("regenerate")).toBeInTheDocument();
    expect(screen.getByTitle("deleteFromHere")).toBeInTheDocument();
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

    // Click the edit button
    await user.click(screen.getByTitle("edit"));

    // A textarea should now be visible with the original content
    const textarea = screen.getByRole("textbox");
    expect(textarea).toBeInTheDocument();
    expect(textarea).toHaveValue("original text");

    // There should be save and cancel buttons
    // t("save") => "save", tc("cancel") => "cancel"
    expect(screen.getByText("save")).toBeInTheDocument();
    expect(screen.getByText("cancel")).toBeInTheDocument();
  });
});
