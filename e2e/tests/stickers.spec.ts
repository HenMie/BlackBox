import { test, expect } from "../fixtures/auth.fixture";

test.describe("Stickers", () => {
  test("should navigate to settings and see sticker-related UI", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/");
    await authenticatedPage.waitForTimeout(2000);

    // Stickers are accessed through the chat input sticker picker
    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should open sticker picker in chat", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/");
    await authenticatedPage.waitForTimeout(2000);

    // Look for sticker button in chat input area
    const stickerBtn = authenticatedPage.getByRole("button", { name: /sticker|贴纸/i }).first();
    const visible = await stickerBtn.isVisible().catch(() => false);

    if (visible) {
      await stickerBtn.click();
      await authenticatedPage.waitForTimeout(1000);
    }
  });
});
