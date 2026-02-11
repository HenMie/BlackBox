import { test, expect } from "../fixtures/auth.fixture";

test.describe("Navigation", () => {
  test("should navigate between main tabs", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/");

    // Desktop sidebar has 3 nav buttons with aria-labels matching the tab names
    // The nav buttons use aria-label from nav translations: Messages, Social, Settings
    // (or 消息, 社交, 设置 in zh-CN)

    // Navigate to Social
    const socialButton = authenticatedPage
      .locator("aside")
      .getByRole("button", { name: /Social|社交/i });
    await expect(socialButton).toBeVisible();
    await socialButton.click();
    await expect(authenticatedPage).toHaveURL(/\/social/);

    // Navigate to Settings
    const settingsButton = authenticatedPage
      .locator("aside")
      .getByRole("button", { name: /Settings|设置/i });
    await expect(settingsButton).toBeVisible();
    await settingsButton.click();
    await expect(authenticatedPage).toHaveURL(/\/settings/);

    // Navigate back to Messages (home)
    const messagesButton = authenticatedPage
      .locator("aside")
      .getByRole("button", { name: /Messages|消息/i });
    await expect(messagesButton).toBeVisible();
    await messagesButton.click();
    await expect(authenticatedPage).toHaveURL(/^http:\/\/localhost:\d+\/$/);
  });

  test("should show 404 for unknown routes", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/nonexistent", { waitUntil: "domcontentloaded" });

    await expect(authenticatedPage.getByRole("heading", { name: "404" })).toBeVisible();
  });

  test("should have back buttons on settings sub-pages", async ({ authenticatedPage }) => {
    // Memory sub-page
    await authenticatedPage.goto("/settings/memory");
    const memoryBackLink = authenticatedPage.locator('a[href="/settings"]');
    await expect(memoryBackLink).toBeVisible();

    // Tokens sub-page
    await authenticatedPage.goto("/settings/tokens");
    const tokensBackLink = authenticatedPage.locator('a[href="/settings"]');
    await expect(tokensBackLink).toBeVisible();

    // Stickers sub-page
    await authenticatedPage.goto("/settings/stickers");
    const stickersBackLink = authenticatedPage.locator('a[href="/settings"]');
    await expect(stickersBackLink).toBeVisible();
  });

  test("should navigate to character edit from settings", async ({
    authenticatedPage,
    testCharacterId,
  }) => {
    await authenticatedPage.goto(`/settings/characters/${testCharacterId}`);
    await expect(authenticatedPage).toHaveURL(
      new RegExp(`/settings/characters/${testCharacterId}`),
    );

    // The character edit page shows a heading with "Edit Character" / "编辑角色"
    await expect(
      authenticatedPage.getByRole("heading", { level: 1 }).filter({
        hasText: /Edit Character|编辑角色/i,
      }),
    ).toBeVisible();
  });
});
