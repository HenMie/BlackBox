import { describe, expect, it } from "vitest";
import { ApiError } from "@/lib/api";
import {
  resolveLoginErrorKey,
  resolveRegisterErrorKey,
} from "@/lib/login-error";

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

describe("resolveRegisterErrorKey", () => {
  it("maps 409 to emailAlreadyRegistered", () => {
    const err = new ApiError(409, "anything");

    expect(resolveRegisterErrorKey(err)).toBe("emailAlreadyRegistered");
  });

  it("maps backend duplicate-email detail", () => {
    const err = new ApiError(500, "Email already registered");

    expect(resolveRegisterErrorKey(err)).toBe("emailAlreadyRegistered");
  });

  it("maps 422 to invalidRegistration", () => {
    const err = new ApiError(422, "validation error");

    expect(resolveRegisterErrorKey(err)).toBe("invalidRegistration");
  });

  it("maps 400 to invalidRegistration", () => {
    const err = new ApiError(400, "bad request");

    expect(resolveRegisterErrorKey(err)).toBe("invalidRegistration");
  });

  it("maps public-registration-disabled to registrationDisabled", () => {
    const err = new ApiError(403, "Public registration is disabled");

    expect(resolveRegisterErrorKey(err)).toBe("registrationDisabled");
  });

  it("falls back to registerFailed for unknown errors", () => {
    const err = new ApiError(500, "Server error");

    expect(resolveRegisterErrorKey(err)).toBe("registerFailed");
  });
});
