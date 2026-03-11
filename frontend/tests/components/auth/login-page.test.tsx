import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import LoginPage from "@/app/auth/login/page";

const mocks = vi.hoisted(() => ({
  registrationStatus: {
    allowPublicRegistration: false,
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
});
