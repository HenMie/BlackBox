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
}));

vi.mock("@/hooks/use-registration-status", () => ({
  useRegistrationStatus: () => mocks.registrationStatus,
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
}));

describe("LoginPage", () => {
  beforeEach(() => {
    mocks.api.mockReset();
    mocks.registrationStatus = {
      allowPublicRegistration: false,
      error: "",
      loading: false,
    };
    mocks.setTokens.mockReset();
  });

  it("hides the register link when public registration is disabled", () => {
    render(<LoginPage />);

    expect(
      screen.queryByRole("link", { name: "register" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText("registrationClosedNotice")).toBeInTheDocument();
  });

  it("shows an explicit status error instead of guessing registration availability", () => {
    mocks.registrationStatus = {
      allowPublicRegistration: null,
      error: "Request failed",
      loading: false,
    };

    render(<LoginPage />);

    expect(
      screen.queryByRole("link", { name: "register" }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText("registrationStatusUnavailableNotice"),
    ).toBeInTheDocument();
  });

  it("titles the password visibility toggle as its state changes", async () => {
    const user = userEvent.setup();

    render(<LoginPage />);

    const showButton = screen.getByRole("button", { name: "showPassword" });
    expect(showButton).toHaveAttribute("title", "showPassword");

    await user.click(showButton);

    expect(screen.getByRole("button", { name: "hidePassword" })).toHaveAttribute(
      "title",
      "hidePassword",
    );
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
