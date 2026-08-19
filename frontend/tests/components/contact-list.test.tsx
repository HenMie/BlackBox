import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ComponentProps } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ContactList } from "@/components/contact-list";
import type { Character } from "@/hooks/use-characters";
import type { Conversation } from "@/stores/chat-store";

const translate = (key: string) => key;

vi.mock("next-intl", () => ({
  useTranslations: () => translate,
  useLocale: () => "zh-CN",
}));

vi.mock("@/components/character-dialog", () => ({
  CharacterDialog: ({ open, onSaved }: { open: boolean; onSaved: () => void }) =>
    open ? <button type="button" onClick={onSaved}>character-dialog-saved</button> : null,
}));

let mockProfiles: Array<{
  id: string;
  username: string;
  avatar_url: string | null;
  is_default?: boolean;
}> = [];

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({ profiles: mockProfiles, loading: false, refresh: vi.fn() }),
}));

const characters: Character[] = [
  {
    id: "char-1",
    name: "Alice",
    avatar_url: null,
    is_default: true,
    memory_enabled: true,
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
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  },
  {
    id: "char-2",
    name: "Bob",
    avatar_url: null,
    is_default: false,
    memory_enabled: false,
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
    created_at: "2026-01-02T00:00:00Z",
    updated_at: "2026-01-02T00:00:00Z",
  },
];

const olderConversation: Conversation = {
  id: "conv-old",
  character_id: "char-1",
  title: "Morning notes",
  status: "active",
  last_message_content: "Tea after breakfast",
  message_count: 2,
  user_profile_id: "profile-1",
  user_profile_name: "Work Mode",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-02-01T08:00:00Z",
};

const recentConversation: Conversation = {
  id: "conv-recent",
  character_id: "char-2",
  title: "Evening ideas",
  status: "active",
  last_message_content: "A calm walk sounds good",
  message_count: 4,
  user_profile_id: "profile-2",
  user_profile_name: "Weekend Self",
  created_at: "2026-01-02T00:00:00Z",
  updated_at: "2026-03-01T20:00:00Z",
};

let mockConversations: Conversation[] = [];
let mockCurrentConversationId: string | null = null;
let mockLoadConversations = vi.fn<() => Promise<"applied" | "superseded">>();
const mockSelectConversation = vi.fn();
const mockCreateConversation = vi.fn();
const mockRefreshCharacters = vi.fn();

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({
      conversations: mockConversations,
      currentConversationId: mockCurrentConversationId,
      loadConversations: mockLoadConversations,
      selectConversation: mockSelectConversation,
      createConversation: mockCreateConversation,
    }),
}));

function createDeferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}

async function renderList(props: Partial<ComponentProps<typeof ContactList>> = {}) {
  const view = render(
    <ContactList
      characters={characters}
      refreshCharacters={mockRefreshCharacters}
      {...props}
    />,
  );
  await waitFor(() => expect(mockLoadConversations).toHaveBeenCalledOnce());
  return view;
}

