import { expect, test } from "../fixtures/auth.fixture";
import { SocialPage } from "../pages/social.page";

test.describe("Social discovery", () => {
  test("renders the shared discovery shell without column shadows", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    await expect(authenticatedPage).toHaveURL(/\/social$/);
    await expect(socialPage.heading).toHaveText(/moments|动态/i);
    await expect(socialPage.discoverySubnav).toBeVisible();
    await expect(socialPage.discoverySubnav).toHaveCSS("box-shadow", "none");
    await expect(socialPage.discoverySubnav).toHaveCSS("border-right-width", "0px");
    await expect(authenticatedPage.locator("#desktop-left-panel")).toHaveCSS(
      "border-right-width",
      "1px",
    );
    await expect(authenticatedPage.locator("#desktop-left-panel")).toHaveCSS("width", "320px");
    await expect(authenticatedPage.locator(".app-navigation-rail")).toHaveCSS(
      "border-right-width",
      "1px",
    );

    await socialPage.openActions();
    await expect(authenticatedPage.getByRole("menuitemradio", { name: /^(all|全部)$/i }))
      .toHaveAttribute("data-state", "checked");
    await expect(authenticatedPage.getByRole("menuitem", { name: /calendar|纪念日历/i }))
      .toBeVisible();
  });

  test("filters to a real character and exposes generation from context", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    await socialPage.selectFirstCharacter();
    await socialPage.openActions();
    await expect(authenticatedPage.getByRole("menuitem", { name: /generate|生成动态/i }))
      .toBeVisible();
  });

  test("shows the real moments feed or its explicit empty state", async ({ authenticatedPage }) => {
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

  test("navigates to journal review on desktop and mobile", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();
    await socialPage.openDiary();
    await expect(authenticatedPage).toHaveURL(/\/social\/diary$/);
    await expect(socialPage.heading).toHaveText(/journal review|日记回顾/i);

    await authenticatedPage.setViewportSize({ width: 390, height: 844 });
    await authenticatedPage.goto("/social", { waitUntil: "domcontentloaded" });
    await socialPage.openDiary();
    await expect(authenticatedPage).toHaveURL(/\/social\/diary$/);
    await expect(authenticatedPage.getByRole("tab", { name: /diary|日记/i })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });

  test("accepts composite cursors on global and character feeds", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const cursor = JSON.stringify({
      published_at: "2099-01-01T00:00:00+00:00",
      id: "ffffffff-ffff-ffff-ffff-ffffffffffff",
    });

    for (const params of [
      { cursor, limit: "1" },
      { cursor, limit: "1", character_id: testCharacterId },
    ]) {
      const response = await authenticatedPage.request.get("/api/v1/moments/feed", {
        headers,
        params,
      });
      expect(response.ok()).toBeTruthy();
      const feed = (await response.json()) as {
        moments: unknown[];
        next_cursor: string | null;
      };
      expect(Array.isArray(feed.moments)).toBeTruthy();
      expect(feed.next_cursor === null || typeof feed.next_cursor === "string").toBeTruthy();
    }
  });
});
