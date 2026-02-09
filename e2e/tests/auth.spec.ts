import { test, expect } from "@playwright/test";
import { LoginPage } from "../pages/login.page";
import { RegisterPage } from "../pages/register.page";

test.describe("Authentication", () => {
  test("should register a new account", async ({ page }) => {
    const registerPage = new RegisterPage(page);
    await registerPage.goto();

    const email = `e2e-register-${Date.now()}@test.com`;
    await registerPage.register(email, "TestPassword123!", "E2E User");

    // Should redirect to home after registration
    await page.waitForURL("/", { timeout: 10_000 });
    expect(page.url()).toContain("/");
  });

  test("should login with valid credentials", async ({ page }) => {
    // First register
    const email = `e2e-login-${Date.now()}@test.com`;
    const password = "TestPassword123!";

    await page.goto("/auth/register");
    const registerPage = new RegisterPage(page);
    await registerPage.register(email, password, "Login Test");
    await page.waitForURL("/", { timeout: 10_000 });

    // Clear tokens and login again
    await page.evaluate(() => localStorage.clear());
    const loginPage = new LoginPage(page);
    await loginPage.goto();
    await loginPage.login(email, password);

    await page.waitForURL("/", { timeout: 10_000 });
    expect(page.url()).toContain("/");
  });

  test("should show error for invalid credentials", async ({ page }) => {
    const loginPage = new LoginPage(page);
    await loginPage.goto();
    await loginPage.login("nonexistent@test.com", "WrongPassword123!");

    // Should stay on login page and show error
    await page.waitForTimeout(2000);
    expect(page.url()).toContain("/auth/login");
  });

  test("should redirect to login when not authenticated", async ({ page }) => {
    await page.evaluate(() => localStorage.clear());
    await page.goto("/");

    // Should redirect to login
    await page.waitForURL(/\/auth\/login/, { timeout: 10_000 });
    expect(page.url()).toContain("/auth/login");
  });
});
