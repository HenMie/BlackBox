import { test, expect } from "../fixtures/auth.fixture";
import { CharacterEditPage } from "../pages/character-edit.page";

// ── 3.1 Character List ──────────────────────────────────────────

test.describe("Character List", () => {
  test("should display contact list with characters", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/", { waitUntil: "domcontentloaded" });

    // The aside element on desktop renders the contact list
    const aside = authenticatedPage.locator("aside");
    await expect(aside).toBeVisible({ timeout: 20_000 });

    // At least one contact item (role="button" with aria-selected) should be present
    const contactItems = aside.locator("[role='button']");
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

    // Click the "New chat" / "+" button in the contact list header
    const newChatButton = authenticatedPage.getByRole("button", { name: /New chat/i }).first();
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
    const headers = {
      Authorization: `Bearer ${authToken}`,
      "Content-Type": "application/json",
    };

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

// ── 3.3 Character Edit Page ─────────────────────────────────────

test.describe("Character Edit Page", () => {
  test("should navigate to character edit page", async ({ authenticatedPage, testCharacterId }) => {
    const editPage = new CharacterEditPage(authenticatedPage);
    await editPage.goto(testCharacterId);

    await expect(authenticatedPage).toHaveURL(new RegExp(`/settings/characters/${testCharacterId}`));
    await expect(editPage.breadcrumb).toBeVisible();
  });

  test("should display character name in edit form", async ({ authenticatedPage, testCharacterId }) => {
    const editPage = new CharacterEditPage(authenticatedPage);
    await editPage.goto(testCharacterId);

    const name = await editPage.getName();
    expect(name).toBeTruthy();
    expect(name).toMatch(/E2E Real Character/i);
  });

  test("should update character name and save", async ({ authenticatedPage, testCharacterId }) => {
    const editPage = new CharacterEditPage(authenticatedPage);
    await editPage.goto(testCharacterId);

    const originalName = await editPage.getName();
    const updatedName = `${originalName} Updated`;

    await editPage.setName(updatedName);
    await editPage.save();
    await editPage.waitForSaveSuccess();

    // Verify the input still shows the updated name after save
    const currentName = await editPage.getName();
    expect(currentName).toBe(updatedName);

    // Restore original name to avoid side effects on other tests
    await editPage.setName(originalName);
    await editPage.save();
    await editPage.waitForSaveSuccess();
  });

  test("should display memory toggle switches", async ({ authenticatedPage, testCharacterId }) => {
    const editPage = new CharacterEditPage(authenticatedPage);
    await editPage.goto(testCharacterId);

    // All 4 memory toggle switches should be visible
    await expect(editPage.memoryRecallToggle).toBeVisible({ timeout: 10_000 });
    await expect(editPage.memoryWriteToggle).toBeVisible({ timeout: 10_000 });
    await expect(editPage.memoryRecallVisibleToggle).toBeVisible({ timeout: 10_000 });
    await expect(editPage.memoryWriteVisibleToggle).toBeVisible({ timeout: 10_000 });

    // Verify switch count on the page is at least 4
    const allSwitches = authenticatedPage.getByRole("switch");
    expect(await allSwitches.count()).toBeGreaterThanOrEqual(4);
  });

  test("should toggle memory settings via API", async ({ authenticatedPage, authToken, testCharacterId }) => {
    const headers = {
      Authorization: `Bearer ${authToken}`,
      "Content-Type": "application/json",
    };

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
    const headers = {
      Authorization: `Bearer ${authToken}`,
      "Content-Type": "application/json",
    };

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
