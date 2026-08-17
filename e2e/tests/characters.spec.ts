import { test, expect } from "../fixtures/auth.fixture";
import type { Page } from "@playwright/test";

// ── 3.1 Character List ──────────────────────────────────────────

test.describe("Character List", () => {
  test("should display contact list with characters", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/", { waitUntil: "domcontentloaded" });

    // The aside element on desktop renders the contact list
    const aside = authenticatedPage.locator("aside");
    await expect(aside).toBeVisible({ timeout: 20_000 });

    // At least one character row should be present in the contact list.
    const contactItems = aside.locator("button[data-testid^='character-row-']");
    await expect(contactItems.first()).toBeVisible({ timeout: 20_000 });
    expect(await contactItems.count()).toBeGreaterThanOrEqual(1);
  });

  test("should show character name in contact list", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/", { waitUntil: "domcontentloaded" });

    const aside = authenticatedPage.locator("aside");
    await expect(aside).toBeVisible({ timeout: 20_000 });

    // The bootstrap creates a character with name matching "E2E Real Character"
    const characterName = aside.getByText(/E2E Real Character/i).first();
    await expect(characterName).toBeVisible({ timeout: 20_000 });
  });
});

// ── 3.2 Character Creation ──────────────────────────────────────

test.describe("Character Creation", () => {
  test("should create a new character via dialog", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/", { waitUntil: "domcontentloaded" });

    const newChatButton = authenticatedPage
      .getByRole("button", { name: /新对话|New chat/i })
      .first();
    await expect(newChatButton).toBeVisible({ timeout: 20_000 });
    await newChatButton.click();

    // Fill in the character name via the dialog's #char-name input
    const charNameInput = authenticatedPage.locator("#char-name");
    await expect(charNameInput).toBeVisible({ timeout: 10_000 });
    const uniqueName = `E2E Dialog Char ${Date.now()}`;
    await charNameInput.fill(uniqueName);

    // Click the create button in the dialog
    const createBtn = authenticatedPage.getByRole("button", { name: /^(创建|Create)$/i }).first();
    await expect(createBtn).toBeEnabled({ timeout: 5_000 });
    await createBtn.click();

    // Verify success message appears in dialog
    const successMsg = authenticatedPage.getByText(/角色创建成功|Character created successfully/i).first();
    await expect(successMsg).toBeVisible({ timeout: 15_000 });
  });

  test("should create character via API", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const uniqueName = `E2E API Char ${Date.now()}`;

    const response = await authenticatedPage.request.post("/api/v1/characters", {
      headers,
      data: {
        name: uniqueName,
        persona: "Test character created via API",
      },
    });

    expect(response.status()).toBe(201);

    const body = (await response.json()) as { id: string; name: string };
    expect(body.id).toBeTruthy();
    expect(body.name).toBe(uniqueName);
  });
});

// ── 3.3 Character Settings Side Panel ───────────────────────────

