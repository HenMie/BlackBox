import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const pathnameMock = vi.fn();
const guardMock = vi.fn();
const replaceMock = vi.fn();

vi.mock("next-intl", () => ({
  useTranslations: (ns: string) => (key: string) => `${ns}.${key}`,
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

import AdminLayout from "@/app/admin/layout";

describe("AdminLayout", () => {
  beforeEach(() => {
    pathnameMock.mockReset().mockReturnValue("/admin/logs");
    guardMock.mockReset().mockReturnValue(true);
    replaceMock.mockReset();
  });

  it("renders scrapbook shell navigation with the active section highlighted", () => {
    render(
      <AdminLayout>
        <div>admin-body</div>
      </AdminLayout>,
    );

    expect(screen.getByText("admin-body")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "admin.auditLogs" })[0]).toHaveAttribute("aria-current", "page");
    expect(screen.getAllByRole("button", { name: "nav.logout" })).toHaveLength(2);
    expect(screen.getAllByRole("link", { name: "admin.dashboard" })[0]).not.toHaveAttribute("aria-current");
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

  it("clears the session and returns to administrator login", async () => {
    render(<AdminLayout><div>admin-body</div></AdminLayout>);
    const logout = screen.getAllByRole("button", { name: "nav.logout" })[0];
    logout.click();
    expect(replaceMock).toHaveBeenCalledWith("/auth/login");
  });
});
