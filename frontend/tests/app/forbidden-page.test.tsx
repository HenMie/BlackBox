import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const isAuthenticatedMock = vi.fn();
const getUserRoleMock = vi.fn();
const logoutSessionMock = vi.fn();

vi.mock("@/lib/auth", () => ({
  isAuthenticated: () => isAuthenticatedMock(),
  getUserRole: () => getUserRoleMock(),
  logoutSession: () => logoutSessionMock(),
}));

import ForbiddenPage from "@/app/forbidden/page";

describe("ForbiddenPage", () => {
  beforeEach(() => {
    isAuthenticatedMock.mockReset().mockReturnValue(true);
    getUserRoleMock.mockReset().mockReturnValue("user");
    logoutSessionMock.mockReset().mockResolvedValue(undefined);
  });

  it("renders localized admin-only access notice and clears non-admin sessions", () => {
    render(<ForbiddenPage />);

    expect(screen.getByText("subtitle")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "title" })).toBeInTheDocument();
    expect(screen.getByText("description")).toBeInTheDocument();
    expect(screen.getByText("hint")).toBeInTheDocument();
    expect(logoutSessionMock).toHaveBeenCalledTimes(1);

    const loginLink = screen.getByRole("link", { name: "action" });
    expect(loginLink).toHaveAttribute("href", "/auth/login");
  });

  it("keeps existing admin sessions intact", () => {
    getUserRoleMock.mockReturnValue("admin");

    render(<ForbiddenPage />);

    expect(logoutSessionMock).not.toHaveBeenCalled();
  });
});
