import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ConversationManagementCard } from "@/components/conversation-management-card";
import type { Conversation } from "@/stores/chat-store";
import enMessages from "../../messages/en.json";
import zhMessages from "../../messages/zh-CN.json";

const apiMock = vi.hoisted(() => vi.fn());
const toastSuccessMock = vi.hoisted(() => vi.fn());
const toastErrorMock = vi.hoisted(() => vi.fn());
const createConversationMock = vi.hoisted(() => vi.fn());
const selectConversationMock = vi.hoisted(() => vi.fn());
const updateConversationMock = vi.hoisted(() => vi.fn());
const deleteConversationMock = vi.hoisted(() => vi.fn());
const routerPushMock = vi.hoisted(() => vi.fn());

let mockProfiles: Array<{
  id: string;
  username: string;
  avatar_url: string | null;
  is_default?: boolean;
}> = [];

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    api: apiMock,
  };
});

vi.mock("sonner", () => ({
  toast: {
    success: toastSuccessMock,
    error: toastErrorMock,
  },
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: routerPushMock }),
}));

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

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({
    profiles: mockProfiles,
    loading: false,
    refresh: vi.fn(),
  }),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      createConversation: createConversationMock,
      selectConversation: selectConversationMock,
      updateConversation: updateConversationMock,
      deleteConversation: deleteConversationMock,
    }),
}));

const conversation: Conversation = {
  id: "conv-1",
  character_id: "char-1",
  title: "Thread One",
  status: "active",
  last_message_content: "Latest message",
  message_count: 3,
  user_profile_id: "profile-1",
  user_profile_name: "Default",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-02-01T12:00:00Z",
};

function cloneConversation(overrides: Partial<Conversation> = {}): Conversation {
  return { ...conversation, ...overrides };
}

