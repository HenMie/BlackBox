import type { Locator, Page } from "@playwright/test";

export class ChatPage {
  readonly page: Page;
  readonly chatInput: Locator;
  readonly sendButton: Locator;
  readonly memoryDrawerButton: Locator;
  readonly firstContactItem: Locator;

  constructor(page: Page) {
    this.page = page;
    this.chatInput = page.locator(".tiptap, [contenteditable='true']").first();
    this.sendButton = page.getByRole("button", { name: /send|发送/i }).first();
    this.memoryDrawerButton = page.getByRole("button", { name: /memory|记忆/i }).first();
    this.firstContactItem = page.locator("aside [aria-selected]").first();
  }

  async goto() {
    await this.page.goto("/");
  }

  async selectFirstConversation() {
    await this.firstContactItem.waitFor({ state: "visible", timeout: 20_000 });
    await this.firstContactItem.click({ timeout: 10_000 });

    return await this.page
      .locator("main h2")
      .first()
      .waitFor({ state: "visible", timeout: 20_000 })
      .then(async () => {
        await this.chatInput.waitFor({ state: "visible", timeout: 20_000 });
        return true;
      })
      .catch(() => false);
  }

  async sendMessage(text: string) {
    await this.chatInput.waitFor({ state: "visible", timeout: 15_000 });
    await this.chatInput.click({ timeout: 10_000 });
    await this.chatInput.fill(text);
    await this.sendButton.waitFor({ state: "visible", timeout: 10_000 });
    await this.sendButton.click({ timeout: 10_000 });
  }
}

