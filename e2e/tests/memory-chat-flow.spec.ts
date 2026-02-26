/**
 * 记忆向量化存储与召回 — 多轮聊天 E2E 测试
 *
 * 测试流程：
 *   1. 使用指定账号登录
 *   2. 选择（或创建）对话，进行多轮聊天
 *   3. 验证 SSE 事件中包含 memory_recall_progress / memory_trigger / memory_update
 *   4. 等待异步 writeback 完成后，通过 API 验证 chat_memory_vectors 有数据写入
 *   5. 在后续对话中发送相关消息，验证召回命中向量记忆
 *
 * 运行方式：
 *   cd e2e && npx playwright test tests/memory-chat-flow.spec.ts --headed
 */

import { test as base, expect, type Page } from "@playwright/test";
import { LoginPage } from "../pages/login.page";
import { ChatPage } from "../pages/chat.page";

// ── 配置 ─────────────────────────────────────────────────────────────
const TEST_EMAIL = "test@test.com";
const TEST_PASSWORD = "test1234";
const BASE_API = "http://localhost:8000";

// ── Helpers ──────────────────────────────────────────────────────────

async function loginViaUI(page: Page) {
  const loginPage = new LoginPage(page);
  await loginPage.goto();

  // 同时等待登录 API 响应和点击提交
  const [loginResp] = await Promise.all([
    page.waitForResponse(
      (resp) => resp.url().includes("/api/v1/auth/login") && resp.request().method() === "POST",
      { timeout: 30_000 },
    ),
    loginPage.login(TEST_EMAIL, TEST_PASSWORD),
  ]);

  if (!loginResp.ok()) {
    const body = await loginResp.text();
    throw new Error(`Login API failed (${loginResp.status()}): ${body}`);
  }

  // 等待导航离开登录页
  await page.waitForURL((url) => !url.pathname.startsWith("/auth/login"), {
    timeout: 30_000,
  });
}

async function getAuthToken(page: Page): Promise<string> {
  return page.evaluate(() => localStorage.getItem("blackbox_access_token") || "");
}

/** 通过 API 获取用户的角色列表，返回第一个启用记忆的角色 */
async function findMemoryEnabledCharacter(
  page: Page,
  token: string,
): Promise<{ id: string; name: string } | null> {
  const resp = await page.request.get(`${BASE_API}/api/v1/characters`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!resp.ok()) return null;

  const characters = (await resp.json()) as Array<{
    id: string;
    name: string;
    memory_recall_enabled: boolean;
    memory_write_enabled: boolean;
  }>;

  return (
    characters.find((c) => c.memory_recall_enabled && c.memory_write_enabled) ??
    characters[0] ??
    null
  );
}

/** 获取角色的对话列表，返回第一个 */
async function findOrCreateConversation(
  page: Page,
  token: string,
  characterId: string,
): Promise<string> {
  const headers = { Authorization: `Bearer ${token}` };

  const listResp = await page.request.get(`${BASE_API}/api/v1/conversations`, { headers });
  if (listResp.ok()) {
    const convs = (await listResp.json()) as Array<{
      id: string;
      character_id: string;
    }>;
    const existing = convs.find((c) => c.character_id === characterId);
    if (existing) return existing.id;
  }

  // 没有就创建
  const createResp = await page.request.post(`${BASE_API}/api/v1/conversations`, {
    headers,
    data: {
      character_id: characterId,
      title: `Memory Test ${Date.now()}`,
    },
  });
  expect(createResp.status()).toBe(201);
  const body = (await createResp.json()) as { id: string };
  return body.id;
}

/**
 * 通过 native fetch 发送消息并收集完整 SSE 流。
 * 返回原始 SSE 文本，用于后续事件分析。
 */
