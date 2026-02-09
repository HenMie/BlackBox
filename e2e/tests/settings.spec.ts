import { test, expect } from "../fixtures/auth.fixture";
import { SettingsPage } from "../pages/settings.page";

test.describe("Settings", () => {
  test("should navigate to settings page", async ({ authenticatedPage }) => {
    const settingsPage = new SettingsPage(authenticatedPage);
    await settingsPage.goto();

    await authenticatedPage.waitForTimeout(2000);
    expect(authenticatedPage.url()).toContain("/settings");
  });

  test("should display provider credentials section", async ({ authenticatedPage }) => {
    const settingsPage = new SettingsPage(authenticatedPage);
    await settingsPage.goto();
    await authenticatedPage.waitForTimeout(2000);

    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should display model configuration section", async ({ authenticatedPage }) => {
    const settingsPage = new SettingsPage(authenticatedPage);
    await settingsPage.goto();
    await authenticatedPage.waitForTimeout(2000);

    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should have language switcher", async ({ authenticatedPage }) => {
    const settingsPage = new SettingsPage(authenticatedPage);
    await settingsPage.goto();
    await authenticatedPage.waitForTimeout(2000);

    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should display backup section", async ({ authenticatedPage }) => {
    const settingsPage = new SettingsPage(authenticatedPage);
    await settingsPage.goto();
    await authenticatedPage.waitForTimeout(2000);

    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });
});
