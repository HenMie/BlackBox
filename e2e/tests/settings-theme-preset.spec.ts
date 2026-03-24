import { test, expect } from "@playwright/test";

function uniqueEmail(prefix = "e2e-theme"): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@test.com`;
}

const TEST_PASSWORD = "TestPassword123!";

async function registerAndOpenAppearance(page: Parameters<typeof test>[0]["page"]) {
  const email = uniqueEmail();
  const username = email.split("@")[0];

  await page.goto("/auth/register");
  await page.locator("#email").fill(email);
  await page.locator("#username").fill(username);
  await page.locator("#password").fill(TEST_PASSWORD);
  await page.locator("form button[type='submit']").click();
  await page.waitForURL("/", { timeout: 15_000 });

  await page.goto("/settings?panel=appearance");
  await expect(page).toHaveURL(/\/settings\?panel=appearance/);
}

test.describe("Theme preset activation", () => {
  test("keeps the appearance preview readable while changing preset-owned accents", async ({ page }) => {
    await registerAndOpenAppearance(page);

    const html = page.locator("html");
    const presetCard = page.getByRole("radio", { name: /Ink Amber|墨琥珀/i });
    const previewSurface = page.locator(".theme-appearance-preset-preview-surface").last();
    const userBubble = previewSurface.locator(".bg-primary.text-primary-foreground").first();
    const assistantBubble = previewSurface
      .locator(".border.border-border\\/50.bg-background\\/90")
      .first();

    await expect(userBubble).toBeVisible();
    await expect(assistantBubble).toBeVisible();

    const warmGold = await page.evaluate(() => {
      const user = document.querySelector(
        ".theme-appearance-preset-preview-surface.overflow-hidden .bg-primary.text-primary-foreground",
      ) as HTMLElement | null;
      const assistant = document.querySelector(
        ".theme-appearance-preset-preview-surface.overflow-hidden .border.border-border\\/50.bg-background\\/90",
      ) as HTMLElement | null;
      if (!user || !assistant) {
        throw new Error("theme preset preview bubbles not found");
      }
      return {
        preset: document.documentElement.getAttribute("data-theme-preset"),
        userBackground: getComputedStyle(user).backgroundColor,
        assistantBackground: getComputedStyle(assistant).backgroundColor,
      };
    });

    expect(warmGold.preset).toBe("warm_gold");

    await presetCard.click();
    await expect(html).toHaveAttribute("data-theme-preset", "ink_amber");

    const inkAmber = await page.evaluate(() => {
      const user = document.querySelector(
        ".theme-appearance-preset-preview-surface.overflow-hidden .bg-primary.text-primary-foreground",
      ) as HTMLElement | null;
      const assistant = document.querySelector(
        ".theme-appearance-preset-preview-surface.overflow-hidden .border.border-border\\/50.bg-background\\/90",
      ) as HTMLElement | null;
      if (!user || !assistant) {
        throw new Error("theme preset preview bubbles not found");
      }
      return {
        preset: document.documentElement.getAttribute("data-theme-preset"),
        userBackground: getComputedStyle(user).backgroundColor,
        assistantBackground: getComputedStyle(assistant).backgroundColor,
      };
    });

    expect(inkAmber.preset).toBe("ink_amber");
    expect(inkAmber.userBackground).not.toBe(warmGold.userBackground);
    expect(inkAmber.assistantBackground).toBe(warmGold.assistantBackground);
  });
});
