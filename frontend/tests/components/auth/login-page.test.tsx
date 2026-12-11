import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import LoginPage from "@/app/auth/login/page";
import { ApiError } from "@/lib/api";

const mocks = vi.hoisted(() => ({
  api: vi.fn(),
  clearTokens: vi.fn(),
  getTokenRole: vi.fn(),
  getUserRole: vi.fn(),
  isAuthenticated: vi.fn(),
  revokeRefreshToken: vi.fn(),
  setTokens: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    api: (...args: unknown[]) => mocks.api(...args),
  };
});

vi.mock("@/lib/auth", () => ({
  clearTokens: (...args: unknown[]) => mocks.clearTokens(...args),
  getTokenRole: (...args: unknown[]) => mocks.getTokenRole(...args),
  getUserRole: () => mocks.getUserRole(),
  isAuthenticated: () => mocks.isAuthenticated(),
  revokeRefreshToken: (...args: unknown[]) => mocks.revokeRefreshToken(...args),
  setTokens: (...args: unknown[]) => mocks.setTokens(...args),
}));

describe("LoginPage", () => {
  beforeEach(() => {
    mocks.api.mockReset();
    mocks.clearTokens.mockReset();
    mocks.getTokenRole.mockReset().mockReturnValue("admin");
    mocks.getUserRole.mockReset().mockReturnValue(null);
    mocks.isAuthenticated.mockReset().mockReturnValue(false);
    mocks.revokeRefreshToken.mockReset().mockResolvedValue(undefined);
    mocks.setTokens.mockReset();
  });

  it("does not expose a web registration entry", () => {
    render(<LoginPage />);

    expect(
      screen.queryByRole("link", { name: "register" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText("adminOnlyNotice")).toBeInTheDocument();
  });

  it("uses the administrator-only login copy", () => {
    render(<LoginPage />);

    expect(screen.getByText("loginDesc")).toBeInTheDocument();
  });

  it("titles the password visibility toggle without a duplicate static label", async () => {
    const user = userEvent.setup();

    render(<LoginPage />);

    const showButton = screen.getByRole("button", { name: "showPassword" });
    expect(showButton).toHaveAttribute("title", "showPassword");
    expect(screen.queryByText("showPassword")).not.toBeInTheDocument();

    await user.click(showButton);

    expect(screen.getByRole("button", { name: "hidePassword" })).toHaveAttribute(
      "title",
      "hidePassword",
    );
    expect(screen.queryByText("hidePassword")).not.toBeInTheDocument();
  });

  it("names login failures and keeps the mapped reason as alert detail", async () => {
    const user = userEvent.setup();
    mocks.api.mockRejectedValue(new ApiError(401, "Invalid credentials"));

    render(<LoginPage />);

    await user.type(screen.getByLabelText("email"), "friend@example.com");
    await user.type(screen.getByLabelText("password"), "wrong-password");
    await user.click(screen.getByRole("button", { name: "signIn" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "loginErrorTitle" }))
        .toHaveAccessibleDescription("invalidCredentials");
    });
    expect(mocks.setTokens).not.toHaveBeenCalled();
  });

  it("rejects non-admin accounts before storing tokens and immediately revokes the refresh token", async () => {
    const user = userEvent.setup();
    mocks.api.mockResolvedValue({
      access_token: "user-access-token",
      refresh_token: "user-refresh-token",
    });
    mocks.getTokenRole.mockReturnValue("user");

    render(<LoginPage />);

    await user.type(screen.getByLabelText("email"), "regular@example.com");
    await user.type(screen.getByLabelText("password"), "password123");
    await user.click(screen.getByRole("button", { name: "signIn" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "loginErrorTitle" }))
        .toHaveAccessibleDescription("adminRoleRequired");
    });
    expect(mocks.setTokens).not.toHaveBeenCalled();
    expect(mocks.revokeRefreshToken).toHaveBeenCalledWith("user-refresh-token");
  });
});
