import { test, expect } from "../fixtures/auth.fixture";

test.describe("Settings Overview", () => {
  test("should navigate to settings page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");
    await expect(authenticatedPage).toHaveURL(/\/settings/);
    await expect(authenticatedPage.getByRole("heading", { level: 1 })).toBeVisible();
  });

  test("should display all section headings", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    // Model Presets section (uses modelPresets.title)
    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Model Presets|模型方案/i }),
    ).toBeVisible();

    // Language section
    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Language|语言/i }),
    ).toBeVisible();

    // Theme section
    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Appearance|外观/i }),
    ).toBeVisible();

    // Prompt Templates section
    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Prompt Templates|提示词模板/i }),
    ).toBeVisible();

    // Memory Management section
    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Memory Management|记忆管理/i }),
    ).toBeVisible();

    // Sticker Management section
    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Sticker Management|贴纸管理/i }),
    ).toBeVisible();

    // Token Usage section
    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Token Usage|Token 用量/i }),
    ).toBeVisible();

    // Data & Backups section
    await expect(
      authenticatedPage.locator("h2").filter({ hasText: /Data & Backups|数据与备份/i }),
    ).toBeVisible();
  });

  test("should show quick-nav section pills", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    // The quick-nav bar contains pill buttons for each section
    const quickNavContainer = authenticatedPage.locator(".overflow-x-auto .flex.gap-2");
    await expect(quickNavContainer).toBeVisible();

    // Verify at least the expected number of pill buttons exist
    const pills = quickNavContainer.locator("button");
    const pillCount = await pills.count();
    expect(pillCount).toBeGreaterThanOrEqual(6);
  });
});

test.describe("Language & Theme", () => {
  test("should display language switcher", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    // The LanguageSection renders a LocaleSwitcher component
    const languageSection = authenticatedPage.locator("#settings-language");
    await expect(languageSection).toBeVisible();
    // LocaleSwitcher is within this section
    await expect(languageSection.locator("h2").filter({ hasText: /Language|语言/i })).toBeVisible();
  });

  test("should display theme buttons", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    const themeSection = authenticatedPage.locator("#settings-theme");
    await expect(themeSection).toBeVisible();

    // 3 theme buttons: Light/浅色/明亮, Dark/黑暗, System/跟随系统
    await expect(
      themeSection.getByRole("button", { name: /Light|明亮/i }),
    ).toBeVisible();
    await expect(
      themeSection.getByRole("button", { name: /Dark|黑暗/i }),
    ).toBeVisible();
    await expect(
      themeSection.getByRole("button", { name: /System|跟随系统/i }),
    ).toBeVisible();
  });
});

test.describe("Model Presets", () => {
  test("should show model preset card", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    // The bootstrap creates a preset with gemini provider and gemini-3-flash-preview model
    await expect(authenticatedPage.getByText(/gemini/i).first()).toBeVisible();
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
      provider: string;
      model: string;
      config?: { base_url?: string };
    };
    expect(profile.provider).toBe("gemini");
    expect(profile.model).toBe("gemini-3-flash-preview");
  });

  test("should verify embedding model profile", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get("/api/v1/settings/models/embedding", {
      headers,
    });
    expect(response.ok()).toBeTruthy();

    const profile = (await response.json()) as {
      provider: string;
      model: string;
      config?: { base_url?: string };
    };
    expect(profile.provider).toBe("gemini");
    expect(profile.model).toBe("Qwen3-Embedding-8B");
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
  test("should have link to prompts page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    const promptsLink = authenticatedPage.locator('a[href="/settings/prompts"]');
    await expect(promptsLink).toBeVisible();
  });

  test("should have link to memory page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    const memoryLink = authenticatedPage.locator('a[href="/settings/memory"]');
    await expect(memoryLink).toBeVisible();
  });

  test("should have link to stickers page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    const stickersLink = authenticatedPage.locator('a[href="/settings/stickers"]');
    await expect(stickersLink).toBeVisible();
  });

  test("should have link to tokens page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    const tokensLink = authenticatedPage.locator('a[href="/settings/tokens"]');
    await expect(tokensLink).toBeVisible();
  });
});

test.describe("Logout", () => {
  test("should display logout button", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");

    const logoutButton = authenticatedPage.getByRole("button", {
      name: /logout|退出登录|登出|退出/i,
    });
    await expect(logoutButton).toBeVisible();

    // Verify it has destructive styling
    await expect(logoutButton).toHaveClass(/text-destructive/);
  });
});
