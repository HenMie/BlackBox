import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { UserProfilesPanel } from "@/components/settings/user-profiles-panel";

const mocks = vi.hoisted(() => ({
  profiles: [] as Array<Record<string, unknown>>,
  loading: false,
  error: null as string | null,
  create: vi.fn(),
  update: vi.fn(),
  remove: vi.fn(),
  setDefault: vi.fn(),
  refresh: vi.fn(),
  fetchConversations: vi.fn(),
  conversations: [] as Array<Record<string, unknown>>,
}));

vi.mock("next-intl", () => ({
  useTranslations: (namespace: string) => (key: string, values?: Record<string, unknown>) => {
    if (values && "name" in values && "count" in values) {
      return `${namespace}.${key}.${String(values.name)}.${String(values.count)}`;
    }
    if (values && "count" in values) {
      return `${namespace}.${key}.${String(values.count)}`;
    }
    if (values && "name" in values) {
      return `${namespace}.${key}.${String(values.name)}`;
    }
    return `${namespace}.${key}`;
  },
}));

vi.mock("@/hooks/use-user-profiles", () => ({
  useUserProfiles: () => ({
    profiles: mocks.profiles,
    loading: mocks.loading,
    error: mocks.error,
    create: mocks.create,
    update: mocks.update,
    remove: mocks.remove,
    setDefault: mocks.setDefault,
    refresh: mocks.refresh,
  }),
}));

vi.mock("@/stores/chat-store", () => ({
  useChatStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({
      conversations: mocks.conversations,
      fetchConversations: mocks.fetchConversations,
    }),
}));

vi.mock("@/components/settings/user-profile-editor-dialog", () => ({
  EMPTY_USER_PROFILE_FORM: {
    username: "",
    avatar_url: "",
    persona: "",
    signature: "",
    birthday: "",
  },
  UserProfileEditorDialog: ({
    open,
    onSave,
    statusMessage,
  }: {
    open: boolean;
    onSave: () => void;
    statusMessage?: { type: "success" | "error"; text: string } | null;
  }) =>
    open ? (
      <div role="dialog">
        <button type="button" onClick={onSave}>
          dialog-save
        </button>
        {statusMessage ? (
          <p role="alert">{statusMessage.text}</p>
        ) : null}
      </div>
    ) : null,
}));

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function setDeletableProfileFixtures() {
  mocks.profiles = [
    {
      id: "profile-1",
      username: "Avery",
      avatar_url: null,
      persona: null,
      signature: null,
      birthday: null,
      is_default: false,
    },
    {
      id: "profile-2",
      username: "Morgan",
      avatar_url: null,
      persona: null,
      signature: null,
      birthday: null,
      is_default: true,
    },
  ];
}

function setSelectableProfileFixtures() {
  mocks.profiles = [
    {
      id: "profile-1",
      username: "Avery",
      avatar_url: null,
      persona: null,
      signature: null,
      birthday: "2024-02-03",
      is_default: true,
    },
    {
      id: "profile-2",
      username: "Morgan",
      avatar_url: null,
      persona: null,
      signature: null,
      birthday: "2025-04-05",
      is_default: false,
    },
  ];
}

async function openProfileActions(
  user: ReturnType<typeof userEvent.setup>,
  profileName: string,
) {
  const trigger = screen.getByRole("button", {
    name: `userProfile.actionsFor.${profileName}`,
  });
  await user.click(trigger);
  return { trigger, menu: await screen.findByRole("menu") };
}

