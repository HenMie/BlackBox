import { test, expect } from "../fixtures/auth.fixture";

test.describe("Admin navigation", () => {
  test("opens the administrator workspace and exposes only admin routes", async ({ adminPage }) => {
    await expect(adminPage).toHaveURL(/\/admin$/);
    await expect(adminPage.getByRole("main")).toBeVisible();

    for (const path of ["/admin/users", "/admin/model-presets", "/admin/errors", "/admin/logs"]) {
      await adminPage.goto(path, { waitUntil: "domcontentloaded" });
      await expect(adminPage).toHaveURL(new RegExp(`${path.replace("/", "\\/")}$`));
      await expect(adminPage.locator("main")).toBeVisible();
    }
  });

  test("logs out without returning to the retired user app", async ({ adminPage }) => {
    await adminPage.getByRole("button", { name: /退出登录|Log out/i }).first().click();
    await expect(adminPage).toHaveURL(/\/auth\/login$/);
  });
});
