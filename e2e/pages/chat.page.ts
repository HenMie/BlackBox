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
    // Use role="button" selector which is always present on contact items,
    // unlike aria-selected which only has a truthy value when active.
    this.firstContactItem = page.locator("aside [role='button'][aria-selected]").first();
  }

  async goto() {
    await this.page.goto("/");
  }

  async selectFirstConversation() {
    try {
      // Wait for the sidebar to be visible first
      await this.page.locator("aside").waitFor({ state: "visible", timeout: 15_000 });

      // Wait for the contact list to finish loading by polling for at least
      // one contact item to appear. The contact list shows skeleton loaders
      // while fetching, then renders real items with role="button".
      await this.firstContactItem.waitFor({ state: "visible", timeout: 20_000 });

      // Small delay to allow any entry animations (FadeIn) to settle
      await this.page.waitForTimeout(300);

      await this.firstContactItem.click({ timeout: 10_000 });

      // After clicking a contact, wait for the chat view to load.
      // The chat view shows either an h2 heading or the chat input area.
      await this.page
        .locator("main h2, main .tiptap, main [contenteditable='true']")
        .first()
        .waitFor({ state: "visible", timeout: 20_000 });

      // Wait for the chat input to be ready
      await this.chatInput.waitFor({ state: "visible", timeout: 20_000 });

      return true;
    } catch {
      return false;
    }
  }

  async sendMessage(text: string) {
    await this.chatInput.waitFor({ state: "visible", timeout: 15_000 });
    await this.chatInput.click({ timeout: 10_000 });
    await this.chatInput.fill(text);
    await this.sendButton.waitFor({ state: "visible", timeout: 10_000 });
    await this.sendButton.click({ timeout: 10_000 });
  }
}

