import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import LoginPage from "@/app/auth/login/page";

const mocks = vi.hoisted(() => ({
  registrationStatus: {
    allowPublicRegistration: false,
    error: "",
    loading: false,
  },
}));

vi.mock("@/hooks/use-registration-status", () => ({
  useRegistrationStatus: () => mocks.registrationStatus,
}));

describe("LoginPage", () => {
  beforeEach(() => {
    mocks.registrationStatus = {
      allowPublicRegistration: false,
      error: "",
      loading: false,
    };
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
});
