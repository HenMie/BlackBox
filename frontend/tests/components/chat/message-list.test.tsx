import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
    assistantAvatarUrl,
    assistantDisplayName,
    userAvatarUrl,
    userDisplayName,
    onDelete,
    onDeleteFromHere,
    selectMode,
    isSelected,
    onToggleSelect,
    continuesFromPrevious,
  }: {
    message: Message;
    showRecall?: boolean;
    recallSteps?: Array<{ step: string }>;
    recallComplete?: boolean;
    assistantAvatarUrl?: string;
    assistantDisplayName?: string;
    userAvatarUrl?: string;
    userDisplayName?: string;
    onDelete?: (messageId: string) => void;
    onDeleteFromHere?: (messageId: string) => void;
    selectMode?: boolean;
    isSelected?: boolean;
    onToggleSelect?: (messageId: string) => void;
    continuesFromPrevious?: boolean;
  }) => (
    <div
      data-testid={`message-item-${message.id}`}
      data-show-recall={showRecall ? "true" : "false"}
      data-recall-complete={recallComplete ? "true" : "false"}
      data-assistant-avatar-url={assistantAvatarUrl ?? ""}
      data-assistant-display-name={assistantDisplayName ?? ""}
      data-user-avatar-url={userAvatarUrl ?? ""}
      data-user-display-name={userDisplayName ?? ""}
      data-selected={isSelected ? "true" : "false"}
      data-continues-from-previous={continuesFromPrevious ? "true" : "false"}
    >
      <span>{message.content}</span>
      <div role="group" aria-label="Message actions">
        <button
          type="button"
          aria-label="delete"
          title="delete"
          onClick={() => onDelete?.(message.id)}
        >
          delete
        </button>
        <button
          type="button"
          aria-label="deleteFromHere"
          title="deleteFromHere"
          onClick={() => onDeleteFromHere?.(message.id)}
        >
          deleteFromHere
        </button>
      </div>
      {selectMode && (
        <button type="button" title={`toggle-${message.id}`} onClick={() => onToggleSelect?.(message.id)}>
          toggle
        </button>
      )}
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
let mockProfiles: Array<{ id: string; name: string; avatar_url: string | null }> = [];
let mockLoading = false;
let mockMessageLoadError: string | null = null;
let mockStoreError: string | null = null;
let mockOlderMessagesError: string | null = null;
let mockHasOlderMessages = false;
let mockLoadingOlder = false;
const mockLoadMessages = vi.fn();
const mockLoadOlderMessages = vi.fn();
const mockDeleteMessage = vi.fn();
const mockDeleteMessagesFrom = vi.fn();
const mockOpenMemoryRebuild = vi.fn();

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({
    profiles: mockProfiles,
    loading: false,
    error: null,
    refresh: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    setDefault: vi.fn(),
  }),
}));

