import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import type { ComponentProps } from "react";
import userEvent from "@testing-library/user-event";
import { ContactList } from "@/components/contact-list";
import type { Character } from "@/hooks/use-characters";
import type { Conversation } from "@/stores/chat-store";

// Mock framer-motion
vi.mock("@/components/motion", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/components/motion")>();
  return {
    ...actual,
    FadeIn: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
    AnimatedCollapse: ({ children, open }: { children: React.ReactNode; open: boolean }) =>
      open ? <div>{children}</div> : null,
  };
});

// Mock CharacterDialog (complex dialog component)
vi.mock("@/components/character-dialog", () => ({
  CharacterDialog: () => null,
}));

// Mock useUserProfiles
vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({ profiles: [], loading: false, refresh: vi.fn() }),
}));

// Mock next/navigation
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

// Character mock data (passed as props now)
const mockCharacters: Character[] = [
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
    memory_rerank_method: "disabled",
    memory_recall_config: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  },
  {
    id: "char-2",
    name: "Bob",
    avatar_url: null,
    is_default: false,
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
    memory_rerank_method: "disabled",
    memory_recall_config: null,
    created_at: "2026-01-02T00:00:00Z",
    updated_at: "2026-01-02T00:00:00Z",
  },
];

const mockRefreshCharacters = vi.fn();

const mockConversations: Conversation[] = [
  {
    id: "conv-1",
    character_id: "char-1",
    title: "Chat with Alice",
    status: "active",
    last_message_content: null,
    message_count: 0,
    user_profile_id: "profile-1",
    user_profile_name: "AliceProfile",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-02-01T12:00:00Z",
  },
];

const mockSelectConversation = vi.fn();
const mockCreateConversation = vi.fn();
const mockLoadConversations = vi.fn().mockResolvedValue(undefined);

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      conversations: mockConversations,
      currentConversationId: null,
      loadConversations: mockLoadConversations,
      selectConversation: mockSelectConversation,
      createConversation: mockCreateConversation,
    }),
}));

describe("ContactList", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  async function renderContactList(props: Partial<ComponentProps<typeof ContactList>> = {}) {
    render(
      <ContactList
        characters={mockCharacters}
        refreshCharacters={mockRefreshCharacters}
        {...props}
      />
    );
    await waitFor(() => {
      expect(mockLoadConversations).toHaveBeenCalledTimes(1);
    });
  }

  it("renders character list", async () => {
    await renderContactList();

    expect(screen.getByText("Alice")).toBeInTheDocument();
    expect(screen.getByText("Bob")).toBeInTheDocument();
  });

  it("calls onSelectConversation when a conversation sub-item is clicked", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    mockSelectConversation.mockResolvedValue(undefined);

    await renderContactList({ onSelectConversation: onSelect });

    // Click on the conversation sub-item "Chat with Alice" (not the character name)
    await user.click(screen.getByText("Chat with Alice"));

    expect(mockSelectConversation).toHaveBeenCalledWith("conv-1");
    expect(onSelect).toHaveBeenCalledWith("conv-1");
  });

  it("shows conversation title as preview text", async () => {
    await renderContactList();

    expect(screen.getByText("Chat with Alice")).toBeInTheDocument();
  });

  it("calls onEditCharacter when edit button is clicked", async () => {
    const user = userEvent.setup();
    const onEditCharacter = vi.fn();

    await renderContactList({ onEditCharacter });

    const editButton = screen.getAllByLabelText("Edit character")[0];
    await user.click(editButton);

    expect(onEditCharacter).toHaveBeenCalledWith("char-1");
  });
});
