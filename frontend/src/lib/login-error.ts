import type { ApiError } from "./api";

export type LoginErrorKey =
  | "invalidCredentials"
  | "accountDisabled"
  | "loginFailed";

export type RegisterErrorKey =
  | "emailAlreadyRegistered"
  | "invalidRegistration"
  | "registrationDisabled"
  | "registerFailed";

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

export function resolveRegisterErrorKey(error: ApiError): RegisterErrorKey {
  const detail = error.message.trim().toLowerCase();

  if (error.status === 409 || detail === "email already registered") {
    return "emailAlreadyRegistered";
  }

  if (error.status === 400 || error.status === 422) {
    return "invalidRegistration";
  }

  if (
    error.status === 403 ||
    detail === "public registration is disabled"
  ) {
    return "registrationDisabled";
  }

  return "registerFailed";
}
