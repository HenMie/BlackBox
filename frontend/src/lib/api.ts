import {
  clearTokensForSession,
  getAccessToken,
  getRefreshToken,
  parseJwtSubject,
  setRefreshedTokens,
} from "./auth";
import {
  AuthSessionChangedError,
  assertSessionEpoch,
  getSessionEpoch,
} from "./session-reset";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";
const ERROR_REPORT_PATH = "/v1/error-reports";

let lastReportedError = { message: "", timestamp: 0 };

async function reportError(payload: {
  level?: string;
  source?: "web" | "frontend" | "ios";
  message: string;
  stack_trace?: string;
  path?: string;
  context?: Record<string, unknown>;
}) {
  const now = Date.now();
  if (
    payload.message === lastReportedError.message &&
    now - lastReportedError.timestamp < 5000
  ) {
    return;
  }
  lastReportedError = { message: payload.message, timestamp: now };

  const token = getAccessToken();
  if (!token) return;

  try {
    const res = await fetch(`${API_BASE}${ERROR_REPORT_PATH}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      console.error("[api] Failed to report error:", `HTTP ${res.status}`);
    }
  } catch (error) {
    console.error("[api] Failed to report error:", error);
  }
}

interface FetchOptions extends RequestInit {
  skipAuth?: boolean;
}

export type RefreshStatus = "success" | "invalid" | "network" | "superseded";

const CROSS_TAB_REFRESH_LOCK = "blackbox_auth_refresh";

async function withCrossTabRefreshLock<T>(task: () => Promise<T>): Promise<T> {
  let lockManager: LockManager | undefined;
  try {
    if (typeof navigator !== "undefined") {
      lockManager = navigator.locks;
    }
  } catch {
    lockManager = undefined;
  }

  if (!lockManager || typeof lockManager.request !== "function") {
    return task();
  }

  let entered = false;
  try {
    return await lockManager.request(CROSS_TAB_REFRESH_LOCK, () => {
      entered = true;
      return task();
    });
  } catch (error) {
    if (entered) {
      throw error;
    }
    return task();
  }
}

function hasConflictingSessionSubject(
  previousToken: string | null,
  candidateToken: string,
): boolean {
  const previousSubject = parseJwtSubject(previousToken);
  const candidateSubject = parseJwtSubject(candidateToken);
  return Boolean(
    previousSubject &&
      candidateSubject &&
      previousSubject !== candidateSubject,
  );
}

let refreshRequest: {
  epoch: number;
  refreshToken: string | null;
  promise: Promise<RefreshStatus>;
} | null = null;

export async function refreshTokens(): Promise<RefreshStatus> {
  const requestEpoch = getSessionEpoch();
  const refreshToken = getRefreshToken();
  if (
    refreshRequest?.epoch === requestEpoch &&
    refreshRequest.refreshToken === refreshToken
  ) {
    return refreshRequest.promise;
  }

  const promise = doRefresh(requestEpoch, refreshToken);
  refreshRequest = { epoch: requestEpoch, refreshToken, promise };
  try {
    return await promise;
  } finally {
    if (refreshRequest?.promise === promise) {
      refreshRequest = null;
    }
  }
}

async function doRefresh(
  requestEpoch: number,
  refreshToken: string | null,
): Promise<RefreshStatus> {
  return withCrossTabRefreshLock(async () => {
    if (getSessionEpoch() !== requestEpoch || getRefreshToken() !== refreshToken) {
      return "superseded";
    }

    if (!refreshToken) {
      return clearTokensForSession(requestEpoch, { refreshToken })
        ? "invalid"
        : "superseded";
    }

    let res: Response;
    try {
      res = await fetch(`${API_BASE}/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    } catch {
      if (getSessionEpoch() !== requestEpoch || getRefreshToken() !== refreshToken) {
        return "superseded";
      }
      return "network";
    }

    if (getSessionEpoch() !== requestEpoch || getRefreshToken() !== refreshToken) {
      return "superseded";
    }

    if (res.status === 401) {
      return clearTokensForSession(requestEpoch, { refreshToken })
        ? "invalid"
        : "superseded";
    }
    if (!res.ok) {
      const message = await getErrorMessage(res);
      if (getSessionEpoch() !== requestEpoch || getRefreshToken() !== refreshToken) {
        return "superseded";
      }
      throw new ApiError(res.status, message);
    }

    const data = await res.json();
    return setRefreshedTokens(
      data.access_token,
      data.refresh_token,
      requestEpoch,
      refreshToken,
    )
      ? "success"
      : "superseded";
  });
}

