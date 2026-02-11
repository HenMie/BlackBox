import { test, expect } from "../fixtures/auth.fixture";

test.describe("Calendar API", () => {
  test("should get calendar month data", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const response = await authenticatedPage.request.get(
      `/api/v1/calendar/${testCharacterId}?year=2026&month=2`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
      }
    );
    expect(response.ok()).toBeTruthy();

    const body = (await response.json()) as {
      items: unknown[];
      year: number;
      month: number;
    };
    expect(body).toHaveProperty("items");
    expect(body).toHaveProperty("year");
    expect(body).toHaveProperty("month");
    expect(Array.isArray(body.items)).toBeTruthy();
  });

  test("should list festival preferences", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const response = await authenticatedPage.request.get(
      `/api/v1/calendar/${testCharacterId}/festivals/preferences`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
      }
    );
    expect(response.ok()).toBeTruthy();

    const body = (await response.json()) as { items: unknown[] };
    expect(body).toHaveProperty("items");
    expect(Array.isArray(body.items)).toBeTruthy();
  });

  test("should update festival preference", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const response = await authenticatedPage.request.patch(
      `/api/v1/calendar/${testCharacterId}/festivals/preferences/new_year`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        data: { enabled: true, note: "E2E test" },
      }
    );
    expect(response.ok()).toBeTruthy();
  });

  test("should create an anniversary", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const response = await authenticatedPage.request.post(
      `/api/v1/calendar/${testCharacterId}/anniversaries`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        data: {
          title: "E2E Anniversary",
          date: "2026-06-15",
          recurrence: "yearly",
        },
      }
    );
    expect(response.status()).toBe(201);

    const body = (await response.json()) as { id: string };
    expect(body).toHaveProperty("id");
    expect(typeof body.id).toBe("string");
  });

  test("should update an anniversary", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    // First create an anniversary to update
    const createResp = await authenticatedPage.request.post(
      `/api/v1/calendar/${testCharacterId}/anniversaries`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        data: {
          title: "E2E Anniversary To Update",
          date: "2026-07-20",
          recurrence: "yearly",
        },
      }
    );
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Now update it
    const updateResp = await authenticatedPage.request.patch(
      `/api/v1/calendar/${testCharacterId}/anniversaries/${created.id}`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        data: { title: "E2E Anniversary Updated" },
      }
    );
    expect(updateResp.ok()).toBeTruthy();

    const updated = (await updateResp.json()) as { title: string };
    expect(updated.title).toBe("E2E Anniversary Updated");
  });

  test("should delete an anniversary", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    // First create an anniversary to delete
    const createResp = await authenticatedPage.request.post(
      `/api/v1/calendar/${testCharacterId}/anniversaries`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
        data: {
          title: "E2E Anniversary To Delete",
          date: "2026-08-10",
        },
      }
    );
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Now delete it
    const deleteResp = await authenticatedPage.request.delete(
      `/api/v1/calendar/${testCharacterId}/anniversaries/${created.id}`,
      {
        headers: { Authorization: `Bearer ${authToken}` },
      }
    );
    expect(deleteResp.status()).toBe(204);
  });
});
