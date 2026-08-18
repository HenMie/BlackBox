import { test, expect } from "../fixtures/auth.fixture";

test.describe("Hindsight memory workspace", () => {
  test("exposes the character-scoped Hindsight resources", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const overviewResponse = await authenticatedPage.request.get(
      `/api/v1/memory/${testCharacterId}/overview`,
      { headers },
    );
    expect(overviewResponse.ok()).toBeTruthy();
    const overview = (await overviewResponse.json()) as {
      memory_enabled: boolean;
      counts: Record<string, number>;
    };
    expect(overview.memory_enabled).toBe(true);
    expect(overview.counts).toEqual(
      expect.objectContaining({
        memories: expect.any(Number),
        documents: expect.any(Number),
        mental_models: expect.any(Number),
        operations: expect.any(Number),
      }),
    );

    for (const resource of ["memories", "documents", "mental-models", "operations"]) {
      const response = await authenticatedPage.request.get(
        `/api/v1/memory/${testCharacterId}/${resource}`,
        { headers },
      );
      expect(response.ok(), `${resource} should be available`).toBeTruthy();
    }
  });

  test("shows the four Hindsight management views", async ({
    authenticatedPage,
    testCharacterId,
  }) => {
    await authenticatedPage.goto(`/memory?character=${testCharacterId}`);

    await expect(
      authenticatedPage.getByRole("heading", { name: /memory|记忆管理/i }),
    ).toBeVisible();

    const tabs = [
      /memories|记忆/i,
      /sources|来源/i,
      /mental models|心理模型/i,
      /activity|处理活动/i,
    ];
    for (const name of tabs) {
      const tab = authenticatedPage.getByRole("tab", { name });
      await expect(tab).toBeVisible();
      await tab.click();
      await expect(tab).toHaveAttribute("data-state", "active");
    }

    await expect(authenticatedPage.getByText(/world anchor|世界锚点/i)).toHaveCount(0);
    await expect(authenticatedPage.getByText(/table fill|AI 填表/i)).toHaveCount(0);
  });
});
