import { test, expect } from "../fixtures/auth.fixture";

test.describe("Token Usage", () => {
  test("should navigate to token usage page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/tokens");
    await expect(authenticatedPage).toHaveURL(/\/settings\?panel=tokens/);
    await expect(
      authenticatedPage.getByRole("heading", { name: /Token Usage|Token 用量|用量与 Token 成本/i }),
    ).toBeVisible();
  });

  test("should keep identity settings reachable from the shared navigation", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/tokens");

    await expect(
      authenticatedPage
        .getByRole("navigation", { name: /Settings|设置/i })
        .getByRole("button", { name: /Identity profiles|身份人设/i }),
    ).toBeVisible();
  });

  test("should display token stats area", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/tokens");

    // The page renders TokenStatsCards and TokenUsageChart
    // Verify the main content container is visible
    await expect(authenticatedPage.locator("main")).toBeVisible();

    // The page should contain stats or chart related elements
    // TokenStatsCards renders summary metrics; TokenUsageChart renders the chart
    // Verify that at least the heading is rendered indicating the page loaded
    await expect(
      authenticatedPage.locator("main").getByRole("heading", {
        name: /Token Usage|Token 用量|用量与 Token 成本/i,
      }),
    ).toBeVisible();
    await expect(
      authenticatedPage.locator("main").getByText(/Usage history|用量流水/i).last(),
    ).toBeVisible();
  });

  test("should get token history via API", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get(
      "/api/v1/usage/tokens/history?limit=10",
      { headers },
    );
    expect(response.ok()).toBeTruthy();

    const history = await response.json();
    expect(Array.isArray(history)).toBeTruthy();
  });

  test("should get token summary via API", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get("/api/v1/usage/tokens/summary", {
      headers,
    });
    expect(response.ok()).toBeTruthy();

    const summary = await response.json();
    expect(Array.isArray(summary)).toBeTruthy();
  });

  test("should trigger aggregation via API", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.post("/api/v1/usage/tokens/aggregate", {
      headers,
    });
    expect(response.ok()).toBeTruthy();
  });
});
