import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor, within } from "@testing-library/react";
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
  CharacterDialog: ({ open, onSaved }: { open: boolean; onSaved: () => void }) =>
    open ? (
      <button type="button" onClick={onSaved}>
        character-dialog-saved
      </button>
    ) : null,
}));

// Mock useUserProfiles
let mockProfiles: Array<{ id: string; username: string; avatar_url: string | null; is_default?: boolean }> = [];

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({ profiles: mockProfiles, loading: false, refresh: vi.fn() }),
}));

// Mock next/navigation
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

// Character mock data (passed as props now)
const mockMemoryRecallConfig = {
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
};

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
    memory_recall_config: mockMemoryRecallConfig,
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
    memory_recall_config: mockMemoryRecallConfig,
    created_at: "2026-01-02T00:00:00Z",
    updated_at: "2026-01-02T00:00:00Z",
  },
];

const mockRefreshCharacters = vi.fn();
let mockCurrentConversationId: string | null = null;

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
let mockLoadConversations = vi.fn().mockResolvedValue("applied");

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      conversations: mockConversations,
      currentConversationId: mockCurrentConversationId,
      loadConversations: mockLoadConversations,
      selectConversation: mockSelectConversation,
      createConversation: mockCreateConversation,
    }),
}));

describe("ContactList", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  beforeEach(() => {
    vi.clearAllMocks();
    mockSelectConversation.mockReset();
    mockSelectConversation.mockResolvedValue("applied");
    mockCreateConversation.mockReset();
    mockLoadConversations = vi.fn().mockResolvedValue("applied");
    mockProfiles = [];
    mockCurrentConversationId = null;
    mockConversations[0].updated_at = "2026-02-01T12:00:00Z";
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

  function getPreparedConversationButton() {
    const profileSelector = screen.getByRole("combobox", { name: "selectProfile" });
    const preparationRow = profileSelector.parentElement;
    if (!preparationRow) throw new Error("Profile selector is missing its preparation row");
    return within(preparationRow).getByRole("button", { name: "newChat" });
  }

  it("renders character list", async () => {
    await renderContactList();

    expect(screen.getByText("Alice")).toBeInTheDocument();
    expect(screen.getByText("Bob")).toBeInTheDocument();
  });

  it("keeps contact controls mounted after the initial animation window", async () => {
    vi.useFakeTimers();
    render(
      <ContactList
        characters={mockCharacters}
        refreshCharacters={mockRefreshCharacters}
      />
    );
    await act(async () => {
      await Promise.resolve(mockLoadConversations.mock.results[0]?.value);
    });

    const initialControl = screen.getByTestId("new-conversation-row-char-1");
    act(() => vi.advanceTimersByTime(600));

    expect(screen.getByTestId("new-conversation-row-char-1")).toBe(initialControl);
  });

  it("calls onSelectConversation when a conversation sub-item is clicked", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    mockSelectConversation.mockResolvedValue("applied");

    await renderContactList({ onSelectConversation: onSelect });

    // Click on the conversation sub-item "Chat with Alice" (not the character name)
    await user.click(screen.getByText("Chat with Alice"));

    await waitFor(() => {
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-1");
      expect(onSelect).toHaveBeenCalledWith("conv-1");
    });
  });

  it("does not announce a superseded conversation selection as opened", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    mockSelectConversation.mockResolvedValueOnce("superseded");

    await renderContactList({ onSelectConversation: onSelect });
    await user.click(screen.getByTestId("conversation-item-conv-1"));

    await waitFor(() => {
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-1");
    });
    expect(onSelect).not.toHaveBeenCalled();
    expect(screen.queryByRole("alert", { name: "selectConversationFailed" })).not.toBeInTheDocument();
  });

  it("does not complete a pending conversation selection after unmount", async () => {
    const user = userEvent.setup();
    const selectRequest = createDeferred<"applied" | "superseded">();
    const onSelect = vi.fn();
    mockSelectConversation.mockReturnValueOnce(selectRequest.promise);

    const view = render(
      <ContactList
        characters={mockCharacters}
        refreshCharacters={mockRefreshCharacters}
        onSelectConversation={onSelect}
      />,
    );
    await waitFor(() => {
      expect(mockLoadConversations).toHaveBeenCalledTimes(1);
    });

    await user.click(screen.getByTestId("conversation-item-conv-1"));
    await waitFor(() => {
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-1");
    });
    view.unmount();

    await act(async () => {
      selectRequest.resolve("applied");
      await selectRequest.promise;
    });

    expect(onSelect).not.toHaveBeenCalled();
  });

  it("shows the concrete load failure when conversations cannot be loaded", async () => {
    mockLoadConversations.mockRejectedValueOnce(new Error("Conversation index unavailable"));

    await renderContactList();

    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "loadConversationsFailed" });
      expect(alert).toHaveAccessibleDescription("Conversation index unavailable");
      expect(alert).toHaveTextContent("Conversation index unavailable");
    });
  });

  it("retries a failed conversation load once and clears the error after success", async () => {
    const user = userEvent.setup();
    const retryRequest = createDeferred<"applied" | "superseded">();
    mockLoadConversations
      .mockRejectedValueOnce(new Error("Conversation index unavailable"))
      .mockReturnValueOnce(retryRequest.promise);

    await renderContactList();

    const retryButton = await screen.findByRole("button", {
      name: "retryLoadConversations",
    });
    await user.click(retryButton);

    expect(retryButton).toBeDisabled();
    expect(retryButton).toHaveAttribute("aria-busy", "true");
    expect(retryButton).toHaveAccessibleName("retryingLoadConversations");
    await user.click(retryButton);
    expect(mockLoadConversations).toHaveBeenCalledTimes(2);

    await act(async () => {
      retryRequest.resolve("applied");
      await retryRequest.promise;
    });

    await waitFor(() => {
      expect(screen.queryByRole("alert", { name: "loadConversationsFailed" })).not.toBeInTheDocument();
    });
  });

  it("ignores a stale load failure after the conversation loader changes", async () => {
    const staleRequest = createDeferred<"applied" | "superseded">();
    mockLoadConversations = vi.fn().mockReturnValueOnce(staleRequest.promise);
    const view = render(
      <ContactList characters={mockCharacters} refreshCharacters={mockRefreshCharacters} />,
    );
    await waitFor(() => {
      expect(mockLoadConversations).toHaveBeenCalledTimes(1);
    });

    const latestLoader = vi.fn().mockResolvedValue("applied");
    mockLoadConversations = latestLoader;
    view.rerender(
      <ContactList characters={mockCharacters} refreshCharacters={mockRefreshCharacters} />,
    );
    await waitFor(() => {
      expect(latestLoader).toHaveBeenCalledTimes(1);
    });

    await act(async () => {
      staleRequest.reject(new Error("stale conversation load failure"));
      await staleRequest.promise.catch(() => undefined);
    });

    expect(screen.queryByText("stale conversation load failure")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert", { name: "loadConversationsFailed" })).not.toBeInTheDocument();
  });

  it.each([
    ["without a previous error", false],
    ["while retrying a previous error", true],
  ])("keeps an explicit retry path when a load is superseded %s", async (_case, retry) => {
    const user = userEvent.setup();
    if (retry) {
      mockLoadConversations = vi.fn()
        .mockRejectedValueOnce(new Error("Conversation index unavailable"))
        .mockResolvedValueOnce("superseded");
    } else {
      mockLoadConversations = vi.fn().mockResolvedValueOnce("superseded");
    }

    await renderContactList();
    if (retry) {
      await user.click(await screen.findByRole("button", {
        name: "retryLoadConversations",
      }));
    }

    const alert = await screen.findByRole("alert", { name: "loadConversationsFailed" });
    expect(alert).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "retryLoadConversations" })).toBeEnabled();
  });

  it("shows a character-save conversation refresh failure without an unhandled rejection", async () => {
    const user = userEvent.setup();

    await renderContactList();
    mockLoadConversations.mockRejectedValueOnce(new Error("Saved character refresh failed"));

    await user.click(screen.getByRole("button", { name: "newChat" }));
    await user.click(screen.getByRole("button", { name: "character-dialog-saved" }));

    expect(mockRefreshCharacters).toHaveBeenCalledTimes(1);
    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "loadConversationsFailed" });
      expect(alert).toHaveAccessibleDescription("Saved character refresh failed");
    });
  });

  it("shows the concrete select failure when opening a conversation fails", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    mockSelectConversation.mockRejectedValueOnce(new Error("Conversation disappeared"));

    await renderContactList({ onSelectConversation: onSelect });
    await user.click(screen.getByTestId("conversation-item-conv-1"));

    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "selectConversationFailed" });
      expect(alert).toHaveAccessibleDescription("Conversation disappeared");
      expect(alert).toHaveTextContent("Conversation disappeared");
    });
    expect(onSelect).not.toHaveBeenCalled();
  });

  it("keeps the character row focused on the AI name only", async () => {
    await renderContactList();

    const characterRow = screen.getByTestId("character-row-char-1");

    expect(within(characterRow).getByText("Alice")).toBeInTheDocument();
    expect(characterRow).not.toHaveTextContent("AliceProfile");
    expect(characterRow).not.toHaveTextContent(/ago|yesterday|today/i);
    expect(screen.getByTestId("conversation-item-conv-1")).toHaveTextContent("AliceProfile");
  });

  it("keeps character group and conversation action hierarchy distinct", async () => {
    await renderContactList();

    expect(screen.getByTestId("character-row-char-1")).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByTestId("conversation-item-conv-1")).toBeInTheDocument();
    const newConversationRow = screen.getByTestId("new-conversation-row-char-1");

    expect(newConversationRow).toBeInTheDocument();
    expect(newConversationRow.className).toContain("h-8");
    expect(newConversationRow.className).toContain("bg-background/38");
    expect(newConversationRow.className).toContain("hover:bg-background/56");
  });

  it("shows the active conversation as a child row within its character group", async () => {
    mockCurrentConversationId = "conv-1";

    await renderContactList();

    const conversationRow = screen.getByTestId("conversation-item-conv-1");
    expect(conversationRow).toHaveClass("bg-background/60");
    expect(conversationRow.style.boxShadow).toContain("inset 0 0 0 1px");
    expect(screen.getByTestId("character-row-char-1")).toHaveAttribute("aria-expanded", "true");
  });

  it("calls onEditCharacter when edit button is clicked", async () => {
    const user = userEvent.setup();
    const onEditCharacter = vi.fn();

    await renderContactList({ onEditCharacter });

    const editButton = screen.getAllByLabelText("editCharacter")[0];
    await user.click(editButton);

    expect(onEditCharacter).toHaveBeenCalledWith("char-1");
  });

  it("shows a profile recovery path when starting a conversation without available profiles", async () => {
    const user = userEvent.setup();

    await renderContactList();

    await user.click(screen.getByTestId("new-conversation-row-char-1"));

    expect(screen.getByTestId("profile-required-row-char-1")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "createProfile" })).toHaveAttribute(
      "href",
      "/settings?panel=profile",
    );
  });

  it("creates a grouped conversation after choosing a profile", async () => {
    const user = userEvent.setup();
    mockProfiles = [
      { id: "profile-1", username: "AliceProfile", avatar_url: null, is_default: true },
      { id: "profile-2", username: "Archive", avatar_url: null },
    ];
    mockCreateConversation.mockResolvedValue({ id: "conv-new" });
    mockSelectConversation.mockResolvedValue("applied");

    await renderContactList();

    await user.click(screen.getByTestId("new-conversation-row-char-1"));
    const profileSelector = screen.getByRole("combobox", { name: "selectProfile" });
    await user.click(profileSelector);
    await user.keyboard("{ArrowDown}{Enter}");
    await waitFor(() => {
      expect(screen.getByRole("combobox", { name: "selectProfile" })).toHaveTextContent("Archive");
    });
    const createButton = getPreparedConversationButton();
    await waitFor(() => {
      expect(createButton).toBeEnabled();
    });
    await user.click(createButton);

    await waitFor(() => {
      expect(mockCreateConversation).toHaveBeenCalledWith(
        "char-1",
        expect.stringMatching(/^Alice \d{4}-\d{2}-\d{2} \d{2}:\d{2}$/),
        "profile-2",
      );
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-new");
    });
  });

  it("keeps the profile selector open and shows the concrete create failure", async () => {
    const user = userEvent.setup();
    mockProfiles = [
      { id: "profile-1", username: "AliceProfile", avatar_url: null, is_default: true },
    ];
    mockCreateConversation.mockRejectedValueOnce(new Error("Profile mismatch"));

    await renderContactList();

    await user.click(screen.getByTestId("new-conversation-row-char-1"));
    await user.click(getPreparedConversationButton());

    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "newConversationFailed" });
      expect(alert).toHaveAccessibleDescription("Profile mismatch");
      expect(alert).toHaveTextContent("Profile mismatch");
    });
    expect(screen.getByRole("combobox", { name: "selectProfile" })).toBeInTheDocument();
  });

  it("uses the select failure fallback when a new conversation cannot be opened", async () => {
    const user = userEvent.setup();
    mockProfiles = [
      { id: "profile-1", username: "AliceProfile", avatar_url: null, is_default: true },
    ];
    mockCreateConversation.mockResolvedValueOnce({ id: "conv-new" });
    mockSelectConversation.mockRejectedValueOnce(new Error(""));

    await renderContactList();

    await user.click(screen.getByTestId("new-conversation-row-char-1"));
    await user.click(getPreparedConversationButton());

    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "selectConversationFailed" });
      expect(alert).toHaveAccessibleDescription("selectConversationFailed");
      expect(alert).toHaveTextContent("selectConversationFailed");
    });
    expect(mockCreateConversation).toHaveBeenCalledTimes(1);
    expect(mockSelectConversation).toHaveBeenCalledWith("conv-new");
    expect(screen.getByRole("combobox", { name: "selectProfile" })).toBeInTheDocument();
  });

  it("keeps the profile selector open when a new conversation selection is superseded", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    mockProfiles = [
      { id: "profile-1", username: "AliceProfile", avatar_url: null, is_default: true },
    ];
    mockCreateConversation.mockResolvedValueOnce({ id: "conv-new" });
    mockSelectConversation.mockResolvedValueOnce("superseded");

    await renderContactList({ onSelectConversation: onSelect });
    await user.click(screen.getByTestId("new-conversation-row-char-1"));
    await user.click(getPreparedConversationButton());

    await waitFor(() => {
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-new");
    });
    expect(onSelect).not.toHaveBeenCalled();
    expect(screen.getByRole("combobox", { name: "selectProfile" })).toBeInTheDocument();
    expect(screen.queryByRole("alert", { name: "selectConversationFailed" })).not.toBeInTheDocument();
  });

  it("marks conversation creation busy and blocks duplicate submissions", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<{ id: string }>();
    mockProfiles = [
      { id: "profile-1", username: "AliceProfile", avatar_url: null, is_default: true },
    ];
    mockCreateConversation.mockReturnValueOnce(createRequest.promise);
    mockSelectConversation.mockResolvedValue("applied");

    await renderContactList();

    await user.click(screen.getByTestId("new-conversation-row-char-1"));
    const createButton = getPreparedConversationButton();
    await user.click(createButton);

    const busyCreateButton = await screen.findByRole("button", {
      name: "creatingConversation",
    });
    expect(busyCreateButton).toBeDisabled();
    await user.click(busyCreateButton);
    expect(mockCreateConversation).toHaveBeenCalledTimes(1);

    createRequest.resolve({ id: "conv-new" });

    await waitFor(() => {
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-new");
    });
  });

  it("does not continue a pending conversation creation after unmount", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<{ id: string }>();
    const onSelect = vi.fn();
    mockProfiles = [
      { id: "profile-1", username: "AliceProfile", avatar_url: null, is_default: true },
    ];
    mockCreateConversation.mockReturnValueOnce(createRequest.promise);

    const view = render(
      <ContactList
        characters={mockCharacters}
        refreshCharacters={mockRefreshCharacters}
        onSelectConversation={onSelect}
      />,
    );
    await waitFor(() => {
      expect(mockLoadConversations).toHaveBeenCalledTimes(1);
    });

    await user.click(screen.getByTestId("new-conversation-row-char-1"));
    await user.click(getPreparedConversationButton());
    await waitFor(() => {
      expect(mockCreateConversation).toHaveBeenCalledTimes(1);
    });
    view.unmount();

    await act(async () => {
      createRequest.resolve({ id: "conv-new" });
      await createRequest.promise;
    });

    expect(mockSelectConversation).not.toHaveBeenCalled();
    expect(onSelect).not.toHaveBeenCalled();
  });

  it("blocks preparing another character while conversation creation is pending", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<{ id: string }>();
    mockProfiles = [
      { id: "profile-1", username: "AliceProfile", avatar_url: null, is_default: true },
    ];
    mockCreateConversation.mockReturnValueOnce(createRequest.promise);
    mockSelectConversation.mockResolvedValue("applied");

    await renderContactList();

    await user.click(screen.getByTestId("new-conversation-row-char-1"));
    const createButton = getPreparedConversationButton();
    await user.click(createButton);

    await waitFor(() => {
      expect(screen.getByTestId("new-conversation-row-char-1")).toHaveAttribute("aria-busy", "true");
      expect(screen.getByTestId("new-conversation-row-char-2")).toBeDisabled();
    });
    await user.click(screen.getByTestId("new-conversation-row-char-2"));

    expect(screen.getByTestId("character-row-char-2")).toHaveAttribute("aria-expanded", "false");
    expect(mockCreateConversation).toHaveBeenCalledTimes(1);

    createRequest.resolve({ id: "conv-new" });

    await waitFor(() => {
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-new");
    });
  });

  it("keeps search filtering scoped to grouped character and profile rows", async () => {
    const user = userEvent.setup();

    await renderContactList();

    await user.type(screen.getByRole("textbox", { name: "searchPlaceholder" }), "aliceprofile");

    expect(screen.getByTestId("character-row-char-1")).toBeInTheDocument();
    expect(screen.getByTestId("conversation-item-conv-1")).toHaveTextContent("AliceProfile");
    expect(screen.queryByTestId("character-row-char-2")).not.toBeInTheDocument();
  });

  it("uses cold white paper surfaces for the conversation list chrome", async () => {
    await renderContactList();

    const search = screen.getByRole("textbox", { name: "searchPlaceholder" });
    const characterSection = screen.getByTestId("character-row-char-1").closest("section");
    const characterRow = screen.getByTestId("character-row-char-1").closest(".group\\/contact");
    const conversationRow = screen.getByTestId("conversation-item-conv-1");

    expect(search.className).toContain("bg-background/52");
    expect(characterSection?.className).toContain("bg-transparent");
    expect(characterRow?.className).toContain("bg-background/34");
    expect(conversationRow.className).toContain("hover:bg-background/26");
  });

  it("keeps conversation timestamp rendering resilient when date input is invalid", async () => {
    mockConversations[0].updated_at = "invalid-date";
    await renderContactList();

    expect(screen.getByTestId("conversation-item-conv-1")).toBeInTheDocument();
    expect(screen.queryByText(/invalid date/i)).not.toBeInTheDocument();
  });
});
