import { renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const replace = vi.fn();
const useAuthGuardMock = vi.fn();
const getUserRoleMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
}));

vi.mock("@/hooks/use-auth-guard", () => ({
  useAuthGuard: () => useAuthGuardMock(),
}));

vi.mock("@/lib/auth", () => ({
  getUserRole: () => getUserRoleMock(),
}));

import { useAdminGuard } from "@/hooks/use-admin-guard";

describe("useAdminGuard", () => {
  beforeEach(() => {
    replace.mockReset();
    useAuthGuardMock.mockReset();
    getUserRoleMock.mockReset();
  });

  it("redirects non-admin users to explicit forbidden route", async () => {
    useAuthGuardMock.mockReturnValue(true);
    getUserRoleMock.mockReturnValue("user");

    const { result } = renderHook(() => useAdminGuard());

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/forbidden");
    });

    expect(result.current).toBe(false);
  });
});
