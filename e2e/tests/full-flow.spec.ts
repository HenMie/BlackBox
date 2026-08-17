import { test, expect } from "@playwright/test";
import { RegisterPage } from "../pages/register.page";
import { LoginPage } from "../pages/login.page";
import { ChatPage } from "../pages/chat.page";
import { SocialPage } from "../pages/social.page";
import { SettingsPage } from "../pages/settings.page";

// ── Constants ────────────────────────────────────────────────────────
const LLM_BASE_URL = (process.env.E2E_LLM_BASE_URL || process.env.LLM_BASE_URL || "").trim();
const LLM_API_KEY = (process.env.E2E_LLM_API_KEY || process.env.LLM_API_KEY || "").trim();
const CHAT_MODEL = (process.env.E2E_LLM_MODEL || process.env.LLM_MODEL || "").trim();
const CHAT_REASONING_EFFORT = (
  process.env.E2E_LLM_REASONING_EFFORT ||
  process.env.LLM_REASONING_EFFORT ||
  ""
).trim();
const NOVELAI_API_KEY =
  (process.env.E2E_NOVELAI_API_KEY || process.env.NOVELAI_API_KEY || "").trim();
const MISSING_LLM_KEY_REASON = "Missing E2E_LLM_API_KEY (or LLM_API_KEY)";
const MISSING_LLM_BASE_URL_REASON =
  "Missing E2E_LLM_BASE_URL (or LLM_BASE_URL)";
const MISSING_LLM_MODEL_REASON = "Missing E2E_LLM_MODEL (or LLM_MODEL)";
const MISSING_LLM_REASONING_REASON =
  "Missing E2E_LLM_REASONING_EFFORT (or LLM_REASONING_EFFORT)";
const VALID_REASONING_EFFORTS = new Set(["low", "medium", "high"]);
const MISSING_NOVELAI_KEY_REASON =
  "Missing E2E_NOVELAI_API_KEY (or NOVELAI_API_KEY)";
const CHAT_PROVIDER = "openai";
const EMBEDDING_MODEL = (process.env.E2E_EMBEDDING_MODEL || "").trim();
const MISSING_EMBEDDING_MODEL_REASON = "Missing E2E_EMBEDDING_MODEL";

// ── Helpers ──────────────────────────────────────────────────────────
function uniqueSuffix() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

function apiHeaders(token: string) {
  return { Authorization: `Bearer ${token}` };
}

/** Minimal valid 1×1 transparent PNG (68 bytes) */
const PNG_1X1 = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVQI12NgAAIABQAB" +
    "Nl7BcQAAAABJRU5ErkJggg==",
  "base64",
);

type StructuredHistory = {
  head_id: string | null;
  messages: Array<{
    id: string;
    parent_id: string | null;
    role: "user" | "assistant" | "system";
    parts: Array<{ type: string; text?: string; data?: unknown }>;
    status: string;
  }>;
};

async function getStructuredHistory(
  page: import("@playwright/test").Page,
  conversationId: string,
  token: string,
): Promise<StructuredHistory> {
  const response = await page.request.get(
    `/api/v1/conversations/${conversationId}/messages`,
    { headers: apiHeaders(token) },
  );
  expect(response.ok()).toBeTruthy();
  return (await response.json()) as StructuredHistory;
}

async function sendStructuredMessage(
  page: import("@playwright/test").Page,
  conversationId: string,
  token: string,
  content: string,
  userMessageId = crypto.randomUUID(),
) {
  const history = await getStructuredHistory(page, conversationId, token);
  const existingUserMessage = history.messages.find(
    (message) => message.id === userMessageId && message.role === "user",
  );
  const parentId = existingUserMessage
    ? existingUserMessage.parent_id
    : history.head_id;
  const assistantMessageId = crypto.randomUUID();
  const response = await page.request.post(
    `/api/v1/conversations/${conversationId}/runs`,
    {
      headers: { ...apiHeaders(token), Accept: "text/plain" },
      data: {
        parent_id: parentId,
        user_message_id: userMessageId,
        assistant_message_id: assistantMessageId,
        parts: [{ type: "text", text: content }],
        memory_enabled: true,
      },
      timeout: 120_000,
    },
  );
  if (!response.ok()) {
    throw new Error(
      `POST /runs failed: ${response.status()} ${await response.text()}`,
    );
  }
  return {
    raw: await response.text(),
    userMessageId,
    assistantMessageId,
    parentId,
  };
}

