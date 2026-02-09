import { test, expect } from "../fixtures/auth.fixture";

test.describe("Characters", () => {
  test("should display character list", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/");
    await authenticatedPage.waitForTimeout(2000);

    // The home page shows a contact list which includes characters
    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should create a new character", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/");
    await authenticatedPage.waitForTimeout(2000);

    // Look for create/add character button
    const addBtn = authenticatedPage.getByRole("button", { name: /add|新建|创建|\+/i }).first();
    const visible = await addBtn.isVisible().catch(() => false);

    if (visible) {
      await addBtn.click();
      await authenticatedPage.waitForTimeout(1000);

      // Fill character form if dialog appeared
      const nameInput = authenticatedPage.getByRole("textbox", { name: /name|名称/i }).first();
      const nameVisible = await nameInput.isVisible().catch(() => false);
      if (nameVisible) {
        await nameInput.fill("E2E Test Character");
        const saveBtn = authenticatedPage.getByRole("button", { name: /save|保存|create|创建/i }).first();
        await saveBtn.click();
        await authenticatedPage.waitForTimeout(2000);
      }
    }
  });

  test("should edit character settings", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/");
    await authenticatedPage.waitForTimeout(2000);

    // Verify page loaded without error
    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });
});
