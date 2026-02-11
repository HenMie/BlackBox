import { test, expect } from "../fixtures/auth.fixture";

const PROMPTS_API = "/api/v1/prompts";
const SCHEMES_API = "/api/v1/prompt-schemes";
const PRESETS_API = "/api/v1/model-presets";

test.describe("Prompt Templates", () => {
  test("should navigate to prompts page", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/prompts");

    await expect(authenticatedPage).toHaveURL(/\/settings\/prompts/);
  });

  test("should display template sidebar", async ({ authenticatedPage }) => {
    await authenticatedPage.goto("/settings/prompts");

    // The page has a master-detail layout with sidebar
    const sidebar = authenticatedPage.locator("aside").or(
      authenticatedPage.locator("[data-sidebar]"),
    ).first();
    await expect(sidebar).toBeVisible();
  });

  test("should create a prompt template via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };
    const templateName = `E2E Test Template ${Date.now()}`;

    const resp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates`,
      {
        headers,
        data: { name: templateName, scope: "chat" },
      },
    );

    expect(resp.status()).toBe(201);
    const body = (await resp.json()) as { id: string; name: string; scope: string };
    expect(body.id).toBeTruthy();
    expect(body.name).toBe(templateName);
    expect(body.scope).toBe("chat");
  });

  test("should list prompt templates via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const resp = await authenticatedPage.request.get(
      `${PROMPTS_API}/templates`,
      { headers },
    );

    expect(resp.ok()).toBeTruthy();
    const templates = (await resp.json()) as Array<{ id: string; name: string }>;
    expect(Array.isArray(templates)).toBeTruthy();
  });

  test("should get template with blocks via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a template first
    const createResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates`,
      {
        headers,
        data: { name: `E2E Detail Template ${Date.now()}`, scope: "chat" },
      },
    );
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Get the template with blocks
    const getResp = await authenticatedPage.request.get(
      `${PROMPTS_API}/templates/${created.id}`,
      { headers },
    );
    expect(getResp.ok()).toBeTruthy();
    const template = (await getResp.json()) as {
      id: string;
      name: string;
      blocks: Array<unknown>;
    };
    expect(template.id).toBe(created.id);
    expect(Array.isArray(template.blocks)).toBeTruthy();
  });

  test("should add a block to template via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a template
    const createResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates`,
      {
        headers,
        data: { name: `E2E Block Template ${Date.now()}`, scope: "chat" },
      },
    );
    expect(createResp.status()).toBe(201);
    const template = (await createResp.json()) as { id: string };

    // Add a block
    const blockResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates/${template.id}/blocks`,
      {
        headers,
        data: {
          role: "system",
          title: "E2E Test Block",
          content: "E2E test block content",
          order_no: 0,
        },
      },
    );
    expect(blockResp.status()).toBe(201);
    const block = (await blockResp.json()) as {
      id: string;
      role: string;
      title: string;
      content: string;
    };
    expect(block.id).toBeTruthy();
    expect(block.role).toBe("system");
    expect(block.title).toBe("E2E Test Block");
    expect(block.content).toBe("E2E test block content");
  });

  test("should list blocks via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a template and add a block
    const tplResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates`,
      {
        headers,
        data: { name: `E2E List Blocks ${Date.now()}`, scope: "chat" },
      },
    );
    expect(tplResp.status()).toBe(201);
    const tpl = (await tplResp.json()) as { id: string };

    await authenticatedPage.request.post(
      `${PROMPTS_API}/templates/${tpl.id}/blocks`,
      {
        headers,
        data: {
          role: "system",
          title: "Block for listing",
          content: "List test content",
          order_no: 0,
        },
      },
    );

    // List blocks
    const listResp = await authenticatedPage.request.get(
      `${PROMPTS_API}/templates/${tpl.id}/blocks`,
      { headers },
    );
    expect(listResp.ok()).toBeTruthy();
    const blocks = (await listResp.json()) as Array<{
      id: string;
      role: string;
    }>;
    expect(Array.isArray(blocks)).toBeTruthy();
    expect(blocks.length).toBeGreaterThanOrEqual(1);
    expect(blocks.some((b) => b.role === "system")).toBeTruthy();
  });

  test("should update block via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create template + block
    const tplResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates`,
      {
        headers,
        data: { name: `E2E Update Block ${Date.now()}`, scope: "chat" },
      },
    );
    expect(tplResp.status()).toBe(201);
    const tpl = (await tplResp.json()) as { id: string };

    const blockResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates/${tpl.id}/blocks`,
      {
        headers,
        data: {
          role: "system",
          title: "Original Title",
          content: "Original content",
          order_no: 0,
        },
      },
    );
    expect(blockResp.status()).toBe(201);
    const block = (await blockResp.json()) as { id: string };

    // Update the block
    const patchResp = await authenticatedPage.request.patch(
      `${PROMPTS_API}/blocks/${block.id}`,
      {
        headers,
        data: { content: "Updated content by E2E" },
      },
    );
    expect(patchResp.ok()).toBeTruthy();
    const updated = (await patchResp.json()) as {
      id: string;
      content: string;
    };
    expect(updated.content).toBe("Updated content by E2E");
  });

  test("should delete block via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create template + block
    const tplResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates`,
      {
        headers,
        data: { name: `E2E Delete Block ${Date.now()}`, scope: "chat" },
      },
    );
    expect(tplResp.status()).toBe(201);
    const tpl = (await tplResp.json()) as { id: string };

    const blockResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates/${tpl.id}/blocks`,
      {
        headers,
        data: {
          role: "system",
          title: "Block to delete",
          content: "Delete me",
          order_no: 0,
        },
      },
    );
    expect(blockResp.status()).toBe(201);
    const block = (await blockResp.json()) as { id: string };

    // Delete the block
    const deleteResp = await authenticatedPage.request.delete(
      `${PROMPTS_API}/blocks/${block.id}`,
      { headers },
    );
    expect(deleteResp.status()).toBe(204);

    // Verify the block is gone
    const listResp = await authenticatedPage.request.get(
      `${PROMPTS_API}/templates/${tpl.id}/blocks`,
      { headers },
    );
    const blocks = (await listResp.json()) as Array<{ id: string }>;
    expect(blocks.every((b) => b.id !== block.id)).toBeTruthy();
  });

  test("should duplicate template via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create template with a block
    const tplResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates`,
      {
        headers,
        data: { name: `E2E Duplicate Source ${Date.now()}`, scope: "chat" },
      },
    );
    expect(tplResp.status()).toBe(201);
    const tpl = (await tplResp.json()) as { id: string; name: string };

    await authenticatedPage.request.post(
      `${PROMPTS_API}/templates/${tpl.id}/blocks`,
      {
        headers,
        data: {
          role: "system",
          title: "Source block",
          content: "Block to be duplicated",
          order_no: 0,
        },
      },
    );

    // Duplicate the template
    const dupResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates/${tpl.id}/duplicate`,
      { headers },
    );
    expect(dupResp.status()).toBe(201);
    const duplicated = (await dupResp.json()) as {
      id: string;
      name: string;
      blocks: Array<{ id: string }>;
    };
    expect(duplicated.id).not.toBe(tpl.id);
    // The duplicated name should contain the original name or "(副本)"
    expect(duplicated.name).toContain("副本");
    expect(duplicated.blocks.length).toBeGreaterThanOrEqual(1);
  });

  test("should delete template via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a template to delete
    const createResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates`,
      {
        headers,
        data: { name: `E2E Delete Template ${Date.now()}`, scope: "chat" },
      },
    );
    expect(createResp.status()).toBe(201);
    const created = (await createResp.json()) as { id: string };

    // Delete the template
    const deleteResp = await authenticatedPage.request.delete(
      `${PROMPTS_API}/templates/${created.id}`,
      { headers },
    );
    expect(deleteResp.status()).toBe(204);

    // Verify it is gone
    const getResp = await authenticatedPage.request.get(
      `${PROMPTS_API}/templates/${created.id}`,
      { headers },
    );
    expect(getResp.status()).toBe(404);
  });

  test("should create prompt scheme via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Get existing model presets (fixture creates one)
    const presetsResp = await authenticatedPage.request.get(PRESETS_API, {
      headers,
    });
    expect(presetsResp.ok()).toBeTruthy();
    const presets = (await presetsResp.json()) as Array<{ id: string }>;
    expect(presets.length).toBeGreaterThanOrEqual(1);
    const presetId = presets[0].id;

    // Create a prompt scheme
    const schemeResp = await authenticatedPage.request.post(SCHEMES_API, {
      headers,
      data: {
        name: `E2E Scheme ${Date.now()}`,
        scope: "chat",
        model_preset_id: presetId,
        temperature: 0.7,
        max_tokens: 1024,
      },
    });
    expect(schemeResp.status()).toBe(201);
    const scheme = (await schemeResp.json()) as {
      id: string;
      name: string;
      scope: string;
    };
    expect(scheme.id).toBeTruthy();
    expect(scheme.scope).toBe("chat");
  });

  test("should list prompt schemes via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    const resp = await authenticatedPage.request.get(SCHEMES_API, {
      headers,
    });
    expect(resp.ok()).toBeTruthy();
    const schemes = (await resp.json()) as Array<{
      id: string;
      name: string;
    }>;
    expect(Array.isArray(schemes)).toBeTruthy();
    // At least the fixture-created scheme should exist
    expect(schemes.length).toBeGreaterThanOrEqual(1);
  });

  test("should render preview via API", async ({
    authenticatedPage,
    authToken,
  }) => {
    const headers = { Authorization: `Bearer ${authToken}` };

    // Create a template with a block that uses a variable
    const tplResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/templates`,
      {
        headers,
        data: { name: `E2E Preview ${Date.now()}`, scope: "chat" },
      },
    );
    expect(tplResp.status()).toBe(201);
    const tpl = (await tplResp.json()) as { id: string };

    await authenticatedPage.request.post(
      `${PROMPTS_API}/templates/${tpl.id}/blocks`,
      {
        headers,
        data: {
          role: "system",
          title: "Preview block",
          content: "Hello {{user.name}}, welcome!",
          order_no: 0,
        },
      },
    );

    // Render preview
    const previewResp = await authenticatedPage.request.post(
      `${PROMPTS_API}/render-preview`,
      {
        headers,
        data: {
          template_id: tpl.id,
          variables: { "user.name": "E2E Tester" },
        },
      },
    );
    expect(previewResp.ok()).toBeTruthy();
    const preview = (await previewResp.json()) as {
      rendered_blocks: Array<{ content: string }>;
      total_chars: number;
      estimated_tokens: number;
    };
    expect(preview.rendered_blocks.length).toBeGreaterThanOrEqual(1);
    expect(preview.total_chars).toBeGreaterThan(0);
    expect(preview.estimated_tokens).toBeGreaterThanOrEqual(0);
  });
});
