import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect, useState } from "react";
import type { ComponentProps } from "react";
import {
  ChatOnboardingState,
  DesktopChatView,
  MobileChatView,
} from "@/components/chat/chat-page-views";
import type { MemoryHealthSummary } from "@/hooks/use-memory-health";
import type { Character } from "@/hooks/use-characters";
import type {
  Conversation,
  SendMessagePayload,
  SendMessageReceipt,
} from "@/stores/chat-store";

const mockMessageList = vi.fn();
const mockConversationProfileSelector = vi.fn();

vi.mock("@/components/chat/conversation-profile-selector", () => ({
  ConversationProfileSelector: (props: unknown) => {
    mockConversationProfileSelector(props);
    return <div data-testid="conversation-profile-selector" />;
  },
}));

vi.mock("@/components/memory-hud", () => ({
  MemoryHUD: () => <div data-testid="memory-hud" />,
}));

vi.mock("@/components/memory-status-strip", () => ({
  MemoryStatusStrip: () => <div data-testid="memory-status-strip" />,
}));

vi.mock("@/components/chat/memory-health-notice", () => ({
  MemoryHealthNotice: ({
    onOpenRebuild,
    onRetry,
  }: {
    onOpenRebuild?: () => void;
    onRetry?: () => void | Promise<unknown>;
  }) => (
    <div>
      <button type="button" data-testid="memory-health-notice" onClick={onOpenRebuild}>
        memory-health-notice
      </button>
      <button type="button" data-testid="memory-health-retry" onClick={() => void onRetry?.()}>
        memory-health-retry
      </button>
    </div>
  ),
}));

vi.mock("@/components/token-display", () => ({
  TokenDisplay: ({ className }: { className?: string }) => (
    <div data-testid="token-display" className={className} />
  ),
}));

vi.mock("@/components/chat/scheme-model-warning", () => ({
  SchemeModelWarning: () => <div data-testid="scheme-model-warning" />,
}));

vi.mock("@/components/chat/message-list", () => ({
  MessageList: (props: unknown) => {
    mockMessageList(props);
    return <div data-testid="message-list" />;
  },
}));

