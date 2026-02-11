import { test, expect } from "../fixtures/auth.fixture";
import { ChatPage } from "../pages/chat.page";

const API_BASE = "/api/v1/stickers";

test.describe("Stickers", () => {
  test("should open sticker picker in chat", async ({ authenticatedPage }) => {
    const chatPage = new ChatPage(authenticatedPage);
    await chatPage.goto();

    const selected = await chatPage.selectFirstConversation();
    test.skip(!selected, "No conversation available, skipping sticker picker test");

    const stickerBtn = authenticatedPage
      .getByRole("button", { name: /sticker|贴纸|smile/i })
      .first();
    await expect(stickerBtn).toBeVisible();
    await stickerBtn.click();

    await expect(
      authenticatedPage.getByText(/搜索贴纸|search stickers/i),
    ).toBeVisible();
  });

  test("should create a sticker pack via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const packName = `E2E Pack ${Date.now()}`;

    const resp = await authenticatedPage.request.post(`${API_BASE}/packs`, {
      headers,
      data: { name: packName },
    });

    expect(resp.status()).toBe(201);
    const body = (await resp.json()) as { id: string; name: string };
    expect(body.id).toBeTruthy();
    expect(body.name).toBe(packName);
  });

  test("should list sticker packs via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const resp = await authenticatedPage.request.get(`${API_BASE}/packs`, {
      headers,
    });

    expect(resp.ok()).toBeTruthy();
    const packs = (await resp.json()) as Array<{ id: string; name: string }>;
    expect(Array.isArray(packs)).toBeTruthy();
  });

  test("should update sticker pack name via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const originalName = `E2E Pack Update ${Date.now()}`;

    // Create a pack first
    const createResp = await authenticatedPage.request.post(
      `${API_BASE}/packs`,
      {
        headers,
        data: { name: originalName },
      },
    );
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Update the pack name
    const updatedName = `${originalName} - Updated`;
    const patchResp = await authenticatedPage.request.patch(
      `${API_BASE}/packs/${created.id}`,
      {
        headers,
        data: { name: updatedName },
      },
    );
    expect(patchResp.ok()).toBeTruthy();
    const updated = (await patchResp.json()) as { id: string; name: string };
    expect(updated.name).toBe(updatedName);
  });

  test("should delete sticker pack via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a pack to delete
    const createResp = await authenticatedPage.request.post(
      `${API_BASE}/packs`,
      {
        headers,
        data: { name: `E2E Pack Delete ${Date.now()}` },
      },
    );
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Delete the pack
    const deleteResp = await authenticatedPage.request.delete(
      `${API_BASE}/packs/${created.id}`,
      { headers },
    );
    expect(deleteResp.status()).toBe(204);

    // Verify it no longer appears in the list
    const listResp = await authenticatedPage.request.get(
      `${API_BASE}/packs`,
      { headers },
    );
    const packs = (await listResp.json()) as Array<{ id: string }>;
    expect(packs.every((p) => p.id !== created.id)).toBeTruthy();
  });

  test("should get sticker pack with stickers via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a pack
    const createResp = await authenticatedPage.request.post(
      `${API_BASE}/packs`,
      {
        headers,
        data: { name: `E2E Pack Detail ${Date.now()}` },
      },
    );
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Get the pack with stickers
    const getResp = await authenticatedPage.request.get(
      `${API_BASE}/packs/${created.id}`,
      { headers },
    );
    expect(getResp.ok()).toBeTruthy();
    const pack = (await getResp.json()) as {
      id: string;
      name: string;
      stickers: Array<unknown>;
    };
    expect(pack.id).toBe(created.id);
    expect(Array.isArray(pack.stickers)).toBeTruthy();
  });

  test("should search stickers via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const resp = await authenticatedPage.request.get(
      `${API_BASE}/search?q=test`,
      { headers },
    );

    expect(resp.ok()).toBeTruthy();
    const results = (await resp.json()) as Array<{ id: string }>;
    expect(Array.isArray(results)).toBeTruthy();
  });

  test("should navigate to sticker management page", async ({
    authenticatedPage,
  }) => {
    await authenticatedPage.goto("/settings/stickers");

    await expect(authenticatedPage).toHaveURL(/\/settings\/stickers/);

    // Verify back button exists to navigate to /settings
    const backBtn = authenticatedPage
      .getByRole("link", { name: /back|返回/i })
      .or(authenticatedPage.locator("a[href='/settings']"))
      .first();
    await expect(backBtn).toBeVisible();
  });

  test("should match sticker keyword via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const resp = await authenticatedPage.request.get(
      `${API_BASE}/match?keyword=test`,
      { headers },
    );

    expect(resp.ok()).toBeTruthy();
    // Response is either a sticker object or null
    const body = await resp.json();
    expect(body === null || typeof body === "object").toBeTruthy();
  });
});