function buildHeaders(fetchOptions: RequestInit, skipAuth?: boolean) {
  const headers = new Headers(fetchOptions.headers);

  if (!skipAuth) {
    const token = getAccessToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  if (!headers.has("Content-Type") && fetchOptions.body && typeof fetchOptions.body === "string") {
    headers.set("Content-Type", "application/json");
  }

  return headers;
}

async function retryWithAccessToken(
  path: string,
  fetchOptions: RequestInit,
  headers: Headers,
  requestEpoch: number,
  token: string,
): Promise<{ response: Response; epoch: number }> {
  headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(`${API_BASE}${path}`, { ...fetchOptions, headers });
  assertSessionEpoch(requestEpoch);
  if (res.status === 401) {
    const cleared = clearTokensForSession(requestEpoch, { accessToken: token });
    return {
      response: res,
      epoch: cleared ? getSessionEpoch() : requestEpoch,
    };
  }
  return { response: res, epoch: requestEpoch };
}

async function executeRequest(
  path: string,
  options: FetchOptions = {}
): Promise<{ response: Response; epoch: number | null }> {
  const { skipAuth, ...fetchOptions } = options;
  const requestEpoch = skipAuth ? null : getSessionEpoch();
  let usedAccessToken = skipAuth ? null : getAccessToken();
  const headers = buildHeaders(fetchOptions, skipAuth);

  let res = await fetch(`${API_BASE}${path}`, { ...fetchOptions, headers });
  if (requestEpoch !== null) {
    assertSessionEpoch(requestEpoch);
  }

  if (res.status === 401 && !skipAuth) {
    const latestAccessToken = getAccessToken();
    if (latestAccessToken && latestAccessToken !== usedAccessToken) {
      if (hasConflictingSessionSubject(usedAccessToken, latestAccessToken)) {
        throw new AuthSessionChangedError();
      }
      headers.set("Authorization", `Bearer ${latestAccessToken}`);
      res = await fetch(`${API_BASE}${path}`, { ...fetchOptions, headers });
      assertSessionEpoch(requestEpoch!);
      if (res.status !== 401) {
        return { response: res, epoch: requestEpoch };
      }
      usedAccessToken = latestAccessToken;
    }

    const refreshStatus = await refreshTokens();
    if (refreshStatus === "superseded") {
      assertSessionEpoch(requestEpoch!);
      const updatedToken = getAccessToken();
      if (updatedToken && updatedToken !== usedAccessToken) {
        if (hasConflictingSessionSubject(usedAccessToken, updatedToken)) {
          throw new AuthSessionChangedError();
        }
        return retryWithAccessToken(
          path,
          fetchOptions,
          headers,
          requestEpoch!,
          updatedToken,
        );
      }
      return { response: res, epoch: requestEpoch };
    }
    if (refreshStatus === "success") {
      assertSessionEpoch(requestEpoch!);
      const newToken = getAccessToken();
      if (newToken) {
        return retryWithAccessToken(
          path,
          fetchOptions,
          headers,
          requestEpoch!,
          newToken,
        );
      }
      res = await fetch(`${API_BASE}${path}`, { ...fetchOptions, headers });
      assertSessionEpoch(requestEpoch!);
      if (res.status === 401) {
        const cleared = clearTokensForSession(requestEpoch!, {
          accessToken: null,
        });
        return {
          response: res,
          epoch: cleared ? getSessionEpoch() : requestEpoch,
        };
      }
      return { response: res, epoch: requestEpoch };
    }
    if (refreshStatus === "invalid") {
      if (getAccessToken()) {
        assertSessionEpoch(requestEpoch!);
      }
      return { response: res, epoch: getSessionEpoch() };
    }
  }

  if (requestEpoch !== null) {
    assertSessionEpoch(requestEpoch);
  }
  return { response: res, epoch: requestEpoch };
}

async function getErrorMessage(res: Response) {
  let message = "Request failed";
  try {
    const jsonSource = typeof res.clone === "function" ? res.clone() : res;
    const data = await jsonSource.json();
    if (data && typeof data === "object" && "detail" in data) {
      const detail = (data as { detail?: unknown }).detail;
      if (typeof detail === "string" && detail.trim()) {
        message = detail;
      }
    }
  } catch {
    const text = await res.text().catch(() => "");
    if (text.trim()) {
      message = text.trim();
    }
  }
  return message;
}

async function ensureOkResponse(
  path: string,
  fetchOptions: RequestInit,
  res: Response,
  requestEpoch: number | null,
) {
  if (res.ok) {
    return res;
  }

  const message = await getErrorMessage(res);
  if (requestEpoch !== null) {
    assertSessionEpoch(requestEpoch);
  }

  if (res.status >= 500 && !path.includes(ERROR_REPORT_PATH)) {
    void reportError({
      level: "error",
      source: "web",
      message: `API ${res.status}: ${message}`,
      path: path,
      context: { method: fetchOptions.method || "GET" },
    });
  }

  throw new ApiError(res.status, message);
}

export async function apiBlob(
  path: string,
  options: FetchOptions = {}
): Promise<Blob> {
  const { skipAuth, ...fetchOptions } = options;
  const { response: res, epoch } = await executeRequest(path, { ...fetchOptions, skipAuth });
  const okRes = await ensureOkResponse(path, fetchOptions, res, epoch);
  const blob = await okRes.blob();
  if (epoch !== null) {
    assertSessionEpoch(epoch);
  }
  return blob;
}

export async function api<T = unknown>(
  path: string,
  options: FetchOptions = {}
): Promise<T> {
  const { skipAuth, ...fetchOptions } = options;
  const { response: res, epoch } = await executeRequest(path, { ...fetchOptions, skipAuth });
  const okRes = await ensureOkResponse(path, fetchOptions, res, epoch);

  if (okRes.status === 204) {
    return undefined as T;
  }

  const data = await okRes.json();
  if (epoch !== null) {
    assertSessionEpoch(epoch);
  }
  return data;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}
