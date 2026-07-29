import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "../mocks/server";
import { invalidateUserProfileCache } from "@/hooks/use-user-profiles";
import type { Conversation } from "@/stores/chat-store";

let profilesState = [
  {
    id: "profile-1",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    username: "Archive profile",
    avatar_url: null,
    persona: "Initial persona",
    signature: null,
    birthday: null,
    is_default: true,
  },
];

const chatStoreState = {
  currentConversationId: "conv-2" as string | null,
  currentConversation: null as Conversation | null,
  sending: false,
  lastTokenUsage: null,
  setMemoryVisibility: vi.fn(),
  sendMessage: vi.fn(),
  selectConversation: vi.fn(),
  updateConversation: vi.fn(),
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
  ],
};

vi.mock("next/dynamic", () => ({
  default: () => () => <div data-testid="dynamic-stub" />,
}));

vi.mock("@/hooks/use-auth-guard", () => ({
  useAuthGuard: () => true,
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
  AppLayout: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

vi.mock("@/components/contact-list", () => ({
  ContactList: () => <div data-testid="contact-list" />,
}));

vi.mock("@/components/character-settings-panel", () => ({ CharacterSettingsPanel: () => null }));
vi.mock("@/components/character-dialog", () => ({ CharacterDialog: () => null }));
vi.mock("@/components/ui/sheet", () => ({
  Sheet: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetContent: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetHeader: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetTitle: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

vi.mock("framer-motion", () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  motion: {
    div: ({
      children,
      drag: _drag,
      dragConstraints: _dragConstraints,
      dragElastic: _dragElastic,
      layoutId: _layoutId,
      ...props
    }: React.ComponentProps<"div"> & {
      drag?: unknown;
      dragConstraints?: unknown;
      dragElastic?: unknown;
      layoutId?: unknown;
    }) => {
      void _drag;
      void _dragConstraints;
      void _dragElastic;
      void _layoutId;
      return <div {...props}>{children}</div>;
    },
    section: ({
      children,
      drag: _drag,
      dragConstraints: _dragConstraints,
      dragElastic: _dragElastic,
      layoutId: _layoutId,
      ...props
    }: React.ComponentProps<"section"> & {
      drag?: unknown;
      dragConstraints?: unknown;
      dragElastic?: unknown;
      layoutId?: unknown;
    }) => {
      void _drag;
      void _dragConstraints;
      void _dragElastic;
      void _layoutId;
      return <section {...props}>{children}</section>;
    },
  },
  useMotionValue: (value: number) => value,
  useTransform: () => 0,
  useReducedMotion: () => true,
}));

vi.mock("@/components/memory-hud", () => ({
  MemoryHUD: () => <div data-testid="memory-hud" />,
}));

vi.mock("@/components/memory-status-strip", () => ({
  MemoryStatusStrip: () => <div data-testid="memory-status-strip" />,
}));

vi.mock("@/components/chat/memory-health-notice", () => ({
  MemoryHealthNotice: () => null,
}));

vi.mock("@/components/token-display", () => ({
  TokenDisplay: () => <div data-testid="token-display" />,
}));

vi.mock("@/components/chat/scheme-model-warning", () => ({
  SchemeModelWarning: () => null,
}));

vi.mock("@/components/chat/message-list", () => ({
  MessageList: ({ userProfileName }: { userProfileName?: string | null }) => (
    <div data-testid="message-list-profile-name">{userProfileName}</div>
  ),
}));

vi.mock("@/components/avatar-uploader", () => ({
  AvatarUploader: () => <div data-testid="avatar-uploader" />,
}));

import Home from "@/app/page";

describe("Home profile editor flow", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
    invalidateUserProfileCache();
    chatStoreState.currentConversation = chatStoreState.conversations[0];
    profilesState = [
      {
        id: "profile-1",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        username: "Archive profile",
        avatar_url: null,
        persona: "Initial persona",
        signature: null,
        birthday: null,
        is_default: true,
      },
    ];

    server.use(
      http.get("/api/v1/user-profiles", () => HttpResponse.json(profilesState)),
      http.patch("/api/v1/user-profiles/:id", async ({ params, request }) => {
        const body = await request.json() as Record<string, unknown>;
        profilesState = profilesState.map((profile) =>
          profile.id === params.id
            ? {
                ...profile,
                ...body,
                updated_at: "2026-03-24T16:00:00Z",
              }
            : profile
        );

        return HttpResponse.json(
          profilesState.find((profile) => profile.id === params.id) ?? null
        );
      }),
    );
  });

  it("opens from the real header selector and refreshes the visible profile name after save", async () => {
    const user = userEvent.setup();
    render(<Home />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Archive profile/i })).toBeInTheDocument();
    });
    expect(screen.getByTestId("message-list-profile-name")).toHaveTextContent("Archive profile");

    await user.click(screen.getByRole("button", { name: /Archive profile/i }));
    await user.click(await screen.findByRole("button", { name: "editCurrentProfile" }));

    const usernameInput = await screen.findByRole("textbox", { name: "username" });
    expect(usernameInput).toHaveValue("Archive profile");
    await user.clear(usernameInput);
    await user.type(usernameInput, "Updated profile");
    await user.click(screen.getByRole("button", { name: "save" }));

    await waitFor(() => {
      expect(screen.queryByLabelText("username")).not.toBeInTheDocument();
    });
    expect(await screen.findByRole("button", { name: /Updated profile/i })).toBeInTheDocument();
    expect(screen.getByTestId("message-list-profile-name")).toHaveTextContent("Updated profile");
  });
});
