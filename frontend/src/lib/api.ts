import { getAccessToken, getRefreshToken, setTokens, clearTokens } from "./auth";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";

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

export async function api<T = unknown>(
  path: string,
  options: FetchOptions = {}
): Promise<T> {
  const { skipAuth, ...fetchOptions } = options;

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

  if (!res.ok) {
    let message = "Request failed";
    try {
      const data = await res.json();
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

    throw new ApiError(res.status, message);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return res.json();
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