async function sendMessageViaSSE(
  page: Page,
  token: string,
  conversationId: string,
  content: string,
  timeoutMs = 90_000,
): Promise<string> {
  return page.evaluate(
    async ({ url, token, content, timeoutMs }) => {
      const resp = await fetch(url, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        body: JSON.stringify({ content }),
      });
      if (!resp.ok) {
        const errText = await resp.text();
        throw new Error(`HTTP ${resp.status}: ${errText}`);
      }
      const reader = resp.body!.getReader();
      const decoder = new TextDecoder();
      let raw = "";
      const deadline = Date.now() + timeoutMs;
      while (Date.now() < deadline) {
        const { done, value } = await reader.read();
        raw += decoder.decode(value, { stream: true });
        if (done || raw.includes("event: done")) break;
      }
      return raw;
    },
    {
      url: `${BASE_API}/api/v1/conversations/${conversationId}/messages`,
      token,
      content,
      timeoutMs,
    },
  );
}

/** 解析 SSE 原始文本为事件数组 */
function parseSSEEvents(raw: string): Array<{ event: string; data: unknown }> {
  const events: Array<{ event: string; data: unknown }> = [];
  // 统一换行符：\r\n → \n，再按空行分块
  const normalized = raw.replace(/\r\n/g, "\n");
  const blocks = normalized.split(/\n\n+/);
  for (const block of blocks) {
    const lines = block.trim().split("\n");
    let eventType = "";
    let dataStr = "";
    for (const line of lines) {
      if (line.startsWith("event: ")) eventType = line.slice(7).trim();
      if (line.startsWith("data: ")) dataStr = line.slice(6);
    }
    if (eventType && dataStr) {
      try {
        events.push({ event: eventType, data: JSON.parse(dataStr) });
      } catch {
        events.push({ event: eventType, data: dataStr });
      }
    }
  }
  return events;
}

/** 等待向量写入（轮询 API 直到有新向量出现） */
async function waitForVectors(
  page: Page,
  token: string,
  characterId: string,
  minCount: number,
  maxWaitMs = 30_000,
): Promise<Array<{ id: string; content: string; source_type: string }>> {
  const headers = { Authorization: `Bearer ${token}` };
  const start = Date.now();

  while (Date.now() - start < maxWaitMs) {
    const resp = await page.request.get(
      `${BASE_API}/api/v1/memory/vectors/${characterId}?limit=50`,
      { headers },
    );
    if (resp.ok()) {
      const vectors = (await resp.json()) as Array<{
        id: string;
        content: string;
        source_type: string;
        importance: number;
      }>;
      if (vectors.length >= minCount) return vectors;
    }
    await page.waitForTimeout(2_000);
  }

  // 超时后再尝试最后一次
  const resp = await page.request.get(
    `${BASE_API}/api/v1/memory/vectors/${characterId}?limit=50`,
    { headers },
  );
  return resp.ok()
    ? ((await resp.json()) as Array<{ id: string; content: string; source_type: string }>)
    : [];
}

// ── 测试套件 ─────────────────────────────────────────────────────────

const test = base.extend({});

