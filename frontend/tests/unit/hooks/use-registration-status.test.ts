import { renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api";
import { useRegistrationStatus } from "@/hooks/use-registration-status";

const mocks = vi.hoisted(() => ({
  api: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    api: (...args: unknown[]) => mocks.api(...args),
  };
});

describe("useRegistrationStatus", () => {
  beforeEach(() => {
    mocks.api.mockReset();
  });

  it("loads the public registration flag", async () => {
    mocks.api.mockResolvedValue({ allow_public_registration: false });

    const { result } = renderHook(() => useRegistrationStatus());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.allowPublicRegistration).toBe(false);
    expect(result.current.error).toBe("");
  });

  it("exposes lookup failures instead of silently assuming registration is open", async () => {
    mocks.api.mockRejectedValue(new ApiError(503, "Service unavailable"));

    const { result } = renderHook(() => useRegistrationStatus());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.allowPublicRegistration).toBeNull();
    expect(result.current.error).toBe("Service unavailable");
  });
});
