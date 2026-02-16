import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MessageList } from "@/components/chat/message-list";
import type { Message, ImageJobState } from "@/stores/chat-store";

// Mock framer-motion (used by MessageItem -> MessageSlideIn)
vi.mock("@/components/motion", () => ({
  MessageSlideIn: ({ children }: { children: React.ReactNode }) => (
    <div>{children}</div>
  ),
}));

// Mock ContentBlock
vi.mock("@/components/chat/content-block", () => ({
  ContentBlock: ({ content }: { content: string }) => (
    <div data-testid="content-block">{content}</div>
  ),
}));

// Mock BranchNavigator
vi.mock("@/components/chat/branch-navigator", () => ({
  BranchNavigator: () => null,
}));

// Mock @tanstack/react-virtual to avoid layout issues in jsdom
vi.mock("@tanstack/react-virtual", () => ({
  useVirtualizer: ({ count }: { count: number }) => ({
    getTotalSize: () => count * 80,
    getVirtualItems: () =>
      Array.from({ length: count }, (_, i) => ({
        index: i,
        key: `virtual-${i}`,
        start: i * 80,
        size: 80,
      })),
    scrollToIndex: vi.fn(),
    measureElement: vi.fn(),
  }),
}));

// Store mock state
let mockMessages: Message[] = [];
let mockStreamingMessageId: string | null = null;
let mockStreamingContent: string | undefined = undefined;
let mockImageJobs: Record<string, ImageJobState> = {};

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      messages: mockMessages,
      streamingMessageId: mockStreamingMessageId,
      streamingContent: mockStreamingContent,
      regenerateMessage: vi.fn(),
      editMessage: vi.fn(),
      deleteMessage: vi.fn(),
      deleteMessagesFrom: vi.fn(),
      imageJobs: mockImageJobs,
      promptInspectData: {},
      conversations: [{ id: "conv-1", character_id: "char-1" }],
      pendingTableEdits: {},
      clearPendingTableEdits: vi.fn(),
      error: null,
      loadOlderMessages: vi.fn(),
      hasOlderMessages: false,
      loadingOlder: false,
    }),
}));

function makeMessage(id: string, role: "user" | "assistant", content: string): Message {
  return {
    id,
    conversation_id: "conv-1",
    parent_id: null,
    regen_group_id: null,
    role,
    content,
    is_active: true,
    is_deleted: false,
    metadata: null,
    media: [],
    created_at: "2026-01-01T00:00:00Z",
  };
}

describe("MessageList", () => {
  beforeEach(() => {
    mockMessages = [];
    mockStreamingMessageId = null;
    mockStreamingContent = undefined;
    mockImageJobs = {};
  });

  it("shows empty state when no messages", () => {
    mockMessages = [];
    render(<MessageList conversationId="conv-1" />);

    // The empty state shows t("startNewChat") => "startNewChat"
    expect(screen.getByText("startNewChat")).toBeInTheDocument();
  });

  it("renders messages from chat store", () => {
    mockMessages = [
      makeMessage("msg-1", "user", "Hello"),
      makeMessage("msg-2", "assistant", "Hi there"),
    ];

    render(<MessageList conversationId="conv-1" />);

    // Both messages should be rendered via ContentBlock mock
    expect(screen.getByText("Hello")).toBeInTheDocument();
    expect(screen.getByText("Hi there")).toBeInTheDocument();
  });
});
