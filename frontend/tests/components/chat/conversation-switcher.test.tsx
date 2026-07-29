import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ConversationSwitcher } from "@/components/chat/conversation-switcher";
import type { Conversation } from "@/stores/chat-store";

const mockApi = vi.hoisted(() => vi.fn());
const mockSelectConversation = vi.hoisted(() => vi.fn());
const mockCreateConversation = vi.hoisted(() => vi.fn());

let mockProfiles: Array<{ id: string; username: string; avatar_url: string | null; is_default?: boolean }> = [];

vi.mock("next-intl", () => ({
  useTranslations: () => {
    const t = (key: string, values?: Record<string, unknown>) => {
      if (typeof values?.title === "string") {
        return `${key}:${values.title}`;
      }
      return key;
    };
    t.rich = (key: string) => key;
    t.raw = (key: string) => key;
    return t;
  },
  useLocale: () => "zh-CN",
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    api: mockApi,
  };
});

vi.mock("@/hooks/use-relative-time", () => ({
  useRelativeTime: () => "recently",
}));

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({ profiles: mockProfiles, loading: false, refresh: vi.fn() }),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      selectConversation: mockSelectConversation,
      createConversation: mockCreateConversation,
    }),
}));

const mockConversations: Conversation[] = [
  {
    id: "conv-1",
    character_id: "char-1",
    title: "Current thread",
    status: "active",
    last_message_content: null,
    message_count: 4,
    user_profile_id: "profile-1",
    user_profile_name: "Work",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-02-01T12:00:00Z",
  },
  {
    id: "conv-2",
    character_id: "char-1",
    title: "Other thread",
    status: "active",
    last_message_content: null,
    message_count: 2,
    user_profile_id: "profile-2",
    user_profile_name: "Personal",
    created_at: "2026-01-02T00:00:00Z",
    updated_at: "2026-02-02T12:00:00Z",
  },
];

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

function renderSwitcher({
  characterId = "char-1",
  characterName = "Alice",
  currentConversationId = "conv-1",
}: {
  characterId?: string;
  characterName?: string;
  currentConversationId?: string;
} = {}) {
  return render(
    <ConversationSwitcher
      characterId={characterId}
      characterName={characterName}
      currentConversationId={currentConversationId}
    />,
  );
}

async function openSwitcher() {
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "openSwitcher" }));
  return user;
}