describe("UserProfilesPanel", () => {
  beforeEach(() => {
    mocks.profiles = [];
    mocks.loading = false;
    mocks.error = null;
    mocks.conversations = [];
    mocks.create.mockReset();
    mocks.update.mockReset();
    mocks.remove.mockReset();
    mocks.setDefault.mockReset();
    mocks.refresh.mockReset();
    mocks.fetchConversations.mockReset().mockImplementation(async () => mocks.conversations);
  });

  it("shows a guided empty state and create action", async () => {
    const user = userEvent.setup();

    render(<UserProfilesPanel />);

    expect(screen.getByText("userProfile.noProfiles")).toBeInTheDocument();
    const addButtons = screen.getAllByRole("button", { name: "userProfile.addProfile" });
    expect(addButtons.length).toBeGreaterThanOrEqual(2);
    expect(addButtons[0]).toHaveAttribute("title", "userProfile.addProfile");
    expect(addButtons[1]).toHaveAttribute("title", "userProfile.addProfile");

    await user.click(addButtons[1]);
    expect(mocks.fetchConversations).toHaveBeenCalledWith("all");
  });

  it("shows conversation binding load failures separately from profile failures", async () => {
    mocks.error = "profile store offline";
    mocks.fetchConversations.mockRejectedValueOnce(new Error("conversation bindings offline"));

    render(<UserProfilesPanel />);

    expect(await screen.findByRole("alert", {
      name: "userProfile.conversationLoadFailed",
    })).toHaveAccessibleDescription("conversation bindings offline");
    expect(screen.getByRole("alert", { name: "userProfile.loadFailed" })).toHaveAccessibleDescription(
      "profile store offline",
    );
  });

  it("makes conversation binding retries explicit and blocks duplicate retries", async () => {
    const user = userEvent.setup();
    const retryRequest = createDeferred<Array<Record<string, unknown>>>();
    mocks.fetchConversations
      .mockRejectedValueOnce(new Error("conversation bindings offline"))
      .mockReturnValueOnce(retryRequest.promise);

    render(<UserProfilesPanel />);

    const retryButton = await screen.findByRole("button", {
      name: "userProfile.retryConversationLoad",
    });
    await user.click(retryButton);

    expect(retryButton).toBeDisabled();
    expect(retryButton).toHaveAttribute("aria-busy", "true");
    expect(retryButton).toHaveAccessibleName("userProfile.retryingConversationLoad");
    await user.click(retryButton);
    expect(mocks.fetchConversations).toHaveBeenCalledTimes(2);

    await act(async () => {
      retryRequest.resolve([]);
      await retryRequest.promise;
    });

    expect(screen.queryByRole("alert", {
      name: "userProfile.conversationLoadFailed",
    })).not.toBeInTheDocument();
  });

  it("ignores stale conversation binding callbacks after the loader changes", async () => {
    const staleRequest = createDeferred<Array<Record<string, unknown>>>();
    mocks.fetchConversations.mockReturnValueOnce(staleRequest.promise);
    const view = render(<UserProfilesPanel />);
    await waitFor(() => {
      expect(mocks.fetchConversations).toHaveBeenCalledTimes(1);
    });

    const latestLoader = vi.fn().mockResolvedValue([]);
    mocks.fetchConversations = latestLoader;
    view.rerender(<UserProfilesPanel />);
    await waitFor(() => {
      expect(latestLoader).toHaveBeenCalledWith("all");
    });

    await act(async () => {
      staleRequest.reject(new Error("stale conversation binding failure"));
      await staleRequest.promise.catch(() => undefined);
    });

    expect(screen.queryByText("stale conversation binding failure")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert", {
      name: "userProfile.conversationLoadFailed",
    })).not.toBeInTheDocument();
  });

  it("keeps the delete menu item disabled while conversation bindings are loading", async () => {
    const user = userEvent.setup();
    const loadRequest = createDeferred<Array<Record<string, unknown>>>();
    setDeletableProfileFixtures();
    mocks.fetchConversations.mockReturnValueOnce(loadRequest.promise);

    render(<UserProfilesPanel />);

    const { menu } = await openProfileActions(user, "Avery");
    const deleteButton = within(menu).getByRole("menuitem", {
      name: "userProfile.cannotDeleteBindingsUnknownFor.Avery",
    });
    expect(deleteButton).toHaveAttribute("aria-disabled", "true");
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(mocks.remove).not.toHaveBeenCalled();
  });

  it.each([
    ["empty", []],
    ["active-only", [{ id: "conv-active", status: "active", user_profile_id: "profile-2" }]],
  ])("keeps delete disabled after a binding load failure with %s cached conversations", async (_cache, conversations) => {
    const user = userEvent.setup();
    setDeletableProfileFixtures();
    mocks.conversations = conversations;
    mocks.fetchConversations.mockRejectedValueOnce(new Error("conversation bindings offline"));

    render(<UserProfilesPanel />);

    expect(await screen.findByRole("alert", {
      name: "userProfile.conversationLoadFailed",
    })).toBeInTheDocument();
    const { menu } = await openProfileActions(user, "Avery");
    const deleteButton = within(menu).getByRole("menuitem", {
      name: "userProfile.cannotDeleteBindingsUnknownFor.Avery",
    });
    expect(deleteButton).toHaveAttribute("aria-disabled", "true");
    expect(mocks.remove).not.toHaveBeenCalled();
  });

  it("restores deletion from the complete bind count after a successful retry", async () => {
    const user = userEvent.setup();
    const retryRequest = createDeferred<Array<Record<string, unknown>>>();
    setDeletableProfileFixtures();
    mocks.fetchConversations
      .mockRejectedValueOnce(new Error("conversation bindings offline"))
      .mockReturnValueOnce(retryRequest.promise);

    render(<UserProfilesPanel />);

    const retryButton = await screen.findByRole("button", {
      name: "userProfile.retryConversationLoad",
    });
    let actionMenu = await openProfileActions(user, "Avery");
    expect(within(actionMenu.menu).getByRole("menuitem", {
      name: "userProfile.cannotDeleteBindingsUnknownFor.Avery",
    })).toHaveAttribute("aria-disabled", "true");

    await user.keyboard("{Escape}");
    await user.click(retryButton);

    await act(async () => {
      retryRequest.resolve([]);
      await retryRequest.promise;
    });

    actionMenu = await openProfileActions(user, "Avery");
    const deleteButton = within(actionMenu.menu).getByRole("menuitem", {
      name: "userProfile.deleteProfileFor.Avery",
    });
    expect(deleteButton).not.toHaveAttribute("aria-disabled", "true");

    await user.click(deleteButton);
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
  });

  it("blocks confirmation when binding ownership becomes unknown after the dialog opens", async () => {
    const user = userEvent.setup();
    setDeletableProfileFixtures();
    const view = render(<UserProfilesPanel />);

    const { menu } = await openProfileActions(user, "Avery");
    const deleteButton = within(menu).getByRole("menuitem", {
      name: "userProfile.deleteProfileFor.Avery",
    });
    await user.click(deleteButton);
    const dialog = screen.getByRole("alertdialog");

    const pendingLoad = createDeferred<Array<Record<string, unknown>>>();
    mocks.fetchConversations = vi.fn().mockReturnValueOnce(pendingLoad.promise);
    view.rerender(<UserProfilesPanel />);

    const confirmButton = within(dialog).getByRole("button", {
      name: "userProfile.cannotDeleteBindingsUnknownFor.Avery",
    });
    expect(confirmButton).toBeDisabled();
    expect(confirmButton).toHaveAttribute(
      "title",
      "userProfile.cannotDeleteBindingsUnknownFor.Avery",
    );
    await user.click(confirmButton);
    expect(mocks.remove).not.toHaveBeenCalled();
  });

  it("keeps the complete binding snapshot when the shared active list changes", async () => {
    const user = userEvent.setup();
    setDeletableProfileFixtures();
    mocks.fetchConversations.mockResolvedValueOnce([
      { id: "conv-archived", status: "archived", user_profile_id: "profile-1" },
    ]);

    const view = render(<UserProfilesPanel />);

    let actionMenu = await openProfileActions(user, "Avery");
    expect(within(actionMenu.menu).getByRole("menuitem", {
      name: "userProfile.cannotDeleteBoundFor.Avery.1",
    })).toHaveAttribute("aria-disabled", "true");

    await user.keyboard("{Escape}");

    mocks.conversations = [
      { id: "conv-active", status: "active", user_profile_id: "profile-2" },
    ];
    view.rerender(<UserProfilesPanel />);

    actionMenu = await openProfileActions(user, "Avery");
    const deleteButton = within(actionMenu.menu).getByRole("menuitem", {
      name: "userProfile.cannotDeleteBoundFor.Avery.1",
    });
    expect(deleteButton).toHaveAttribute("aria-disabled", "true");
  });

  it("keeps confirmation disabled when a reload applies a real binding", async () => {
    const user = userEvent.setup();
    setDeletableProfileFixtures();
    const view = render(<UserProfilesPanel />);

    const { menu } = await openProfileActions(user, "Avery");
    const deleteButton = within(menu).getByRole("menuitem", {
      name: "userProfile.deleteProfileFor.Avery",
    });
    await user.click(deleteButton);
    const dialog = screen.getByRole("alertdialog");

    const reloadRequest = createDeferred<Array<Record<string, unknown>>>();
    mocks.fetchConversations = vi.fn().mockReturnValueOnce(reloadRequest.promise);
    view.rerender(<UserProfilesPanel />);
    await act(async () => {
      reloadRequest.resolve([{ id: "conv-bound", user_profile_id: "profile-1" }]);
      await reloadRequest.promise;
    });

    const confirmButton = within(dialog).getByRole("button", {
      name: "userProfile.cannotDeleteBoundFor.Avery.1",
    });
    expect(confirmButton).toBeDisabled();
    expect(confirmButton).toHaveAttribute("title", "userProfile.cannotDeleteBoundFor.Avery.1");
    await user.click(confirmButton);
    expect(mocks.remove).not.toHaveBeenCalled();
  });

  it("disables the delete menu item while a default change is pending", async () => {
    const user = userEvent.setup();
    const defaultRequest = createDeferred<unknown>();
    setDeletableProfileFixtures();
    mocks.setDefault.mockReturnValueOnce(defaultRequest.promise);

    render(<UserProfilesPanel />);

    let actionMenu = await openProfileActions(user, "Avery");
    await user.click(within(actionMenu.menu).getByRole("menuitem", {
      name: "userProfile.setDefaultFor.Avery",
    }));

    actionMenu = await openProfileActions(user, "Avery");
    const deleteButton = within(actionMenu.menu).getByRole("menuitem", {
      name: "userProfile.cannotDeleteWhileSettingDefaultFor.Avery",
    });
    expect(deleteButton).toHaveAttribute("aria-disabled", "true");
    await user.click(deleteButton);
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(mocks.remove).not.toHaveBeenCalled();
  });

  it("invalidates an open confirmation when the canonical target becomes default", async () => {
    const user = userEvent.setup();
    setDeletableProfileFixtures();
    const view = render(<UserProfilesPanel />);

    const { menu } = await openProfileActions(user, "Avery");
    const deleteButton = within(menu).getByRole("menuitem", {
      name: "userProfile.deleteProfileFor.Avery",
    });
    await user.click(deleteButton);
    const dialog = screen.getByRole("alertdialog");

    mocks.profiles = [
      { ...mocks.profiles[0], is_default: true },
      { ...mocks.profiles[1], is_default: false },
    ];
    view.rerender(<UserProfilesPanel />);

    const confirmButton = within(dialog).getByRole("button", {
      name: "userProfile.cannotDeleteDefault",
    });
    expect(confirmButton).toBeDisabled();
    expect(confirmButton).toHaveAttribute("title", "userProfile.cannotDeleteDefault");
    await user.click(confirmButton);
    expect(mocks.remove).not.toHaveBeenCalled();
  });

  it.each([
    {
      state: "the target disappears",
      profiles: [
        { id: "profile-2", username: "Morgan", is_default: true },
        { id: "profile-3", username: "Riley", is_default: false },
      ],
      reason: "userProfile.cannotDeleteMissing",
    },
    {
      state: "the target becomes the last profile",
      profiles: [
        { id: "profile-1", username: "Avery", is_default: false },
      ],
      reason: "userProfile.cannotDeleteLast",
    },
  ])("invalidates an open confirmation when $state", async ({ profiles, reason }) => {
    const user = userEvent.setup();
    setDeletableProfileFixtures();
    const view = render(<UserProfilesPanel />);

    const { menu } = await openProfileActions(user, "Avery");
    const deleteButton = within(menu).getByRole("menuitem", {
      name: "userProfile.deleteProfileFor.Avery",
    });
    await user.click(deleteButton);
    const dialog = screen.getByRole("alertdialog");

    mocks.profiles = profiles;
    view.rerender(<UserProfilesPanel />);

    const confirmButton = within(dialog).getByRole("button", { name: reason });
    expect(confirmButton).toBeDisabled();
    expect(confirmButton).toHaveAttribute("title", reason);
    await user.click(confirmButton);
    expect(mocks.remove).not.toHaveBeenCalled();
  });

  it("shows a retryable load failure instead of the empty profile state", async () => {
    const user = userEvent.setup();
    mocks.error = "profile store offline";

    render(<UserProfilesPanel />);

    expect(screen.getByRole("alert", { name: "userProfile.loadFailed" })).toHaveAccessibleDescription(
      "profile store offline",
    );
    expect(screen.queryByText("userProfile.noProfiles")).not.toBeInTheDocument();

    const retryButton = screen.getByRole("button", { name: "userProfile.retryLoad" });
    expect(retryButton).toHaveAttribute("title", "userProfile.retryLoad");
    await user.click(retryButton);

    expect(mocks.refresh).toHaveBeenCalledTimes(1);
  });

  it("keeps the editor open and shows the concrete save failure", async () => {
    const user = userEvent.setup();
    mocks.create.mockRejectedValueOnce(new Error("username is reserved"));

    render(<UserProfilesPanel />);

    await user.click(screen.getAllByRole("button", { name: "userProfile.addProfile" })[0]);
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "dialog-save" }));

    expect(within(dialog).getByRole("alert")).toHaveTextContent(
      "username is reserved",
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("keeps profile selection unchanged when a card action is opened", async () => {
    const user = userEvent.setup();
    setSelectableProfileFixtures();

    render(<UserProfilesPanel />);

    expect(screen.getByText("2024-02-03")).toBeInTheDocument();
    expect(screen.getByRole("button", {
      name: "userProfile.selectProfileFor.Avery",
    })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", {
      name: "userProfile.selectProfileFor.Morgan",
    })).toHaveAttribute("aria-pressed", "false");
    const { menu } = await openProfileActions(user, "Morgan");
    await user.click(within(menu).getByRole("menuitem", {
      name: "userProfile.deleteProfileFor.Morgan",
    }));

    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(screen.getByText("2024-02-03")).toBeInTheDocument();
    expect(screen.queryByText("2025-04-05")).not.toBeInTheDocument();
  });

  it("moves focus into delete confirmation and restores it on cancel", async () => {
    const user = userEvent.setup();
    setSelectableProfileFixtures();

    render(<UserProfilesPanel />);

    const { trigger, menu } = await openProfileActions(user, "Morgan");
    const deleteMorgan = within(menu).getByRole("menuitem", {
      name: "userProfile.deleteProfileFor.Morgan",
    });
    await user.click(deleteMorgan);

    const cancel = screen.getByRole("button", { name: "common.cancel" });
    expect(cancel).toHaveFocus();
    await user.click(cancel);

    await waitFor(() => expect(trigger).toHaveFocus());
  });

  it("restores focus to the selected profile after deletion removes the trigger", async () => {
    const user = userEvent.setup();
    setSelectableProfileFixtures();
    mocks.remove.mockImplementationOnce(async () => {
      mocks.profiles = [mocks.profiles[0]];
    });

    render(<UserProfilesPanel />);

    const { menu } = await openProfileActions(user, "Morgan");
    await user.click(within(menu).getByRole("menuitem", {
      name: "userProfile.deleteProfileFor.Morgan",
    }));
    await user.click(screen.getByRole("button", { name: "common.confirm" }));

    await waitFor(() => {
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    });
    expect(screen.getByRole("button", {
      name: "userProfile.selectProfileFor.Avery",
    })).toHaveFocus();
  });

  it("activates a card action from the keyboard without selecting its profile", async () => {
    const user = userEvent.setup();
    setSelectableProfileFixtures();

    render(<UserProfilesPanel />);

    const actionMenu = screen.getByRole("button", {
      name: "userProfile.actionsFor.Morgan",
    });
    actionMenu.focus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("menu")).toBeInTheDocument();
    await user.keyboard("{Enter}");

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("2024-02-03")).toBeInTheDocument();
    expect(screen.queryByText("2025-04-05")).not.toBeInTheDocument();
    expect(screen.getByRole("button", {
      name: "userProfile.selectProfileFor.Avery",
    })).toHaveAttribute("aria-pressed", "true");
  });

  it.each(["pointer", "keyboard"])(
    "selects a profile through the dedicated card button with %s input",
    async (input) => {
      const user = userEvent.setup();
      setSelectableProfileFixtures();

      render(<UserProfilesPanel />);

      const selectMorgan = screen.getByRole("button", {
        name: "userProfile.selectProfileFor.Morgan",
      });
      if (input === "pointer") {
        await user.click(selectMorgan);
      } else {
        selectMorgan.focus();
        await user.keyboard("{Enter}");
      }

      expect(screen.getByText("2025-04-05")).toBeInTheDocument();
      expect(screen.queryByText("2024-02-03")).not.toBeInTheDocument();
      expect(screen.getByRole("button", {
        name: "userProfile.selectProfileFor.Avery",
      })).toHaveAttribute("aria-pressed", "false");
      expect(selectMorgan).toHaveAttribute("aria-pressed", "true");
    },
  );

  it("does not submit the profile editor again while a save is pending", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.create.mockReturnValue(saveRequest.promise);

    render(<UserProfilesPanel />);

    await user.click(screen.getAllByRole("button", { name: "userProfile.addProfile" })[0]);
    const dialog = screen.getByRole("dialog");
    const saveButton = within(dialog).getByRole("button", { name: "dialog-save" });

    await user.click(saveButton);
    await user.click(saveButton);

    expect(mocks.create).toHaveBeenCalledTimes(1);

    await act(async () => {
      saveRequest.resolve(undefined);
      await saveRequest.promise;
      await Promise.resolve();
    });
  });

  it("ignores a stale save failure after another profile editor is opened", async () => {
    const user = userEvent.setup();
    const saveRequest = createDeferred<unknown>();
    mocks.profiles = [
      {
        id: "profile-1",
        username: "Avery",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: false,
      },
    ];
    mocks.create.mockReturnValueOnce(saveRequest.promise);

    render(<UserProfilesPanel />);

    await user.click(screen.getByRole("button", { name: "userProfile.addProfile" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "dialog-save" }));
    const { menu } = await openProfileActions(user, "Avery");
    await user.click(within(menu).getByRole("menuitem", {
      name: "userProfile.editProfileFor.Avery",
    }));

    await act(async () => {
      saveRequest.reject(new Error("stale save failed"));
      await saveRequest.promise.catch(() => undefined);
      await Promise.resolve();
    });

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.queryByText("stale save failed")).not.toBeInTheDocument();
  });

  it("keeps the delete confirmation open and shows the concrete delete failure", async () => {
    const user = userEvent.setup();
    const deleteRequest = createDeferred<unknown>();
    mocks.profiles = [
      {
        id: "profile-1",
        username: "Avery",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: false,
      },
      {
        id: "profile-2",
        username: "Morgan",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: true,
      },
    ];
    mocks.remove.mockReturnValueOnce(deleteRequest.promise);

    render(<UserProfilesPanel />);

    const { menu } = await openProfileActions(user, "Avery");
    const deleteButton = within(menu).getByRole("menuitem", {
      name: "userProfile.deleteProfileFor.Avery",
    });
    await user.click(deleteButton);
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "common.confirm" }));

    const deletingButton = await within(dialog).findByRole("button", { name: "common.deleting" });
    expect(deletingButton).toHaveAttribute("aria-busy", "true");
    expect(deletingButton).toHaveAttribute("title", "common.deleting");

    await act(async () => {
      deleteRequest.reject(new Error("profile is linked to active chats"));
      await deleteRequest.promise.catch(() => undefined);
    });

    expect(await within(dialog).findByRole("alert", { name: "userProfile.deleteFailed" })).toHaveAccessibleDescription(
      "profile is linked to active chats",
    );
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(mocks.remove).toHaveBeenCalledWith("profile-1");
  });

  it("marks set-default actions busy and blocks concurrent default changes", async () => {
    const user = userEvent.setup();
    const defaultRequest = createDeferred<unknown>();
    mocks.profiles = [
      {
        id: "profile-1",
        username: "Avery",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: false,
      },
      {
        id: "profile-2",
        username: "Riley",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: false,
      },
      {
        id: "profile-3",
        username: "Morgan",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: true,
      },
    ];
    mocks.setDefault.mockReturnValueOnce(defaultRequest.promise);

    render(<UserProfilesPanel />);

    let actionMenu = await openProfileActions(user, "Avery");
    const averyDefaultButton = within(actionMenu.menu).getByRole("menuitem", {
      name: "userProfile.setDefaultFor.Avery",
    });
    await user.click(averyDefaultButton);

    actionMenu = await openProfileActions(user, "Riley");
    const rileyDefaultButton = within(actionMenu.menu).getByRole("menuitem", {
      name: "userProfile.setDefaultFor.Riley",
    });
    expect(rileyDefaultButton).toHaveAttribute("aria-disabled", "true");

    await user.click(rileyDefaultButton);
    expect(mocks.setDefault).toHaveBeenCalledTimes(1);
    expect(mocks.setDefault).toHaveBeenCalledWith("profile-1");

    await act(async () => {
      defaultRequest.resolve(undefined);
      await defaultRequest.promise;
      await Promise.resolve();
    });

    await user.keyboard("{Escape}");
    expect(screen.getByRole("status")).toHaveTextContent("userProfile.saveSuccess");
  });

  it("names set-default failures in the panel status", async () => {
    const user = userEvent.setup();
    mocks.profiles = [
      {
        id: "profile-1",
        username: "Avery",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: false,
      },
      {
        id: "profile-2",
        username: "Morgan",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: true,
      },
    ];
    mocks.setDefault.mockRejectedValueOnce(new Error("default profile locked"));

    render(<UserProfilesPanel />);

    const { menu } = await openProfileActions(user, "Avery");
    await user.click(within(menu).getByRole("menuitem", {
      name: "userProfile.setDefaultFor.Avery",
    }));

    expect(await screen.findByRole("alert", { name: "userProfile.saveFailed" })).toHaveAccessibleDescription(
      "default profile locked",
    );
  });

  it("keeps birthday in the detail section and disables delete for bound profiles", async () => {
    mocks.profiles = [
      {
        id: "profile-1",
        username: "Avery",
        avatar_url: null,
        persona: "Archivist persona",
        signature: "Keeps every thread tidy.",
        birthday: "2024-02-03",
        is_default: false,
      },
      {
        id: "profile-2",
        username: "Morgan",
        avatar_url: null,
        persona: null,
        signature: null,
        birthday: null,
        is_default: true,
      },
    ];
    mocks.conversations = [
      { id: "conv-1", user_profile_id: "profile-1" },
    ];

    render(<UserProfilesPanel />);

    await waitFor(() => {
      expect(screen.queryByText("userProfile.retryingConversationLoad")).not.toBeInTheDocument();
    });

    expect(screen.getByText("2024-02-03")).toBeInTheDocument();
    expect(screen.getAllByText("userProfile.boundCount.1")).toHaveLength(2);
    expect(screen.getAllByText("2024-02-03")).toHaveLength(1);
    const user = userEvent.setup();
    const { menu } = await openProfileActions(user, "Avery");
    expect(
      within(menu).getByRole("menuitem", { name: "userProfile.editProfileFor.Avery" }),
    ).toHaveAttribute("title", "userProfile.editProfileFor.Avery");
    expect(
      within(menu).getByRole("menuitem", { name: "userProfile.setDefaultFor.Avery" }),
    ).toHaveAttribute("title", "userProfile.setDefaultFor.Avery");

    const deleteButton = within(menu).getByRole("menuitem", {
      name: "userProfile.cannotDeleteBoundFor.Avery.1",
    });
    expect(deleteButton).toHaveAttribute("title", "userProfile.cannotDeleteBoundFor.Avery.1");
    expect(deleteButton).toHaveAttribute("aria-disabled", "true");
  });
});
