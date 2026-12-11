import { test as base, expect, type Page } from "@playwright/test";

export type AdminTokens = {
  access: string;
  refresh: string;
};

const DEFAULT_REQUEST_TIMEOUT_MS = 20_000;

function apiBaseURL(webBaseURL: string): string {
  return (process.env.E2E_API_BASE_URL || webBaseURL).replace(/\/+$/, "");
}

async function postJSON<T>(
  url: string,
  body: unknown,
  headers?: Record<string, string>,
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), DEFAULT_REQUEST_TIMEOUT_MS);
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(headers ?? {}),
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    if (!response.ok) {
      const text = await response.text();
      throw new Error(`POST ${url} failed: ${response.status} ${text}`);
    }
    return (await response.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export async function loginViaApi(
  baseURL: string,
  email: string,
  password: string,
): Promise<AdminTokens> {
  const res = await postJSON<{ access_token: string; refresh_token: string }>(
    `${apiBaseURL(baseURL)}/api/v1/auth/login`,
    { email, password },
  );
  return { access: res.access_token, refresh: res.refresh_token };
}

let cachedAdminTokens: AdminTokens | null = null;

async function resolveAdminTokens(baseURL: string): Promise<AdminTokens> {
  if (cachedAdminTokens) return cachedAdminTokens;

  const explicitAccess = (process.env.E2E_ADMIN_TOKEN || "").trim();
  const explicitRefresh = (process.env.E2E_ADMIN_REFRESH_TOKEN || "").trim();
  if (explicitAccess) {
    cachedAdminTokens = { access: explicitAccess, refresh: explicitRefresh };
    return cachedAdminTokens;
  }

  const email = (process.env.E2E_ADMIN_EMAIL || "").trim();
  const password = (process.env.E2E_ADMIN_PASSWORD || "").trim();
  if (!email || !password) {
    throw new Error(
      "Set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD (or E2E_ADMIN_TOKEN) to run admin E2E tests.",
    );
  }

  cachedAdminTokens = await loginViaApi(baseURL, email, password);
  return cachedAdminTokens;
}

type AdminFixtures = {
  adminTokens: AdminTokens;
  adminPage: Page;
};

export const test = base.extend<AdminFixtures>({
  adminTokens: async ({ baseURL }, use) => {
    const tokens = await resolveAdminTokens(baseURL!);
    await use(tokens);
  },

  adminPage: async ({ page, baseURL, adminTokens }, use) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ access, refresh }) => {
        localStorage.setItem("blackbox_access_token", access);
        if (refresh) {
          localStorage.setItem("blackbox_refresh_token", refresh);
        }
      },
      adminTokens,
    );
    await page.goto(`${baseURL}/admin`, { waitUntil: "domcontentloaded" });
    await use(page);
  },
});

export { expect };
