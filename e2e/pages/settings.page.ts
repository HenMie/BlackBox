import type { Page, Locator } from "@playwright/test";

export class SettingsPage {
  readonly page: Page;
  readonly main: Locator;
  readonly desktopNavigation: Locator;
  readonly mobileHeader: Locator;

  constructor(page: Page) {
    this.page = page;
    this.main = page.locator("main");
    this.desktopNavigation = page.getByRole("navigation", { name: /Settings|设置/i });
    this.mobileHeader = page.locator(".settings-mobile-header");
  }

  async goto(panel?: "profile" | "preferences" | "appearance" | "models" | "tokens" | "backup") {
    const query = panel && panel !== "profile" ? `?panel=${panel}` : "";
    await this.page.goto(`/settings${query}`);
  }

  async selectPanel(label: RegExp) {
    if (await this.desktopNavigation.isVisible()) {
      await this.desktopNavigation.getByRole("button", { name: label }).click();
      return;
    }

    await this.mobileHeader.getByRole("button", { name: /Settings|设置/i }).click();
    await this.page.getByRole("dialog").getByRole("button", { name: label }).click();
  }

  async expectPanelActive(label: RegExp) {
    const navigation = await this.desktopNavigation.isVisible()
      ? this.desktopNavigation
      : this.page.getByRole("dialog");
    return navigation.getByRole("button", { name: label });
  }

  async switchLanguage(locale: string) {
    await this.goto("preferences");
    const select = this.main.getByRole("combobox", { name: /Language|语言/i });
    await select.click();
    await this.page.getByRole("option", { name: new RegExp(locale, "i") }).click();
  }

  async exportData() {
    await this.goto("backup");
    await this.main.getByRole("button", { name: /Export Data|导出数据/i }).click();
  }

  async logout() {
    await this.desktopNavigation.getByRole("button", { name: /Logout|退出登录/i }).click();
  }
}
