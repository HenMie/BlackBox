import type { Page, Locator } from "@playwright/test";

export class SettingsPage {
  readonly page: Page;
  readonly providerSection: Locator;
  readonly modelConfigSection: Locator;
  readonly languageSection: Locator;
  readonly backupSection: Locator;
  readonly tokenUsageSection: Locator;

  constructor(page: Page) {
    this.page = page;
    this.providerSection = page.locator("text=/provider|API/i").first();
    this.modelConfigSection = page.locator("text=/model|模型/i").first();
    this.languageSection = page.locator("text=/language|语言/i").first();
    this.backupSection = page.locator("text=/backup|备份/i").first();
    this.tokenUsageSection = page.locator("text=/token|用量/i").first();
  }

  async goto() {
    await this.page.goto("/settings");
  }

  async addCredential(provider: string, apiKey: string) {
    const addBtn = this.page.getByRole("button", { name: /add|添加/i }).first();
    await addBtn.click();
    const providerSelect = this.page.getByRole("combobox").first();
    await providerSelect.click();
    await this.page.getByRole("option", { name: new RegExp(provider, "i") }).click();
    const keyInput = this.page.locator('input[type="password"], input[name="apiKey"]').first();
    await keyInput.fill(apiKey);
    const saveBtn = this.page.getByRole("button", { name: /save|保存/i }).first();
    await saveBtn.click();
  }

  async switchLanguage(locale: string) {
    const select = this.page.locator("select, [role='combobox']").first();
    await select.click();
    await this.page.getByRole("option", { name: new RegExp(locale, "i") }).click();
  }

  async exportData() {
    const exportBtn = this.page.getByRole("button", { name: /export|导出/i }).first();
    await exportBtn.click();
  }
}
