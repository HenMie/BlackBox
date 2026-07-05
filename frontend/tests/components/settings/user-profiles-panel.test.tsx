import { act, render, screen, within } from "@testing-library/react";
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
  loadConversations: vi.fn().mockResolvedValue(undefined),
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
      loadConversations: mocks.loadConversations,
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
    mocks.loadConversations.mockClear();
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
    expect(mocks.loadConversations).toHaveBeenCalledWith("all");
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
    await user.click(screen.getByRole("button", { name: "userProfile.editProfileFor.Avery" }));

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

    await user.click(screen.getByRole("button", { name: "userProfile.deleteProfileFor.Avery" }));
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "common.confirm" }));

    const deletingButton = await within(dialog).findByRole("button", { name: "common.deleting" });
    expect(deletingButton).toHaveAttribute("aria-busy", "true");
    expect(deletingButton).toHaveAttribute("title", "common.deleting");

    deleteRequest.reject(new Error("profile is linked to active chats"));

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

    const averyDefaultButton = screen.getByRole("button", {
      name: "userProfile.setDefaultFor.Avery",
    });
    const rileyDefaultButton = screen.getByRole("button", {
      name: "userProfile.setDefaultFor.Riley",
    });

    await user.click(averyDefaultButton);

    expect(averyDefaultButton).toHaveAttribute("aria-busy", "true");
    expect(averyDefaultButton).toHaveAttribute("aria-label", "userProfile.settingDefaultFor.Avery");
    expect(averyDefaultButton).toHaveAttribute("title", "userProfile.settingDefaultFor.Avery");
    expect(screen.getByRole("button", { name: "userProfile.settingDefault" })).toHaveAttribute(
      "title",
      "userProfile.settingDefaultFor.Avery",
    );
    expect(rileyDefaultButton).toBeDisabled();

    await user.click(rileyDefaultButton);
    expect(mocks.setDefault).toHaveBeenCalledTimes(1);
    expect(mocks.setDefault).toHaveBeenCalledWith("profile-1");

    await act(async () => {
      defaultRequest.resolve(undefined);
      await defaultRequest.promise;
      await Promise.resolve();
    });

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

    await user.click(screen.getByRole("button", {
      name: "userProfile.setDefaultFor.Avery",
    }));

    expect(await screen.findByRole("alert", { name: "userProfile.saveFailed" })).toHaveAccessibleDescription(
      "default profile locked",
    );
  });

  it("keeps birthday in the detail section and disables delete for bound profiles", () => {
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

    expect(screen.getByText("2024-02-03")).toBeInTheDocument();
    expect(screen.getByText("userProfile.boundCount.1")).toBeInTheDocument();
    expect(screen.getAllByText("2024-02-03")).toHaveLength(1);
    expect(
      screen.getByRole("button", { name: "userProfile.editProfileFor.Avery" }),
    ).toHaveAttribute("title", "userProfile.editProfileFor.Avery");
    expect(
      screen.getByRole("button", { name: "userProfile.setDefaultFor.Avery" }),
    ).toHaveAttribute("title", "userProfile.setDefaultFor.Avery");

    const deleteButton = screen.getByRole("button", {
      name: "userProfile.cannotDeleteBoundFor.Avery.1",
    });
    expect(deleteButton).toHaveAttribute("title", "userProfile.cannotDeleteBoundFor.Avery.1");
    expect(deleteButton).toBeDisabled();
  });
});
