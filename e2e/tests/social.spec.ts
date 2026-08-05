import { expect, test } from "../fixtures/auth.fixture";
import { SocialPage } from "../pages/social.page";

test.describe("Social - Scrapbook landing", () => {
  test("shows scrapbook header chrome on /social", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    await expect(authenticatedPage).toHaveURL(/\/social$/);
    await expect(socialPage.heading).toBeVisible();
    await expect(socialPage.diaryEntryButton).toBeVisible();
    await expect(socialPage.calendarEntryButton).toBeVisible();
    await expect(socialPage.generateMomentButton).toHaveCount(0);
  });

  test("shows story filter row with mixed-feed default", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    await expect(socialPage.storiesBar).toBeVisible();
    await expect(socialPage.allCharactersButton).toHaveCount(1);
    await expect(socialPage.allCharactersButton).toHaveAttribute("aria-pressed", "true");
    await expect(socialPage.characterAvatarButtons.first()).toBeVisible({ timeout: 15_000 });
    expect(await socialPage.characterAvatarButtons.count()).toBeGreaterThanOrEqual(1);
  });

  test("shows feed or empty state without tab chrome", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    const hasMoments = await socialPage.hasMoments();
    await expect(socialPage.momentsFeed).toBeVisible();
    if (hasMoments) {
      await expect(socialPage.momentCards.first()).toBeVisible();
    } else {
      await expect(socialPage.emptyMomentsText).toBeVisible();
    }
  });
});
