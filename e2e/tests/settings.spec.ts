import { test, expect, CHAT_MODEL } from "../fixtures/auth.fixture";

const escapeRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

test.describe("Settings Overview", () => {
  test("should navigate to settings page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");
    await expect(authenticatedPage).toHaveURL(/\/settings/);
    await expect(authenticatedPage.getByRole("heading", { level: 1 })).toBeVisible();
  });

  test("should frame settings as polished chat and social settings instead of legacy heading inventory", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    await expect(
      authenticatedPage.getByRole("heading", {
        name: /关系档案控制台|Relationship archive console|Settings/i,
      }),
    ).toBeVisible();
    await expect(authenticatedPage.getByText(/档案总览|Settings overview/i).first()).toBeVisible();
    await expect(
      authenticatedPage.getByRole("button", { name: /Identity profiles|身份人设/i }).first(),
    ).toBeVisible();
    await expect(
      authenticatedPage.getByRole("button", { name: /Data safety & backups|数据安全与备份|Backup, recovery & peace of mind|备份、恢复与安心感/i }).first(),
    ).toBeVisible();

    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Prompt Templates|提示词模板/i }),
    ).toHaveCount(0);
    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Sticker Management|贴纸管理/i }),
    ).toHaveCount(0);
  });

  test("should keep overview actions focused on panel entry instead of quick-nav pills", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    await expect(
      authenticatedPage.getByRole("button", { name: /Identity profiles|身份人设/i }).first(),
    ).toBeVisible();
    await expect(
      authenticatedPage.getByRole("button", { name: /AI coordination & model roles|AI 行为与模型分工|AI 协作与模型分工/i }).first(),
    ).toBeVisible();
  });
});

test.describe("Model Presets", () => {
  test("should show model preset card", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings?panel=models");
    await expect(
      authenticatedPage
        .locator("main")
        .locator("code:visible")
        .filter({ hasText: new RegExp(`^${escapeRegExp(CHAT_MODEL)}$`, "i") })
        .first(),
    ).toBeVisible();
  });

  test("should verify model profile API for main_chat", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get("/api/v1/settings/models/main_chat", {
      headers,
    });
    expect(response.ok()).toBeTruthy();

    const profile = (await response.json()) as {
      provider: string | null;
      model: string | null;
      config?: { base_url?: string };
    };
    expect(profile.provider).toBe("openai");
    expect(profile.model).toBe(CHAT_MODEL);
  });

  test("should verify embedding model profile", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get("/api/v1/settings/models/embedding", {
      headers,
    });
    expect(response.ok()).toBeTruthy();

    const profile = (await response.json()) as {
      provider: string | null;
      model: string | null;
      config?: { base_url?: string };
    };
    expect(profile.provider === null || profile.provider === "openai").toBeTruthy();
    expect(typeof profile.model === "string" || profile.model === null).toBeTruthy();
  });

  test("should list all model profiles via API", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get("/api/v1/settings/models", {
      headers,
    });
    expect(response.ok()).toBeTruthy();

    const profiles = (await response.json()) as Array<{ task_type: string }>;
    expect(Array.isArray(profiles)).toBeTruthy();
    expect(profiles.length).toBeGreaterThan(0);
  });
});

test.describe("Settings Links", () => {
  test("should use panel query route for profile settings", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/profiles");
    await expect(authenticatedPage).toHaveURL(/\/settings\?panel=profile/);
  });

  test("should use panel query route for token settings", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/tokens");
    await expect(authenticatedPage).toHaveURL(/\/settings\?panel=tokens/);
  });

  test("should keep stickers compatibility route reachable", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/stickers");
    await expect(authenticatedPage).toHaveURL(/\/settings\/stickers/);
    await expect(authenticatedPage.locator('a[href="/settings"]')).toBeVisible();
  });
});

test.describe("Logout", () => {
  test("should display logout button", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    const logoutButton = authenticatedPage.getByRole("button", {
      name: /logout|退出登录|登出|退出/i,
    }).first();
    await expect(logoutButton).toBeVisible();
    await expect(logoutButton).toHaveClass(/text-destructive/);
  });
});
