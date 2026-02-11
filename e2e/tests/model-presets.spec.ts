import { test, expect } from "../fixtures/auth.fixture";

const API_BASE = "/api/v1/model-presets";

test.describe("Model Presets", () => {
  test("should list model presets", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const resp = await authenticatedPage.request.get(API_BASE, { headers });

    expect(resp.ok()).toBeTruthy();
    const presets = (await resp.json()) as Array<{
      id: string;
      name: string;
      provider: string;
    }>;
    expect(Array.isArray(presets)).toBeTruthy();
    // The fixture creates at least one preset
    expect(presets.length).toBeGreaterThanOrEqual(1);
  });

  test("should create a model preset", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const presetName = `E2E Test Preset ${Date.now()}`;

    const resp = await authenticatedPage.request.post(API_BASE, {
      headers,
      data: {
        name: presetName,
        provider: "openai",
        api_key: "sk-test-fake-key-for-e2e",
        model_name: "gpt-4",
      },
    });

    expect(resp.status()).toBe(201);
    const body = (await resp.json()) as {
      id: string;
      name: string;
      provider: string;
      model_name: string;
      key_hint: string;
    };
    expect(body.id).toBeTruthy();
    expect(body.name).toBe(presetName);
    expect(body.provider).toBe("openai");
    expect(body.model_name).toBe("gpt-4");
    // key_hint should mask the API key
    expect(body.key_hint).toBeTruthy();
    expect(body.key_hint).not.toBe("sk-test-fake-key-for-e2e");
  });

  test("should get a single model preset", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a preset
    const createResp = await authenticatedPage.request.post(API_BASE, {
      headers,
      data: {
        name: `E2E Get Preset ${Date.now()}`,
        provider: "openai",
        api_key: "sk-test-get-preset-key",
        model_name: "gpt-4o",
      },
    });
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Get the preset
    const getResp = await authenticatedPage.request.get(
      `${API_BASE}/${created.id}`,
      { headers },
    );
    expect(getResp.ok()).toBeTruthy();
    const preset = (await getResp.json()) as {
      id: string;
      name: string;
      provider: string;
      model_name: string;
    };
    expect(preset.id).toBe(created.id);
    expect(preset.provider).toBe("openai");
    expect(preset.model_name).toBe("gpt-4o");
  });

  test("should update model preset", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a preset to update
    const createResp = await authenticatedPage.request.post(API_BASE, {
      headers,
      data: {
        name: `E2E Update Preset ${Date.now()}`,
        provider: "openai",
        api_key: "sk-test-update-preset-key",
        model_name: "gpt-4",
      },
    });
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as {
      id: string;
      name: string;
    };

    // Update the preset name
    const updatedName = "Updated E2E Preset";
    const patchResp = await authenticatedPage.request.patch(
      `${API_BASE}/${created.id}`,
      {
        headers,
        data: { name: updatedName },
      },
    );
    expect(patchResp.ok()).toBeTruthy();
    const updated = (await patchResp.json()) as {
      id: string;
      name: string;
    };
    expect(updated.name).toBe(updatedName);
  });

  test("should decrypt preset key", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const testApiKey = "sk-test-decrypt-key-12345678";

    // Create a preset with a known key
    const createResp = await authenticatedPage.request.post(API_BASE, {
      headers,
      data: {
        name: `E2E Decrypt Preset ${Date.now()}`,
        provider: "openai",
        api_key: testApiKey,
        model_name: "gpt-4",
      },
    });
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Decrypt the key
    const decryptResp = await authenticatedPage.request.post(
      `${API_BASE}/${created.id}/decrypt`,
      { headers },
    );
    expect(decryptResp.ok()).toBeTruthy();
    const decrypted = (await decryptResp.json()) as {
      id: string;
      api_key: string;
    };
    expect(decrypted.id).toBe(created.id);
    expect(decrypted.api_key).toBe(testApiKey);
  });

  test("should delete model preset", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a preset to delete (not referenced by anything)
    const createResp = await authenticatedPage.request.post(API_BASE, {
      headers,
      data: {
        name: `E2E Delete Preset ${Date.now()}`,
        provider: "openai",
        api_key: "sk-test-delete-preset-key",
        model_name: "gpt-4",
      },
    });
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Delete the preset
    const deleteResp = await authenticatedPage.request.delete(
      `${API_BASE}/${created.id}`,
      { headers },
    );
    expect(deleteResp.status()).toBe(204);

    // Verify it returns 404
    const getResp = await authenticatedPage.request.get(
      `${API_BASE}/${created.id}`,
      { headers },
    );
    expect(getResp.status()).toBe(404);
  });

  test("should fail to delete preset referenced by prompt template", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a preset
    const presetResp = await authenticatedPage.request.post(API_BASE, {
      headers,
      data: {
        name: `E2E Referenced Preset ${Date.now()}`,
        provider: "openai",
        api_key: "sk-test-referenced-preset-key",
        model_name: "gpt-4",
      },
    });
    expect(presetResp.status()).toBe(201);
    const preset = (await presetResp.json()) as { id: string };

    // Create a prompt template that references this preset
    const tplResp = await authenticatedPage.request.post(
      "/api/v1/prompts/templates",
      {
        headers,
        data: {
          name: `E2E Binding Template ${Date.now()}`,
          scope: "chat",
          model_preset_id: preset.id,
        },
      },
    );
    expect(tplResp.status()).toBe(201);

    // Try to delete the preset -- should fail with 409
    const deleteResp = await authenticatedPage.request.delete(
      `${API_BASE}/${preset.id}`,
      { headers },
    );
    expect(deleteResp.status()).toBe(409);

    const errorBody = (await deleteResp.json()) as { detail: string };
    expect(errorBody.detail).toContain("referenced");
  });

  test("should update preset API key", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const originalKey = "sk-test-original-key-abcdef";
    const newKey = "sk-test-new-key-ghijkl-12345";

    // Create a preset
    const createResp = await authenticatedPage.request.post(API_BASE, {
      headers,
      data: {
        name: `E2E Key Update Preset ${Date.now()}`,
        provider: "openai",
        api_key: originalKey,
        model_name: "gpt-4",
      },
    });
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Update the API key
    const patchResp = await authenticatedPage.request.patch(
      `${API_BASE}/${created.id}`,
      {
        headers,
        data: { api_key: newKey },
      },
    );
    expect(patchResp.ok()).toBeTruthy();
    const updated = (await patchResp.json()) as { key_hint: string };
    // key_hint should reflect the new key (first 4 + last 4 chars)
    expect(updated.key_hint).toContain("sk-t");

    // Verify via decrypt that the key was updated
    const decryptResp = await authenticatedPage.request.post(
      `${API_BASE}/${created.id}/decrypt`,
      { headers },
    );
    expect(decryptResp.ok()).toBeTruthy();
    const decrypted = (await decryptResp.json()) as { api_key: string };
    expect(decrypted.api_key).toBe(newKey);
  });
});
