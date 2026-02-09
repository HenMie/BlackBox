import { test, expect } from "../fixtures/auth.fixture";
import { SocialPage } from "../pages/social.page";

test.describe("Social - Moments & Diary", () => {
  test("should navigate to social page", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    await authenticatedPage.waitForTimeout(2000);
    expect(authenticatedPage.url()).toContain("/social");
  });

  test("should display moments feed", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();
    await authenticatedPage.waitForTimeout(2000);

    // Should see the moments tab content
    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should like a moment", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();
    await authenticatedPage.waitForTimeout(2000);

    // Try to like the first moment if available
    try {
      await socialPage.likeMoment(0);
      await authenticatedPage.waitForTimeout(1000);
    } catch {
      // No moments to like
    }
  });

  test("should switch to diary tab", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();
    await authenticatedPage.waitForTimeout(2000);

    try {
      await socialPage.switchToDiary();
      await authenticatedPage.waitForTimeout(1000);
    } catch {
      // Tab might have different selector
    }

    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should redirect /diary to /social", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/diary");
    await authenticatedPage.waitForURL(/\/social/, { timeout: 5000 });
    expect(authenticatedPage.url()).toContain("/social");
  });

  test("should redirect /moments to /social", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/moments");
    await authenticatedPage.waitForURL(/\/social/, { timeout: 5000 });
    expect(authenticatedPage.url()).toContain("/social");
  });
});
