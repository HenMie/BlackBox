import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AdminUsersPage from "@/app/admin/users/page";
import type { AdminUser } from "@/hooks/use-admin";
import { runSessionResets } from "@/lib/session-reset";

const mocks = vi.hoisted(() => ({
  createUser: vi.fn(),
  deleteUser: vi.fn(),
  refetchSettings: vi.fn(),
  refetchUsers: vi.fn(),
  toastError: vi.fn(),
  toastSuccess: vi.fn(),
  updateSettings: vi.fn(),
  updateUser: vi.fn(),
}));

const adminUsersState = vi.hoisted(() => ({
  data: {
    items: [] as AdminUser[],
    total: 0,
    page: 1,
    per_page: 20,
  },
  loading: false,
}));

const adminSystemSettingsState = vi.hoisted(() => ({
  data: {
    allow_public_registration: true,
    created_at: "2026-03-01T00:00:00Z",
    updated_at: "2026-03-01T00:00:00Z",
  },
  loading: false,
  error: "",
}));

vi.mock("sonner", () => ({
  toast: {
    error: (...args: unknown[]) => mocks.toastError(...args),
    success: (...args: unknown[]) => mocks.toastSuccess(...args),
  },
}));

vi.mock("@/hooks/use-admin", () => ({
  useAdminUsers: () => ({
    data: adminUsersState.data,
    loading: adminUsersState.loading,
    refetch: mocks.refetchUsers,
  }),
  adminCreateUser: (...args: unknown[]) => mocks.createUser(...args),
  adminUpdateUser: (...args: unknown[]) => mocks.updateUser(...args),
  adminDeleteUser: (...args: unknown[]) => mocks.deleteUser(...args),
  useAdminSystemSettings: () => ({
    data: adminSystemSettingsState.data,
    loading: adminSystemSettingsState.loading,
    error: adminSystemSettingsState.error,
    refetch: mocks.refetchSettings,
  }),
  updateAdminSystemSettings: (...args: unknown[]) => mocks.updateSettings(...args),
}));

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function makeAdminUser(overrides: Partial<AdminUser> = {}): AdminUser {
  return {
    id: "user-1",
    email: "person@example.test",
    username: "person",
    role: "user",
    status: "active",
    timezone: "Asia/Shanghai",
    last_online_at: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

describe("AdminUsersPage", () => {
  beforeEach(() => {
    adminUsersState.data = {
      items: [],
      total: 0,
      page: 1,
      per_page: 20,
    };
    adminUsersState.loading = false;
    adminSystemSettingsState.data = {
      allow_public_registration: true,
      created_at: "2026-03-01T00:00:00Z",
      updated_at: "2026-03-01T00:00:00Z",
    };
    adminSystemSettingsState.loading = false;
    adminSystemSettingsState.error = "";
    mocks.createUser.mockReset();
    mocks.deleteUser.mockReset();
    mocks.refetchSettings.mockReset().mockResolvedValue(undefined);
    mocks.refetchUsers.mockReset().mockResolvedValue(undefined);
    mocks.toastError.mockReset();
    mocks.toastSuccess.mockReset();
    mocks.updateSettings.mockReset().mockResolvedValue(undefined);
    mocks.updateUser.mockReset();
  });

  it("toggles public registration from the users page", async () => {
    const user = userEvent.setup();

    render(<AdminUsersPage />);

    const registrationSwitch = screen.getByRole("switch", { name: "switchLabel" });
    expect(registrationSwitch).toHaveAttribute("title", "switchLabel");

    await user.click(registrationSwitch);

    await waitFor(() => {
      expect(mocks.updateSettings).toHaveBeenCalledWith({
        allow_public_registration: false,
      });
    });
    expect(mocks.refetchSettings).toHaveBeenCalledTimes(1);
    expect(mocks.toastSuccess).toHaveBeenCalledWith("saved");
    expect(screen.queryByText("本页适合做什么")).not.toBeInTheDocument();
  });

  it("announces public registration saving state", async () => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<void>();
    mocks.updateSettings.mockReturnValueOnce(updateRequest.promise);

    render(<AdminUsersPage />);

    const registrationSwitch = screen.getByRole("switch", { name: "switchLabel" });
    await user.click(registrationSwitch);

    await waitFor(() => {
      expect(registrationSwitch).toBeDisabled();
    });
    expect(registrationSwitch).toHaveAttribute("aria-busy", "true");

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("saving");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveAttribute("aria-atomic", "true");
    expect(registrationSwitch.closest("div")?.querySelector(".animate-spin")).toHaveAttribute(
      "aria-hidden",
      "true",
    );

    await act(async () => {
      updateRequest.resolve();
      await updateRequest.promise;
    });

    await waitFor(() => {
      expect(mocks.refetchSettings).toHaveBeenCalledTimes(1);
    });
  });

  it("announces public registration settings errors", () => {
    adminSystemSettingsState.error = "registration settings unavailable";

    render(<AdminUsersPage />);

    const alert = screen.getByRole("alert", { name: "settingsLoadFailed" });
    expect(alert).toHaveAccessibleDescription("registration settings unavailable");
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });

  it("keeps the create dialog open and shows the concrete create failure", async () => {
    const user = userEvent.setup();
    mocks.createUser.mockRejectedValueOnce(new Error("email already exists"));

    render(<AdminUsersPage />);

    await user.click(screen.getByRole("button", { name: "createUser" }));
    const dialog = await screen.findByRole("dialog");

    await user.type(within(dialog).getByLabelText("email"), "exists@example.test");
    await user.type(within(dialog).getByLabelText("username"), "existing");
    await user.type(within(dialog).getByLabelText("password"), "secret123");
    expect(within(dialog).getByRole("combobox", { name: "role" })).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "create" }));

    expect(await within(dialog).findByRole("alert", {
      name: "createFailed",
    })).toHaveAccessibleDescription("email already exists");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(mocks.toastError).toHaveBeenCalledWith("email already exists");
    expect(mocks.refetchUsers).not.toHaveBeenCalled();
  });

  it("announces admin user creation while the request is running", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<void>();
    mocks.createUser.mockReturnValueOnce(createRequest.promise);

    render(<AdminUsersPage />);

    await user.click(screen.getByRole("button", { name: "createUser" }));
    const dialog = await screen.findByRole("dialog");

    await user.type(within(dialog).getByLabelText("email"), "new@example.test");
    await user.type(within(dialog).getByLabelText("username"), "new-user");
    await user.type(within(dialog).getByLabelText("password"), "secret123");
    await user.click(within(dialog).getByRole("button", { name: "create" }));

    const creatingButton = await within(dialog).findByRole("button", { name: "creating" });
    expect(creatingButton).toBeDisabled();
    expect(creatingButton).toHaveAttribute("aria-busy", "true");
    expect(creatingButton).toHaveAttribute("aria-live", "polite");
    expect(creatingButton).toHaveAttribute("aria-atomic", "true");
    expect(creatingButton.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");

    await act(async () => {
      createRequest.resolve();
      await createRequest.promise;
    });

    await waitFor(() => {
      expect(mocks.refetchUsers).toHaveBeenCalledTimes(1);
    });
    expect(mocks.toastSuccess).toHaveBeenCalledWith("saved");
  });

  it("clears an open create form, including its password, when the session changes", async () => {
    const user = userEvent.setup();

    render(<AdminUsersPage />);

    await user.click(screen.getByRole("button", { name: "createUser" }));
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("password"), "secret123");

    act(() => runSessionResets());

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "createUser" }));
    const resetDialog = await screen.findByRole("dialog");
    expect(within(resetDialog).getByLabelText("password")).toHaveValue("");
  });

  it("does not apply a completed create action to a newer session", async () => {
    const user = userEvent.setup();
    const createRequest = createDeferred<void>();
    mocks.createUser.mockReturnValueOnce(createRequest.promise);

    render(<AdminUsersPage />);

    await user.click(screen.getByRole("button", { name: "createUser" }));
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("email"), "new@example.test");
    await user.type(within(dialog).getByLabelText("username"), "new-user");
    await user.type(within(dialog).getByLabelText("password"), "secret123");
    await user.click(within(dialog).getByRole("button", { name: "create" }));
    await within(dialog).findByRole("button", { name: "creating" });

    act(() => runSessionResets());
    await act(async () => {
      createRequest.resolve();
      await createRequest.promise;
    });

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(mocks.refetchUsers).not.toHaveBeenCalled();
    expect(mocks.toastSuccess).not.toHaveBeenCalled();
  });

  it("keeps the delete confirmation open and shows the concrete delete failure", async () => {
    const user = userEvent.setup();
    const adminUser = makeAdminUser();
    adminUsersState.data = {
      items: [adminUser],
      total: 1,
      page: 1,
      per_page: 20,
    };
    mocks.deleteUser.mockRejectedValueOnce(new Error("cannot delete active owner"));

    render(<AdminUsersPage />);

    const tableActions = within(screen.getByRole("table")).getByRole("button", {
      name: "actionsFor",
    });
    expect(tableActions).toHaveAttribute("title", "actionsFor");
    await user.click(tableActions);
    await user.click(await screen.findByRole("menuitem", { name: "delete" }));
    const dialog = await screen.findByRole("alertdialog");

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    expect(await within(dialog).findByRole("alert", {
      name: "deleteFailed",
    })).toHaveAccessibleDescription("cannot delete active owner");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(mocks.deleteUser).toHaveBeenCalledWith("user-1");
    expect(mocks.refetchUsers).not.toHaveBeenCalled();
  });

  it("announces admin user deletion while the request is running", async () => {
    const user = userEvent.setup();
    const deleteRequest = createDeferred<void>();
    const adminUser = makeAdminUser();
    adminUsersState.data = {
      items: [adminUser],
      total: 1,
      page: 1,
      per_page: 20,
    };
    mocks.deleteUser.mockReturnValueOnce(deleteRequest.promise);

    render(<AdminUsersPage />);

    const tableActions = within(screen.getByRole("table")).getByRole("button", {
      name: "actionsFor",
    });
    await user.click(tableActions);
    await user.click(await screen.findByRole("menuitem", { name: "delete" }));
    const dialog = await screen.findByRole("alertdialog");

    await user.click(within(dialog).getByRole("button", { name: "delete" }));

    const deletingButton = await within(dialog).findByRole("button", {
      name: "deleting",
    });
    expect(deletingButton).toBeDisabled();
    expect(deletingButton).toHaveAttribute("aria-busy", "true");
    expect(deletingButton).toHaveAttribute("aria-live", "polite");
    expect(deletingButton).toHaveAttribute("aria-atomic", "true");
    expect(deletingButton.querySelector(".animate-spin")).toHaveAttribute(
      "aria-hidden",
      "true",
    );

    await act(async () => {
      deleteRequest.resolve();
      await deleteRequest.promise;
    });

    await waitFor(() => {
      expect(mocks.refetchUsers).toHaveBeenCalledTimes(1);
    });
  });

  it.each([
    { kind: "role", menuItem: "promoteAdmin", payload: { role: "admin" } },
    { kind: "status", menuItem: "disable", payload: { status: "disabled" } },
  ])("announces admin user $kind updates while the request is running", async ({ menuItem, payload }) => {
    const user = userEvent.setup();
    const updateRequest = createDeferred<void>();
    const adminUser = makeAdminUser();
    adminUsersState.data = {
      items: [adminUser],
      total: 1,
      page: 1,
      per_page: 20,
    };
    mocks.updateUser.mockReturnValueOnce(updateRequest.promise);

    render(<AdminUsersPage />);

    const table = screen.getByRole("table");
    const tableActions = within(table).getByRole("button", {
      name: "actionsFor",
    });
    await user.click(tableActions);
    await user.click(await screen.findByRole("menuitem", { name: menuItem }));

    await waitFor(() => {
      expect(mocks.updateUser).toHaveBeenCalledWith("user-1", payload);
    });
    const savingActions = await within(table).findByRole("button", {
      name: "saving",
    });
    expect(savingActions).toBeDisabled();
    expect(savingActions).toHaveAttribute("aria-busy", "true");
    expect(savingActions).toHaveAttribute("aria-live", "polite");
    expect(savingActions).toHaveAttribute("aria-atomic", "true");
    expect(savingActions.querySelector(".animate-spin")).toHaveAttribute(
      "aria-hidden",
      "true",
    );

    await act(async () => {
      updateRequest.resolve();
      await updateRequest.promise;
    });

    await waitFor(() => {
      expect(mocks.refetchUsers).toHaveBeenCalledTimes(1);
    });
  });

  it("names pagination controls", () => {
    adminUsersState.data = {
      items: [
        {
          id: "user-1",
          email: "person@example.test",
          username: "person",
          role: "user",
          status: "active",
          timezone: "Asia/Shanghai",
          last_online_at: null,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
        },
      ],
      total: 25,
      page: 1,
      per_page: 20,
    };

    render(<AdminUsersPage />);

    expect(screen.getByRole("textbox", { name: "search" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "allRoles" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "allStatuses" })).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "compactList" })).getByRole("listitem")).toBeInTheDocument();
    expect(
      within(screen.getByRole("list", { name: "compactList" })).getByRole("button", {
        name: "actionsFor",
      }),
    ).toHaveAttribute("title", "actionsFor");
    expect(screen.getByRole("button", { name: "prev" })).toHaveAttribute(
      "title",
      "prev",
    );
    expect(screen.getByRole("button", { name: "next" })).toHaveAttribute(
      "title",
      "next",
    );
  });
});
