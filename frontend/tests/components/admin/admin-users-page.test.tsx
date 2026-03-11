import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AdminUsersPage from "@/app/admin/users/page";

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

vi.mock("sonner", () => ({
  toast: {
    error: (...args: unknown[]) => mocks.toastError(...args),
    success: (...args: unknown[]) => mocks.toastSuccess(...args),
  },
}));

vi.mock("@/hooks/use-admin", () => ({
  useAdminUsers: () => ({
    data: {
      items: [],
      total: 0,
      page: 1,
      per_page: 20,
    },
    loading: false,
    refetch: mocks.refetchUsers,
  }),
  adminCreateUser: (...args: unknown[]) => mocks.createUser(...args),
  adminUpdateUser: (...args: unknown[]) => mocks.updateUser(...args),
  adminDeleteUser: (...args: unknown[]) => mocks.deleteUser(...args),
  useAdminSystemSettings: () => ({
    data: {
      allow_public_registration: true,
      created_at: "2026-03-01T00:00:00Z",
      updated_at: "2026-03-01T00:00:00Z",
    },
    loading: false,
    error: "",
    refetch: mocks.refetchSettings,
  }),
  updateAdminSystemSettings: (...args: unknown[]) => mocks.updateSettings(...args),
}));

describe("AdminUsersPage", () => {
  beforeEach(() => {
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

    await user.click(screen.getByRole("switch"));

    await waitFor(() => {
      expect(mocks.updateSettings).toHaveBeenCalledWith({
        allow_public_registration: false,
      });
    });
    expect(mocks.refetchSettings).toHaveBeenCalledTimes(1);
    expect(mocks.toastSuccess).toHaveBeenCalledWith("save");
  });
});
