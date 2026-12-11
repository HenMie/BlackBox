import { describe, expect, it } from "vitest";
import { ApiError } from "@/lib/api";
import { resolveLoginErrorKey } from "@/lib/login-error";

describe("resolveLoginErrorKey", () => {
  it("maps 401 to invalidCredentials", () => {
    const err = new ApiError(401, "anything");

    expect(resolveLoginErrorKey(err)).toBe("invalidCredentials");
  });

  it("maps backend invalid credentials detail", () => {
    const err = new ApiError(500, "Invalid credentials");

    expect(resolveLoginErrorKey(err)).toBe("invalidCredentials");
  });

  it("maps 403 to accountDisabled", () => {
    const err = new ApiError(403, "forbidden");

    expect(resolveLoginErrorKey(err)).toBe("accountDisabled");
  });

  it("maps backend disabled account detail", () => {
    const err = new ApiError(500, "Account disabled");

    expect(resolveLoginErrorKey(err)).toBe("accountDisabled");
  });

  it("falls back to loginFailed for unknown errors", () => {
    const err = new ApiError(500, "Server error");

    expect(resolveLoginErrorKey(err)).toBe("loginFailed");
  });
});