describe("ConversationSwitcher", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockProfiles = [
      { id: "profile-1", username: "Work", avatar_url: null, is_default: true },
      { id: "profile-2", username: "Personal", avatar_url: null },
    ];
    mockApi.mockResolvedValue([...mockConversations]);
    mockSelectConversation.mockResolvedValue("applied");
    mockCreateConversation.mockResolvedValue({ id: "conv-new" });
  });

  it("loads conversations from the accessible switcher trigger", async () => {
    renderSwitcher();

    expect(screen.getByRole("button", { name: "openSwitcher" })).toHaveAttribute(
      "title",
      "openSwitcher",
    );
    expect(screen.getByRole("button", { name: "openSwitcher" })).toHaveAttribute(
      "type",
      "button",
    );
    await openSwitcher();

    expect(mockApi).toHaveBeenCalledWith("/v1/conversations?character_id=char-1&status_filter=all");
    const dialog = await screen.findByRole("dialog", { name: "openSwitcher" });
    const currentConversation = within(dialog).getByRole("button", { name: /Work.*Alice/i });
    expect(currentConversation).toHaveAttribute("aria-current", "true");
    expect(currentConversation).toHaveAttribute("title", "Work\u2192Alice");
    const otherConversation = within(dialog).getByRole("button", { name: /Personal.*Alice/i });
    expect(otherConversation).not.toHaveAttribute("aria-current");
    expect(otherConversation).toHaveAttribute("title", "Personal\u2192Alice");
  });

  it("shows the concrete load failure in the popover", async () => {
    mockApi.mockRejectedValueOnce(new Error("conversation list denied"));
    renderSwitcher();

    await openSwitcher();

    const alert = await screen.findByRole("alert", { name: "loadFailed" });
    expect(alert).toHaveAccessibleDescription("conversation list denied");
    expect(alert).toHaveTextContent("conversation list denied");
    expect(screen.queryByText("noConversations")).not.toBeInTheDocument();
  });

  it("ignores delayed conversation loads from a previous character", async () => {
    const firstLoad = createDeferred<Conversation[]>();
    const secondLoad = createDeferred<Conversation[]>();
    mockApi.mockImplementation((url: string) => (
      url.includes("character_id=char-1") ? firstLoad.promise : secondLoad.promise
    ));

    const { rerender } = renderSwitcher();

    await openSwitcher();
    const loadingStatus = await screen.findByRole("status", { name: "loadingConversations" });
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");
    await waitFor(() => {
      expect(mockApi).toHaveBeenCalledWith("/v1/conversations?character_id=char-1&status_filter=all");
    });

    rerender(
      <ConversationSwitcher
        characterId="char-2"
        characterName="Bob"
        currentConversationId="conv-3"
      />,
    );

    await waitFor(() => {
      expect(mockApi).toHaveBeenCalledWith("/v1/conversations?character_id=char-2&status_filter=all");
    });

    secondLoad.resolve([
      {
        id: "conv-3",
        character_id: "char-2",
        title: "Current Bob thread",
        status: "active",
        last_message_content: null,
        message_count: 7,
        user_profile_id: "profile-1",
        user_profile_name: "Focus",
        created_at: "2026-02-01T00:00:00Z",
        updated_at: "2026-02-02T12:00:00Z",
      },
    ]);

    expect(await screen.findByRole("button", { name: /Focus.*Bob/i })).toBeInTheDocument();

    firstLoad.resolve([...mockConversations]);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Focus.*Bob/i })).toBeInTheDocument();
    });
    expect(screen.queryByRole("button", { name: /Work.*Bob/i })).not.toBeInTheDocument();
  });

  it("keeps the confirm dialog open and shows the concrete switch failure", async () => {
    mockSelectConversation.mockRejectedValueOnce(new Error("switch refused"));
    renderSwitcher();

    const user = await openSwitcher();
    await user.click(await screen.findByRole("button", { name: /Personal.*Alice/i }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("switchConfirmFor:Personal\u2192Alice");
    const switchButton = within(dialog).getByRole("button", { name: "switchAction" });
    expect(switchButton).toHaveAttribute("title", "switchAction");
    await user.click(switchButton);

    await waitFor(() => {
      const alert = within(dialog).getByRole("alert", { name: "switchFailed" });
      const cancelButton = within(dialog).getByRole("button", { name: "cancel" });
      expect(alert).toHaveAccessibleDescription("switch refused");
      expect(alert).toHaveTextContent("switch refused");
      expect(
        alert.compareDocumentPosition(cancelButton) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    });
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(mockSelectConversation).toHaveBeenCalledWith(
      "conv-2",
      expect.objectContaining({ id: "conv-2" }),
    );
  });

  it("keeps the confirm dialog open when the switch is superseded", async () => {
    mockSelectConversation.mockResolvedValueOnce("superseded");
    renderSwitcher();

    const user = await openSwitcher();
    await user.click(await screen.findByRole("button", { name: /Personal.*Alice/i }));
    const dialog = await screen.findByRole("alertdialog");
    const switchButton = within(dialog).getByRole("button", { name: "switchAction" });
    await user.click(switchButton);

    await waitFor(() => {
      expect(switchButton).not.toBeDisabled();
    });
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(within(dialog).queryByRole("alert")).not.toBeInTheDocument();
  });

  it("locks the switch confirmation while switching conversations", async () => {
    const switchRequest = createDeferred<"applied" | "superseded">();
    mockSelectConversation.mockReturnValueOnce(switchRequest.promise);
    renderSwitcher();

    const user = await openSwitcher();
    await user.click(await screen.findByRole("button", { name: /Personal.*Alice/i }));
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "switchAction" }));

    await waitFor(() => {
      const switchingButton = within(dialog).getByRole("button", { name: "switchingConversation" });
      expect(switchingButton).toBeDisabled();
      expect(switchingButton).toHaveAttribute("aria-busy", "true");
      expect(switchingButton).toHaveAttribute("title", "switchingConversation");
      expect(within(dialog).getByRole("button", { name: "cancel" })).toBeDisabled();
    });
    await user.click(within(dialog).getByRole("button", { name: "switchingConversation" }));
    expect(mockSelectConversation).toHaveBeenCalledTimes(1);
    await user.keyboard("{Escape}");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();

    switchRequest.resolve("applied");

    await waitFor(() => {
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    });
  });

  it("marks creation busy, blocks duplicates, and keeps the selector open on failure", async () => {
    const createRequest = createDeferred<{ id: string }>();
    mockCreateConversation.mockReturnValueOnce(createRequest.promise);
    renderSwitcher();

    const user = await openSwitcher();
    const newConversationButton = screen.getByRole("button", { name: "newConversation" });
    expect(newConversationButton).toHaveAttribute("title", "newConversation");
    await user.click(newConversationButton);
    expect(screen.getByRole("link", { name: "createProfile" })).toHaveAttribute(
      "title",
      "createProfile",
    );
    const createButton = screen.getByRole("button", { name: "newConversation" });
    expect(createButton).toHaveAttribute("type", "button");
    expect(createButton).toHaveAttribute("title", "newConversation");
    await user.click(createButton);

    await waitFor(() => {
      expect(createButton).toHaveTextContent("creatingConversation");
      expect(createButton).toHaveAttribute("title", "creatingConversation");
      expect(createButton).toBeDisabled();
    });
    await user.click(createButton);
    expect(mockCreateConversation).toHaveBeenCalledTimes(1);

    createRequest.reject(new Error("create refused"));

    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "createFailed" });
      expect(alert).toHaveAccessibleDescription("create refused");
      expect(alert).toHaveTextContent("create refused");
    });
    expect(screen.getByRole("combobox", { name: "selectProfile" })).toBeInTheDocument();
  });

  it("keeps the selector open when a newly created conversation selection is superseded", async () => {
    mockSelectConversation.mockResolvedValueOnce("superseded");
    renderSwitcher();

    const user = await openSwitcher();
    await user.click(screen.getByRole("button", { name: "newConversation" }));
    await user.click(screen.getByRole("button", { name: "newConversation" }));

    await waitFor(() => {
      expect(mockSelectConversation).toHaveBeenCalledWith("conv-new");
    });
    expect(screen.getByRole("dialog", { name: "openSwitcher" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "selectProfile" })).toBeInTheDocument();
  });

  it("does not select an old created conversation after the character changes", async () => {
    const createRequest = createDeferred<{ id: string }>();
    mockCreateConversation.mockReturnValueOnce(createRequest.promise);
    const { rerender } = renderSwitcher();

    const user = await openSwitcher();
    await user.click(screen.getByRole("button", { name: "newConversation" }));
    await user.click(screen.getByRole("button", { name: "newConversation" }));

    await waitFor(() => {
      expect(mockCreateConversation).toHaveBeenCalledWith(
        "char-1",
        expect.stringMatching(/^Alice /),
        "profile-1",
      );
    });

    rerender(
      <ConversationSwitcher
        characterId="char-2"
        characterName="Bob"
        currentConversationId="conv-3"
      />,
    );

    createRequest.resolve({ id: "conv-old-created" });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "openSwitcher" })).toBeInTheDocument();
    });

    expect(mockSelectConversation).not.toHaveBeenCalledWith("conv-old-created");
  });
});
