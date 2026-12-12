import { test, expect } from "../fixtures/auth.fixture";
import { AdminPage } from "../pages/admin.page";

test.describe("Admin user management", () => {
  test("admin can create, search, and clean up a managed user account", async ({
    adminPage,
    adminTokens,
    request,
    baseURL,
  }) => {
    const consolePage = new AdminPage(adminPage);
    await consolePage.goto("/admin/users");
    await expect(consolePage.main).toBeVisible();

    const suffix = `${Date.now()}-${Math.floor(Math.random() * 100_000)}`;
    const email = `e2e-managed-${suffix}@test.com`;
    const username = `managed-${suffix}`;

    const createRes = await request.post(`${baseURL}/api/v1/admin/users`, {
      headers: { Authorization: `Bearer ${adminTokens.access}` },
      data: {
        email,
        username,
        password: "ManagedUser123!",
        role: "user",
      },
    });
    expect(createRes.status()).toBe(201);
    const created = (await createRes.json()) as { id: string };

    let deleteStatus: number | undefined;
    let deleteError: unknown;
    try {
      const searchInput = consolePage.main
        .locator('input[type="search"], input[placeholder*="搜索"], input[placeholder*="Search"]')
        .first();
      await searchInput.fill(email);
      const userRow = consolePage.main.locator("table tbody tr", { hasText: email });
      await expect(userRow).toHaveCount(1);
      await expect(userRow.getByText(email, { exact: true })).toBeVisible();
    } finally {
      try {
        const deleteRes = await request.delete(`${baseURL}/api/v1/admin/users/${created.id}`, {
          headers: { Authorization: `Bearer ${adminTokens.access}` },
        });
        deleteStatus = deleteRes.status();
      } catch (error) {
        deleteError = error;
      }
    }
    if (deleteError) {
      throw deleteError;
    }
    expect(deleteStatus).toBeGreaterThanOrEqual(200);
    expect(deleteStatus).toBeLessThan(300);
  });
});
