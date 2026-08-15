import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Conversation } from "@/stores/chat-store";

const chatStoreState = {
  currentConversationId: null as string | null,
  currentConversation: null as Conversation | null,
  sending: false,
  lastTokenUsage: null,
  setMemoryVisibility: vi.fn(),
  sendMessage: vi.fn(),
  selectConversation: vi.fn(),
  conversations: [
    {
      id: "conv-2",
      character_id: "char-1",
      title: "Latest conversation",
      status: "active",
      last_message_content: "Most recent page",
      message_count: 4,
      user_profile_id: "profile-1",
      user_profile_name: "Archive profile",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-02-01T10:00:00Z",
    },
    {
      id: "conv-1",
      character_id: "char-1",
      title: "Older conversation",
      status: "active",
      last_message_content: "Older page",
      message_count: 2,
      user_profile_id: "profile-1",
      user_profile_name: "Archive profile",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-15T10:00:00Z",
    },
  ],
};

vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => (key: string) => `${ns}.${key}`,
}));

vi.mock("next/dynamic", () => ({
  default: () => () => <div data-testid="dynamic-stub" />,
}));

vi.mock("@/hooks/use-auth-guard", () => ({
  useAuthGuard: () => true,
}));

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({
    profiles: [
      {
        id: "profile-1",
        username: "Archive profile",
        avatar_url: null,
        persona: "Initial persona",
        signature: null,
        birthday: null,
        is_default: true,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ],
    refresh: vi.fn(),
  }),
}));

vi.mock("@/hooks/use-characters", () => ({
  useCharacters: () => ({
    characters: [
      {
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
      },
    ],
    refresh: vi.fn(),
  }),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: typeof chatStoreState) => unknown) => selector(chatStoreState),
}));

vi.mock("@/hooks/use-auto-table-fill", () => ({ useAutoTableFill: vi.fn() }));
vi.mock("@/hooks/use-memory-health", () => ({
  useMemoryHealth: () => ({ health: null, loading: false, error: null, fetchHealth: vi.fn() }),
}));

vi.mock("@/components/app-layout", () => ({
  AppLayout: ({ children, mobileShowChat }: { children: React.ReactNode; mobileShowChat: boolean }) => (
    <div data-testid="app-layout" data-mobile-show-chat={String(mobileShowChat)}>{children}</div>
  ),
}));

vi.mock("@/components/contact-list", () => ({
  ContactList: () => <div data-testid="contact-list" />,
}));

