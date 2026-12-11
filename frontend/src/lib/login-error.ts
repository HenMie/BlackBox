import type { ApiError } from "./api";

export type LoginErrorKey =
  | "invalidCredentials"
  | "accountDisabled"
  | "loginFailed";

export function resolveLoginErrorKey(error: ApiError): LoginErrorKey {
  const detail = error.message.trim().toLowerCase();

  if (error.status === 401 || detail === "invalid credentials") {
    return "invalidCredentials";
  }

  if (error.status === 403 || detail === "account disabled") {
    return "accountDisabled";
  }

  return "loginFailed";
}
