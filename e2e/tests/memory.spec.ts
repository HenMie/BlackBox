import { test, expect } from "../fixtures/auth.fixture";
import { ChatPage } from "../pages/chat.page";

// ----------------------------------------------------------------
// 4.1 Memory Drawer (UI)
// ----------------------------------------------------------------
test.describe("Memory Drawer", () => {
  test("should open memory drawer and display tabs", async ({ authenticatedPage }) => {
    const chatPage = new ChatPage(authenticatedPage);
    await chatPage.goto();

    const selected = await chatPage.selectFirstConversation();
    test.skip(!selected, "No conversation available, skipping memory drawer test");

    await chatPage.memoryDrawerButton.waitFor({ state: "visible", timeout: 10_000 });
    await chatPage.memoryDrawerButton.click();

    // Verify drawer opens (Sheet component sets data-state='open')
    const drawer = authenticatedPage.locator("[data-state='open']").first();
    await expect(drawer).toBeVisible();

    // Verify all 6 memory table tabs are visible
    await expect(
      authenticatedPage.getByRole("tab", { name: /world anchor|世界锚点/i }),
    ).toBeVisible();
    await expect(
      authenticatedPage.getByRole("tab", { name: /mental state|心理状态/i }),
    ).toBeVisible();
    await expect(
      authenticatedPage.getByRole("tab", { name: /characters|角色/i }),
    ).toBeVisible();
    await expect(
      authenticatedPage.getByRole("tab", { name: /tasks|任务/i }),
    ).toBeVisible();
    await expect(
      authenticatedPage.getByRole("tab", { name: /chat summar|对话摘要/i }),
    ).toBeVisible();
    await expect(
      authenticatedPage.getByRole("tab", { name: /events|事件/i }),
    ).toBeVisible();
  });

  test("should switch between memory tabs", async ({ authenticatedPage }) => {
    const chatPage = new ChatPage(authenticatedPage);
    await chatPage.goto();

    const selected = await chatPage.selectFirstConversation();
    test.skip(!selected, "No conversation available, skipping tab switch test");

    await chatPage.memoryDrawerButton.waitFor({ state: "visible", timeout: 10_000 });
    await chatPage.memoryDrawerButton.click();

    const drawer = authenticatedPage.locator("[data-state='open']").first();
    await expect(drawer).toBeVisible();

    // Default tab should be world_anchor (first tab, aria-selected=true)
    const worldAnchorTab = authenticatedPage.getByRole("tab", {
      name: /world anchor|世界锚点/i,
    });
    await expect(worldAnchorTab).toHaveAttribute("aria-selected", "true");

    // Click on mental_state tab
    const mentalStateTab = authenticatedPage.getByRole("tab", {
      name: /mental state|心理状态/i,
    });
    await mentalStateTab.click();
    await expect(mentalStateTab).toHaveAttribute("aria-selected", "true");
    await expect(worldAnchorTab).toHaveAttribute("aria-selected", "false");

    // Click on events tab
    const eventsTab = authenticatedPage.getByRole("tab", {
      name: /events|事件/i,
    });
    await eventsTab.click();
    await expect(eventsTab).toHaveAttribute("aria-selected", "true");
    await expect(mentalStateTab).toHaveAttribute("aria-selected", "false");

    // Click on characters tab
    const charactersTab = authenticatedPage.getByRole("tab", {
      name: /characters|角色/i,
    });
    await charactersTab.click();
    await expect(charactersTab).toHaveAttribute("aria-selected", "true");
    await expect(eventsTab).toHaveAttribute("aria-selected", "false");
  });
});