vi.mock("@/components/chat/memory-health-notice", () => ({
  MemoryHealthNotice: ({ onOpenRebuild }: { onOpenRebuild: () => void }) => (
    <button type="button" data-testid="memory-health-notice" onClick={() => { mockOpenMemoryRebuild(); onOpenRebuild(); }}>
      memory-health-notice
    </button>
  ),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      messages: mockMessages,
      streamingMessageId: mockStreamingMessageId,
      streamingContent: mockStreamingContent,
      regenerateMessage: vi.fn(),
      editMessage: vi.fn(),
      deleteMessage: mockDeleteMessage,
      deleteMessagesFrom: mockDeleteMessagesFrom,
      imageJobs: mockImageJobs,
      promptInspectData: {},
      memoryStatus: mockMemoryStatus,
      streamingThinking: mockStreamingThinking,
      loading: mockLoading,
      messageLoadError: mockMessageLoadError,
      error: mockStoreError,
      loadMessages: mockLoadMessages,
      loadOlderMessages: mockLoadOlderMessages,
      hasOlderMessages: mockHasOlderMessages,
      loadingOlder: mockLoadingOlder,
      olderMessagesError: mockOlderMessagesError,
      conversations: [{
        id: "conv-1",
        character_id: "char-1",
        user_profile_id: "profile-1",
        user_profile_name: "Bound User",
      }],
      openMemoryRebuild: mockOpenMemoryRebuild,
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

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

function getMessageActionButton(name: string, index = 0) {
  return within(
    screen.getAllByRole("group", { name: "Message actions" })[index],
  ).getByRole("button", { name });
}

describe("MessageList", () => {
  beforeEach(() => {
    mockMessages = [];
    mockStreamingMessageId = null;
    mockStreamingContent = undefined;
    mockStreamingThinking = "";
    mockImageJobs = {};
    mockMemoryStatus = { updatedAt: null };
    mockProfiles = [];
    mockLoading = false;
    mockMessageLoadError = null;
    mockStoreError = null;
    mockOlderMessagesError = null;
    mockHasOlderMessages = false;
    mockLoadingOlder = false;
    mockLoadMessages.mockReset();
    mockLoadMessages.mockResolvedValue("applied");
    mockLoadOlderMessages.mockReset();
    mockDeleteMessage.mockReset();
    mockDeleteMessagesFrom.mockReset();
    mockOpenMemoryRebuild.mockReset();
  });

  it("shows a softened modern accent shell when no messages", () => {
    const { container } = render(<MessageList conversationId="conv-1" />);

    expect(screen.getByText("startNewChat")).toBeInTheDocument();
    expect(screen.getByText("selectOrStart")).toBeInTheDocument();
    const iconShell = container.querySelector("svg[aria-hidden='true']")?.parentElement;
    expect(iconShell?.className).toContain("bg-[color:var(--theme-shell-accent-soft)]");
    expect(iconShell?.className).toContain("text-[color:var(--theme-shell-accent)]");
  });

  it("announces initial message loading instead of showing the empty state", () => {
    mockLoading = true;

    render(<MessageList conversationId="conv-1" />);

    const status = screen.getByRole("status", { name: "loadingMessages" });
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByText("startNewChat")).not.toBeInTheDocument();
  });

  it("shows empty message load failures with a retry action", async () => {
    const user = userEvent.setup();
    mockMessageLoadError = "conversation unavailable";

    render(<MessageList conversationId="conv-1" />);

    const alert = screen.getByRole("alert", { name: "messageLoadFailed" });
    const detail = screen.getByText("conversation unavailable");
    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(screen.queryByText("startNewChat")).not.toBeInTheDocument();

    const retry = screen.getByRole("button", { name: "retryLoadMessages" });
    expect(retry).toHaveAttribute("title", "retryLoadMessages");
    await user.click(retry);

    expect(mockLoadMessages).toHaveBeenCalledWith("conv-1");
  });

  it("consumes retry rejection after the store exposes the load failure", async () => {
    const user = userEvent.setup();
    mockMessageLoadError = "conversation unavailable";
    mockLoadMessages.mockRejectedValueOnce(new Error("retry unavailable"));

    render(<MessageList conversationId="conv-1" />);
    await user.click(screen.getByRole("button", { name: "retryLoadMessages" }));

    await waitFor(() => {
      expect(mockLoadMessages).toHaveBeenCalledWith("conv-1");
    });
    expect(screen.getByRole("alert", { name: "messageLoadFailed" })).toBeInTheDocument();
  });

  it("does not mislabel an empty provider failure as a conversation load failure", () => {
    mockStoreError = "provider stream rejected";

    render(<MessageList conversationId="conv-1" />);

    expect(screen.getByRole("alert", { name: "errorGeneric" })).toHaveTextContent("errorGeneric");
    expect(screen.queryByText("messageLoadFailed")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "retryLoadMessages" })).not.toBeInTheDocument();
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

  it("keeps streaming updates out of the live log and announces the completed reply", async () => {
    mockMessages = [makeMessage("msg-1", "user", "Hello")];
    mockStreamingMessageId = "msg-2";
    mockStreamingContent = "Partial reply";

    const { container, rerender } = render(<MessageList conversationId="conv-1" />);

    const messageLog = screen.getByRole("log");
    const completionStatus = container.querySelector<HTMLElement>(
      '[role="status"][aria-atomic="true"]',
    );
    expect(messageLog).toHaveAttribute("aria-live", "off");
    expect(completionStatus).toBeEmptyDOMElement();

    mockMessages = [
      makeMessage("msg-1", "user", "Hello"),
      makeMessage("msg-2", "assistant", "Completed reply"),
    ];
    mockStreamingMessageId = null;
    mockStreamingContent = "";
    rerender(<MessageList conversationId="conv-1" />);

    await waitFor(() => {
      expect(completionStatus).toHaveTextContent("aiReplied");
    });
    expect(messageLog).toHaveAttribute("aria-live", "off");
  });

  it("announces a completed reply that is loaded after the stream closes", async () => {
    mockMessages = [makeMessage("msg-1", "user", "Hello")];
    mockStreamingMessageId = "msg-2";
    mockStreamingContent = "Partial reply";

    const { container, rerender } = render(<MessageList conversationId="conv-1" />);
    const completionStatus = container.querySelector<HTMLElement>(
      '[role="status"][aria-atomic="true"]',
    );

    mockStreamingMessageId = null;
    mockStreamingContent = "";
    rerender(<MessageList conversationId="conv-1" />);
    expect(completionStatus).toBeEmptyDOMElement();

    mockMessages = [
      makeMessage("msg-1", "user", "Hello"),
      makeMessage("msg-2", "assistant", "Reloaded completed reply"),
    ];
    rerender(<MessageList conversationId="conv-1" />);

    await waitFor(() => {
      expect(completionStatus).toHaveTextContent("aiReplied");
    });
  });

  it("keeps message load recovery available when existing messages remain", async () => {
    const user = userEvent.setup();
    mockMessages = [makeMessage("msg-1", "assistant", "Previously loaded")];
    mockMessageLoadError = "conversation refresh unavailable";

    render(<MessageList conversationId="conv-1" />);

    const alert = screen.getByRole("alert", { name: "messageLoadFailed" });
    expect(alert).toHaveTextContent("conversation refresh unavailable");
    await user.click(screen.getByRole("button", { name: "retryLoadMessages" }));

    expect(mockLoadMessages).toHaveBeenCalledWith("conv-1");
  });

  it("marks consecutive messages so the UI can render a tighter chat rhythm", () => {
    mockMessages = [
      makeMessage("msg-1", "assistant", "Hi there"),
      makeMessage("msg-2", "assistant", "Another reply"),
    ];

    render(<MessageList conversationId="conv-1" />);

    expect(screen.getByTestId("message-item-msg-1")).toHaveAttribute("data-continues-from-previous", "false");
    expect(screen.getByTestId("message-item-msg-2")).toHaveAttribute("data-continues-from-previous", "true");
  });

  it("keeps the scroll surface hook for message rhythm polish", () => {
    mockMessages = [makeMessage("msg-1", "assistant", "Hello again")];

    render(<MessageList conversationId="conv-1" />);

    expect(screen.getByTestId("message-list-scroll")).toBeInTheDocument();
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

  it("resolves assistant and bound user profile avatars for message items", () => {
    mockMessages = [
      makeMessage("msg-1", "user", "User text"),
      makeMessage("msg-2", "assistant", "Assistant text"),
    ];
    mockProfiles = [
      { id: "profile-1", name: "Alice", avatar_url: "https://example.com/alice.png" },
    ];

    render(
      <MessageList
        conversationId="conv-1"
        assistantAvatarUrl="https://example.com/character.png"
        assistantDisplayName="Role Bot"
      />,
    );

    const userItem = screen.getByTestId("message-item-msg-1");
    expect(userItem).toHaveAttribute("data-user-avatar-url", "https://example.com/alice.png");
    expect(userItem).toHaveAttribute("data-user-display-name", "Bound User");

    const assistantItem = screen.getByTestId("message-item-msg-2");
    expect(assistantItem).toHaveAttribute("data-assistant-avatar-url", "https://example.com/character.png");
    expect(assistantItem).toHaveAttribute("data-assistant-display-name", "Role Bot");
  });

  it("confirms single delete before executing", async () => {
    const user = userEvent.setup();
    mockMessages = [makeMessage("msg-1", "assistant", "Delete target")];

    render(<MessageList conversationId="conv-1" />);

    await user.click(getMessageActionButton("delete"));

    expect(mockDeleteMessage).not.toHaveBeenCalled();
    expect(screen.getByRole("alertdialog")).toHaveTextContent("Delete target");
    await user.click(screen.getAllByRole("button", { name: "delete" }).at(-1)!);
    expect(mockDeleteMessage).toHaveBeenCalledWith("msg-1");
    expect(mockDeleteMessagesFrom).not.toHaveBeenCalled();
  });

  it("bounds long message content in the delete confirmation", async () => {
    const user = userEvent.setup();
    const longContent = "A".repeat(600);
    mockMessages = [makeMessage("msg-1", "assistant", longContent)];

    render(<MessageList conversationId="conv-1" />);

    await user.click(getMessageActionButton("delete"));

    const dialog = screen.getByRole("alertdialog");
    expect(within(dialog).getByText(`${"A".repeat(180)}...`)).toBeInTheDocument();
    expect(within(dialog).queryByText(longContent)).not.toBeInTheDocument();
  });

  it("keeps delete confirmation open and shows the concrete delete failure", async () => {
    const user = userEvent.setup();
    mockMessages = [makeMessage("msg-1", "assistant", "Delete target")];
    mockDeleteMessage.mockRejectedValueOnce(new Error("delete denied"));

    render(<MessageList conversationId="conv-1" />);

    await user.click(getMessageActionButton("delete"));
    const dialog = screen.getByRole("alertdialog");
    await user.click(screen.getAllByRole("button", { name: "delete" }).at(-1)!);

    await waitFor(() => {
      const alert = within(dialog).getByRole("alert", { name: "deleteFailed" });
      const detail = within(alert).getByText("delete denied");
      expect(alert).toHaveAttribute("aria-describedby", detail.id);
      expect(alert).toHaveTextContent("delete denied");
    });
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
  });

  it("marks single delete busy and blocks duplicate submissions", async () => {
    const user = userEvent.setup();
    const deleteRequest = createDeferred<void>();
    mockMessages = [makeMessage("msg-1", "assistant", "Delete target")];
    mockDeleteMessage.mockReturnValueOnce(deleteRequest.promise);

    render(<MessageList conversationId="conv-1" />);

    await user.click(getMessageActionButton("delete"));
    const deleteButton = screen.getAllByRole("button", { name: "delete" }).at(-1)!;
    await user.click(deleteButton);

    await waitFor(() => {
      expect(deleteButton).toHaveTextContent("deletingMessages");
      expect(deleteButton).toBeDisabled();
      expect(screen.getByRole("button", { name: "cancel" })).toBeDisabled();
    });
    await user.click(deleteButton);
    expect(mockDeleteMessage).toHaveBeenCalledTimes(1);
    await user.keyboard("{Escape}");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();

    deleteRequest.resolve(undefined);

    await waitFor(() => {
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    });
  });

  it("enters explicit range delete mode from secondary action", async () => {
    const user = userEvent.setup();
    mockMessages = [
      makeMessage("msg-1", "user", "First"),
      makeMessage("msg-2", "assistant", "Second"),
    ];

    render(<MessageList conversationId="conv-1" />);

    await user.click(getMessageActionButton("deleteFromHere"));

    expect(screen.getByText("deleteSelectedCount")).toBeInTheDocument();
    expect(mockDeleteMessage).not.toHaveBeenCalled();
    expect(mockDeleteMessagesFrom).not.toHaveBeenCalled();

    await user.click(screen.getAllByRole("button", { name: "delete" }).at(-1)!);
    await user.click(screen.getAllByRole("button", { name: "deleteFromHere" }).at(-1)!);
    expect(mockDeleteMessagesFrom).toHaveBeenCalledWith("msg-1");
  });

  it("renders chat store errors as alerts with settings recovery when actionable", () => {
    mockMessages = [makeMessage("msg-1", "assistant", "Hello")];
    mockStoreError = "No model configured for main_chat";

    render(<MessageList conversationId="conv-1" />);

    expect(screen.getByRole("alert", { name: "errorNoModel" })).toHaveTextContent("errorNoModel");
    expect(screen.getByRole("link", { name: "goToSettings" })).toHaveAttribute("href", "/settings");
  });

  it("shows retryable older-message load failures", async () => {
    const user = userEvent.setup();
    mockMessages = [makeMessage("msg-1", "assistant", "Hello")];
    mockHasOlderMessages = true;
    mockOlderMessagesError = "older page unavailable";

    render(<MessageList conversationId="conv-1" />);

    const alert = screen.getByRole("alert", { name: "loadOlderMessagesFailed" });
    const detail = screen.getByText("older page unavailable");
    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(alert).toHaveTextContent("loadOlderMessagesFailed");
    expect(alert).toHaveTextContent("older page unavailable");
    expect(screen.queryByRole("button", { name: "scrollUpForMore" })).not.toBeInTheDocument();

    const retryButton = screen.getByRole("button", { name: "retryLoadOlderMessages" });
    expect(retryButton).toHaveAttribute("title", "retryLoadOlderMessages");
    await user.click(retryButton);

    expect(mockLoadOlderMessages).toHaveBeenCalledTimes(1);
  });

  it("announces older-message loading state", () => {
    mockMessages = [makeMessage("msg-1", "assistant", "Hello")];
    mockHasOlderMessages = true;
    mockLoadingOlder = true;

    render(<MessageList conversationId="conv-1" />);

    const loadingStatus = screen.getByRole("status", { name: "loadingOlderMessages" });
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
  });

  it("names the manual older-message load action", async () => {
    const user = userEvent.setup();
    mockMessages = [makeMessage("msg-1", "assistant", "Hello")];
    mockHasOlderMessages = true;

    render(<MessageList conversationId="conv-1" />);

    const loadMoreButton = screen.getByRole("button", { name: "scrollUpForMore" });
    expect(loadMoreButton).toHaveAttribute("type", "button");
    expect(loadMoreButton).toHaveAttribute("title", "scrollUpForMore");
    await user.click(loadMoreButton);

    expect(mockLoadOlderMessages).toHaveBeenCalledTimes(1);
  });

  it("clears range delete mode when the anchor message disappears", async () => {
    mockMessages = [
      makeMessage("msg-1", "user", "First"),
      makeMessage("msg-2", "assistant", "Second"),
    ];

    const { rerender } = render(<MessageList conversationId="conv-1" />);

    const user = userEvent.setup();
    await user.click(getMessageActionButton("deleteFromHere"));
    const selectionToolbar = screen.getByRole("toolbar", { name: "deleteSelectedCount" });
    expect(within(selectionToolbar).getByText("deleteSelectedCount")).toBeInTheDocument();
    expect(within(selectionToolbar).getByRole("button", { name: "cancel" })).toHaveAttribute("type", "button");
    expect(within(selectionToolbar).getByRole("button", { name: "delete" })).toHaveAttribute("type", "button");

    mockMessages = [makeMessage("msg-2", "assistant", "Second")];
    rerender(<MessageList conversationId="conv-1" />);

    expect(screen.queryByText("deleteSelectedCount")).not.toBeInTheDocument();
  });

  it("names the actionable settings recovery link inside chat errors", () => {
    mockMessages = [makeMessage("msg-1", "assistant", "Hello")];
    mockStoreError = "No valid API key";

    render(<MessageList conversationId="conv-1" />);

    const settingsLink = screen.getByRole("link", { name: "goToSettings" });
    expect(settingsLink).toHaveAttribute("href", "/settings");
    expect(settingsLink).toHaveAttribute("title", "goToSettings");
  });


  it("refreshes memory health after single delete completes", async () => {
    const user = userEvent.setup();
    const onMemoryHealthRefresh = vi.fn().mockResolvedValue(undefined);
    mockMessages = [makeMessage("msg-1", "assistant", "Delete target")];
    mockDeleteMessage.mockResolvedValueOnce(undefined);

    render(
      <MessageList
        conversationId="conv-1"
        onMemoryHealthRefresh={onMemoryHealthRefresh}
      />,
    );

    await user.click(getMessageActionButton("delete"));
    await user.click(screen.getAllByRole("button", { name: "delete" }).at(-1)!);

    await waitFor(() => {
      expect(onMemoryHealthRefresh).toHaveBeenCalledTimes(1);
    });
  });

  it("refreshes memory health after range delete completes", async () => {
    const user = userEvent.setup();
    const onMemoryHealthRefresh = vi.fn().mockResolvedValue(undefined);
    mockMessages = [
      makeMessage("msg-1", "user", "First"),
      makeMessage("msg-2", "assistant", "Second"),
    ];
    mockDeleteMessagesFrom.mockResolvedValueOnce(2);

    render(
      <MessageList
        conversationId="conv-1"
        onMemoryHealthRefresh={onMemoryHealthRefresh}
      />,
    );

    await user.click(getMessageActionButton("deleteFromHere"));
    await user.click(screen.getAllByRole("button", { name: "delete" }).at(-1)!);
    await user.click(screen.getAllByRole("button", { name: "deleteFromHere" }).at(-1)!);

    await waitFor(() => {
      expect(onMemoryHealthRefresh).toHaveBeenCalledTimes(1);
    });
  });

});