const mockCharacter: Character = {
  id: "char-1",
  name: "Alice",
  avatar_url: null,
  is_default: true,
  embedding_model: null,
  embedding_dim: 1536,
  memory_recall_enabled: true,
  memory_write_enabled: true,
  memory_recall_visible_in_chat: true,
  memory_write_visible_in_chat: true,
  prompt_template_id: null,
  diary_template_id: null,
  moment_template_id: null,
  chat_scheme_id: null,
  diary_scheme_id: null,
  moment_scheme_id: null,
  diary_enabled: false,
  diary_auto_rule: { time: "23:00" },
  moment_enabled: false,
  moment_auto_rule: {
    mode: "fixed_time",
    daily_max_posts: 1,
    fixed_time: { time: "20:00" },
    probability: { interval_minutes: 60, probability: 0.3 },
    random_window: { start_time: "09:00", end_time: "22:00", posts_per_day: 1 },
  },
  festivals_enabled: true,
  memory_recall_config: {
    vector_max_distance: 0.85,
    characters_recall_k: 8,
    events_recall_k: 12,
    tasks_recall_k: 8,
    characters_keep_k: 4,
    events_keep_k: 7,
    tasks_keep_k: 4,
    chat_recall_k: 10,
    chat_keep_k: 5,
    chunk_context_enabled: true,
    chunk_context_keep_k: 4,
    recent_summary_skip_turns: 10,
    recent_summary_load_turns: 12,
    recent_summary_keep_k: 6,
  },
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const staleHealth: MemoryHealthSummary = {
  character_id: "char-1",
  is_stale: true,
  stale_tables: ["world_anchor"],
  tables: [
    {
      table_name: "world_anchor",
      status: "stale",
      reason: "message_deleted",
      updated_at: "2026-01-01T00:00:00Z",
      source: "message_delete_stale",
    },
  ],
};

const mockConversation: Conversation = {
  id: "conv-1",
  character_id: "char-1",
  title: "Chat with Alice",
  status: "active",
  last_message_content: null,
  message_count: 0,
  user_profile_id: "profile-1",
  user_profile_name: "Work Mode",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-02-01T12:00:00Z",
};

function ChatInputStub({
  onSend,
}: {
  onSend: (payload: SendMessagePayload) => Promise<SendMessageReceipt>;
}) {
  return (
    <button type="button" onClick={() => void onSend({ content: "hello" })}>
      send
    </button>
  );
}

function buildDesktopProps(
  overrides: Partial<ComponentProps<typeof DesktopChatView>> = {}
): ComponentProps<typeof DesktopChatView> {
  return {
    conversationId: mockConversation.id,
    conv: mockConversation,
    character: mockCharacter,
    ChatInputComponent: ChatInputStub,
    sendMessage: vi.fn(),
    cancelGeneration: vi.fn(),
    canCancelGeneration: true,
    sending: false,
    lastTokenUsage: null,
    t: ((key: string) => key) as ComponentProps<typeof DesktopChatView>["t"],
    onMemoryOpen: vi.fn(),
    onOpenSettings: vi.fn(),
    showRightPanel: false,
    onToggleLeftPanel: vi.fn(),
    leftPanelCollapsed: false,
    canToggleLeftPanel: true,
    memoryHealth: null,
    memoryHealthLoading: false,
    memoryHealthError: null,
    onOpenMemoryRebuild: vi.fn(),
    ...overrides,
  };
}

const contactMessages = {
  onboardingEyebrow: "Relationship entry",
  noCharacters: "Create a character first",
  noCharactersDesc: "Create your first character, then continue by opening a conversation.",
  createCharacterAction: "Create first character",
  createCharacterHint: "After creating a character, choose a profile and open the first conversation.",
  noConversations: "No conversations yet",
  noConversationsDesc: "Create the first conversation for a character before you start chatting.",
  createCharacter: "Create character",
  firstConversationHint: "Start from the new conversation action beside a character.",
  recentConversationBadge: "Recently updated",
  resumeConversationTitle: "Return to the latest conversation",
  resumeConversationDesc: "Keep the existing tone, memory, and identity context.",
  resumeConversationAction: "Continue conversation",
  resumingConversation: "Opening...",
  resumeConversationFallback: "No messages yet. Open it and write the first line.",
  newChat: "New Chat",
} as const;

const tc = ((key: keyof typeof contactMessages) => contactMessages[key] ?? key) as ComponentProps<
  typeof ChatOnboardingState
>["tc"];

describe("Chat page views", () => {
  it("forwards generation cancellation to the desktop composer", async () => {
    const user = userEvent.setup();
    const cancelGeneration = vi.fn();
    function GeneratingInput({
      onStop,
      generating,
    }: {
      onStop?: () => void;
      generating?: boolean;
    }) {
      return generating ? (
        <button type="button" onClick={onStop}>stop generation</button>
      ) : null;
    }

    render(
      <DesktopChatView
        {...buildDesktopProps({
          ChatInputComponent: GeneratingInput,
          sending: true,
          cancelGeneration,
        })}
      />,
    );

    await user.click(screen.getByRole("button", { name: "stop generation" }));

    expect(cancelGeneration).toHaveBeenCalledOnce();
  });

  it("forwards memory health refresh to desktop message list", () => {
    const onMemoryHealthRefresh = vi.fn();

    render(
      <DesktopChatView
        {...buildDesktopProps({
          onMemoryHealthRefresh,
        })}
      />,
    );

    expect(mockMessageList).toHaveBeenCalled();
    expect(mockMessageList).toHaveBeenLastCalledWith(
      expect.objectContaining({
        onMemoryHealthRefresh,
      }),
    );
  });

  it("forwards memory health refresh to mobile message list", () => {
    const onMemoryHealthRefresh = vi.fn();

    render(
      <MobileChatView
        {...buildDesktopProps({
          onMemoryHealthRefresh,
        })}
      />,
    );

    expect(mockMessageList).toHaveBeenCalled();
    expect(mockMessageList).toHaveBeenLastCalledWith(
      expect.objectContaining({
        onMemoryHealthRefresh,
      }),
    );
  });

  it("renders custom onboarding copy", () => {
    render(
      <ChatOnboardingState
        title="Select a conversation"
        description="Choose one from the left to continue."
      />
    );

    expect(screen.getByText("Select a conversation")).toBeInTheDocument();
    expect(screen.getByText("Choose one from the left to continue.")).toBeInTheDocument();
  });

  it("renders optional onboarding action and triggers callback", async () => {
    const user = userEvent.setup();
    const onAction = vi.fn();

    render(
      <ChatOnboardingState
        title="Create your first character"
        description="Start by creating a character."
        actionLabel="Create character"
        onAction={onAction}
      />
    );

    const actionButton = screen.getByRole("button", { name: "Create character" });
    expect(actionButton).toHaveAttribute("type", "button");
    expect(actionButton).toHaveAttribute("title", "Create character");
    await user.click(actionButton);

    expect(onAction).toHaveBeenCalledTimes(1);
  });

  it("uses the messaging accent for the no-character onboarding state", () => {
    const onCreateCharacter = vi.fn();
    const { container } = render(
      <ChatOnboardingState
        tc={tc}
        hasCharacters={false}
        onCreateCharacter={onCreateCharacter}
      />
    );

    const iconShell = container.querySelector("svg.lucide-sparkles")?.parentElement;
    const createButton = screen.getByRole("button", { name: "Create first character" });

    expect(iconShell?.className).toContain("bg-[color:var(--chat-selected)]");
    expect(iconShell?.className).toContain("text-[color:var(--chat-accent-strong)]");
    expect(createButton).toHaveAttribute("type", "button");
    expect(createButton).toHaveAttribute("title", "Create first character");
  });

  it("renders the first-conversation recovery state when characters exist without conversations", async () => {
    const user = userEvent.setup();
    const onCreateCharacter = vi.fn();

    render(
      <ChatOnboardingState
        tc={tc}
        hasCharacters
        latestConversation={null}
        onCreateCharacter={onCreateCharacter}
      />,
    );

    expect(screen.getByText("Relationship entry")).toBeInTheDocument();
    expect(screen.getByText("No conversations yet")).toBeInTheDocument();
    expect(
      screen.getByText("Create the first conversation for a character before you start chatting."),
    ).toBeInTheDocument();

    const createButton = screen.getByRole("button", { name: "Create character" });
    expect(createButton).toHaveAttribute("type", "button");
    expect(createButton).toHaveAttribute("title", "Create character");
    await user.click(createButton);

    expect(onCreateCharacter).toHaveBeenCalledTimes(1);
  });

  it("renders latest conversation context and resumes it from onboarding", async () => {
    const user = userEvent.setup();
    const onResumeLatestConversation = vi.fn();

    render(
      <ChatOnboardingState
        tc={tc}
        hasCharacters
        latestConversation={{
          ...mockConversation,
          title: "Evening check-in",
          last_message_content: "See you after dinner.",
        }}
        latestConversationCharacter={mockCharacter}
        onResumeLatestConversation={onResumeLatestConversation}
      />,
    );

    expect(screen.getByText("Recently updated")).toBeInTheDocument();
    expect(screen.getByText("Return to the latest conversation")).toBeInTheDocument();
    expect(screen.getByText("Evening check-in")).toBeInTheDocument();
    expect(screen.getByText("Alice")).toBeInTheDocument();
    expect(screen.getByText("See you after dinner.")).toBeInTheDocument();

    const resumeButton = screen.getByRole("button", { name: "Continue conversation" });
    expect(resumeButton).toHaveAttribute("type", "button");
    expect(resumeButton).toHaveAttribute("title", "Continue conversation");
    await user.click(resumeButton);

    expect(onResumeLatestConversation).toHaveBeenCalledTimes(1);
  });

  it("shows resume failure and disables the latest conversation action while opening", () => {
    render(
      <ChatOnboardingState
        tc={tc}
        hasCharacters
        latestConversation={{
          ...mockConversation,
          title: "Evening check-in",
          last_message_content: "See you after dinner.",
        }}
        latestConversationCharacter={mockCharacter}
        resumeError="resume denied"
        resumingLatestConversation
        onResumeLatestConversation={vi.fn()}
      />,
    );

    const resumeAlert = screen.getByRole("alert", { name: "Return to the latest conversation" });
    const resumeError = screen.getByText("resume denied");
    expect(resumeAlert).toHaveAttribute("aria-describedby", resumeError.id);
    expect(resumeAlert).toHaveTextContent("resume denied");
    const button = screen.getByRole("button", { name: "Opening..." });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(button).toHaveAttribute("title", "Opening...");
  });

  it("keeps trust surfaces in the desktop header without repeating the user profile name", () => {
    const onOpenSettings = vi.fn();

    render(<DesktopChatView {...buildDesktopProps({ onOpenSettings })} />);

    expect(screen.getByText("Alice")).toBeInTheDocument();
    const settingsButton = screen.getByRole("button", { name: "Alice - goToSettings" });
    expect(settingsButton).toHaveAttribute("type", "button");
    expect(settingsButton).toHaveAttribute("title", "Alice - goToSettings");
    expect(screen.getByTestId("conversation-profile-selector")).toBeInTheDocument();
    expect(mockConversationProfileSelector).toHaveBeenLastCalledWith(
      expect.objectContaining({
        conversationId: "conv-1",
        currentProfileId: "profile-1",
        currentProfileName: "Work Mode",
      }),
    );
    expect(screen.queryByText("Work Mode")).not.toBeInTheDocument();
    const collapseButton = screen.getByRole("button", { name: "collapsePanel" });
    expect(collapseButton).toHaveAttribute("type", "button");
    expect(collapseButton).toHaveAttribute("title", "collapsePanel");
    expect(screen.getByTestId("desktop-chat-header").className).toContain("min-h-[68px]");
    expect(screen.getByTestId("desktop-chat-header-shell")).toHaveClass("chat-header-dock");
    expect(screen.getByTestId("desktop-chat-header")).toHaveClass("chat-header-surface", "rounded-2xl");
    const statusRow = screen.getByTestId("desktop-archive-status");
    expect(statusRow).toHaveClass("theme-archive-status-surface");
    expect(statusRow.className).toContain("overflow-hidden");
    const tokenDisplay = within(statusRow).getByTestId("token-display");
    expect(tokenDisplay).toHaveClass("theme-archive-accent-surface");
    expect(within(statusRow).getByTestId("memory-hud")).toBeInTheDocument();
    expect(within(statusRow).getByTestId("memory-status-strip")).toBeInTheDocument();
    expect(screen.queryByText("online")).not.toBeInTheDocument();
  });

  it("titles the desktop panel expand control", () => {
    render(<DesktopChatView {...buildDesktopProps({ leftPanelCollapsed: true })} />);

    const expandButton = screen.getByRole("button", { name: "expandPanel" });
    expect(expandButton).toHaveAttribute("type", "button");
    expect(expandButton).toHaveAttribute("title", "expandPanel");
  });

  it("prefers refreshed currentProfileName for selector and message list", () => {
    render(
      <DesktopChatView
        {...buildDesktopProps({
          currentProfileName: "Refreshed Profile",
          conv: { ...mockConversation, user_profile_name: "Stale Profile" },
        })}
      />,
    );

    expect(mockConversationProfileSelector).toHaveBeenLastCalledWith(
      expect.objectContaining({
        currentProfileName: "Refreshed Profile",
      }),
    );
    expect(mockMessageList).toHaveBeenLastCalledWith(
      expect.objectContaining({
        userProfileName: "Refreshed Profile",
      }),
    );
  });

  it("remounts the desktop composer when the conversation changes", async () => {
    const user = userEvent.setup();
    const mountedConversations: Array<string | null> = [];

    function StatefulChatInput({ conversationId }: { conversationId?: string | null }) {
      const [label, setLabel] = useState("draft");

      useEffect(() => {
        mountedConversations.push(conversationId ?? null);
      }, [conversationId]);

      return (
        <button
          type="button"
          data-testid="composer-state"
          onClick={() => setLabel("edited")}
        >
          {label}:{conversationId}
        </button>
      );
    }

    const { rerender } = render(
      <DesktopChatView
        {...buildDesktopProps({
          ChatInputComponent: StatefulChatInput,
        })}
      />,
    );

    await user.click(screen.getByTestId("composer-state"));
    expect(screen.getByTestId("composer-state")).toHaveTextContent("edited:conv-1");

    rerender(
      <DesktopChatView
        {...buildDesktopProps({
          conversationId: "conv-2",
          conv: { ...mockConversation, id: "conv-2" },
          ChatInputComponent: StatefulChatInput,
        })}
      />,
    );

    expect(screen.getByTestId("composer-state")).toHaveTextContent("draft:conv-2");
    expect(mountedConversations).toEqual(["conv-1", "conv-2"]);
  });

  it("hides subtitle when profile name is missing", () => {
    render(
      <DesktopChatView
        {...buildDesktopProps({
          conv: { ...mockConversation, user_profile_name: "" },
        })}
      />
    );

    expect(screen.queryByText("online")).not.toBeInTheDocument();
  });

  it("renders memory health notice and forwards rebuild action", async () => {
    const user = (await import("@testing-library/user-event")).default.setup();
    const onOpenMemoryRebuild = vi.fn();

    render(
      <DesktopChatView
        {...buildDesktopProps({
          memoryHealth: staleHealth,
          onOpenMemoryRebuild,
        })}
      />,
    );

    await user.click(screen.getByTestId("memory-health-notice"));
    expect(onOpenMemoryRebuild).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["desktop", DesktopChatView],
    ["mobile", MobileChatView],
  ] as const)("forwards memory health retry through the %s notice", async (_viewport, View) => {
    const user = userEvent.setup();
    const onMemoryHealthRefresh = vi.fn();

    render(
      <View
        {...buildDesktopProps({
          memoryHealthError: "health endpoint unavailable",
          onMemoryHealthRefresh,
        })}
      />,
    );

    await user.click(screen.getByTestId("memory-health-retry"));
    expect(onMemoryHealthRefresh).toHaveBeenCalledTimes(1);
  });

  it("renders mobile archive status row without dropping trust surfaces", () => {
    render(<MobileChatView {...buildDesktopProps()} />);

    const statusRow = screen.getByTestId("mobile-archive-status");
    expect(statusRow).toHaveClass("theme-archive-status-surface");
    expect(statusRow.className).toContain("bg-[color:var(--chat-header-surface)]");
    expect(within(statusRow).getByTestId("token-display")).toHaveClass("theme-archive-accent-surface");
    expect(within(statusRow).getByTestId("memory-hud")).toBeInTheDocument();
    expect(within(statusRow).getByTestId("memory-status-strip")).toBeInTheDocument();
  });
});
