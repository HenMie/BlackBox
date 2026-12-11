import { test, expect } from "../fixtures/auth.fixture";
import { AdminPage } from "../pages/admin.page";

test.describe("Admin models, settings, and observability", () => {
  test("model providers & catalog workspace renders cleanly", async ({ adminPage }) => {
    const consolePage = new AdminPage(adminPage);
    await consolePage.goto("/admin/model-presets");
    await expect(consolePage.main).toBeVisible();
    await expect(adminPage.getByRole("heading").first()).toBeVisible();
  });

  test("overview, error logs, and audit logs pages render", async ({ adminPage }) => {
    const consolePage = new AdminPage(adminPage);

    for (const section of ["/admin", "/admin/errors", "/admin/logs"] as const) {
      await consolePage.goto(section);
      await expect(consolePage.main).toBeVisible();
      await expect(adminPage.getByRole("heading").first()).toBeVisible();
    }
  });
});
