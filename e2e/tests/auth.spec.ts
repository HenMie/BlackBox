import { test, expect } from "@playwright/test";
import { LoginPage } from "../pages/login.page";
import { RegisterPage } from "../pages/register.page";

/** Generate a unique email for each test run to avoid collisions. */
function uniqueEmail(prefix = "e2e-auth"): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@test.com`;
}

const TEST_PASSWORD = "TestPassword123!";
const TEST_DISPLAY_NAME = "E2E Auth Tester";

// ────────────────────────────────────────────────────────────────
// 1.1 Register Flow
// ────────────────────────────────────────────────────────────────

test.describe("Register Flow", () => {
  test("should register a new account successfully", async ({ page }) => {
    const registerPage = new RegisterPage(page);
    await registerPage.goto();

    const email = uniqueEmail("e2e-reg");
    await registerPage.register(email, TEST_PASSWORD, TEST_DISPLAY_NAME);

    // Should redirect to home after successful registration
    await page.waitForURL("/", { timeout: 10_000 });

    // Verify JWT tokens are stored in localStorage
    const tokens = await page.evaluate(() => ({
      access: localStorage.getItem("blackbox_access_token"),
      refresh: localStorage.getItem("blackbox_refresh_token"),
    }));
    expect(tokens.access).toBeTruthy();
    expect(tokens.refresh).toBeTruthy();
  });

  test("should show validation error for empty email", async ({ page }) => {
    const registerPage = new RegisterPage(page);
    await registerPage.goto();

    // Fill only password, leave email empty
    await registerPage.passwordInput.fill(TEST_PASSWORD);
    await registerPage.submitButton.click();

    // The HTML5 required attribute should prevent form submission.
    // The page should stay on the register URL.
    await expect(page).toHaveURL(/\/auth\/register/, { timeout: 10_000 });

    // The email input should be marked invalid by the browser (required + empty)
    const emailValidity = await registerPage.emailInput.evaluate(
      (el: HTMLInputElement) => el.validity.valueMissing,
    );
    expect(emailValidity).toBe(true);
  });

  test("should show validation error for short password", async ({ page }) => {
    const registerPage = new RegisterPage(page);
    await registerPage.goto();

    const email = uniqueEmail("e2e-shortpw");
    await registerPage.emailInput.fill(email);
    await registerPage.passwordInput.fill("short"); // < 8 chars, violates minLength=8
    await registerPage.submitButton.click();

    // The page should remain on register (HTML5 minLength validation)
    await expect(page).toHaveURL(/\/auth\/register/, { timeout: 10_000 });

    // Verify the password input is invalid due to minLength constraint
    const passwordTooShort = await registerPage.passwordInput.evaluate(
      (el: HTMLInputElement) => el.validity.tooShort,
    );
    expect(passwordTooShort).toBe(true);
  });

  test("should show error for duplicate email registration", async ({ page }) => {
    const registerPage = new RegisterPage(page);
    const email = uniqueEmail("e2e-dup");

    // First registration
    await registerPage.goto();
    await registerPage.register(email, TEST_PASSWORD, TEST_DISPLAY_NAME);
    await page.waitForURL("/", { timeout: 10_000 });

    // Clear tokens and go back to register with the same email
    await page.evaluate(() => localStorage.clear());
    await registerPage.goto();
    await registerPage.register(email, TEST_PASSWORD, "Duplicate User");

    // Should stay on register page and show an error alert
    await expect(page).toHaveURL(/\/auth\/register/, { timeout: 10_000 });
    await expect(registerPage.errorMessage.first()).toBeVisible({ timeout: 10_000 });

    // The backend returns "Email already registered"
    await expect(registerPage.errorMessage.first()).toContainText(
      /email already registered|already|已注册|已存在/i,
    );
  });

  test("should navigate between register and login pages", async ({ page }) => {
    const registerPage = new RegisterPage(page);
    await registerPage.goto();

    // Verify we are on the register page
    await expect(page).toHaveURL(/\/auth\/register/);

    // Click the login link
    await registerPage.loginLink.click();
    await page.waitForURL(/\/auth\/login/, { timeout: 10_000 });
    await expect(page).toHaveURL(/\/auth\/login/);

    // Now go back: from login page, click the register link
    const loginPage = new LoginPage(page);
    await loginPage.registerLink.click();
    await page.waitForURL(/\/auth\/register/, { timeout: 10_000 });
    await expect(page).toHaveURL(/\/auth\/register/);
  });
});

// ────────────────────────────────────────────────────────────────
// 1.2 Login Flow
// ────────────────────────────────────────────────────────────────

test.describe("Login Flow", () => {
  test("should login with valid credentials", async ({ page }) => {
    const email = uniqueEmail("e2e-login");

    // Step 1: Register to create the account
    const registerPage = new RegisterPage(page);
    await registerPage.goto();
    await registerPage.register(email, TEST_PASSWORD, TEST_DISPLAY_NAME);
    await page.waitForURL("/", { timeout: 10_000 });

    // Step 2: Clear tokens to simulate logged-out state
    await page.evaluate(() => localStorage.clear());

    // Step 3: Login with the registered credentials
    const loginPage = new LoginPage(page);
    await loginPage.goto();
    await loginPage.login(email, TEST_PASSWORD);

    // Should redirect to home
    await page.waitForURL("/", { timeout: 10_000 });

    // Verify tokens are stored
    const tokens = await page.evaluate(() => ({
      access: localStorage.getItem("blackbox_access_token"),
      refresh: localStorage.getItem("blackbox_refresh_token"),
    }));
    expect(tokens.access).toBeTruthy();
    expect(tokens.refresh).toBeTruthy();
  });

  test("should show error for wrong password", async ({ page }) => {
    const email = uniqueEmail("e2e-wrongpw");

    // Register the account first
    const registerPage = new RegisterPage(page);
    await registerPage.goto();
    await registerPage.register(email, TEST_PASSWORD, TEST_DISPLAY_NAME);
    await page.waitForURL("/", { timeout: 10_000 });

    // Clear tokens and attempt login with wrong password
    await page.evaluate(() => localStorage.clear());
    const loginPage = new LoginPage(page);
    await loginPage.goto();
    await loginPage.login(email, "WrongPassword999!");

    // Should stay on login page and display error
    await expect(page).toHaveURL(/\/auth\/login/, { timeout: 10_000 });
    await expect(loginPage.errorMessage.first()).toBeVisible({ timeout: 10_000 });

    // Backend returns "Invalid credentials"
    await expect(loginPage.errorMessage.first()).toContainText(
      /invalid credentials|invalid|错误|失败/i,
    );
  });

  test("should show error for nonexistent email", async ({ page }) => {
    const loginPage = new LoginPage(page);
    await loginPage.goto();

    const fakeEmail = uniqueEmail("e2e-nonexist");
    await loginPage.login(fakeEmail, TEST_PASSWORD);

    // Should stay on login page and display error
    await expect(page).toHaveURL(/\/auth\/login/, { timeout: 10_000 });
    await expect(loginPage.errorMessage.first()).toBeVisible({ timeout: 10_000 });

    // Backend returns "Invalid credentials" for both wrong-password and no-user
    await expect(loginPage.errorMessage.first()).toContainText(
      /invalid credentials|invalid|错误|失败/i,
    );
  });

  test("should toggle password visibility", async ({ page }) => {
    const loginPage = new LoginPage(page);
    await loginPage.goto();

    // Fill in a password so we can verify type toggling
    await loginPage.passwordInput.fill("SomeSecret123");

    // Initially the password input type should be "password" (obscured)
    await expect(loginPage.passwordInput).toHaveAttribute("type", "password");

    // Click the "Show password" toggle button (aria-label based)
    const showPasswordButton = page.getByRole("button", {
      name: /show password|hide password|显示密码|隐藏密码/i,
    });
    await showPasswordButton.click();

    // After clicking, input type should be "text" (visible)
    await expect(loginPage.passwordInput).toHaveAttribute("type", "text");

    // Click again to hide
    await showPasswordButton.click();

    // Should be back to "password"
    await expect(loginPage.passwordInput).toHaveAttribute("type", "password");
  });
});

// ────────────────────────────────────────────────────────────────
// 1.3 Auth Guard
// ────────────────────────────────────────────────────────────────

test.describe("Auth Guard", () => {
  test("should redirect to login when not authenticated", async ({ page }) => {
    // Navigate to login first to have a page context for localStorage
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(() => localStorage.clear());

    // Now attempt to visit the protected home page
    await page.goto("/");

    // The auth guard should redirect to /auth/login
    await page.waitForURL(/\/auth\/login/, { timeout: 10_000 });
    await expect(page).toHaveURL(/\/auth\/login/);
  });

  test("should redirect to login when tokens are invalid", async ({ page }) => {
    // Navigate to a page to get localStorage context
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });

    // Set garbage tokens
    await page.evaluate(() => {
      localStorage.setItem("blackbox_access_token", "garbage.invalid.token");
      localStorage.setItem("blackbox_refresh_token", "garbage.invalid.refresh");
    });

    // Visit the protected home page
    await page.goto("/");

    // The auth guard checks isAuthenticated() which only checks token existence,
    // but the first API call will fail with 401, triggering refresh which also
    // fails, clearing tokens. The app should eventually redirect to login.
    // However, useAuthGuard only checks localStorage presence, so the page may
    // render initially. We verify that the page either stays on home (with garbage
    // tokens that pass the localStorage check) or redirects.
    // Since isAuthenticated() just checks !!getAccessToken(), garbage tokens WILL
    // pass the guard. The redirect happens when API calls fail.
    // We verify the tokens are set (guard passes) but API calls would fail.
    const hasToken = await page.evaluate(() =>
      !!localStorage.getItem("blackbox_access_token"),
    );

    // If the app makes an API call on mount that triggers 401 -> refresh -> fail -> clear -> redirect,
    // we should end up at login. If not, the garbage token at least passes the initial guard.
    // Wait for potential redirect (the home page loads conversations which triggers 401)
    try {
      await page.waitForURL(/\/auth\/login/, { timeout: 10_000 });
      // Redirected to login after API failure cleared tokens
      await expect(page).toHaveURL(/\/auth\/login/);
    } catch {
      // If no redirect happened within timeout, the guard only checks presence.
      // Verify tokens were cleared by failed API calls.
      const tokensAfter = await page.evaluate(() => ({
        access: localStorage.getItem("blackbox_access_token"),
        refresh: localStorage.getItem("blackbox_refresh_token"),
      }));
      // Tokens should have been cleared by failed refresh attempt
      // (the api() wrapper calls clearTokens() when refresh fails)
      expect(tokensAfter.access).toBeNull();
    }
  });

  test("should verify refresh token API works", async ({ page, baseURL }) => {
    const email = uniqueEmail("e2e-refresh");

    // Register to get tokens
    const registerResponse = await page.request.post(`${baseURL}/api/v1/auth/register`, {
      data: {
        email,
        password: TEST_PASSWORD,
        display_name: "Refresh Token Tester",
      },
    });
    expect(registerResponse.ok()).toBeTruthy();

    const registerData = await registerResponse.json() as {
      access_token: string;
      refresh_token: string;
    };
    expect(registerData.access_token).toBeTruthy();
    expect(registerData.refresh_token).toBeTruthy();

    // Use the refresh token to get new tokens
    const refreshResponse = await page.request.post(`${baseURL}/api/v1/auth/refresh`, {
      data: {
        refresh_token: registerData.refresh_token,
      },
    });
    expect(refreshResponse.ok()).toBeTruthy();

    const refreshData = await refreshResponse.json() as {
      access_token: string;
      refresh_token: string;
    };
    expect(refreshData.access_token).toBeTruthy();
    expect(refreshData.refresh_token).toBeTruthy();

    // New tokens should be different from the original ones (token rotation)
    expect(refreshData.access_token).not.toBe(registerData.access_token);
    expect(refreshData.refresh_token).not.toBe(registerData.refresh_token);

    // The old refresh token should now be blacklisted (single-use)
    const replayResponse = await page.request.post(`${baseURL}/api/v1/auth/refresh`, {
      data: {
        refresh_token: registerData.refresh_token,
      },
    });
    // Should fail because the refresh token was already used
    expect(replayResponse.ok()).toBeFalsy();
    expect(replayResponse.status()).toBe(401);
  });
});
