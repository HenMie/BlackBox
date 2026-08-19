import { test, expect } from "../fixtures/auth.fixture";

test.describe("Backup & Restore", () => {
  test("should keep backup entry reachable from settings navigation or deep link", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings");
    await expect(
      authenticatedPage
        .getByRole("navigation", { name: /Settings|设置/i })
        .getByRole("button", { name: /Backup & recovery|备份与恢复/i }),
    ).toBeVisible();

    await authenticatedPage.goto("/settings?panel=backup");
    await expect(
      authenticatedPage.getByText(/Manual Export|手动导出|Backup & recovery|备份与恢复/i).first(),
    ).toBeVisible();
  });

  test("should list backups via API", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get("/api/v1/data/backups", {
      headers,
    });
    expect(response.ok()).toBeTruthy();

    const body = (await response.json()) as { backups: unknown[] };
    expect(body).toHaveProperty("backups");
    expect(Array.isArray(body.backups)).toBeTruthy();
  });

  test("should trigger data export via API", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.post("/api/v1/data/export", {
      headers,
    });
    expect(response.ok()).toBeTruthy();

    const result = (await response.json()) as { job_id: string };
    expect(result.job_id).toBeTruthy();
    expect(typeof result.job_id).toBe("string");
  });

  test("should check export job status", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // First trigger an export to get a job_id
    const exportResponse = await authenticatedPage.request.post("/api/v1/data/export", {
      headers,
    });
    expect(exportResponse.ok()).toBeTruthy();

    const exportResult = (await exportResponse.json()) as { job_id: string };
    const jobId = exportResult.job_id;
    expect(jobId).toBeTruthy();

    // Check job status
    const statusResponse = await authenticatedPage.request.get(
      `/api/v1/data/jobs/${jobId}`,
      { headers },
    );
    expect(statusResponse.ok()).toBeTruthy();

    const status = (await statusResponse.json()) as { status: string };
    expect(status.status).toBeTruthy();
    expect(typeof status.status).toBe("string");
  });

  test("should display export button on settings page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings?panel=backup");

    // The BackupManagementSection renders an export button
    const exportButton = authenticatedPage.locator("main").getByRole("button", {
      name: /Export Data|导出数据|export|导出/i,
    }).last();
    await expect(exportButton).toBeVisible();
  });
});
