import { test, expect } from "../fixtures/auth.fixture";
import { AdminPage, type AdminSectionPath } from "../pages/admin.page";

const ADMIN_SECTIONS: AdminSectionPath[] = [
  "/admin",
  "/admin/users",
  "/admin/model-presets",
  "/admin/errors",
  "/admin/logs",
];

test.describe("Admin console navigation", () => {
  test("admin can navigate across all console sections without runtime errors", async ({ adminPage }) => {
    const pageErrors: string[] = [];
    adminPage.on("pageerror", (error) => pageErrors.push(error.message));

    const consolePage = new AdminPage(adminPage);
    for (const section of ADMIN_SECTIONS) {
      await consolePage.goto(section);
      await expect(adminPage).toHaveURL(new RegExp(`${section.replace(/\//g, "\\/")}$`));
      await expect(consolePage.main).toBeVisible();
    }

    expect(pageErrors).toEqual([]);
  });
});
