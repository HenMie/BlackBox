import type { Locator, Page } from "@playwright/test";

export class ChatPage {
  readonly page: Page;
  readonly chatInput: Locator;
  readonly sendButton: Locator;
  readonly memoryManagementButton: Locator;
  readonly firstContactItem: Locator;
  readonly composerToolsButton: Locator;

  constructor(page: Page) {
    this.page = page;
    this.chatInput = page.getByRole("textbox", { name: /message input|消息输入框/i });
    this.sendButton = page.getByRole("button", { name: /send|发送/i }).first();
    this.memoryManagementButton = page.getByRole("button", { name: /memory|记忆/i }).first();
    this.firstContactItem = page.locator("aside button[data-testid^='conversation-item-']").first();
    this.composerToolsButton = page.getByRole("button", { name: /add content|添加内容/i });
  }

  async goto() {
    await this.page.goto("/");
  }

  async selectFirstConversation() {
    await this.page.locator("aside").waitFor({ state: "visible", timeout: 15_000 });

    await this.firstContactItem.waitFor({ state: "visible", timeout: 20_000 });
    await this.firstContactItem.click({ timeout: 10_000 });

    await this.chatInput.waitFor({ state: "visible", timeout: 20_000 });

    return true;
  }

  async openComposerTools() {
    await this.composerToolsButton.waitFor({ state: "visible", timeout: 10_000 });
    await this.composerToolsButton.click();
  }

  async sendMessage(text: string) {
    await this.chatInput.waitFor({ state: "visible", timeout: 15_000 });
    await this.chatInput.click({ timeout: 10_000 });
    await this.chatInput.fill(text);
    await this.sendButton.waitFor({ state: "visible", timeout: 10_000 });
    await this.sendButton.click({ timeout: 10_000 });
  }
}