// ----------------------------------------------------------------
// 4.2 Memory CRUD (API level)
// ----------------------------------------------------------------
test.describe("Memory CRUD", () => {
  test("should create a world_anchor record", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const marker = `E2E-create-${Date.now()}`;
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.post(
      `/api/v1/memory/world_anchor/${testCharacterId}`,
      {
        headers,
        data: {
          recent_life_track: marker,
          content: {
            location: "test-lab",
            current_goal: "testing creation",
          },
        },
      },
    );

    expect(response.status()).toBe(201);
    const record = (await response.json()) as {
      id: string;
      recent_life_track: string;
      content: Record<string, unknown>;
      version: number;
    };
    expect(record.id).toBeTruthy();
    expect(record.recent_life_track).toBe(marker);
    expect(record.content).toHaveProperty("location", "test-lab");
    expect(record.version).toBeGreaterThanOrEqual(1);
  });

  test("should list memory records", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get(
      `/api/v1/memory/world_anchor/${testCharacterId}`,
      { headers },
    );

    expect(response.ok()).toBeTruthy();
    const records = (await response.json()) as Array<{
      id: string;
      recent_life_track?: string;
    }>;
    expect(Array.isArray(records)).toBeTruthy();
    // The bootstrap already created a world_anchor record
    expect(records.length).toBeGreaterThan(0);
  });

  test("should update a memory record", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const createMarker = `E2E-update-before-${Date.now()}`;

    // Create a record for the events table (multi-row table, safe to add)
    const createResp = await authenticatedPage.request.post(
      `/api/v1/memory/events/${testCharacterId}`,
      {
        headers,
        data: {
          title: createMarker,
          description: "initial description",
          content: { detail: "before update" },
        },
      },
    );
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string; title: string };
    expect(created.id).toBeTruthy();

    // Update the record
    const updateMarker = `E2E-update-after-${Date.now()}`;
    const updateResp = await authenticatedPage.request.patch(
      `/api/v1/memory/events/${created.id}`,
      {
        headers,
        data: {
          title: updateMarker,
          description: "updated description",
          content: { detail: "after update" },
        },
      },
    );
    expect(updateResp.ok()).toBeTruthy();
    const updated = (await updateResp.json()) as {
      id: string;
      title: string;
      description: string;
      content: Record<string, unknown>;
    };
    expect(updated.title).toBe(updateMarker);
    expect(updated.description).toBe("updated description");
    expect(updated.content).toHaveProperty("detail", "after update");
  });

  test("should delete a memory record", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const marker = `E2E-delete-${Date.now()}`;

    // Create a record to delete
    const createResp = await authenticatedPage.request.post(
      `/api/v1/memory/events/${testCharacterId}`,
      {
        headers,
        data: {
          title: marker,
          content: { purpose: "to be deleted" },
        },
      },
    );
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };
    const recordId = created.id;
    expect(recordId).toBeTruthy();

    // Delete the record
    const deleteResp = await authenticatedPage.request.delete(
      `/api/v1/memory/events/${recordId}`,
      { headers },
    );
    expect(deleteResp.status()).toBe(204);

    // Verify deletion: listing should not contain the deleted record
    const listResp = await authenticatedPage.request.get(
      `/api/v1/memory/events/${testCharacterId}`,
      { headers },
    );
    expect(listResp.ok()).toBeTruthy();
    const records = (await listResp.json()) as Array<{ id: string }>;
    expect(records.every((r) => r.id !== recordId)).toBeTruthy();
  });

  test("should search memory records", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const uniqueTerm = `E2ESearchUnique${Date.now()}`;

    // Create a record with unique searchable content
    const createResp = await authenticatedPage.request.post(
      `/api/v1/memory/events/${testCharacterId}`,
      {
        headers,
        data: {
          title: uniqueTerm,
          description: `Description containing ${uniqueTerm}`,
          content: { searchable: uniqueTerm },
        },
      },
    );
    expect(createResp.status()).toBe(201);

    // Search for the unique term
    const searchResp = await authenticatedPage.request.get(
      `/api/v1/memory/events/${testCharacterId}/search?q=${encodeURIComponent(uniqueTerm)}`,
      { headers },
    );
    expect(searchResp.ok()).toBeTruthy();
    const results = (await searchResp.json()) as Array<{
      id: string;
      title?: string;
    }>;
    expect(Array.isArray(results)).toBeTruthy();
    expect(results.some((r) => r.title === uniqueTerm)).toBeTruthy();
  });
});

