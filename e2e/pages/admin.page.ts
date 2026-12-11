import type { Locator, Page } from "@playwright/test";

export type AdminSectionPath =
  | "/admin"
  | "/admin/users"
  | "/admin/model-presets"
  | "/admin/errors"
  | "/admin/logs";

export class AdminPage {
  readonly page: Page;
  readonly main: Locator;

  constructor(page: Page) {
    this.page = page;
    this.main = page.locator("#admin-main-content");
  }

  async goto(section: AdminSectionPath = "/admin") {
    await this.page.goto(section, { waitUntil: "domcontentloaded" });
  }

  navLink(section: AdminSectionPath): Locator {
    return this.page.locator(`a[href="${section}"]`).first();
  }
}
