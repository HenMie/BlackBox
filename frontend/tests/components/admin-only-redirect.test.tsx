import { render } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const replace = vi.fn();
const authGuard = vi.fn();
const role = vi.fn();

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));
vi.mock("@/hooks/use-auth-guard", () => ({ useAuthGuard: () => authGuard() }));
vi.mock("@/lib/auth", () => ({ getUserRole: () => role() }));

import { AdminOnlyRedirect } from "@/components/admin-only-redirect";

describe("AdminOnlyRedirect", () => {
  beforeEach(() => {
    replace.mockReset();
    authGuard.mockReset();
    role.mockReset();
  });

  it("sends an administrator to the admin panel", () => {
    authGuard.mockReturnValue(true);
    role.mockReturnValue("admin");
    render(<AdminOnlyRedirect />);
    expect(replace).toHaveBeenCalledWith("/admin");
  });

  it("sends a non-administrator to the forbidden page", () => {
    authGuard.mockReturnValue(true);
    role.mockReturnValue("user");
    render(<AdminOnlyRedirect />);
    expect(replace).toHaveBeenCalledWith("/forbidden");
  });

  it("waits for authentication before redirecting", () => {
    authGuard.mockReturnValue(false);
    render(<AdminOnlyRedirect />);
    expect(replace).not.toHaveBeenCalled();
  });
});
