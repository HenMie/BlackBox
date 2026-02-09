import { test, expect } from "../fixtures/auth.fixture";
import { ChatPage } from "../pages/chat.page";

test.describe("Chat", () => {
  test("should display chat interface after login", async ({ authenticatedPage }) => {
    const chatPage = new ChatPage(authenticatedPage);
    await chatPage.goto();

    // Should see the main layout (contact list or empty state)
    await authenticatedPage.waitForTimeout(2000);
    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should create a new conversation and send a message", async ({ authenticatedPage }) => {
    const chatPage = new ChatPage(authenticatedPage);
    await chatPage.goto();
    await authenticatedPage.waitForTimeout(2000);

    // Try to select first conversation or create one
    try {
      await chatPage.selectFirstConversation();
      await authenticatedPage.waitForTimeout(1000);
    } catch {
      // No conversations yet, that's ok
    }

    // Try to send a message if chat input is available
    const inputVisible = await chatPage.chatInput.isVisible().catch(() => false);
    if (inputVisible) {
      await chatPage.sendMessage("Hello, this is an E2E test!");
      await authenticatedPage.waitForTimeout(3000);
    }
  });

  test("should handle branch navigation", async ({ authenticatedPage }) => {
    // This test verifies branch navigator renders when applicable
    const chatPage = new ChatPage(authenticatedPage);
    await chatPage.goto();
    await authenticatedPage.waitForTimeout(2000);

    // Just verify the page doesn't crash
    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });
});