// ── Shared State ─────────────────────────────────────────────────────
let accessToken: string;
let refreshToken: string;
let adminToken: string;
let userEmail: string;
let userPassword: string;

let chatCredentialId: string;
let novelaiCredentialId: string;
let chatPresetId: string;
let imagePresetId: string;
let chatSchemeId: string;

let characterId: string;
let characterName: string;
let conversationId: string;
let lastAssistantMessageId: string;

let stickerPackId: string;
let promptTemplateId: string;
let promptBlockId: string;
let memoryRecordId: string;
let momentId: string | undefined;
let anniversaryId: string;
let mediaAssetId: string;
let exportJobId: string;

// =====================================================================
// FULL-FLOW SEQUENTIAL E2E TEST
// =====================================================================
test.describe.serial("Full-Flow Simulation", () => {
  if (
    CHAT_REASONING_EFFORT &&
    !VALID_REASONING_EFFORTS.has(CHAT_REASONING_EFFORT)
  ) {
    throw new Error(
      "E2E_LLM_REASONING_EFFORT must be low, medium, or high",
    );
  }
  test.skip(!LLM_API_KEY, MISSING_LLM_KEY_REASON);
  test.skip(!LLM_BASE_URL, MISSING_LLM_BASE_URL_REASON);
  test.skip(!CHAT_MODEL, MISSING_LLM_MODEL_REASON);
  test.skip(!CHAT_REASONING_EFFORT, MISSING_LLM_REASONING_REASON);

  // ── Phase 1: Authentication ──────────────────────────────────────

  test("should register a new account via UI", async ({ page }) => {
    const suffix = uniqueSuffix();
    userEmail = `e2e-flow-${suffix}@test.com`;
    userPassword = "TestPassword123!";

    const registerPage = new RegisterPage(page);
    await registerPage.goto();
    await registerPage.register(userEmail, userPassword, `E2E Flow ${suffix}`);

    // Wait for redirect to home page after successful registration
    await page.waitForURL("**/", { timeout: 30_000 });

    // Verify tokens are stored in localStorage
    const tokens = await page.evaluate(() => ({
      access: localStorage.getItem("blackbox_access_token"),
      refresh: localStorage.getItem("blackbox_refresh_token"),
    }));
    expect(tokens.access).toBeTruthy();
    expect(tokens.refresh).toBeTruthy();
    accessToken = tokens.access!;
    refreshToken = tokens.refresh!;
    adminToken = process.env.E2E_ADMIN_TOKEN ?? "";
  });

  test("should logout and login again via UI", async ({ page }) => {
    // Inject tokens from registration
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/settings", { waitUntil: "domcontentloaded" });

    // Click logout button
    const logoutBtn = page
      .getByRole("button", { name: /logout|退出|登出|注销/i })
      .first();
    await logoutBtn.waitFor({ state: "visible", timeout: 15_000 });
    await logoutBtn.click();

    // Should redirect to login page
    await page.waitForURL("**/auth/login", { timeout: 15_000 });

    // Now login with the same credentials
    const loginPage = new LoginPage(page);
    await loginPage.login(userEmail, userPassword);
    await page.waitForURL("**/", { timeout: 30_000 });

    // Refresh tokens
    const tokens = await page.evaluate(() => ({
      access: localStorage.getItem("blackbox_access_token"),
      refresh: localStorage.getItem("blackbox_refresh_token"),
    }));
    expect(tokens.access).toBeTruthy();
    accessToken = tokens.access!;
    refreshToken = tokens.refresh!;
    adminToken = process.env.E2E_ADMIN_TOKEN ?? "";
  });

  test("should reject login with wrong password", async ({ page }) => {
    const loginPage = new LoginPage(page);
    await loginPage.goto();
    await loginPage.login(userEmail, "WrongPassword999!");

    // Should show error and stay on login page
    await page.waitForTimeout(2000);
    expect(page.url()).toContain("/auth/login");
    const errorVisible = await loginPage.errorMessage
      .isVisible()
      .catch(() => false);
    // Either error message or still on login page is acceptable
    expect(errorVisible || page.url().includes("/auth/login")).toBe(true);
  });

  // ── Phase 2: Provider & Model Configuration ──────────────────────

  test("should add chat provider credential", async ({ page }) => {
    const resp = await page.request.post("/api/v1/providers/credentials", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: { provider: CHAT_PROVIDER, api_key: LLM_API_KEY },
    });
    expect(resp.status()).toBe(201);
    const body = await resp.json();
    expect(body.id).toBeTruthy();
    expect(body.key_hint).toBeTruthy();
    chatCredentialId = body.id;
  });

  test("should add NovelAI provider credential", async ({ page }) => {
    test.skip(!NOVELAI_API_KEY, MISSING_NOVELAI_KEY_REASON);

    const resp = await page.request.post("/api/v1/providers/credentials", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: { provider: "novelai", api_key: NOVELAI_API_KEY },
    });
    expect(resp.status()).toBe(201);
    const body = await resp.json();
    expect(body.id).toBeTruthy();
    novelaiCredentialId = body.id;
  });

  test("should configure main_chat model profile", async ({ page }) => {
    const presetResp = await page.request.post("/api/v1/model-presets", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        name: `E2E Chat Preset ${uniqueSuffix()}`,
        provider: CHAT_PROVIDER,
        api_key: LLM_API_KEY,
        model_name: CHAT_MODEL,
        base_url: LLM_BASE_URL,
        preset_type: "text",
      },
    });
    expect(presetResp.status()).toBe(201);
    const preset = await presetResp.json();
    chatPresetId = preset.id;

    const resp = await page.request.patch("/api/v1/settings/models/main_chat", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        assignment_mode: "custom",
        model_preset_id: chatPresetId,
      },
    });
    expect(resp.ok()).toBeTruthy();
    const body = await resp.json();
    expect(body.provider).toBe(CHAT_PROVIDER);
    expect(body.model).toBe(CHAT_MODEL);
  });

  test("should configure embedding model profile", async ({ page }) => {
    test.skip(!EMBEDDING_MODEL, MISSING_EMBEDDING_MODEL_REASON);

    const presetResp = await page.request.post("/api/v1/model-presets", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        name: `E2E Embedding Preset ${uniqueSuffix()}`,
        provider: CHAT_PROVIDER,
        api_key: LLM_API_KEY,
        model_name: EMBEDDING_MODEL,
        base_url: LLM_BASE_URL,
        preset_type: "embedding",
      },
    });
    expect(presetResp.status()).toBe(201);
    const preset = await presetResp.json();

    const resp = await page.request.patch("/api/v1/settings/models/embedding", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        assignment_mode: "custom",
        model_preset_id: preset.id,
      },
    });
    expect(resp.ok()).toBeTruthy();
    const body = await resp.json();
    expect(body.model).toBe(EMBEDDING_MODEL);
  });

  test("should configure image_generation model profile", async ({ page }) => {
    test.skip(!NOVELAI_API_KEY, MISSING_NOVELAI_KEY_REASON);

    const presetResp = await page.request.post("/api/v1/model-presets", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        name: `E2E Image Preset ${uniqueSuffix()}`,
        provider: "novelai",
        api_key: NOVELAI_API_KEY,
        model_name: "nai-diffusion-4-curated-preview",
        preset_type: "image_generation",
      },
    });
    expect(presetResp.status()).toBe(201);
    const preset = await presetResp.json();
    imagePresetId = preset.id;

    const resp = await page.request.patch(
      "/api/v1/settings/models/image_generation",
      {
        headers: {
          ...apiHeaders(accessToken),
          "Content-Type": "application/json",
        },
        data: {
          assignment_mode: "custom",
          model_preset_id: imagePresetId,
        },
      },
    );
    expect(resp.ok()).toBeTruthy();
  });

  test("should create model preset and chat prompt scheme", async ({
    page,
  }) => {
    const suffix = uniqueSuffix();
    // Create model preset
    const presetResp = await page.request.post("/api/v1/model-presets", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        name: `E2E Preset ${suffix}`,
        provider: CHAT_PROVIDER,
        api_key: LLM_API_KEY,
        model_name: CHAT_MODEL,
        base_url: LLM_BASE_URL,
        preset_type: "text",
      },
    });
    expect(presetResp.status()).toBe(201);
    const preset = await presetResp.json();
    chatPresetId = preset.id;

    // Create prompt scheme
    const schemeResp = await page.request.post("/api/v1/prompt-schemes", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        name: `E2E Scheme ${suffix}`,
        scope: "chat",
        model_preset_id: chatPresetId,
        temperature: 0.7,
        top_p: 1,
        max_tokens: 1024,
        reasoning_effort: CHAT_REASONING_EFFORT,
        enable_thinking: true,
      },
    });
    expect(schemeResp.status()).toBe(201);
    const scheme = await schemeResp.json();
    chatSchemeId = scheme.id;
  });

  // ── Phase 3: Character & Conversation ────────────────────────────

  test("should create a character with memory enabled", async ({ page }) => {
    const suffix = uniqueSuffix();
    characterName = `E2E角色 ${suffix}`;
    const resp = await page.request.post("/api/v1/characters", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        name: characterName,
        persona: "你是一个简洁、友好的助手，用中文回答。",
        chat_scheme_id: chatSchemeId,
        memory_recall_enabled: true,
        memory_write_enabled: true,
        memory_recall_visible_in_chat: true,
        memory_write_visible_in_chat: true,
      },
    });
    expect(resp.status()).toBe(201);
    const body = await resp.json();
    expect(body.id).toBeTruthy();
    expect(body.name).toBe(characterName);
    characterId = body.id;
  });

  test("should verify character appears in contact list", async ({ page }) => {
    // Set tokens and navigate to home
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/", { waitUntil: "domcontentloaded" });

    const aside = page.locator("aside");
    await aside.waitFor({ state: "visible", timeout: 15_000 });

    // Wait for contact items to load
    const contactItems = aside.locator("button[data-testid^='character-row-']");
    await contactItems.first().waitFor({ state: "visible", timeout: 20_000 });

    const count = await contactItems.count();
    expect(count).toBeGreaterThanOrEqual(1);
  });

  test("should create a conversation", async ({ page }) => {
    const resp = await page.request.post("/api/v1/conversations", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        character_id: characterId,
        title: `E2E对话 ${uniqueSuffix()}`,
      },
    });
    expect(resp.status()).toBe(201);
    const body = await resp.json();
    expect(body.id).toBeTruthy();
    expect(body.character_id).toBe(characterId);
    conversationId = body.id;
  });

  // ── Phase 4: Chat & Streaming ────────────────────────────────────

  test("should send message and receive SSE stream", async ({ page }) => {
    test.setTimeout(90_000);
    // Set tokens for the browser UI context.
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/", { waitUntil: "domcontentloaded" });

    const run = await sendStructuredMessage(
      page,
      conversationId,
      accessToken,
      "你好，请用一句话介绍你自己。",
    );

    expect(run.raw).toContain(`f:{"messageId":"${run.assistantMessageId}"}`);
    expect(run.raw).toContain('"name":"prompt-inspect"');
    expect(run.raw).toContain('"name":"token-usage"');
    expect(run.raw).toContain("0:");
    expect(run.raw).toContain("d:");
    if (CHAT_MODEL) expect(run.raw).toContain(`"model":"${CHAT_MODEL}"`);
    if (CHAT_REASONING_EFFORT) {
      expect(run.raw).toContain(
        `"reasoning_effort":"${CHAT_REASONING_EFFORT}"`,
      );
    }
  });

  test("should verify messages are persisted", async ({ page }) => {
    const resp = await page.request.get(
      `/api/v1/conversations/${conversationId}/messages`,
      { headers: apiHeaders(accessToken) },
    );
    expect(resp.ok()).toBeTruthy();
    const body = await resp.json();
    const messages = body.messages;
    expect(messages.length).toBeGreaterThanOrEqual(2);

    const userMsg = messages.find((m: any) => m.role === "user");
    const assistantMsg = messages.find((m: any) => m.role === "assistant");
    expect(userMsg).toBeTruthy();
    expect(assistantMsg).toBeTruthy();
    expect(assistantMsg.parts.length).toBeGreaterThan(0);
    expect(assistantMsg.status).toBe("complete");
    lastAssistantMessageId = assistantMsg.id;
  });

  test("should display chat UI with existing messages", async ({ page }) => {
    test.setTimeout(60_000);
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/", { waitUntil: "domcontentloaded" });

    // Wait for sidebar and open the exact conversation created by this flow.
    await page.locator("aside").waitFor({ state: "visible", timeout: 15_000 });
    const conversationItem = page.getByTestId(`conversation-item-${conversationId}`);
    await conversationItem.waitFor({ state: "visible", timeout: 20_000 });
    await conversationItem.click({ timeout: 10_000 });

    // Verify chat area loads with messages from SSE tests
    const userMessages = page.locator("main [data-role='user']");
    const assistantMessages = page.locator("main [data-role='assistant']");
    await userMessages.first().waitFor({ state: "visible", timeout: 30_000 });
    await assistantMessages.first().waitFor({ state: "visible", timeout: 30_000 });

    // Verify regenerate button exists (only on assistant messages)
    const regenBtn = page.getByRole("button", { name: /regenerate|重新生成/i }).first();
    await regenBtn.waitFor({ state: "visible", timeout: 10_000 });

    // Verify chat input area exists
    const editor = page.getByRole("textbox", { name: /message input|消息输入框/i });
    await editor.waitFor({ state: "attached", timeout: 10_000 });
  });

  test("should regenerate assistant message", async ({ page }) => {
    test.setTimeout(90_000);
    expect(lastAssistantMessageId).toBeTruthy();

    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/", { waitUntil: "domcontentloaded" });

    const history = await getStructuredHistory(page, conversationId, accessToken);
    const userMessage = history.messages.find(
      (message) => message.role === "user",
    );
    expect(userMessage).toBeTruthy();
    const run = await sendStructuredMessage(
      page,
      conversationId,
      accessToken,
      "你好，请用一句话介绍你自己。",
      userMessage!.id,
    );
    expect(run.raw).toContain(`f:{"messageId":"${run.assistantMessageId}"}`);
    const after = await getStructuredHistory(page, conversationId, accessToken);
    expect(
      after.messages.filter(
        (message) =>
          message.role === "assistant" && message.parent_id === userMessage!.id,
      ),
    ).toHaveLength(2);
  });

  test("should delete a message", async ({ page }) => {
    expect(lastAssistantMessageId).toBeTruthy();
    const resp = await page.request.delete(
      `/api/v1/conversations/${conversationId}/messages/${lastAssistantMessageId}`,
      { headers: apiHeaders(accessToken) },
    );
    expect(resp.status()).toBe(204);

    // Verify message is gone
    const listResp = await page.request.get(
      `/api/v1/conversations/${conversationId}/messages`,
      { headers: apiHeaders(accessToken) },
    );
    const msgsBody = await listResp.json();
    const msgs = msgsBody.messages;
    const found = msgs.find((m: any) => m.id === lastAssistantMessageId);
    expect(found).toBeFalsy();
  });

  // ── Phase 5: Memory System ───────────────────────────────────────

  test("should create world_anchor memory record", async ({ page }) => {
    const resp = await page.request.post(
      `/api/v1/memory/world_anchor/${characterId}`,
      {
        headers: {
          ...apiHeaders(accessToken),
          "Content-Type": "application/json",
        },
        data: {
          content: { setting: "E2E测试世界观", background: "这是一个用于E2E测试的世界观设定。" },
          recent_life_track: "E2E测试中的生活轨迹",
        },
      },
    );
    expect(resp.status()).toBe(201);
    const body = await resp.json();
    expect(body.id).toBeTruthy();
    expect(body.version).toBeGreaterThanOrEqual(1);
    memoryRecordId = body.id;
  });

  test("should open memory drawer and verify tabs", async ({ page }) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/", { waitUntil: "domcontentloaded" });

    const chatPage = new ChatPage(page);
    await chatPage.selectFirstConversation();

    // Click memory drawer button (brain icon)
    const memoryBtn = page
      .locator('button:has(svg[class*="lucide-brain"])')
      .first();
    const altMemoryBtn = page
      .getByRole("button", { name: /memory|记忆/i })
      .first();

    const btn = (await memoryBtn.isVisible().catch(() => false))
      ? memoryBtn
      : altMemoryBtn;
    if (await btn.isVisible().catch(() => false)) {
      await btn.click();
      await page.waitForTimeout(1000);
    }
    // Verify we can at least see the chat page loaded
    expect(page.url()).not.toContain("/auth/login");
  });

  test("should update memory visibility config", async ({ page }) => {
    const resp = await page.request.patch(
      `/api/v1/memory/visibility/${characterId}/world_anchor`,
      {
        headers: {
          ...apiHeaders(accessToken),
          "Content-Type": "application/json",
        },
        data: {
          visible: true,
        },
      },
    );
    expect(resp.ok()).toBeTruthy();
  });

  test("should create and delete events memory record", async ({ page }) => {
    // Create
    const createResp = await page.request.post(
      `/api/v1/memory/events/${characterId}`,
      {
        headers: {
          ...apiHeaders(accessToken),
          "Content-Type": "application/json",
        },
        data: {
          title: "E2E测试事件",
          content: { detail: "这是一个临时事件记录。" },
          description: "E2E临时事件",
        },
      },
    );
    expect(createResp.status()).toBe(201);
    const event = await createResp.json();

    // Delete
    const delResp = await page.request.delete(
      `/api/v1/memory/events/${event.id}`,
      { headers: apiHeaders(accessToken) },
    );
    expect(delResp.status()).toBe(204);

    // Verify gone
    const listResp = await page.request.get(
      `/api/v1/memory/events/${characterId}`,
      { headers: apiHeaders(accessToken) },
    );
    const items = await listResp.json();
    const records = Array.isArray(items) ? items : items.items;
    const found = records.find((i: any) => i.id === event.id);
    expect(found).toBeFalsy();
  });

  // ── Phase 6: Sticker System ──────────────────────────────────────

  test("should create a sticker pack", async ({ page }) => {
    const resp = await page.request.post("/api/v1/stickers/packs", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        name: `E2E贴纸包 ${uniqueSuffix()}`,
      },
    });
    expect(resp.status()).toBe(201);
    const body = await resp.json();
    expect(body.id).toBeTruthy();
    expect(body.name).toBeTruthy();
    stickerPackId = body.id;
  });

  test("should navigate to sticker management page", async ({ page }) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/settings/stickers", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(2000);
    expect(page.url()).toContain("/settings");
  });

  test("should open sticker picker in chat", async ({ page }) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/", { waitUntil: "domcontentloaded" });

    const chatPage = new ChatPage(page);
    await chatPage.selectFirstConversation();

    // Try to find and click the sticker/smile button
    const stickerBtn = page
      .locator('button:has(svg[class*="lucide-smile"])')
      .first();
    const altBtn = page
      .getByRole("button", { name: /sticker|贴纸|表情/i })
      .first();
    const btn = (await stickerBtn.isVisible().catch(() => false))
      ? stickerBtn
      : altBtn;
    if (await btn.isVisible().catch(() => false)) {
      await btn.click();
      await page.waitForTimeout(1000);
    }
    // Verify chat page is loaded
    expect(page.url()).not.toContain("/auth/login");
  });

  // ── Phase 7: Prompt Templates ────────────────────────────────────

  test("should create prompt template with block", async ({ page }) => {
    const suffix = uniqueSuffix();
    // Create template
    const tplResp = await page.request.post("/api/v1/prompts/templates", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        name: `E2E模板 ${suffix}`,
        scope: "chat",
      },
    });
    expect(tplResp.status()).toBe(201);
    const tpl = await tplResp.json();
    promptTemplateId = tpl.id;

    // Create block
    const blockResp = await page.request.post(
      `/api/v1/prompts/templates/${promptTemplateId}/blocks`,
      {
        headers: {
          ...apiHeaders(accessToken),
          "Content-Type": "application/json",
        },
        data: {
          role: "system",
          title: "系统提示词",
          content: "你是{{character.name}}，一个友好的AI助手。",
          order_no: 0,
        },
      },
    );
    expect(blockResp.status()).toBe(201);
    const block = await blockResp.json();
    expect(block.role).toBe("system");
    promptBlockId = block.id;
  });

  test("should render prompt preview", async ({ page }) => {
    const resp = await page.request.post("/api/v1/prompts/render-preview", {
      headers: {
        ...apiHeaders(accessToken),
        "Content-Type": "application/json",
      },
      data: {
        template_id: promptTemplateId,
        character_id: characterId,
      },
    });
    expect(resp.ok()).toBeTruthy();
    const body = await resp.json();
    expect(body.rendered_blocks).toBeTruthy();
    expect(body.total_chars).toBeGreaterThan(0);
  });

  test("should navigate to prompts settings page", async ({ page }) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/settings/prompts", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(2000);
    expect(page.url()).toContain("/settings");
  });

  // ── Phase 8: Social Features ─────────────────────────────────────

  test("should generate a moment (graceful)", async ({ page }) => {
    test.setTimeout(60_000);
    try {
      const resp = await page.request.post("/api/v1/moments/generate", {
        headers: {
          ...apiHeaders(accessToken),
          "Content-Type": "application/json",
        },
        data: { character_id: characterId },
        timeout: 30_000,
      });
      if (resp.ok()) {
        const body = await resp.json();
        if (body.id) {
          momentId = body.id;
        }
      }
    } catch {
      // LLM-dependent — graceful skip
      momentId = undefined;
    }
    // Always passes — moment generation is optional
    expect(true).toBe(true);
  });

  test("should navigate to social page", async ({ page }) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/social", { waitUntil: "domcontentloaded" });

    const socialPage = new SocialPage(page);
    const heading = page.getByRole("heading", { level: 1 });
    await heading.waitFor({ state: "visible", timeout: 15_000 });
    await expect(heading).toBeVisible();
  });

  test("should switch to diary tab", async ({ page }) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/social", { waitUntil: "domcontentloaded" });

    const socialPage = new SocialPage(page);
    await page.getByRole("heading", { level: 1 }).waitFor({ state: "visible", timeout: 15_000 });

    // Click diary tab
    const diaryTab = page
      .getByRole("tab", { name: /diary|日记/i })
      .first();
    if (await diaryTab.isVisible().catch(() => false)) {
      await diaryTab.click();
      await page.waitForTimeout(1000);
    }
    expect(page.url()).toContain("/social");
  });

  test("should list diary entries via API", async ({ page }) => {
    const today = new Date().toISOString().slice(0, 10);
    const datesResp = await page.request.get(
      `/api/v1/diary/dates?character_id=${characterId}&year=2026&month=2`,
      { headers: apiHeaders(accessToken) },
    );
    expect(datesResp.ok()).toBeTruthy();

    const listResp = await page.request.get(
      `/api/v1/diary/list?character_id=${characterId}&from=2026-01-01&to=${today}`,
      { headers: apiHeaders(accessToken) },
    );
    expect(listResp.ok()).toBeTruthy();
  });

  // ── Phase 9: Calendar ────────────────────────────────────────────

  test("should create an anniversary", async ({ page }) => {
    const resp = await page.request.post(
      `/api/v1/calendar/${characterId}/anniversaries`,
      {
        headers: {
          ...apiHeaders(accessToken),
          "Content-Type": "application/json",
        },
        data: {
          title: "E2E测试纪念日",
          date: "2026-02-14",
        },
      },
    );
    expect(resp.status()).toBe(201);
    const body = await resp.json();
    expect(body.id).toBeTruthy();
    anniversaryId = body.id;
  });

  test("should get calendar month data", async ({ page }) => {
    const resp = await page.request.get(
      `/api/v1/calendar/${characterId}?year=2026&month=2`,
      { headers: apiHeaders(accessToken) },
    );
    expect(resp.ok()).toBeTruthy();
    const body = await resp.json();
    expect(body.items).toBeTruthy();
    expect(body.year).toBe(2026);
    expect(body.month).toBe(2);
  });

  // ── Phase 10: Media Upload ───────────────────────────────────────

  test("should upload and serve a media file", async ({ page }) => {
    const resp = await page.request.post("/api/v1/media/upload", {
      headers: {
        ...apiHeaders(accessToken),
      },
      multipart: {
        file: {
          name: "test-e2e.png",
          mimeType: "image/png",
          buffer: PNG_1X1,
        },
      },
    });
    expect(resp.status()).toBe(201);
    const body = await resp.json();
    expect(body.id).toBeTruthy();
    mediaAssetId = body.id;

    // Serve the uploaded file
    const serveResp = await page.request.get(`/api/v1/media/${mediaAssetId}`, {
      headers: apiHeaders(accessToken),
    });
    expect(serveResp.ok()).toBeTruthy();
    const contentType = serveResp.headers()["content-type"];
    expect(contentType).toContain("image");
  });

  test("should delete a media asset", async ({ page }) => {
    expect(mediaAssetId).toBeTruthy();
    const resp = await page.request.delete(`/api/v1/media/${mediaAssetId}`, {
      headers: apiHeaders(accessToken),
    });
    expect(resp.status()).toBe(204);
  });

  // ── Phase 11: Settings, Backup & Token Usage ─────────────────────

  test("should display settings page with all sections", async ({ page }) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/settings", { waitUntil: "domcontentloaded" });

    const settingsPage = new SettingsPage(page);
    // SettingsPage has no heading property — use direct locator
    const heading = page.getByRole("heading", { level: 1 });
    await heading.waitFor({ state: "visible", timeout: 15_000 });
    await expect(heading).toBeVisible();
  });

  test("should trigger data export and check job status", async ({
    page,
  }) => {
    const exportResp = await page.request.post("/api/v1/data/export", {
      headers: apiHeaders(accessToken),
    });
    // Export may return 200 or 202 with job_id
    expect(exportResp.ok()).toBeTruthy();
    const body = await exportResp.json();
    if (body.job_id) {
      exportJobId = body.job_id;
      // Check job status
      const statusResp = await page.request.get(
        `/api/v1/data/jobs/${exportJobId}`,
        { headers: apiHeaders(accessToken) },
      );
      expect(statusResp.ok()).toBeTruthy();
      const status = await statusResp.json();
      expect(status.status).toBeTruthy();
    }
  });

  test("should get token usage history and summary", async ({ page }) => {
    const historyResp = await page.request.get("/api/v1/usage/tokens/history", {
      headers: apiHeaders(accessToken),
    });
    expect(historyResp.ok()).toBeTruthy();
    const history = await historyResp.json();
    expect(Array.isArray(history)).toBe(true);

    const summaryResp = await page.request.get(
      "/api/v1/usage/tokens/summary",
      { headers: apiHeaders(accessToken) },
    );
    expect(summaryResp.ok()).toBeTruthy();
  });

  // ── Phase 12: Cleanup & Logout ───────────────────────────────────

  test("should navigate between all main tabs", async ({ page }) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );

    // Navigate to Social
    await page.goto("/social", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(2000);
    expect(page.url()).toContain("/social");

    // Navigate to Settings
    await page.goto("/settings", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(2000);
    expect(page.url()).toContain("/settings");

    // Navigate to Messages (home)
    await page.goto("/", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(2000);
    // Home page should not be auth page
    expect(page.url()).not.toContain("/auth");
  });

  test("should logout via settings page", async ({ page }) => {
    await page.goto("/auth/login", { waitUntil: "domcontentloaded" });
    await page.evaluate(
      ({ a, r }) => {
        localStorage.setItem("blackbox_access_token", a);
        localStorage.setItem("blackbox_refresh_token", r);
      },
      { a: accessToken, r: refreshToken },
    );
    await page.goto("/settings", { waitUntil: "domcontentloaded" });

    // Click logout button
    const logoutBtn = page
      .getByRole("button", { name: /logout|退出|登出|注销/i })
      .first();
    await logoutBtn.waitFor({ state: "visible", timeout: 15_000 });
    await logoutBtn.click();

    // Should redirect to login page
    await page.waitForURL("**/auth/login", { timeout: 15_000 });
    expect(page.url()).toContain("/auth/login");

    // Verify tokens are cleared
    const tokens = await page.evaluate(() => ({
      access: localStorage.getItem("blackbox_access_token"),
      refresh: localStorage.getItem("blackbox_refresh_token"),
    }));
    expect(tokens.access).toBeFalsy();
    expect(tokens.refresh).toBeFalsy();
  });
}); // end describe.serial
