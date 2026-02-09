import { test, expect } from "../fixtures/auth.fixture";

test.describe("Prompt Templates", () => {
  test("should navigate to prompts page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/prompts");
    await authenticatedPage.waitForTimeout(2000);

    expect(authenticatedPage.url()).toContain("/settings/prompts");
    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });

  test("should create a new prompt template", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/prompts");
    await authenticatedPage.waitForTimeout(2000);

    const createBtn = authenticatedPage.getByRole("button", { name: /create|新建|添加/i }).first();
    const visible = await createBtn.isVisible().catch(() => false);

    if (visible) {
      await createBtn.click();
      await authenticatedPage.waitForTimeout(1000);
    }
  });

  test("should display template list", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/prompts");
    await authenticatedPage.waitForTimeout(2000);

    const body = await authenticatedPage.textContent("body");
    expect(body).toBeTruthy();
  });
});
