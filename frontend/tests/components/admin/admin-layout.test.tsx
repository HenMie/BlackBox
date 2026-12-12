import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const pathnameMock = vi.fn();
const guardMock = vi.fn();
const replaceMock = vi.fn();
const logoutSessionMock = vi.fn();
const logoutAllSessionsMock = vi.fn();
const toastErrorMock = vi.fn();

vi.mock("sonner", () => ({
  toast: {
    error: (...args: unknown[]) => toastErrorMock(...args),
  },
}));

vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => (key: string) => `${ns}.${key}`,
  useLocale: () => "zh-CN",
}));

vi.mock("next/navigation", async () => {
  const actual = await vi.importActual<typeof import("next/navigation")>("next/navigation");
  return {
    ...actual,
    usePathname: () => pathnameMock(),
    useRouter: () => ({ replace: replaceMock }),
  };
});

vi.mock("@/hooks/use-admin-guard", () => ({
  useAdminGuard: () => guardMock(),
}));

vi.mock("@/lib/auth", () => ({
  logoutSession: () => logoutSessionMock(),
  logoutAllSessions: () => logoutAllSessionsMock(),
}));

import AdminLayout from "@/app/admin/layout";

describe("AdminLayout", () => {
  beforeEach(() => {
    pathnameMock.mockReset().mockReturnValue("/admin/logs");
    guardMock.mockReset().mockReturnValue(true);
    replaceMock.mockReset();
    logoutSessionMock.mockReset().mockResolvedValue(undefined);
    logoutAllSessionsMock.mockReset().mockResolvedValue(undefined);
    toastErrorMock.mockReset();
  });

  it("renders shell navigation with theme, locale, skip link, and logout controls", () => {
    render(
      <AdminLayout>
        <div>admin-body</div>
      </AdminLayout>,
    );

    expect(screen.getByText("admin-body")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "nav.skipToContent" })).toHaveAttribute(
      "href",
      "#admin-main-content",
    );
    expect(screen.getByRole("link", { name: "admin.auditLogs" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("link", { name: "admin.modelProviders.title" })).toHaveAttribute(
      "href",
      "/admin/model-presets",
    );
    expect(screen.getAllByRole("button", { name: "nav.logout" })).toHaveLength(2);
    expect(screen.getAllByRole("button", { name: "nav.logoutAll" })).toHaveLength(2);
    expect(screen.getAllByRole("button", { name: "common.switchToLightTheme" })).toHaveLength(2);
    expect(screen.getAllByRole("combobox", { name: "settings.language" })).toHaveLength(2);
    expect(screen.getByRole("link", { name: "admin.dashboard" })).not.toHaveAttribute(
      "aria-current",
    );
  });

  it("returns nothing when admin guard blocks the shell", () => {
    guardMock.mockReturnValue(false);

    const { container } = render(
      <AdminLayout>
        <div>hidden-body</div>
      </AdminLayout>,
    );

    expect(container).toBeEmptyDOMElement();
    expect(screen.queryByText("hidden-body")).not.toBeInTheDocument();
  });

  it("revokes the session and returns to administrator login", async () => {
    const user = userEvent.setup();
    render(
      <AdminLayout>
        <div>admin-body</div>
      </AdminLayout>,
    );

    await user.click(screen.getAllByRole("button", { name: "nav.logout" })[0]);

    await waitFor(() => {
      expect(logoutSessionMock).toHaveBeenCalledTimes(1);
      expect(replaceMock).toHaveBeenCalledWith("/auth/login");
    });
  });

  it("requires confirmation before signing out all devices", async () => {
    const user = userEvent.setup();
    render(
      <AdminLayout>
        <div>admin-body</div>
      </AdminLayout>,
    );

    await user.click(screen.getAllByRole("button", { name: "nav.logoutAll" })[0]);
    expect(logoutAllSessionsMock).not.toHaveBeenCalled();

    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "common.confirm" }));

    await waitFor(() => {
      expect(logoutAllSessionsMock).toHaveBeenCalledTimes(1);
      expect(replaceMock).toHaveBeenCalledWith("/auth/login");
    });
  });

  it("surfaces server errors when signing out all devices fails while still redirecting to login", async () => {
    const user = userEvent.setup();
    logoutAllSessionsMock.mockRejectedValueOnce(
      new Error("Server rejected logout-all"),
    );
    render(
      <AdminLayout>
        <div>admin-body</div>
      </AdminLayout>,
    );

    await user.click(screen.getAllByRole("button", { name: "nav.logoutAll" })[0]);
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "common.confirm" }));

    await waitFor(() => {
      expect(logoutAllSessionsMock).toHaveBeenCalledTimes(1);
      expect(toastErrorMock).toHaveBeenCalledWith("Server rejected logout-all");
      expect(replaceMock).toHaveBeenCalledWith("/auth/login");
    });
  });
});
