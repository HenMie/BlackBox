import { test, expect } from "../fixtures/auth.fixture";
import { SocialPage } from "../pages/social.page";

test.describe("Social - Navigation", () => {
  test("should navigate to social page", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();
    await expect(authenticatedPage).toHaveURL(/\/social/);
    await expect(
      authenticatedPage.getByRole("heading", { level: 1 })
    ).toBeVisible();
  });

  test("should return 404 for /diary", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/diary", { waitUntil: "domcontentloaded" });
    await expect(
      authenticatedPage.getByRole("heading", { name: "404" })
    ).toBeVisible();
  });

  test("should return 404 for /moments", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/moments", {
      waitUntil: "domcontentloaded",
    });
    await expect(
      authenticatedPage.getByRole("heading", { name: "404" })
    ).toBeVisible();
  });
});

test.describe("Social - Character Selection", () => {
  test("should display character avatar row", async ({
    authenticatedPage,
  }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    // The avatar row renders flex-col buttons with character avatars.
    // Wait for at least one avatar button to appear (characters load async).
    const avatarButtons = socialPage.characterAvatarButtons;
    await expect(avatarButtons.first()).toBeVisible({ timeout: 15_000 });
    const count = await avatarButtons.count();
    expect(count).toBeGreaterThanOrEqual(1);
  });
});

test.describe("Social - Moments", () => {
  test("should display moments feed", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    // Moments tab is active by default; verify the feed container is rendered
    await expect(socialPage.momentsTab).toBeVisible();
    await expect(socialPage.momentsTab).toHaveAttribute(
      "data-state",
      "active"
    );
  });

  test("should like a moment when data exists", async ({
    authenticatedPage,
    testMomentId,
  }) => {
    test.skip(!testMomentId, "No testMomentId available, skipping like test");

    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    // Wait for moments to load
    const hasMoments = await socialPage.hasMoments();
    test.skip(!hasMoments, "No moments displayed on page");

    await socialPage.likeMoment(0);
    await expect(authenticatedPage.locator("article").first()).toBeVisible();
  });

  test("should comment on a moment via API", async ({
    authenticatedPage,
    authToken,
    testMomentId,
  }) => {
    test.skip(
      !testMomentId,
      "No testMomentId available, skipping comment test"
    );

    const commentText = `E2E comment ${Date.now()}`;
    const response = await authenticatedPage.request.post(
      `/api/v1/moments/${testMomentId}/comment`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        data: { content: commentText },
      }
    );
    expect(response.status()).toBe(201);
  });

  test("should get moment interactions via API", async ({
    authenticatedPage,
    authToken,
    testMomentId,
  }) => {
    test.skip(
      !testMomentId,
      "No testMomentId available, skipping interactions test"
    );

    const response = await authenticatedPage.request.get(
      `/api/v1/moments/${testMomentId}/interactions`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
      }
    );
    expect(response.ok()).toBeTruthy();
    const interactions = await response.json();
    expect(Array.isArray(interactions)).toBeTruthy();
  });

  test("should get moments feed via API", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const response = await authenticatedPage.request.get(
      `/api/v1/moments/feed`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        params: { character_id: testCharacterId },
      }
    );
    expect(response.ok()).toBeTruthy();

    const body = (await response.json()) as {
      moments: unknown[];
      next_cursor: string | null;
    };
    expect(body).toHaveProperty("moments");
    expect(body).toHaveProperty("next_cursor");
    expect(Array.isArray(body.moments)).toBeTruthy();
  });
});

test.describe("Social - Diary", () => {
  test("should switch to diary tab", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();
    await socialPage.switchToDiary();
    await expect(socialPage.diaryTab).toHaveAttribute("data-state", "active");
  });

  test("should list diary dates via API", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const response = await authenticatedPage.request.get(
      `/api/v1/diary/dates?character_id=${testCharacterId}&year=2026&month=2`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
      }
    );
    expect(response.ok()).toBeTruthy();

    const body = (await response.json()) as { dates: string[] };
    expect(body).toHaveProperty("dates");
    expect(Array.isArray(body.dates)).toBeTruthy();
  });

  test("should list diary entries via API", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const response = await authenticatedPage.request.get(
      `/api/v1/diary/list?character_id=${testCharacterId}&from=2026-01-01&to=2026-12-31`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
      }
    );
    expect(response.ok()).toBeTruthy();

    const body = (await response.json()) as { entries: unknown[]; total: number };
    expect(body).toHaveProperty("entries");
    expect(Array.isArray(body.entries)).toBeTruthy();
  });
});

test.describe("Social - Calendar Tab", () => {
  test("should switch to calendar tab", async ({ authenticatedPage }) => {
    const socialPage = new SocialPage(authenticatedPage);
    await socialPage.goto();

    // Calendar tab text: "纪念日历" (zh-CN) or "Calendar" (en)
    const calendarTab = authenticatedPage
      .getByRole("tab", { name: /calendar|纪念日历/i })
      .first();
    await calendarTab.waitFor({ state: "visible", timeout: 10_000 });
    await calendarTab.click({ timeout: 10_000 });
    await expect(calendarTab).toHaveAttribute("data-state", "active");
  });
});