// ----------------------------------------------------------------
// 4.3 Memory Visibility (API level)
// ----------------------------------------------------------------
test.describe("Memory Visibility", () => {
  test("should get visibility config", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Ensure at least one visibility config exists by upserting first
    const setupResp = await authenticatedPage.request.patch(
      `/api/v1/memory/visibility/${testCharacterId}/world_anchor`,
      {
        headers,
        data: { visible: true, trigger_mode: "always" },
      },
    );
    expect(setupResp.ok()).toBeTruthy();

    const response = await authenticatedPage.request.get(
      `/api/v1/memory/visibility/${testCharacterId}`,
      { headers },
    );

    expect(response.ok()).toBeTruthy();
    const configs = await response.json();
    expect(Array.isArray(configs)).toBeTruthy();
    expect((configs as Array<unknown>).length).toBeGreaterThan(0);
  });

  test("should update visibility config", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.patch(
      `/api/v1/memory/visibility/${testCharacterId}/world_anchor`,
      {
        headers,
        data: {
          visible: true,
          trigger_mode: "always",
        },
      },
    );

    expect(response.ok()).toBeTruthy();
    const config = (await response.json()) as {
      id: string;
      table_name: string;
      visible: boolean;
      trigger_mode: string;
    };
    expect(config.table_name).toBe("world_anchor");
    expect(config.visible).toBe(true);
    expect(config.trigger_mode).toBe("always");

    // Update again with different values to confirm PATCH works
    const response2 = await authenticatedPage.request.patch(
      `/api/v1/memory/visibility/${testCharacterId}/world_anchor`,
      {
        headers,
        data: {
          visible: false,
          trigger_mode: "semantic",
        },
      },
    );

    expect(response2.ok()).toBeTruthy();
    const config2 = (await response2.json()) as {
      visible: boolean;
      trigger_mode: string;
    };
    expect(config2.visible).toBe(false);
    expect(config2.trigger_mode).toBe("semantic");
  });
});

// ----------------------------------------------------------------
// 4.4 Audit Log (API level)
// ----------------------------------------------------------------
test.describe("Audit Log", () => {
  test("should retrieve audit log", async ({
    authenticatedPage,
    authToken,
    testCharacterId,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get(
      `/api/v1/memory/audit-log/${testCharacterId}`,
      { headers },
    );

    expect(response.ok()).toBeTruthy();
    const logs = await response.json();
    expect(Array.isArray(logs)).toBeTruthy();
    // Bootstrap and previous CRUD tests created records, so audit entries should exist
    if ((logs as Array<unknown>).length > 0) {
      const firstLog = (logs as Array<{
        id: string;
        table_name: string;
        record_id: string;
        source: string;
        created_at: string;
      }>)[0];
      expect(firstLog.id).toBeTruthy();
      expect(firstLog.table_name).toBeTruthy();
      expect(firstLog.record_id).toBeTruthy();
      expect(firstLog.source).toBeTruthy();
      expect(firstLog.created_at).toBeTruthy();
    }
  });
});

// ----------------------------------------------------------------
// 4.5 Table Fill Schemes (API level)
// ----------------------------------------------------------------
test.describe("Table Fill Schemes", () => {
  test("should list table fill schemes", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const response = await authenticatedPage.request.get(
      `/api/v1/memory/table-fill/schemes`,
      { headers },
    );

    expect(response.ok()).toBeTruthy();
    const schemes = await response.json();
    expect(Array.isArray(schemes)).toBeTruthy();
  });
});

// ----------------------------------------------------------------
// 4.6 Memory Management Page (UI)
// ----------------------------------------------------------------
test.describe("Memory Management Page", () => {
  test("should navigate to memory management page", async ({
    authenticatedPage,
  }) => {
    await authenticatedPage.goto("/settings/memory");
    await expect(authenticatedPage).toHaveURL(/\/settings\/memory/);

    // Verify page heading (zh-CN: "记忆管理", en: "Memory Management")
    await expect(
      authenticatedPage.getByRole("heading", { name: /记忆管理|Memory Management/i }),
    ).toBeVisible();
  });

  test("should have back button to settings", async ({
    authenticatedPage,
  }) => {
    await authenticatedPage.goto("/settings/memory");
    await expect(authenticatedPage).toHaveURL(/\/settings\/memory/);

    // The back button is a Link to /settings wrapping an icon button
    const backLink = authenticatedPage.locator("a[href='/settings']").first();
    await expect(backLink).toBeVisible();
  });
});
