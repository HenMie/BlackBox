import type { Locator, Page } from "@playwright/test";

export class RegisterPage {
  readonly page: Page;
  readonly emailInput: Locator;
  readonly displayNameInput: Locator;
  readonly passwordInput: Locator;
  readonly submitButton: Locator;
  readonly errorMessage: Locator;
  readonly loginLink: Locator;

  constructor(page: Page) {
    this.page = page;
    this.emailInput = page.locator("#email");
    this.displayNameInput = page.locator("#displayName");
    this.passwordInput = page.locator("#password");
    this.submitButton = page.locator("form button[type='submit']");
    this.errorMessage = page.locator('[role="alert"], .text-destructive');
    this.loginLink = page.getByRole("link", { name: /login|登录|注册|sign in/i });
  }

  async goto() {
    await this.page.goto("/auth/register");
  }

  async register(email: string, password: string, displayName?: string) {
    await this.emailInput.fill(email);
    if (displayName) {
      await this.displayNameInput.fill(displayName);
    }
    await this.passwordInput.fill(password);
    await this.submitButton.click();
  }
}
