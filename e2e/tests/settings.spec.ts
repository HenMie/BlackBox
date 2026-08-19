import { test, expect, CHAT_MODEL } from "../fixtures/auth.fixture";

const SETTINGS_NAVIGATION = /Settings|设置/i;
const PROFILE_PANEL = /Identity profiles|身份人设/i;
const PREFERENCES_PANEL = /Preferences|偏好/i;
const APPEARANCE_PANEL = /Appearance & reading|外观与阅读/i;
const MODELS_PANEL = /Models & behavior|模型与行为/i;
const TOKENS_PANEL = /Token usage|Token 用量/i;
const BACKUP_PANEL = /Backup & recovery|备份与恢复/i;

test.describe("Settings workspace", () => {
  test("opens identity profiles directly in the shared master-detail shell", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    await expect(authenticatedPage).toHaveURL(/\/settings(?:\?.*)?$/);
    await expect(
      authenticatedPage.locator("main").getByRole("heading", { name: PROFILE_PANEL }),
    ).toBeVisible();

    const navigation = authenticatedPage.getByRole("navigation", {
      name: SETTINGS_NAVIGATION,
    });
    await expect(navigation).toBeVisible();
    await expect(navigation.getByRole("button", { name: PROFILE_PANEL })).toHaveAttribute(
      "aria-current",
      "page",
    );
    for (const panel of [
      PREFERENCES_PANEL,
      APPEARANCE_PANEL,
      MODELS_PANEL,
      TOKENS_PANEL,
      BACKUP_PANEL,
    ]) {
      await expect(navigation.getByRole("button", { name: panel })).toBeVisible();
    }

    await expect(authenticatedPage.getByText(/Settings overview|档案总览|设置总览/i)).toHaveCount(0);
    await expect(authenticatedPage.getByText(/Prompt Templates|提示词模板/i)).toHaveCount(0);
    await expect(authenticatedPage.getByText(/Sticker Management|贴纸管理/i)).toHaveCount(0);
  });

  test("switches panels while preserving unrelated query parameters", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings?source=e2e");
    const navigation = authenticatedPage.getByRole("navigation", {
      name: SETTINGS_NAVIGATION,
    });

    await navigation.getByRole("button", { name: MODELS_PANEL }).click();

    await expect(authenticatedPage).toHaveURL(/\/settings\?source=e2e&panel=models$/);
    await expect(
      authenticatedPage.locator("main").getByRole("heading", {
        name: /Models & Task Routing|模型与任务路由/i,
      }),
    ).toBeVisible();
    await expect(navigation.getByRole("button", { name: MODELS_PANEL })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  test("maps legacy and invalid panel values to identity profiles", async ({ authenticatedPage }) => {
    for (const panel of ["overview", "unknown"]) {
      await authenticatedPage.goto(`/settings?panel=${panel}`);
      await expect(
        authenticatedPage.locator("main").getByRole("heading", { name: PROFILE_PANEL }),
      ).toBeVisible();
    }
  });

  test("uses a settings sheet on mobile without hiding bottom navigation", async ({ authenticatedPage }) => {
    await authenticatedPage.setViewportSize({ width: 390, height: 844 });
    await authenticatedPage.goto("/settings?panel=appearance");

    const mobileHeader = authenticatedPage.locator(".settings-mobile-header");
    await mobileHeader.getByRole("button", { name: SETTINGS_NAVIGATION }).click();
    const sheet = authenticatedPage.getByRole("dialog");
    await expect(sheet).toBeVisible();
    await expect(sheet.getByRole("button", { name: APPEARANCE_PANEL })).toHaveAttribute(
      "aria-current",
      "page",
    );

    await sheet.getByRole("button", { name: PREFERENCES_PANEL }).click();
    await expect(sheet).toBeHidden();
    await expect(authenticatedPage).toHaveURL(/\/settings\?panel=preferences$/);
    await expect(
      authenticatedPage.locator("main").getByRole("heading", { name: PREFERENCES_PANEL }),
    ).toBeVisible();
    await expect(
      authenticatedPage.getByRole("navigation", { name: /Main navigation|主导航/i }),
    ).toBeVisible();
  });

  test("keeps desktop dividers flat", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");
    const shell = authenticatedPage.locator('[data-module="settings"] > aside');
    const rail = authenticatedPage.locator(".app-navigation-rail");
    const middlePanel = authenticatedPage.locator("#desktop-left-panel");
    const subnav = authenticatedPage.locator(".settings-subnav");

    await expect(shell).toHaveCSS("box-shadow", "none");
    await expect(shell).toHaveCSS("width", "410px");
    await expect(middlePanel).toHaveCSS("width", "320px");
    await expect(middlePanel).toHaveCSS("border-right-width", "1px");
    await expect(subnav).toHaveCSS("box-shadow", "none");
    await expect(subnav).toHaveCSS("border-right-width", "0px");
    await expect(rail).toHaveCSS("border-right-width", "1px");
  });
});

test.describe("Model settings", () => {
  test("shows the three task routing controls", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings?panel=models");
    const main = authenticatedPage.locator("main");

    await expect(
      main.getByRole("heading", { name: /Models & Task Routing|模型与任务路由/i }),
    ).toBeVisible();
    for (const task of [/Main Chat|主聊天/i, /Diary|日记/i, /Moments|动态/i]) {
      await expect(main.getByRole("combobox", { name: task })).toBeVisible();
    }
  });

  test("verifies the main chat model profile API", async ({ authenticatedPage, authToken }) => {
    const response = await authenticatedPage.request.get("/api/v1/settings/models/main_chat", {
      headers: { Authorization: `Bearer ${authToken}` },
    });
    expect(response.ok()).toBeTruthy();

    const profile = (await response.json()) as {
      provider: string | null;
      model: string | null;
    };
    expect(profile.provider).toBe("openai");
    expect(profile.model).toBe(CHAT_MODEL);
  });

  test("lists all model profiles via API", async ({ authenticatedPage, authToken }) => {
    const response = await authenticatedPage.request.get("/api/v1/settings/models", {
      headers: { Authorization: `Bearer ${authToken}` },
    });
    expect(response.ok()).toBeTruthy();

    const profiles = (await response.json()) as Array<{ task_type: string }>;
    expect(profiles.length).toBeGreaterThan(0);
  });
});

test.describe("Settings compatibility routes", () => {
  test("keeps profile and token redirects", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/profiles");
    await expect(authenticatedPage).toHaveURL(/\/settings\?panel=profile/);

    await authenticatedPage.goto("/settings/tokens");
    await expect(authenticatedPage).toHaveURL(/\/settings\?panel=tokens/);
  });

  test("keeps the standalone stickers route reachable", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/stickers");
    await expect(authenticatedPage).toHaveURL(/\/settings\/stickers/);
    await expect(authenticatedPage.locator('a[href="/settings"]')).toBeVisible();
  });
});

test.describe("Logout", () => {
  test("keeps logout in the settings subnavigation", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    const logoutButton = authenticatedPage
      .getByRole("navigation", { name: SETTINGS_NAVIGATION })
      .getByRole("button", { name: /logout|退出登录|登出|退出/i });
    await expect(logoutButton).toBeVisible();
    await expect(logoutButton).toHaveClass(/text-destructive/);
  });
});