test.describe("Character Settings Side Panel", () => {
  async function openCharacterSettingsPanel(authenticatedPage: Page, characterId?: string) {
    await authenticatedPage.goto("/", { waitUntil: "domcontentloaded" });
    const characterRow = characterId
      ? authenticatedPage.locator(`aside button[data-testid='character-row-${characterId}']`)
      : authenticatedPage
          .locator("aside button[data-testid^='character-row-']")
          .filter({ hasText: /E2E Real Character/i })
          .first();
    await expect(characterRow).toBeVisible({ timeout: 20_000 });
    const testId = await characterRow.getAttribute("data-testid");
    const resolvedCharacterId = testId?.replace(/^character-row-/, "");
    expect(resolvedCharacterId).toBeTruthy();
    const characterSection = characterRow.locator("xpath=ancestor::section[1]");
    const editButton = characterSection.getByLabel(/编辑角色|Edit character/i);
    await editButton.click({ force: true });
    const panel = authenticatedPage.getByRole("region", {
      name: /角色设置|Character Settings/i,
    });
    await expect(panel).toBeVisible({ timeout: 20_000 });
    return { panel, characterId: resolvedCharacterId! };
  }

  test("should open settings side panel from character row edit button", async ({ authenticatedPage }) => {
    const { panel } = await openCharacterSettingsPanel(authenticatedPage);
    await expect(panel.getByText(/角色设置|Character Settings/i)).toBeVisible();
  });

  test("should display character name in side panel", async ({ authenticatedPage }) => {
    const { panel } = await openCharacterSettingsPanel(authenticatedPage);
    const nameInput = panel.locator("input[maxlength='100']").first();
    await expect(nameInput).toBeVisible({ timeout: 10_000 });
    const name = await nameInput.inputValue();
    expect(name).toMatch(/E2E Real Character/i);
  });

  test("should update character name with auto-save in side panel", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const originalName = `E2E Autosave Character ${Date.now()}`;

    const createResp = await authenticatedPage.request.post("/api/v1/characters", {
      headers,
      data: {
        name: originalName,
        persona: "Disposable character for auto-save isolation",
      },
    });
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };
    const characterId = created.id;
    expect(characterId).toBeTruthy();

    try {
      const { panel } = await openCharacterSettingsPanel(authenticatedPage, characterId);
      const nameInput = panel.locator("input[maxlength='100']").first();

      await expect(nameInput).toHaveValue(originalName);
      const updatedName = `${originalName} Updated`;

      const waitForName = async (expectedName: string) => {
        await expect
          .poll(
            async () => {
              const response = await authenticatedPage.request.get(
                `/api/v1/characters/${characterId}`,
                { headers },
              );
              if (!response.ok()) return null;
              const body = (await response.json()) as { name: string };
              return body.name;
            },
            { timeout: 10_000 },
          )
          .toBe(expectedName);
      };

      const waitForPatch = (expectedName: string) =>
        authenticatedPage.waitForResponse(async (response) => {
          if (
            response.request().method() !== "PATCH" ||
            !response.url().includes(`/api/v1/characters/${characterId}`)
          ) {
            return false;
          }
          if (!response.ok()) {
            return true;
          }
          const body = (await response.json()) as { name?: string };
          return body.name === expectedName;
        });

      const updatePatch = waitForPatch(updatedName);
      await nameInput.clear();
      await nameInput.fill(updatedName);
      expect((await updatePatch).ok()).toBeTruthy();
      await expect(nameInput).toHaveValue(updatedName);
      await waitForName(updatedName);

      const restorePatch = waitForPatch(originalName);
      await nameInput.clear();
      await nameInput.fill(originalName);
      expect((await restorePatch).ok()).toBeTruthy();
      await waitForName(originalName);
    } finally {
      await authenticatedPage.request.delete(`/api/v1/characters/${characterId}`, {
        headers,
      });
    }
  });

  test("should display memory toggle switches in side panel", async ({ authenticatedPage }) => {
    const { panel } = await openCharacterSettingsPanel(authenticatedPage);
    const switches = panel.getByRole("switch");
    await expect(switches.first()).toBeVisible({ timeout: 10_000 });
    expect(await switches.count()).toBeGreaterThanOrEqual(4);
  });

  test("should toggle memory settings via API", async ({ authenticatedPage, authToken, testCharacterId }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // First, get current state
    const getResp = await authenticatedPage.request.get(`/api/v1/characters/${testCharacterId}`, {
      headers,
    });
    expect(getResp.ok()).toBeTruthy();
    const character = (await getResp.json()) as {
      memory_recall_enabled: boolean;
      memory_write_enabled: boolean;
      memory_recall_visible_in_chat: boolean;
      memory_write_visible_in_chat: boolean;
    };

    // Toggle memory_recall_enabled to opposite
    const newRecallEnabled = !character.memory_recall_enabled;

    const patchResp = await authenticatedPage.request.patch(
      `/api/v1/characters/${testCharacterId}/memory-toggles`,
      {
        headers,
        data: {
          memory_recall_enabled: newRecallEnabled,
          memory_write_enabled: character.memory_write_enabled,
          memory_recall_visible_in_chat: character.memory_recall_visible_in_chat,
          memory_write_visible_in_chat: character.memory_write_visible_in_chat,
        },
      },
    );
    expect(patchResp.ok()).toBeTruthy();

    const updated = (await patchResp.json()) as { memory_recall_enabled: boolean };
    expect(updated.memory_recall_enabled).toBe(newRecallEnabled);

    // Restore original state
    await authenticatedPage.request.patch(
      `/api/v1/characters/${testCharacterId}/memory-toggles`,
      {
        headers,
        data: {
          memory_recall_enabled: character.memory_recall_enabled,
          memory_write_enabled: character.memory_write_enabled,
          memory_recall_visible_in_chat: character.memory_recall_visible_in_chat,
          memory_write_visible_in_chat: character.memory_write_visible_in_chat,
        },
      },
    );
  });
});

// ── 3.4 Character Deletion (API) ────────────────────────────────

test.describe("Character Deletion (API)", () => {
  test("should delete a character via API", async ({ authenticatedPage, authToken }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Step 1: Create a disposable character
    const createResp = await authenticatedPage.request.post("/api/v1/characters", {
      headers,
      data: {
        name: `E2E Disposable ${Date.now()}`,
        persona: "Character to be deleted",
      },
    });
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };
    const charId = created.id;
    expect(charId).toBeTruthy();

    // Step 2: Delete the character
    const deleteResp = await authenticatedPage.request.delete(`/api/v1/characters/${charId}`, {
      headers,
    });
    expect(deleteResp.status()).toBe(204);

    // Step 3: Verify the character no longer exists (expect 404)
    const getResp = await authenticatedPage.request.get(`/api/v1/characters/${charId}`, {
      headers,
    });
    expect(getResp.status()).toBe(404);
  });
});
