import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MessageList } from "@/components/chat/message-list";
import type { Message, ImageJobState, MemoryStatus } from "@/stores/chat-store";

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

vi.mock("@/components/chat/message-item", () => ({
  MessageItem: ({
    message,
    showRecall,
    recallSteps,
    recallComplete,
  }: {
    message: Message;
    showRecall?: boolean;
    recallSteps?: Array<{ step: string }>;
    recallComplete?: boolean;
  }) => (
    <div
      data-testid={`message-item-${message.id}`}
      data-show-recall={showRecall ? "true" : "false"}
      data-recall-complete={recallComplete ? "true" : "false"}
    >
      <span>{message.content}</span>
      {showRecall && (
        <div data-testid={`recall-progress-${message.id}`}>
          {(recallSteps ?? []).map((step) => step.step).join(",")}
        </div>
      )}
    </div>
  ),
}));

let mockMessages: Message[] = [];
let mockStreamingMessageId: string | null = null;
let mockStreamingContent: string | undefined;
let mockStreamingThinking = "";
let mockImageJobs: Record<string, ImageJobState> = {};
let mockMemoryStatus: MemoryStatus = { updatedAt: null };

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      messages: mockMessages,
      streamingMessageId: mockStreamingMessageId,
      streamingContent: mockStreamingContent,
      regenerateMessage: vi.fn(),
      editMessage: vi.fn(),
      deleteMessagesFrom: vi.fn(),
      imageJobs: mockImageJobs,
      promptInspectData: {},
      memoryStatus: mockMemoryStatus,
      streamingThinking: mockStreamingThinking,
      error: null,
      loadOlderMessages: vi.fn(),
      hasOlderMessages: false,
      loadingOlder: false,
      conversations: [{ id: "conv-1", character_id: "char-1" }],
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
    mockStreamingThinking = "";
    mockImageJobs = {};
    mockMemoryStatus = { updatedAt: null };
  });

  it("shows empty state when no messages", () => {
    render(<MessageList conversationId="conv-1" />);

    expect(screen.getByText("startNewChat")).toBeInTheDocument();
  });

  it("renders messages from chat store", () => {
    mockMessages = [
      makeMessage("msg-1", "user", "Hello"),
      makeMessage("msg-2", "assistant", "Hi there"),
    ];

    render(<MessageList conversationId="conv-1" />);

    expect(screen.getByText("Hello")).toBeInTheDocument();
    expect(screen.getByText("Hi there")).toBeInTheDocument();
  });

  it("mounts recall progress inside the matching assistant message item", () => {
    mockMessages = [
      makeMessage("msg-1", "user", "Question"),
      makeMessage("msg-2", "assistant", "Answer A"),
      makeMessage("msg-3", "assistant", "Answer B"),
    ];
    mockMemoryStatus = {
      updatedAt: "2026-01-01T00:00:01Z",
      recall: {
        message_id: "msg-2",
        steps: [
          {
            step: "embedding",
            status: "running",
            detail: {},
            timestamp: "2026-01-01T00:00:00Z",
          },
        ],
        current_step: "embedding",
        is_complete: false,
      },
    };

    render(<MessageList conversationId="conv-1" recallVisible={true} />);

    expect(screen.getByTestId("recall-progress-msg-2")).toHaveTextContent("embedding");
    expect(screen.queryByTestId("recall-progress-msg-3")).not.toBeInTheDocument();
  });

  it("does not mount recall progress when recallVisible is false", () => {
    mockMessages = [
      makeMessage("msg-1", "user", "Question"),
      makeMessage("msg-2", "assistant", "Answer"),
    ];
    mockMemoryStatus = {
      updatedAt: "2026-01-01T00:00:01Z",
      recall: {
        message_id: "msg-2",
        steps: [
          {
            step: "structured_retrieval",
            status: "running",
            detail: {},
            timestamp: "2026-01-01T00:00:00Z",
          },
        ],
        current_step: "structured_retrieval",
        is_complete: false,
      },
    };

    render(<MessageList conversationId="conv-1" recallVisible={false} />);

    expect(screen.queryByTestId("recall-progress-msg-2")).not.toBeInTheDocument();
  });
});