vi.mock("@/components/chat/chat-page-views", () => ({
  ChatOnboardingState: ({
    tc,
    latestConversation,
    resumeError,
    resumingLatestConversation,
    onResumeLatestConversation,
  }: {
    tc: (key: string) => string;
    latestConversation: { title?: string | null } | null;
    resumeError?: string;
    resumingLatestConversation?: boolean;
    onResumeLatestConversation?: () => void;
  }) => (
    <div>
      <h2>{tc("resumeConversationTitle")}</h2>
      <p>{tc("resumeConversationDesc")}</p>
      {latestConversation?.title ? <span>{latestConversation.title}</span> : null}
      {resumeError ? <p role="alert">{resumeError}</p> : null}
      {onResumeLatestConversation ? (
        <button
          disabled={resumingLatestConversation}
          aria-busy={resumingLatestConversation}
          onClick={onResumeLatestConversation}
        >
          {resumingLatestConversation
            ? tc("resumingConversation")
            : tc("resumeConversationAction")}
        </button>
      ) : null}
    </div>
  ),
  DesktopChatView: ({
    conv,
    onOpenSettings,
  }: {
    conv?: Conversation;
    onOpenSettings: (characterId?: string) => void;
  }) => (
    <div data-testid="desktop-chat" data-conversation-id={conv?.id}>
      <span>desktop-chat</span>
      <button onClick={() => onOpenSettings("char-1")}>open-character-settings</button>
    </div>
  ),
  MobileChatView: () => <div>mobile-chat</div>,
  MobileSwipeContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/components/character-settings-panel", () => ({ CharacterSettingsPanel: () => null }));
vi.mock("@/components/character-dialog", () => ({ CharacterDialog: () => null }));
vi.mock("@/components/ui/sheet", () => ({
  Sheet: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetContent: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetHeader: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetTitle: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

import Home from "@/app/page";

describe("Home page archive onboarding", () => {
  beforeEach(() => {
    chatStoreState.currentConversationId = null;
    chatStoreState.currentConversation = null;
    chatStoreState.setMemoryVisibility.mockReset();
    chatStoreState.selectConversation.mockReset();
    chatStoreState.selectConversation.mockResolvedValue("applied");
  });

  afterEach(() => {
    vi.mocked(window.matchMedia).mockClear();
  });

  it("shows continuation-first onboarding for existing users and resumes the latest conversation", async () => {
    const user = userEvent.setup();
    render(<Home />);

    expect(screen.getByRole("heading", { name: "contacts.resumeConversationTitle" })).toBeInTheDocument();
    expect(screen.getByText("contacts.resumeConversationDesc")).toBeInTheDocument();
    expect(screen.getByText("Latest conversation")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "contacts.resumeConversationAction" }));

    expect(chatStoreState.selectConversation).toHaveBeenCalledWith("conv-2");
    expect(screen.getByTestId("app-layout")).toHaveAttribute("data-mobile-show-chat", "true");
  });

  it("mounts only the desktop chat surface after resuming on a desktop viewport", async () => {
    const user = userEvent.setup();
    chatStoreState.selectConversation.mockImplementationOnce(async (conversationId: string) => {
      chatStoreState.currentConversationId = conversationId;
      chatStoreState.currentConversation = chatStoreState.conversations[0];
      return "applied";
    });

    render(<Home />);
    await user.click(screen.getByRole("button", { name: "contacts.resumeConversationAction" }));

    expect(await screen.findByTestId("desktop-chat")).toBeInTheDocument();
    expect(screen.queryByText("mobile-chat")).not.toBeInTheDocument();
  });

  it("shows a concrete resume failure when the latest conversation cannot be opened", async () => {
    const user = userEvent.setup();
    chatStoreState.selectConversation.mockRejectedValueOnce(new Error("resume denied"));

    render(<Home />);

    await user.click(screen.getByRole("button", { name: "contacts.resumeConversationAction" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("resume denied");
    });
    expect(chatStoreState.selectConversation).toHaveBeenCalledWith("conv-2");
    expect(screen.getByTestId("app-layout")).toHaveAttribute("data-mobile-show-chat", "false");
  });

  it("does not enter mobile chat when resuming is superseded", async () => {
    const user = userEvent.setup();
    chatStoreState.selectConversation.mockResolvedValueOnce("superseded");

    render(<Home />);
    await user.click(screen.getByRole("button", { name: "contacts.resumeConversationAction" }));

    await waitFor(() => {
      expect(chatStoreState.selectConversation).toHaveBeenCalledWith("conv-2");
    });
    expect(screen.getByTestId("app-layout")).toHaveAttribute("data-mobile-show-chat", "false");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("renders current metadata that is outside the active conversation list", () => {
    const archivedConversation: Conversation = {
      ...chatStoreState.conversations[0],
      id: "conv-archived",
      status: "archived",
    };
    chatStoreState.currentConversationId = archivedConversation.id;
    chatStoreState.currentConversation = archivedConversation;

    render(<Home />);

    expect(screen.getByTestId("desktop-chat")).toHaveAttribute(
      "data-conversation-id",
      archivedConversation.id,
    );
  });

  it("names the desktop character settings region", async () => {
    const user = userEvent.setup();
    chatStoreState.currentConversationId = "conv-2";

    render(<Home />);

    await user.click(screen.getByRole("button", { name: "open-character-settings" }));

    expect(screen.getByRole("region", { name: "chat.characterSettings" })).toBeInTheDocument();
  });
});
