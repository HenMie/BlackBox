import { test as base, expect, type Page } from "@playwright/test";

/**
 * Custom fixture that provides a pre-authenticated browser context.
 * Registers a new user (or logs in) and stores tokens in localStorage.
 */

let cachedTokens: { access: string; refresh: string } | null = null;

async function getTokens(baseURL: string): Promise<{ access: string; refresh: string }> {
  if (cachedTokens) return cachedTokens;

  const email = `e2e-${Date.now()}@test.com`;
  const password = "TestPassword123!";

  // Try register
  const res = await fetch(`${baseURL}/api/v1/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password, display_name: "E2E Tester" }),
  });

  if (!res.ok) {
    // If register fails (user exists), try login
    const loginRes = await fetch(`${baseURL}/api/v1/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!loginRes.ok) throw new Error(`Auth failed: ${loginRes.status}`);
    const data = await loginRes.json();
    cachedTokens = { access: data.access_token, refresh: data.refresh_token };
    return cachedTokens;
  }

  const data = await res.json();
  cachedTokens = { access: data.access_token, refresh: data.refresh_token };
  return cachedTokens;
}

type AuthFixtures = {
  authenticatedPage: Page;
};

export const test = base.extend<AuthFixtures>({
  authenticatedPage: async ({ page, baseURL }, use) => {
    const tokens = await getTokens(baseURL!);

    // Navigate to a page first so we can set localStorage
    await page.goto("/auth/login");
    await page.evaluate(
      ({ access, refresh }) => {
        localStorage.setItem("blackbox_access_token", access);
        localStorage.setItem("blackbox_refresh_token", refresh);
      },
      tokens,
    );

    await page.goto("/");
    await use(page);
  },
});

export { expect };
