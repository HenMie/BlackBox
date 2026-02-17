import type { Locator, Page } from "@playwright/test";

export class RegisterPage {
  readonly page: Page;
  readonly emailInput: Locator;
  readonly usernameInput: Locator;
  readonly displayNameInput: Locator;
  readonly passwordInput: Locator;
  readonly submitButton: Locator;
  readonly errorMessage: Locator;
  readonly loginLink: Locator;

  constructor(page: Page) {
    this.page = page;
    this.emailInput = page.locator("#email");
    this.usernameInput = page.locator("#username");
    this.displayNameInput = page.locator("#displayName");
    this.passwordInput = page.locator("#password");
    this.submitButton = page.locator("form button[type='submit']");
    this.errorMessage = page.locator('[role="alert"], .text-destructive');
    this.loginLink = page.getByRole("link", { name: /login|登录|注册|sign in/i });
  }

  async goto() {
    await this.page.goto("/auth/register");
  }

  async register(email: string, password: string, displayName?: string, username?: string) {
    const resolvedUsername = (username || email.split("@")[0] || "e2e-user").slice(0, 100);

    await this.emailInput.fill(email);
    await this.usernameInput.fill(resolvedUsername);
    if (displayName) {
      await this.displayNameInput.fill(displayName);
    }
    await this.passwordInput.fill(password);
    await this.submitButton.click();
  }
}
