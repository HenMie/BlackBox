import { test, expect } from "@playwright/test";
import { LoginPage } from "../pages/login.page";

test.describe("Admin-only web auth gate", () => {
  test("unauthenticated root and admin routes redirect to /auth/login", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/auth\/login/);

    await page.goto("/admin/users");
    await expect(page).toHaveURL(/\/auth\/login/);
  });

  test("/auth/register redirects to /auth/login without showing registration UI", async ({ page }) => {
    await page.goto("/auth/register");
    await expect(page).toHaveURL(/\/auth\/login/);
    await expect(page.locator("#email")).toBeVisible();
    await expect(page.locator("a[href='/auth/register']")).toHaveCount(0);
  });

  test("consumer routes return 404", async ({ page }) => {
    for (const removedRoute of ["/social", "/settings", "/friends", "/memory"]) {
      const response = await page.goto(removedRoute);
      expect(response?.status()).toBe(404);
    }
  });

  test("non-admin login is rejected and stores no tokens in localStorage", async ({ page, request, baseURL }) => {
    const email = (process.env.E2E_USER_EMAIL || "").trim();
    const password = (process.env.E2E_USER_PASSWORD || "").trim();

    let targetEmail = email;
    let targetPassword = password;

    if (!targetEmail || !targetPassword) {
      const statusRes = await request.get(`${baseURL}/api/v1/auth/register-status`);
      const statusJson = (await statusRes.json()) as { allow_public_registration?: boolean };
      test.skip(
        !statusJson.allow_public_registration,
        "Set E2E_USER_EMAIL/E2E_USER_PASSWORD or enable public registration to test non-admin rejection.",
      );

      const suffix = `${Date.now()}-${Math.floor(Math.random() * 1_000_000)}`;
      targetEmail = `e2e-nonadmin-${suffix}@test.com`;
      targetPassword = "TestPassword123!";
      const regRes = await request.post(`${baseURL}/api/v1/auth/register`, {
        data: {
          email: targetEmail,
          password: targetPassword,
          username: `nonadmin-${suffix}`,
        },
      });
      expect(regRes.ok()).toBeTruthy();
    }

    const loginPage = new LoginPage(page);
    await loginPage.goto();
    await loginPage.login(targetEmail, targetPassword);

    await expect(loginPage.errorAlert).toBeVisible();
    await expect(page).toHaveURL(/\/auth\/login/);

    const storedAccess = await page.evaluate(() => localStorage.getItem("blackbox_access_token"));
    const storedRefresh = await page.evaluate(() => localStorage.getItem("blackbox_refresh_token"));
    expect(storedAccess).toBeNull();
    expect(storedRefresh).toBeNull();
  });
});