function setupDefaultApi() {
  apiMock.mockImplementation((path: string) => {
    if (path.startsWith("/v1/conversations?")) {
      return Promise.resolve([cloneConversation()]);
    }

    throw new Error(`Unexpected API call: ${path}`);
  });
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

function renderCard({
  characterId = "char-1",
  characterName = "Alice",
  onBusyChange,
}: {
  characterId?: string;
  characterName?: string;
  onBusyChange?: (busy: boolean) => void;
} = {}) {
  return render(
    <ConversationManagementCard
      characterId={characterId}
      characterName={characterName}
      onBusyChange={onBusyChange}
    />,
  );
}

describe("ConversationManagementCard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockProfiles = [
      {
        id: "profile-1",
        username: "Default",
        avatar_url: null,
        is_default: true,
      },
    ];
    createConversationMock.mockResolvedValue(
      cloneConversation({
        id: "conv-new",
        title: "Alice 2026-02-01 12:00",
        message_count: 0,
        last_message_content: null,
      }),
    );
    selectConversationMock.mockResolvedValue("applied");
    updateConversationMock.mockImplementation(
      (id: string, data: Partial<Conversation>) =>
        Promise.resolve(cloneConversation({ id, ...data })),
    );
    deleteConversationMock.mockResolvedValue(undefined);
    setupDefaultApi();
  });

  it.each([
    ["en", enMessages.conversations.management],
    ["zh-CN", zhMessages.conversations.management],
  ])("defines target-specific switch confirmation text for %s", (_, messages) => {
    expect(messages.switchConfirmFor).toContain("{title}");
  });

  it("announces conversation loading while the initial request is pending", async () => {
    const loadRequest = createDeferred<Conversation[]>();
    apiMock.mockImplementation((path: string) => {
      if (path.startsWith("/v1/conversations?")) {
        return loadRequest.promise;
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    renderCard();

    expect(screen.getByRole("status")).toHaveTextContent("loadingConversations");

    loadRequest.resolve([cloneConversation()]);

    expect(await screen.findByText("Thread One")).toBeInTheDocument();
  });

  it("shows a concrete load failure and lets the user retry", async () => {
    const user = userEvent.setup();
    apiMock.mockRejectedValueOnce(new Error("conversation index offline"));

    renderCard();

    const alert = await screen.findByRole("alert", { name: "loadFailed" });
    expect(alert).toHaveAccessibleDescription("conversation index offline");
    expect(alert).toHaveTextContent("conversation index offline");

    const retryButton = screen.getByRole("button", { name: "retryLoad" });
    expect(retryButton).toHaveAttribute("title", "retryLoad");
    await user.click(retryButton);

    expect(await screen.findByText("Thread One")).toBeInTheDocument();
  });

  it("ignores delayed loads from a previous character", async () => {
    const firstLoad = createDeferred<Conversation[]>();
    const secondLoad = createDeferred<Conversation[]>();
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/conversations?character_id=char-1&status_filter=all") {
        return firstLoad.promise;
      }
      if (path === "/v1/conversations?character_id=char-2&status_filter=all") {
        return secondLoad.promise;
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { rerender } = renderCard();

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith(
        "/v1/conversations?character_id=char-1&status_filter=all",
      );
    });

    rerender(
      <ConversationManagementCard
        characterId="char-2"
        characterName="Bob"
      />,
    );

    await waitFor(() => {
      expect(apiMock).toHaveBeenCalledWith(
        "/v1/conversations?character_id=char-2&status_filter=all",
      );
    });

    secondLoad.resolve([
      cloneConversation({
        id: "conv-2",
        character_id: "char-2",
        title: "Bob thread",
      }),
    ]);

    expect(await screen.findByText("Bob thread")).toBeInTheDocument();

    firstLoad.resolve([
      cloneConversation({
        title: "Alice stale thread",
      }),
    ]);

    await waitFor(() => {
      expect(screen.getByText("Bob thread")).toBeInTheDocument();
    });
    expect(screen.queryByText("Alice stale thread")).not.toBeInTheDocument();
  });

  it("marks creation busy, blocks duplicate creates, and surfaces the concrete failure", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<Conversation>();
    createConversationMock.mockReturnValue(createRequest.promise);
    apiMock.mockImplementation((path: string) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([cloneConversation()]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    renderCard();
    await screen.findByText("Thread One");

    const newConversationButton = screen.getByRole("button", { name: "newConversation" });
    expect(newConversationButton).toHaveAttribute("title", "newConversation");

    await user.click(newConversationButton);
    const createButton = screen.getByRole("button", {
      name: "creatingConversation",
    });

    expect(createButton).toBeDisabled();
    expect(createButton).toHaveAttribute("title", "creatingConversation");
    await user.click(createButton);
    expect(createConversationMock).toHaveBeenCalledTimes(1);

    createRequest.reject(new Error("profile quota exceeded"));

    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "createFailed" });
      expect(alert).toHaveAccessibleDescription("profile quota exceeded");
      expect(alert).toHaveTextContent("profile quota exceeded");
    });
    expect(
      screen.getByRole("button", { name: "newConversation" }),
    ).not.toBeDisabled();
  });

  it("reports busy state while creating a conversation", async () => {
    const user = userEvent.setup();
    const onBusyChange = vi.fn();
    const createRequest = createDeferred<Conversation>();
    createConversationMock.mockReturnValue(createRequest.promise);
    apiMock.mockImplementation((path: string) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([cloneConversation()]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    renderCard({ onBusyChange });
    await screen.findByText("Thread One");
    expect(onBusyChange).toHaveBeenLastCalledWith(false);

    await user.click(screen.getByRole("button", { name: "newConversation" }));

    await waitFor(() => {
      expect(onBusyChange).toHaveBeenLastCalledWith(true);
    });

    createRequest.resolve(
      cloneConversation({
        id: "conv-new",
        title: "Alice 2026-02-01 12:00",
        message_count: 0,
        last_message_content: null,
      }),
    );

    await waitFor(() => {
      expect(onBusyChange).toHaveBeenLastCalledWith(false);
    });
    expect(createConversationMock).toHaveBeenCalledWith(
      "char-1",
      expect.any(String),
      "profile-1",
    );
    expect(screen.getByText("Alice 2026-02-01 12:00")).toBeInTheDocument();
  });

  it("ignores delayed creates from a previous character", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<Conversation>();
    createConversationMock.mockReturnValue(createRequest.promise);
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/conversations?character_id=char-1&status_filter=all") {
        return Promise.resolve([cloneConversation()]);
      }
      if (path === "/v1/conversations?character_id=char-2&status_filter=all") {
        return Promise.resolve([
          cloneConversation({
            id: "conv-2",
            character_id: "char-2",
            title: "Bob thread",
          }),
        ]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { rerender } = renderCard();
    await screen.findByText("Thread One");

    await user.click(screen.getByRole("button", { name: "newConversation" }));

    expect(createConversationMock).toHaveBeenCalledWith(
      "char-1",
      expect.any(String),
      "profile-1",
    );

    rerender(
      <ConversationManagementCard
        characterId="char-2"
        characterName="Bob"
      />,
    );

    expect(await screen.findByText("Bob thread")).toBeInTheDocument();
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: "newConversation" }),
      ).not.toBeDisabled();
    });

    createRequest.resolve(
      cloneConversation({
        id: "conv-old-created",
        character_id: "char-1",
        title: "Alice stale created",
      }),
    );

    await waitFor(() => {
      expect(screen.getByText("Bob thread")).toBeInTheDocument();
    });
    expect(screen.queryByText("Alice stale created")).not.toBeInTheDocument();
  });

  it("ignores delayed archive toggles from a previous character", async () => {
    const user = userEvent.setup();
    const archiveRequest = createDeferred<Conversation>();
    updateConversationMock.mockReturnValue(archiveRequest.promise);
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/conversations?character_id=char-1&status_filter=all") {
        return Promise.resolve([cloneConversation()]);
      }
      if (path === "/v1/conversations?character_id=char-2&status_filter=all") {
        return Promise.resolve([
          cloneConversation({
            id: "conv-2",
            character_id: "char-2",
            title: "Bob thread",
          }),
        ]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { rerender } = renderCard();
    await screen.findByText("Thread One");

    const archiveButton = screen.getByRole("button", {
      name: "archiveConversation:Thread One",
    });
    await user.click(archiveButton);

    await waitFor(() => {
      expect(archiveButton).toHaveAttribute("aria-busy", "true");
    });

    rerender(
      <ConversationManagementCard
        characterId="char-2"
        characterName="Bob"
      />,
    );

    expect(await screen.findByText("Bob thread")).toBeInTheDocument();
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: "archiveConversation:Bob thread" }),
      ).not.toBeDisabled();
    });

    archiveRequest.resolve(
      cloneConversation({
        status: "archived",
      }),
    );

    await waitFor(() => {
      expect(screen.getByText("Bob thread")).toBeInTheDocument();
    });
    expect(toastSuccessMock).not.toHaveBeenCalled();
    expect(screen.queryByText("Thread One")).not.toBeInTheDocument();
  });

  it("names archive failures without clearing the conversation row", async () => {
    const user = userEvent.setup();
    updateConversationMock.mockRejectedValueOnce(new Error("archive refused"));
    apiMock.mockImplementation((path: string) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([cloneConversation()]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    renderCard();
    await screen.findByText("Thread One");

    await user.click(
      screen.getByRole("button", { name: "archiveConversation:Thread One" }),
    );

    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "archiveFailed" });
      expect(alert).toHaveAccessibleDescription("archive refused");
      expect(alert).toHaveTextContent("archive refused");
    });
    expect(screen.getByText("Thread One")).toBeInTheDocument();
  });

  it("delegates archive changes to the chat store and updates the local row", async () => {
    const user = userEvent.setup();
    updateConversationMock.mockResolvedValueOnce(
      cloneConversation({ status: "archived" }),
    );
    renderCard();
    await screen.findByText("Thread One");

    await user.click(
      screen.getByRole("button", { name: "archiveConversation:Thread One" }),
    );

    await waitFor(() => {
      expect(updateConversationMock).toHaveBeenCalledWith("conv-1", {
        status: "archived",
      });
      expect(
        screen.getByRole("button", { name: "unarchiveConversation:Thread One" }),
      ).toBeInTheDocument();
    });
    expect(toastSuccessMock).toHaveBeenCalledWith("archiveSuccess");
  });

  it("keeps rename input open and avoids duplicate PATCH while saving", async () => {
    const user = userEvent.setup();
    const renameRequest = createDeferred<Conversation>();
    updateConversationMock.mockReturnValue(renameRequest.promise);
    apiMock.mockImplementation((path: string) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([cloneConversation()]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    renderCard();
    await screen.findByText("Thread One");

    const renameButton = screen.getByRole("button", { name: "renameConversation:Thread One" });
    expect(renameButton).toHaveAttribute("title", "renameConversation:Thread One");

    await user.click(renameButton);
    const input = screen.getByRole("textbox", { name: "renameTitle" });
    expect(input).toHaveValue("Thread One");
    expect(input).toHaveAttribute("title", "renameTitle");
    await user.clear(input);
    await user.type(input, "Better thread{Enter}");
    await user.keyboard("{Enter}");

    expect(updateConversationMock).toHaveBeenCalledTimes(1);
    expect(updateConversationMock).toHaveBeenCalledWith("conv-1", {
      title: "Better thread",
    });

    renameRequest.reject(new Error("title is locked"));

    await waitFor(() => {
      const alert = screen.getByRole("alert", { name: "renameFailed" });
      expect(alert).toHaveAccessibleDescription("title is locked");
      expect(alert).toHaveTextContent("title is locked");
    });
    expect(screen.getByRole("textbox", { name: "renameTitle" })).toHaveValue("Better thread");
  });

  it("ignores delayed rename failures from a previous character", async () => {
    const user = userEvent.setup();
    const renameRequest = createDeferred<Conversation>();
    updateConversationMock.mockReturnValue(renameRequest.promise);
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/conversations?character_id=char-1&status_filter=all") {
        return Promise.resolve([cloneConversation()]);
      }
      if (path === "/v1/conversations?character_id=char-2&status_filter=all") {
        return Promise.resolve([
          cloneConversation({
            id: "conv-2",
            character_id: "char-2",
            title: "Bob thread",
          }),
        ]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { rerender } = renderCard();
    await screen.findByText("Thread One");

    await user.click(
      screen.getByRole("button", { name: "renameConversation:Thread One" }),
    );
    const input = screen.getByRole("textbox", { name: "renameTitle" });
    await user.clear(input);
    await user.type(input, "Renamed Alice thread");
    await user.keyboard("{Enter}");

    await waitFor(() => {
      expect(updateConversationMock).toHaveBeenCalledWith("conv-1", {
        title: "Renamed Alice thread",
      });
    });

    rerender(
      <ConversationManagementCard
        characterId="char-2"
        characterName="Bob"
      />,
    );

    expect(await screen.findByText("Bob thread")).toBeInTheDocument();
    expect(
      screen.queryByRole("textbox", { name: "renameTitle" }),
    ).not.toBeInTheDocument();

    renameRequest.reject(new Error("old title locked"));

    await waitFor(() => {
      expect(screen.getByText("Bob thread")).toBeInTheDocument();
    });
    expect(screen.queryByText("old title locked")).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "renameConversation:Bob thread" }),
    ).not.toBeDisabled();
  });

  it("keeps the delete confirmation open when deletion fails", async () => {
    const user = userEvent.setup();
    deleteConversationMock.mockRejectedValueOnce(new Error("delete refused"));
    apiMock.mockImplementation((path: string) => {
      if (path.startsWith("/v1/conversations?")) {
        return Promise.resolve([cloneConversation()]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    renderCard();
    await screen.findByText("Thread One");

    expect(
      screen.getByRole("button", { name: "archiveConversation:Thread One" }),
    ).toHaveAttribute("title", "archiveConversation:Thread One");
    const deleteButton = screen.getByRole("button", { name: "deleteConversation:Thread One" });
    expect(deleteButton).toHaveAttribute("title", "deleteConversation:Thread One");

    await user.click(deleteButton);
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("deleteConfirmFor:Thread One");
    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    await waitFor(() => {
      const alert = within(dialog).getByRole("alert", { name: "deleteFailed" });
      expect(alert).toHaveAccessibleDescription("delete refused");
      expect(alert).toHaveTextContent("delete refused");
    });
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
  });

  it("delegates deletion to the chat store and removes the local management row", async () => {
    const user = userEvent.setup();
    renderCard();
    await screen.findByText("Thread One");

    await user.click(
      screen.getByRole("button", { name: "deleteConversation:Thread One" }),
    );
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    await waitFor(() => {
      expect(deleteConversationMock).toHaveBeenCalledWith("conv-1");
      expect(screen.queryByText("Thread One")).not.toBeInTheDocument();
    });
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  });

  it("closes stale delete confirmations and ignores delayed deletes after character changes", async () => {
    const user = userEvent.setup();
    const deleteRequest = createDeferred<void>();
    deleteConversationMock.mockReturnValue(deleteRequest.promise);
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/conversations?character_id=char-1&status_filter=all") {
        return Promise.resolve([cloneConversation()]);
      }
      if (path === "/v1/conversations?character_id=char-2&status_filter=all") {
        return Promise.resolve([
          cloneConversation({
            id: "conv-2",
            character_id: "char-2",
            title: "Bob thread",
          }),
        ]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { rerender } = renderCard();
    await screen.findByText("Thread One");

    await user.click(
      screen.getByRole("button", { name: "deleteConversation:Thread One" }),
    );
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    await waitFor(() => {
      expect(
        within(dialog).getByRole("button", { name: "deletingConversation" }),
      ).toBeDisabled();
    });

    rerender(
      <ConversationManagementCard
        characterId="char-2"
        characterName="Bob"
      />,
    );

    expect(await screen.findByText("Bob thread")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    });

    deleteRequest.resolve(undefined);

    await waitFor(() => {
      expect(screen.getByText("Bob thread")).toBeInTheDocument();
    });
    expect(toastSuccessMock).not.toHaveBeenCalled();
    expect(screen.queryByText("Thread One")).not.toBeInTheDocument();
  });

  it("keeps the switch confirmation open when selecting a conversation fails", async () => {
    const user = userEvent.setup();
    selectConversationMock.mockRejectedValueOnce(new Error("messages missing"));

    renderCard();
    const navigateButton = await screen.findByRole("button", { name: "switchTitle: Thread One" });
    expect(navigateButton).toHaveAttribute("title", "switchTitle: Thread One");
    await user.click(navigateButton);

    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("switchConfirmFor:Thread One");
    await user.click(
      within(dialog).getByRole("button", { name: "switchAction" }),
    );

    await waitFor(() => {
      const alert = within(dialog).getByRole("alert", { name: "switchFailed" });
      expect(alert).toHaveAccessibleDescription("messages missing");
      expect(alert).toHaveTextContent("messages missing");
    });
    expect(routerPushMock).not.toHaveBeenCalled();
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
  });

  it("does not navigate when selecting a conversation is superseded", async () => {
    const user = userEvent.setup();
    selectConversationMock.mockResolvedValueOnce("superseded");

    renderCard();
    await user.click(await screen.findByRole("button", { name: "switchTitle: Thread One" }));
    const dialog = await screen.findByRole("alertdialog");
    const switchButton = within(dialog).getByRole("button", { name: "switchAction" });
    await user.click(switchButton);

    await waitFor(() => {
      expect(switchButton).not.toBeDisabled();
    });
    expect(routerPushMock).not.toHaveBeenCalled();
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(within(dialog).queryByRole("alert")).not.toBeInTheDocument();
  });

  it("closes stale switch confirmations and ignores delayed switches after character changes", async () => {
    const user = userEvent.setup();
    const switchRequest = createDeferred<"applied" | "superseded">();
    selectConversationMock.mockReturnValueOnce(switchRequest.promise);
    apiMock.mockImplementation((path: string) => {
      if (path === "/v1/conversations?character_id=char-1&status_filter=all") {
        return Promise.resolve([cloneConversation()]);
      }
      if (path === "/v1/conversations?character_id=char-2&status_filter=all") {
        return Promise.resolve([
          cloneConversation({
            id: "conv-2",
            character_id: "char-2",
            title: "Bob thread",
          }),
        ]);
      }
      throw new Error(`Unexpected API call: ${path}`);
    });

    const { rerender } = renderCard();
    const navigateButton = await screen.findByRole("button", {
      name: "switchTitle: Thread One",
    });
    await user.click(navigateButton);

    const dialog = await screen.findByRole("alertdialog");
    await user.click(
      within(dialog).getByRole("button", { name: "switchAction" }),
    );

    await waitFor(() => {
      expect(
        within(dialog).getByRole("button", { name: "switchingConversation" }),
      ).toBeDisabled();
    });
    expect(selectConversationMock).toHaveBeenCalledWith(
      "conv-1",
      expect.objectContaining({ id: "conv-1" }),
    );

    rerender(
      <ConversationManagementCard
        characterId="char-2"
        characterName="Bob"
      />,
    );

    expect(await screen.findByText("Bob thread")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    });

    switchRequest.resolve("applied");

    await waitFor(() => {
      expect(screen.getByText("Bob thread")).toBeInTheDocument();
    });
    expect(routerPushMock).not.toHaveBeenCalled();
  });
});
