import { getAccessToken, getRefreshToken, setTokens, clearTokens } from "./auth";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";
const ERROR_REPORT_PATH = "/v1/error-reports";

let lastReportedError = { message: "", timestamp: 0 };

async function reportError(payload: {
  level?: string;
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

type RefreshStatus = "success" | "invalid" | "network";

let refreshPromise: Promise<RefreshStatus> | null = null;

export async function refreshTokens(): Promise<RefreshStatus> {
  if (refreshPromise) return refreshPromise;

  refreshPromise = doRefresh();
  try {
    return await refreshPromise;
  } finally {
    refreshPromise = null;
  }
}

async function doRefresh(): Promise<RefreshStatus> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    clearTokens();
    return "invalid";
  }

  try {
    const res = await fetch(`${API_BASE}/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    if (!res.ok) {
      clearTokens();
      return "invalid";
    }

    const data = await res.json();
    setTokens(data.access_token, data.refresh_token);
    return "success";
  } catch {
    // 网络错误不清除 token，可能是临时故障
    return "network";
  }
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

async function executeRequest(
  path: string,
  options: FetchOptions = {}
): Promise<Response> {
  const { skipAuth, ...fetchOptions } = options;
  const headers = buildHeaders(fetchOptions, skipAuth);

  let res = await fetch(`${API_BASE}${path}`, { ...fetchOptions, headers });

  if (res.status === 401 && !skipAuth) {
    const refreshStatus = await refreshTokens();
    if (refreshStatus === "success") {
      const newToken = getAccessToken();
      if (newToken) {
        headers.set("Authorization", `Bearer ${newToken}`);
      }
      res = await fetch(`${API_BASE}${path}`, { ...fetchOptions, headers });
      if (res.status === 401) {
        clearTokens();
      }
    }
  }

  return res;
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
) {
  if (res.ok) {
    return res;
  }

  const message = await getErrorMessage(res);

  if (res.status >= 500 && !path.includes(ERROR_REPORT_PATH)) {
    void reportError({
      level: "error",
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
  const res = await executeRequest(path, { ...fetchOptions, skipAuth });
  const okRes = await ensureOkResponse(path, fetchOptions, res);
  return okRes.blob();
}

export async function api<T = unknown>(
  path: string,
  options: FetchOptions = {}
): Promise<T> {
  const { skipAuth, ...fetchOptions } = options;
  const res = await executeRequest(path, { ...fetchOptions, skipAuth });
  const okRes = await ensureOkResponse(path, fetchOptions, res);

  if (okRes.status === 204) {
    return undefined as T;
  }

  return okRes.json();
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
