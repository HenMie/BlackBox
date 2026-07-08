import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import RegisterPage from "@/app/auth/register/page";
import { ApiError } from "@/lib/api";

const mocks = vi.hoisted(() => ({
  api: vi.fn(),
  registrationStatus: {
    allowPublicRegistration: true,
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

describe("RegisterPage", () => {
  beforeEach(() => {
    mocks.api.mockReset();
    mocks.registrationStatus = {
      allowPublicRegistration: true,
      error: "",
      loading: false,
    };
    mocks.setTokens.mockReset();
  });

  it("renders a closed state instead of the form when registration is disabled", () => {
    mocks.registrationStatus = {
      allowPublicRegistration: false,
      loading: false,
    };

    render(<RegisterPage />);

    expect(screen.getByText("registrationClosedTitle")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "createAccount" }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "signIn" })).toBeInTheDocument();
  });

  it("renders an unavailable state instead of guessing when status lookup fails", () => {
    mocks.registrationStatus = {
      allowPublicRegistration: null,
      error: "Request failed",
      loading: false,
    };

    render(<RegisterPage />);

    expect(
      screen.getByText("registrationStatusUnavailableTitle"),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "createAccount" }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "signIn" })).toBeInTheDocument();
  });

  it("shows registrationDisabled when submit races with a backend shutdown", async () => {
    const user = userEvent.setup();
    mocks.api.mockRejectedValue(
      new ApiError(403, "Public registration is disabled"),
    );

    render(<RegisterPage />);

    await user.type(screen.getByLabelText("email"), "new@example.com");
    await user.type(screen.getByLabelText("username"), "NewUser");
    await user.type(screen.getByLabelText("password"), "strongpassword123");
    await user.click(screen.getByRole("button", { name: "createAccount" }));

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "registerErrorTitle" }))
        .toHaveAccessibleDescription("registrationDisabled");
    });
    expect(mocks.setTokens).not.toHaveBeenCalled();
  });

  it("titles the password visibility toggle as its state changes", async () => {
    const user = userEvent.setup();

    render(<RegisterPage />);

    const showButton = screen.getByRole("button", { name: "showPassword" });
    expect(showButton).toHaveAttribute("title", "showPassword");

    await user.click(showButton);

    expect(screen.getByRole("button", { name: "hidePassword" })).toHaveAttribute(
      "title",
      "hidePassword",
    );
  });
});
