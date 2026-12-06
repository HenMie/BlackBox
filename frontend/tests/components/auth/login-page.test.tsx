import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import LoginPage from "@/app/auth/login/page";
import { ApiError } from "@/lib/api";

const mocks = vi.hoisted(() => ({
  api: vi.fn(),
  registrationStatus: {
    allowPublicRegistration: false,
    error: "",
    loading: false,
  },
  setTokens: vi.fn(),
  getUserRole: vi.fn(() => "admin"),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    api: (...args: unknown[]) => mocks.api(...args),
  };
});

vi.mock("@/lib/auth", () => ({
  setTokens: (...args: unknown[]) => mocks.setTokens(...args),
  getUserRole: () => mocks.getUserRole(),
}));

describe("LoginPage", () => {
  beforeEach(() => {
    mocks.api.mockReset();
    mocks.setTokens.mockReset();
    mocks.getUserRole.mockReturnValue("admin");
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
});
