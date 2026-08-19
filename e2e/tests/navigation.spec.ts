import { test, expect } from "../fixtures/auth.fixture";

test.describe("Navigation", () => {
  test("should persist the expanded desktop navigation preference", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/friends", { waitUntil: "domcontentloaded" });
    const aside = authenticatedPage.locator("aside");
    await expect(aside).toHaveAttribute("data-desktop-rail-expanded", "true");

    await authenticatedPage.getByRole("button", { name: /收起导航|Collapse navigation/i }).click();
    await expect(aside).toHaveAttribute("data-desktop-rail-expanded", "false");

    await authenticatedPage.getByRole("button", { name: /发现|Discover/i }).click();
    await expect(authenticatedPage).toHaveURL(/\/social/);
    await expect(authenticatedPage.locator("aside")).toHaveAttribute(
      "data-desktop-rail-expanded",
      "false",
    );
  });

  test("should navigate between main tabs", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/");

    // Desktop sidebar buttons use the localized navigation labels.

    // Navigate to Discover
    const socialButton = authenticatedPage
      .locator("aside")
      .getByRole("button", { name: /Discover|发现/i });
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

    await expect(
      authenticatedPage.getByRole("heading", {
        name: /这页内容暂时找不到了|Page not found|404/i,
      }),
    ).toBeVisible();
  });

  test("should keep back buttons on supported settings sub-pages", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/tokens");
    await expect(authenticatedPage).toHaveURL(/\/settings\?panel=tokens/);
    await expect(
      authenticatedPage
        .locator("main")
        .getByText(/Token|令牌|用量|Usage|History|历史/i)
        .first(),
    ).toBeVisible();

    await authenticatedPage.goto("/settings/stickers");
    await expect(authenticatedPage.locator('a[href="/settings"]')).toBeVisible();
  });

  test("should return 404 for removed character edit route", async ({
    authenticatedPage,
    testCharacterId,
  }) => {
    await authenticatedPage.goto(`/settings/characters/${testCharacterId}`);
    await expect(
      authenticatedPage.getByRole("heading", {
        name: /这页内容暂时找不到了|Page not found|404/i,
      }),
    ).toBeVisible();
  });
});
