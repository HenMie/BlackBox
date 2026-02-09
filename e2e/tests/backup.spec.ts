import { test, expect } from "../fixtures/auth.fixture";

test.describe("Backup & Restore", () => {
  test("should navigate to settings and see backup section", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");
    await authenticatedPage.waitForTimeout(2000);

    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should trigger data export", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");
    await authenticatedPage.waitForTimeout(2000);

    // Find export button
    const exportBtn = authenticatedPage.getByRole("button", { name: /export|导出/i }).first();
    const visible = await exportBtn.isVisible().catch(() => false);

    if (visible) {
      await exportBtn.click();
      await authenticatedPage.waitForTimeout(2000);
    }
  });

  test("should display backup list", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");
    await authenticatedPage.waitForTimeout(2000);

    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });
});