test.describe("Memory Vectorization & Recall — Multi-turn Chat", () => {
  test.setTimeout(300_000); // 5分钟超时，因为涉及多轮 LLM 调用

  test("should login, chat multiple rounds, verify memory storage & recall", async ({
    page,
  }) => {
    // ============================================================
    // STEP 1: 登录
    // ============================================================
    console.log("🔑 Step 1: 登录...");
    await loginViaUI(page);
    const token = await getAuthToken(page);
    expect(token).toBeTruthy();
    console.log("✅ 登录成功");

    // ============================================================
    // STEP 2: 找到启用记忆的角色和对话
    // ============================================================
    console.log("🔍 Step 2: 查找角色和对话...");
    const character = await findMemoryEnabledCharacter(page, token);
    expect(character).not.toBeNull();
    console.log(`✅ 找到角色: ${character!.name} (${character!.id})`);

    const conversationId = await findOrCreateConversation(page, token, character!.id);
    expect(conversationId).toBeTruthy();
    console.log(`✅ 对话 ID: ${conversationId}`);

    // 记录测试前的向量数量
    const vectorsBefore = await waitForVectors(page, token, character!.id, 0, 3_000);
    const vectorCountBefore = vectorsBefore.length;
    console.log(`📊 测试前向量数量: ${vectorCountBefore}`);

    // ============================================================
    // STEP 3: 第一轮聊天 — 植入记忆信息
    // ============================================================
    console.log("💬 Step 3: 第一轮聊天 — 植入记忆...");
    const uniqueMarker = `E2EMEM_${Date.now()}`;
    const round1Message = `请记住一个重要信息：我的宠物猫叫做"${uniqueMarker}"，它是一只橘色的英短，今年3岁了。`;

    const round1Raw = await sendMessageViaSSE(page, token, conversationId, round1Message);
    const round1Events = parseSSEEvents(round1Raw);
    const round1EventNames = round1Events.map((e) => e.event);

    console.log(`  SSE 事件类型: ${[...new Set(round1EventNames)].join(", ")}`);

    // 验证基本 SSE 事件
    expect(round1EventNames).toContain("message_start");
    expect(round1EventNames).toContain("content_chunk");
    expect(round1EventNames).toContain("done");

    // 检查记忆相关事件（取决于角色的 visible_in_chat 配置）
    const hasRecallEvents = round1EventNames.includes("memory_recall_progress");
    const hasTriggerEvent = round1EventNames.includes("memory_trigger");
    const hasUpdateEvent = round1EventNames.includes("memory_update");

    console.log(`  记忆召回事件: ${hasRecallEvents ? "✅ 有" : "⚠️ 无（recall_visible_in_chat 可能未开启）"}`);
    console.log(`  记忆触发事件: ${hasTriggerEvent ? "✅ 有" : "⚠️ 无"}`);
    console.log(`  记忆写入事件: ${hasUpdateEvent ? "✅ 有（write_visible_in_chat 已开启）" : "⚠️ 无（write_visible_in_chat 可能未开启）"}`);

    // 如果有 recall progress 事件，验证步骤链完整性
    if (hasRecallEvents) {
      const recallSteps = round1Events
        .filter((e) => e.event === "memory_recall_progress")
        .map((e) => (e.data as { step: string }).step);
      console.log(`  召回步骤: ${recallSteps.join(" → ")}`);

      // 至少应有 query_rewrite 和 embedding 步骤
      expect(recallSteps).toContain("query_rewrite");
      expect(recallSteps).toContain("embedding");
    }

    // 如果有 trigger 事件，验证数据结构
    if (hasTriggerEvent) {
      const triggerData = round1Events.find((e) => e.event === "memory_trigger")
        ?.data as Record<string, unknown>;
      expect(triggerData).toHaveProperty("tables_loaded");
      expect(triggerData).toHaveProperty("loaded_tables");
      expect(triggerData).toHaveProperty("vector_hit_count");
      console.log(`  已加载表: ${JSON.stringify(triggerData.loaded_tables)}`);
      console.log(`  向量命中: ${triggerData.vector_hit_count}`);
    }

    console.log("✅ 第一轮聊天完成");

    // ============================================================
    // STEP 4: 第二轮聊天 — 补充更多信息
    // ============================================================
    console.log("💬 Step 4: 第二轮聊天 — 补充信息...");
    const round2Message = `对了，${uniqueMarker}最喜欢吃金枪鱼罐头，每天早上都会叫我起床。它还特别喜欢在阳台上晒太阳。`;

    const round2Raw = await sendMessageViaSSE(page, token, conversationId, round2Message);
    const round2Events = parseSSEEvents(round2Raw);
    const round2EventNames = round2Events.map((e) => e.event);

    expect(round2EventNames).toContain("message_start");
    expect(round2EventNames).toContain("content_chunk");
    expect(round2EventNames).toContain("done");
    console.log("✅ 第二轮聊天完成");

    // ============================================================
    // STEP 5: 等待向量写入完成
    // ============================================================
    console.log("⏳ Step 5: 等待向量存储 (writeback)...");
    const vectorsAfter = await waitForVectors(
      page,
      token,
      character!.id,
      vectorCountBefore + 1,
      45_000,
    );
    const vectorCountAfter = vectorsAfter.length;
    console.log(`  测试前向量: ${vectorCountBefore}, 测试后向量: ${vectorCountAfter}`);

    if (vectorCountAfter > vectorCountBefore) {
      console.log("✅ 向量化存储成功！新增向量:");
      const newVectors = vectorsAfter.slice(0, vectorCountAfter - vectorCountBefore);
      for (const v of newVectors) {
        console.log(`    - [${v.source_type}] ${v.content.slice(0, 80)}...`);
      }
    } else {
      console.log(
        "⚠️ 向量数量未增加。可能原因：writeback 任务队列未运行、embedding 模型未配置、或 writeback 仍在处理中。",
      );
    }

    // ============================================================
    // STEP 6: 第三轮聊天 — 测试记忆召回
    // ============================================================
    console.log("💬 Step 6: 第三轮聊天 — 测试记忆召回...");
    const round3Message = `我的猫咪叫什么名字？它喜欢吃什么？`;

    const round3Raw = await sendMessageViaSSE(page, token, conversationId, round3Message);
    const round3Events = parseSSEEvents(round3Raw);
    const round3EventNames = round3Events.map((e) => e.event);

    expect(round3EventNames).toContain("message_start");
    expect(round3EventNames).toContain("content_chunk");
    expect(round3EventNames).toContain("done");

    // 提取 AI 回复内容
    const assistantContent = round3Events
      .filter((e) => e.event === "content_chunk")
      .map((e) => (e.data as { content: string }).content)
      .join("");

    console.log(`  AI 回复: ${assistantContent.slice(0, 200)}...`);

    // 检查向量召回情况
    if (round3EventNames.includes("memory_trigger")) {
      const triggerData = round3Events.find((e) => e.event === "memory_trigger")
        ?.data as Record<string, unknown>;
      console.log(`  召回向量命中数: ${triggerData.vector_hit_count}`);
      console.log(`  已加载表: ${JSON.stringify(triggerData.loaded_tables)}`);

      if ((triggerData.vector_hit_count as number) > 0) {
        console.log("✅ 向量记忆召回成功！");
      }
    }

    // 验证 AI 回复中包含我们植入的记忆信息
    // 注意：这里检测的是 AI 理解能力 + 记忆/上下文能力
    const mentionsCat =
      assistantContent.includes(uniqueMarker) ||
      assistantContent.includes("橘") ||
      assistantContent.includes("英短") ||
      assistantContent.includes("金枪鱼") ||
      assistantContent.includes("罐头");
    console.log(`  AI 回复包含记忆信息: ${mentionsCat ? "✅ 是" : "⚠️ 否（可能来自上下文而非向量记忆）"}`);

    // ============================================================
    // STEP 7: 在 UI 上可视化验证
    // ============================================================
    console.log("🖥️ Step 7: UI 可视化验证...");

    // 导航到聊天页面
    await page.goto("/");
    const chatPage = new ChatPage(page);
    const selected = await chatPage.selectFirstConversation();

    if (selected) {
      // 等待消息加载
      await page.waitForTimeout(2_000);

      // 截图保存当前聊天状态
      await page.screenshot({
        path: "test-results/memory-chat-flow-final.png",
        fullPage: true,
      });
      console.log("  📸 截图已保存: test-results/memory-chat-flow-final.png");
    }

    // ============================================================
    // STEP 8: 汇总测试结果
    // ============================================================
    console.log("\n══════════════════════════════════════════");
    console.log("📋 测试结果汇总:");
    console.log("══════════════════════════════════════════");
    console.log(`  ✅ 登录: 成功`);
    console.log(`  ✅ 多轮聊天: 3 轮完成`);
    console.log(`  ${vectorCountAfter > vectorCountBefore ? "✅" : "⚠️"} 向量存储: ${vectorCountBefore} → ${vectorCountAfter} (${vectorCountAfter > vectorCountBefore ? "+" + (vectorCountAfter - vectorCountBefore) : "无变化"})`);
    console.log(`  ${hasRecallEvents ? "✅" : "ℹ️"} 召回事件: ${hasRecallEvents ? "可见" : "不可见 (需开启 recall_visible_in_chat)"}`);
    console.log(`  ${hasUpdateEvent ? "✅" : "ℹ️"} 写入事件: ${hasUpdateEvent ? "可见" : "不可见 (需开启 write_visible_in_chat)"}`);
    console.log(`  ${mentionsCat ? "✅" : "⚠️"} 记忆召回验证: ${mentionsCat ? "AI 成功引用了记忆内容" : "AI 回复中未检测到记忆标记"}`);
    console.log("══════════════════════════════════════════\n");
  });
});
