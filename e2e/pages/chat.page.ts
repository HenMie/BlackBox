import type { Page, Locator } from "@playwright/test";

export class ChatPage {
  readonly page: Page;
  readonly contactList: Locator;
  readonly messageList: Locator;
  readonly chatInput: Locator;
  readonly sendButton: Locator;
  readonly memoryDrawerButton: Locator;
  readonly emptyState: Locator;

  constructor(page: Page) {
    this.page = page;
    this.contactList = page.locator("[data-testid='contact-list'], .contact-list").first();
    this.messageList = page.locator("[data-testid='message-list'], .message-list").first();
    this.chatInput = page.locator(".tiptap, [contenteditable='true']").first();
    this.sendButton = page.getByRole("button", { name: /send|发送/i });
    this.memoryDrawerButton = page.getByRole("button", { name: /memory|记忆/i });
    this.emptyState = page.locator("text=/select|选择/i").first();
  }

  async goto() {
    await this.page.goto("/");
  }

  async selectFirstConversation() {
    const firstContact = this.contactList.locator("> div, > button, > a").first();
    await firstContact.click();
  }

  async sendMessage(text: string) {
    await this.chatInput.click();
    await this.chatInput.fill(text);
    await this.page.keyboard.press("Enter");
  }

  async waitForResponse() {
    // Wait for streaming to complete (done event renders the message)
    await this.page.waitForTimeout(2000);
  }

  getMessages() {
    return this.messageList.locator("[data-role='user'], [data-role='assistant'], .message-item");
  }
}