describe("ContactList", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockConversations = [olderConversation, recentConversation];
    mockCurrentConversationId = null;
    mockProfiles = [];
    mockLoadConversations = vi.fn().mockResolvedValue("applied");
    mockSelectConversation.mockResolvedValue("applied");
  });

  it("renders a flat recent list sorted by updated_at", async () => {
    await renderList();

    const rows = screen.getAllByTestId(/^conversation-item-/);
    expect(rows.map((row) => row.dataset.testid)).toEqual([
      "conversation-item-conv-recent",
      "conversation-item-conv-old",
    ]);
    expect(screen.queryByTestId("character-row-char-1")).not.toBeInTheDocument();
  });

  it.each([
    ["Evening", "conv-recent"],
    ["breakfast", "conv-old"],
    ["Alice", "conv-old"],
    ["Weekend Self", "conv-recent"],
  ])("searches title, message, character, and profile with %s", async (query, expectedId) => {
    const user = userEvent.setup();
    await renderList();

    await user.type(screen.getByRole("textbox", { name: "searchConversationPlaceholder" }), query);

    expect(screen.getByTestId(`conversation-item-${expectedId}`)).toBeInTheDocument();
    expect(screen.getAllByTestId(/^conversation-item-/)).toHaveLength(1);
  });

  it("shows a dedicated no-results state", async () => {
    const user = userEvent.setup();
    await renderList();

    await user.type(screen.getByRole("textbox", { name: "searchConversationPlaceholder" }), "missing");

    expect(screen.getByText("noSearchResults")).toBeInTheDocument();
  });

  it("selects a conversation with its snapshot and marks the active row", async () => {
    const user = userEvent.setup();
    const onSelectConversation = vi.fn();
    mockCurrentConversationId = "conv-old";
    await renderList({ onSelectConversation });

    expect(screen.getByTestId("conversation-item-conv-old")).toHaveClass("chat-conversation-active");
    await user.click(screen.getByTestId("conversation-item-conv-recent"));

    await waitFor(() => {
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-recent", recentConversation);
      expect(onSelectConversation).toHaveBeenCalledWith("conv-recent");
    });
  });

  it("surfaces the concrete selection failure", async () => {
    const user = userEvent.setup();
    mockSelectConversation.mockRejectedValueOnce(new Error("Conversation disappeared"));
    await renderList();

    await user.click(screen.getByTestId("conversation-item-conv-old"));

    expect(await screen.findByRole("alert", { name: "selectConversationFailed" }))
      .toHaveAccessibleDescription("Conversation disappeared");
  });

  it("does not announce a superseded selection or finish after unmount", async () => {
    const user = userEvent.setup();
    const request = createDeferred<"applied" | "superseded">();
    const onSelectConversation = vi.fn();
    mockSelectConversation.mockReturnValueOnce(request.promise);
    const view = await renderList({ onSelectConversation });

    await user.click(screen.getByTestId("conversation-item-conv-old"));
    view.unmount();
    await act(async () => {
      request.resolve("applied");
      await request.promise;
    });

    expect(onSelectConversation).not.toHaveBeenCalled();
  });

  it("renders loading skeletons, then the empty state", async () => {
    const request = createDeferred<"applied" | "superseded">();
    mockConversations = [];
    mockLoadConversations = vi.fn().mockReturnValue(request.promise);
    const view = render(
      <ContactList characters={characters} refreshCharacters={mockRefreshCharacters} />,
    );

    expect(view.container.querySelectorAll('[data-slot="skeleton"]')).toHaveLength(15);
    await act(async () => {
      request.resolve("applied");
      await request.promise;
    });
    expect(await screen.findByText("noConversations")).toBeInTheDocument();
  });

  it("surfaces load errors and clears them after retry", async () => {
    const user = userEvent.setup();
    mockLoadConversations = vi.fn()
      .mockRejectedValueOnce(new Error("Conversation index unavailable"))
      .mockResolvedValueOnce("applied");
    await renderList();

    const alert = await screen.findByRole("alert", { name: "loadConversationsFailed" });
    expect(alert).toHaveAccessibleDescription("Conversation index unavailable");
    await user.click(screen.getByRole("button", { name: "retryLoadConversations" }));

    await waitFor(() => expect(screen.queryByRole("alert", { name: "loadConversationsFailed" })).not.toBeInTheDocument());
    expect(mockLoadConversations).toHaveBeenCalledTimes(2);
  });

  it("ignores a stale load rejection after the loader changes", async () => {
    const staleRequest = createDeferred<"applied" | "superseded">();
    mockLoadConversations = vi.fn().mockReturnValue(staleRequest.promise);
    const view = await renderList();
    const currentLoader = vi.fn().mockResolvedValue("applied");

    mockLoadConversations = currentLoader;
    view.rerender(<ContactList characters={characters} refreshCharacters={mockRefreshCharacters} />);
    await waitFor(() => expect(currentLoader).toHaveBeenCalledOnce());
    await act(async () => {
      staleRequest.reject(new Error("stale failure"));
      await staleRequest.promise.catch(() => undefined);
    });

    expect(screen.queryByText("stale failure")).not.toBeInTheDocument();
  });

  it("offers profile recovery when creating a conversation without profiles", async () => {
    const user = userEvent.setup();
    await renderList();

    await user.click(screen.getByTestId("new-conversation"));

    expect(screen.getByText("profileRequired")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "createProfile" })).toHaveAttribute(
      "href",
      "/settings?panel=profile",
    );
  });

  it("creates a conversation from the character and profile dialog", async () => {
    const user = userEvent.setup();
    const onSelectConversation = vi.fn();
    mockProfiles = [
      { id: "profile-1", username: "Work Mode", avatar_url: null, is_default: true },
    ];
    const created = { ...olderConversation, id: "conv-created" };
    mockCreateConversation.mockResolvedValueOnce(created);
    await renderList({ onSelectConversation });

    await user.click(screen.getByTestId("new-conversation"));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("combobox", { name: "selectCharacter" })).toHaveTextContent("Alice");
    expect(within(dialog).getByRole("combobox", { name: "selectProfile" })).toHaveTextContent("Work Mode");
    await user.click(within(dialog).getByRole("button", { name: "startConversation" }));

    await waitFor(() => {
      expect(mockCreateConversation).toHaveBeenCalledWith("char-1", undefined, "profile-1");
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-created", created);
      expect(onSelectConversation).toHaveBeenCalledWith("conv-created");
    });
  });

  it("blocks duplicate creation while the request is pending", async () => {
    const user = userEvent.setup();
    const request = createDeferred<Conversation>();
    mockProfiles = [
      { id: "profile-1", username: "Work Mode", avatar_url: null, is_default: true },
    ];
    mockCreateConversation.mockReturnValueOnce(request.promise);
    await renderList();
    await user.click(screen.getByTestId("new-conversation"));

    const createButton = screen.getByRole("button", { name: "startConversation" });
    await user.click(createButton);
    expect(createButton).toBeDisabled();
    expect(createButton).toHaveAttribute("aria-busy", "true");
    expect(mockCreateConversation).toHaveBeenCalledOnce();
  });

  it("surfaces creation failures without closing the dialog", async () => {
    const user = userEvent.setup();
    mockProfiles = [
      { id: "profile-1", username: "Work Mode", avatar_url: null, is_default: true },
    ];
    mockCreateConversation.mockRejectedValueOnce(new Error("Profile mismatch"));
    await renderList();
    await user.click(screen.getByTestId("new-conversation"));
    await user.click(screen.getByRole("button", { name: "startConversation" }));

    expect(await screen.findByRole("alert", { name: "newConversationFailed" }))
      .toHaveAccessibleDescription("Profile mismatch");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("keeps timestamp rendering resilient for invalid dates", async () => {
    mockConversations = [{ ...olderConversation, updated_at: "invalid-date" }];
    await renderList();

    expect(screen.getByTestId("conversation-item-conv-old")).toBeInTheDocument();
  });
});
