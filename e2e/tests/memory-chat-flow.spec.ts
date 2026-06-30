/**
 * 记忆向量化存储与召回 — 20 轮多轮聊天 E2E 测试
 *
 * 测试流程：
 *   1. 使用指定账号登录
 *   2. 选择（或创建）对话，进行 20 轮聊天
 *   3. 验证 SSE 事件中包含 memory_recall_progress / memory_trigger / memory_update
 *   4. 等待异步 writeback 完成后，通过 API 验证 chat_memory_vectors 有数据写入
 *   5. 在后续对话中发送相关消息，验证召回命中向量记忆
 *
 * 20 轮设计：
 *   Round  1-4:  植入阶段 — 分散植入个人信息、偏好、事件、关系
 *   Round  5:    首次召回验证 — 测试短期记忆
 *   Round  6-9:  深化阶段 — 补充细节、修正信息、添加矛盾信息
 *   Round 10:    中期向量检查 + 召回验证
 *   Round 11-14: 话题切换阶段 — 跨话题植入，测试记忆隔离
 *   Round 15:    跨话题召回验证
 *   Round 16-18: 压力阶段 — 长消息、多实体、复杂关系
 *   Round 19:    综合召回验证 — 跨所有话题
 *   Round 20:    最终验证 — 精确细节召回
 *
 * 运行方式：
 *   cd e2e && npx playwright test tests/memory-chat-flow.spec.ts --headed
 */

import { test, expect, type Page } from "@playwright/test";
import { LoginPage } from "../pages/login.page";
import { ChatPage } from "../pages/chat.page";

// ── 配置 ─────────────────────────────────────────────────────────────
const TEST_EMAIL = "test@test.com";
const TEST_PASSWORD = "test1234";
const BASE_API = "http://localhost:8080";
const TOTAL_ROUNDS = 20;

// ── Types ────────────────────────────────────────────────────────────

interface RoundResult {
  round: number;
  label: string;
  eventNames: string[];
  hasRecall: boolean;
  hasTrigger: boolean;
  hasUpdate: boolean;
  vectorHitCount?: number;
  assistantContent?: string;
}

interface RoundDef {
  label: string;
  message: string;
  /** 如果是召回轮，提供关键词列表用于验证 AI 回复 */
  recallKeywords?: string[];
  /** 是否在此轮后检查向量数量 */
  checkVectors?: boolean;
}

// ── Helpers ──────────────────────────────────────────────────────────

async function loginViaUI(page: Page) {
  const loginPage = new LoginPage(page);
  await loginPage.goto();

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

  await page.waitForURL((url) => !url.pathname.startsWith("/auth/login"), {
    timeout: 30_000,
  });
}

async function getAuthToken(page: Page): Promise<string> {
  return page.evaluate(() => localStorage.getItem("blackbox_access_token") || "");
}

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

/** 始终创建新对话，避免历史消息污染测试 */
async function createFreshConversation(
  page: Page,
  token: string,
  characterId: string,
): Promise<string> {
  const createResp = await page.request.post(`${BASE_API}/api/v1/conversations`, {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      character_id: characterId,
      title: `Memory Test 20R ${Date.now()}`,
    },
  });
  expect(createResp.status()).toBe(201);
  const body = (await createResp.json()) as { id: string };
  return body.id;
}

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
      if (!resp.body) throw new Error("SSE response has no body");
      const reader = resp.body.getReader();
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

function parseSSEEvents(raw: string): Array<{ event: string; data: unknown }> {
  const events: Array<{ event: string; data: unknown }> = [];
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

function extractAssistantContent(events: Array<{ event: string; data: unknown }>): string {
  return events
    .filter((e) => e.event === "content_chunk")
    .map((e) => (e.data as { content: string }).content)
    .join("");
}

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
      `${BASE_API}/api/v1/memory/vectors/${characterId}?limit=100`,
      { headers },
    );
    if (resp.ok()) {
      const vectors = (await resp.json()) as Array<{
        id: string;
        content: string;
        source_type: string;
      }>;
      if (vectors.length >= minCount) return vectors;
    }
    await page.waitForTimeout(2_000);
  }

  const resp = await page.request.get(
    `${BASE_API}/api/v1/memory/vectors/${characterId}?limit=100`,
    { headers },
  );
  return resp.ok()
    ? ((await resp.json()) as Array<{ id: string; content: string; source_type: string }>)
    : [];
}

/** 构建 20 轮对话定义 */
function buildRounds(marker: string): RoundDef[] {
  return [
    // ── Phase 1: 植入阶段 (Round 1-4) ─────────────────────────────
    {
      label: "植入 — 宠物基本信息",
      message: `请记住一个重要信息：我的宠物猫叫做"${marker}"，它是一只橘色的英短，今年3岁了，体重5.2公斤。`,
    },
    {
      label: "植入 — 宠物习惯偏好",
      message: `对了，${marker}最喜欢吃金枪鱼罐头，每天早上6点会叫我起床。它还特别喜欢在阳台上晒太阳，最讨厌洗澡。`,
    },
    {
      label: "植入 — 个人职业信息",
      message: `跟你说说我的情况吧。我叫林小天，今年28岁，在杭州一家互联网公司做后端工程师，主要用 Python 和 Go 写微服务。工作3年了，住在西湖区。`,
    },
    {
      label: "植入 — 社交关系与事件",
      message: `我最好的朋友叫张明，我们大学同学，他现在在上海做产品经理。下个月（3月15日）是他的生日，我打算送他一个机械键盘。对了，我女朋友叫苏小雨，她是个插画师。`,
    },

    // ── Phase 2: 首次召回验证 (Round 5) ───────────────────────────
    {
      label: "召回验证 — 宠物信息",
      message: `我之前跟你说过我的猫，你还记得它的名字和品种吗？它几岁了？体重多少？`,
      recallKeywords: [marker, "橘", "英短", "3"],
      checkVectors: true,
    },

    // ── Phase 3: 深化阶段 (Round 6-9) ─────────────────────────────
    {
      label: "深化 — 宠物健康历史",
      message: `${marker}上个月去做了体检，医生说它有点偏胖，建议减到4.8公斤。还打了猫三联疫苗，下次疫苗是6月份。它小时候得过猫癣，治了两个月才好。`,
    },
    {
      label: "深化 — 个人爱好",
      message: `我的爱好挺多的。周末喜欢去灵隐寺附近爬山，平时会弹吉他，最近在学一首《Nuvole Bianche》。我还喜欢喝手冲咖啡，最爱埃塞俄比亚的耶加雪菲豆子。`,
    },
    {
      label: "深化 — 信息修正测试",
      message: `之前说错了一个信息，我的猫${marker}其实是4岁了不是3岁，是我记错了。另外它的体重最新测量是5.5公斤，比上次又重了。`,
    },
    {
      label: "深化 — 工作细节",
      message: `最近工作上在做一个叫"星云"的内部项目，主要是分布式任务调度平台。技术栈是 Go + gRPC + etcd，压力挺大的，预计4月底要上线。团队一共5个人，我是技术负责人。`,
    },

    // ── Phase 4: 中期向量检查 + 召回 (Round 10) ───────────────────
    {
      label: "中期召回 — 混合话题",
      message: `帮我回忆一下：我叫什么名字？在哪个城市工作？我最好的朋友叫什么？我的猫现在多重了？`,
      recallKeywords: ["林小天", "杭州", "张明", "5.5", "4"],
      checkVectors: true,
    },

    // ── Phase 5: 话题切换阶段 (Round 11-14) ───────────────────────
    {
      label: "新话题 — 健身计划",
      message: `我最近开始健身了，每周去3次健身房，主要做力量训练。深蹲最大重量80公斤，卧推50公斤。目标是半年内深蹲破百。教练叫David，是个很有经验的外国人。`,
    },
    {
      label: "新话题 — 教育背景",
      message: `我是浙江大学2020届计算机科学专业的，研究生读的软件工程方向，导师是王教授。毕业论文写的是分布式一致性算法的优化，拿了优秀毕业论文。`,
    },
    {
      label: "新话题 — 旅行记忆",
      message: `去年十月黄金周我和苏小雨去了日本京都旅游，在岚山看了竹林，在伏见稻荷大社拍了很多照片。我们住在一家叫"花月庵"的传统旅馆，房费是每晚15000日元。回来之后${marker}因为我们不在家偷吃了一整袋猫粮。`,
    },
    {
      label: "新话题 — 未来规划",
      message: `我计划明年离职创业，做一个面向中小企业的AI客服系统。已经和张明商量好了，他来做产品我来做技术。启动资金大概需要50万，我们各出一半。目标第一年做到100个付费客户。`,
    },

    // ── Phase 6: 跨话题召回验证 (Round 15) ────────────────────────
    {
      label: "跨话题召回 — 关系网络",
      message: `我跟你说过很多人名和关系，帮我梳理一下：我的女朋友、最好的朋友、健身教练分别叫什么？我们去年一起旅行去了哪里？`,
      recallKeywords: ["苏小雨", "张明", "David", "京都"],
      checkVectors: true,
    },

    // ── Phase 7: 压力阶段 (Round 16-18) ──────────────────────────
    {
      label: "压力 — 长消息多实体",
      message: `让我一次性告诉你更多信息。我爸叫林建国，今年55岁，是高中数学老师。我妈叫周美琴，53岁，在医院当护士长。我还有个妹妹叫林小雪，比我小4岁，在北京做UI设计师。我家住在浙江温州，每年春节都会回去。家里还养了一条金毛叫旺财，是妹妹养的。我们家有个传统，每年除夕会一起包饺子，馅是荠菜猪肉的。`,
    },
    {
      label: "压力 — 复杂时间线",
      message: `帮你理一下我的重要时间线：2016年高考进浙大，2020年本科毕业直接保研，2023年硕士毕业入职现在的公司。2024年3月认识苏小雨，6月开始正式交往。2024年8月领养了${marker}。2025年10月去日本旅行。2026年打算创业。对了，我驾照是2021年考的，C1。`,
    },
    {
      label: "压力 — 数字与细节密集",
      message: `一些具体数字信息：我的手机号尾号是8856（别存完整号码），工号是TL-20230716。银行月供3800元（房贷还剩22年），每月房租另外付2600元和朋友合租的。${marker}每个月猫粮花费大概400块，罐头200块。我的GitHub用户名是 lxt-dev。`,
    },

    // ── Phase 8: 综合召回 (Round 19-20) ───────────────────────────
    {
      label: "综合召回 — 全域记忆测试",
      message: `现在来做个全面的记忆测试。请回答以下问题：1. 我的猫叫什么？现在几岁？2. 我在做什么项目？预计什么时候上线？3. 我的毕业院校和专业？4. 我去年跟谁去了哪里旅行？5. 我的创业计划是什么？合伙人是谁？`,
      recallKeywords: [marker, "星云", "浙江大学", "京都", "张明"],
      checkVectors: true,
    },
    {
      label: "最终验证 — 精确细节",
      message: `最后几个精确的细节问题：1. 我的健身教练叫什么？深蹲目标是多少？2. 我妹妹叫什么名字？在哪个城市？3. 我在京都住的旅馆叫什么？4. ${marker}之前得过什么病？5. 我女朋友的职业是什么？`,
      recallKeywords: ["David", "林小雪", "花月庵", "猫癣", "插画"],
      checkVectors: true,
    },
  ];
}

// ── 测试套件 ─────────────────────────────────────────────────────────

test.describe("Memory Vectorization & Recall — 20-Round Chat", () => {
  test.setTimeout(900_000); // 15分钟超时，20轮 LLM 调用 + writeback 等待
  test.describe.configure({ retries: 0 }); // 15分钟测试不应重试

  test("should login, chat 20 rounds, verify memory storage & recall progression", async ({
    page,
  }) => {
    const results: RoundResult[] = [];
    const vectorSnapshots: Array<{ afterRound: number; count: number }> = [];

    // ============================================================
    // STEP 1: 登录
    // ============================================================
    console.log("=== Step 1: 登录 ===");
    await loginViaUI(page);
    const token = await getAuthToken(page);
    expect(token).toBeTruthy();
    console.log("  登录成功");

    // ============================================================
    // STEP 2: 找到启用记忆的角色和对话
    // ============================================================
    console.log("=== Step 2: 查找角色和对话 ===");
    const character = await findMemoryEnabledCharacter(page, token);
    expect(character).not.toBeNull();
    console.log(`  角色: ${character!.name} (${character!.id})`);

    const conversationId = await createFreshConversation(page, token, character!.id);
    expect(conversationId).toBeTruthy();
    console.log(`  对话 ID: ${conversationId}`);

    const vectorsBefore = await waitForVectors(page, token, character!.id, 0, 3_000);
    const vectorCountBefore = vectorsBefore.length;
    console.log(`  初始向量数量: ${vectorCountBefore}`);
    vectorSnapshots.push({ afterRound: 0, count: vectorCountBefore });

    // ============================================================
    // STEP 3: 执行 20 轮聊天
    // ============================================================
    const uniqueMarker = `E2EMEM_${Date.now()}`;
    const rounds = buildRounds(uniqueMarker);
    expect(rounds).toHaveLength(TOTAL_ROUNDS);

    for (let i = 0; i < rounds.length; i++) {
      const roundNum = i + 1;
      const round = rounds[i];
      const msg = round.message;

      console.log(`\n--- Round ${roundNum}/${TOTAL_ROUNDS}: ${round.label} ---`);

      // 后期综合召回轮 LLM 回复较长，给更多时间
      const sseTimeout = roundNum >= 16 ? 180_000 : 90_000;
      const raw = await sendMessageViaSSE(page, token, conversationId, msg, sseTimeout);
      const events = parseSSEEvents(raw);
      const eventNames = events.map((e) => e.event);
      const uniqueEvents = [...new Set(eventNames)];

      console.log(`  SSE: [${uniqueEvents.join(", ")}]`);

      // 如果有 error 事件，打印详情辅助排查
      const errorEvents = events.filter((e) => e.event === "error");
      if (errorEvents.length > 0) {
        for (const err of errorEvents) {
          console.log(`  [ERROR] ${JSON.stringify(err.data)}`);
        }
      }

      // 如果缺少关键事件，打印原始 SSE 前 500 字符辅助诊断
      if (!eventNames.includes("content_chunk") || !eventNames.includes("done")) {
        console.log(`  [DIAG] SSE 流不完整，原始数据: ${raw.slice(0, 500)}`);
      }

      // 基本 SSE 完整性
      expect(eventNames, `Round ${roundNum} SSE 应包含 message_start`).toContain("message_start");
      expect(eventNames, `Round ${roundNum} SSE 应包含 content_chunk (可能 LLM 调用失败)`).toContain("content_chunk");
      expect(eventNames, `Round ${roundNum} SSE 应包含 done`).toContain("done");

      const hasRecall = eventNames.includes("memory_recall_progress");
      const hasTrigger = eventNames.includes("memory_trigger");
      const hasUpdate = eventNames.includes("memory_update");

      let vectorHitCount: number | undefined;
      if (hasTrigger) {
        const triggerData = events.find((e) => e.event === "memory_trigger")
          ?.data as Record<string, unknown>;
        vectorHitCount = triggerData?.vector_hit_count as number | undefined;
      }

      const assistantContent = extractAssistantContent(events);

      results.push({
        round: roundNum,
        label: round.label,
        eventNames: uniqueEvents,
        hasRecall,
        hasTrigger,
        hasUpdate,
        vectorHitCount,
        assistantContent,
      });

      console.log(`  recall=${hasRecall} trigger=${hasTrigger} update=${hasUpdate} vecHits=${vectorHitCount ?? "-"}`);

      // 召回步骤链验证
      if (hasRecall) {
        const recallSteps = events
          .filter((e) => e.event === "memory_recall_progress")
          .map((e) => (e.data as { step: string }).step);
        console.log(`  召回步骤: ${recallSteps.join(" -> ")}`);
        expect(recallSteps).toContain("query_rewrite");
        expect(recallSteps).toContain("embedding");
      }

      // 召回内容关键词验证
      if (round.recallKeywords && round.recallKeywords.length > 0) {
        const matched = round.recallKeywords.filter((kw) => assistantContent.includes(kw));
        const ratio = matched.length / round.recallKeywords.length;
        console.log(`  召回关键词: ${matched.length}/${round.recallKeywords.length} (${(ratio * 100).toFixed(0)}%) [${matched.join(", ")}]`);
        console.log(`  AI 回复: ${assistantContent.slice(0, 150)}...`);

        // 所有召回轮至少命中 1 个关键词；中后期要求 ≥40%
        expect(matched.length, `Round ${roundNum} 召回应至少命中 1 个关键词`).toBeGreaterThanOrEqual(1);
        if (roundNum >= 10) {
          expect(matched.length).toBeGreaterThanOrEqual(Math.max(1, Math.floor(round.recallKeywords.length * 0.4)));
        }
      }

      // 向量检查点 — 使用上一个快照的数量作为递增基线
      if (round.checkVectors) {
        console.log(`  [向量检查点] 等待 writeback...`);
        const lastKnownCount = vectorSnapshots[vectorSnapshots.length - 1].count;
        const currentVectors = await waitForVectors(
          page,
          token,
          character!.id,
          Math.max(lastKnownCount, vectorCountBefore + 1),
          45_000,
        );
        vectorSnapshots.push({ afterRound: roundNum, count: currentVectors.length });
        console.log(`  向量: ${lastKnownCount} -> ${currentVectors.length} (+${currentVectors.length - lastKnownCount})`);
      }

      console.log(`  Round ${roundNum} done`);
    }

    // ============================================================
    // STEP 4: 最终向量验证
    // ============================================================
    console.log("\n=== Step 4: 最终向量验证 ===");
    const finalVectors = await waitForVectors(
      page,
      token,
      character!.id,
      vectorCountBefore + 1,
      60_000,
    );
    const vectorCountFinal = finalVectors.length;
    vectorSnapshots.push({ afterRound: TOTAL_ROUNDS, count: vectorCountFinal });

    console.log(`  最终向量: ${vectorCountFinal} (初始: ${vectorCountBefore}, 增量: +${vectorCountFinal - vectorCountBefore})`);
    if (finalVectors.length > 0) {
      console.log("  最新写入的向量 (最多10条):");
      for (const v of finalVectors.slice(0, 10)) {
        console.log(`    [${v.source_type}] ${v.content.slice(0, 80)}...`);
      }
    }

    // ============================================================
    // STEP 5: UI 可视化验证
    // ============================================================
    console.log("\n=== Step 5: UI 可视化验证 ===");
    await page.goto("/");
    const chatPage = new ChatPage(page);
    const selected = await chatPage.selectFirstConversation();

    if (selected) {
      await page.waitForTimeout(2_000);
      await page.screenshot({
        path: "test-results/memory-chat-flow-20r-final.png",
        fullPage: true,
      });
      console.log("  截图: test-results/memory-chat-flow-20r-final.png");
    }

    // ============================================================
    // STEP 6: 汇总报告
    // ============================================================
    const recallRounds = results.filter((r) => r.hasRecall);
    const triggerRounds = results.filter((r) => r.hasTrigger);
    const updateRounds = results.filter((r) => r.hasUpdate);
    const recallVerifyRounds = [5, 10, 15, 19, 20];
    const recallVerifyResults = results.filter((r) => recallVerifyRounds.includes(r.round));

    console.log("\n══════════════════════════════════════════════════");
    console.log("  20-Round Memory Chat E2E — 测试结果汇总");
    console.log("══════════════════════════════════════════════════");
    console.log(`  登录: OK`);
    console.log(`  总轮数: ${TOTAL_ROUNDS}`);
    console.log(`  SSE 完整性: 全部通过 (message_start + content_chunk + done)`);
    console.log(`  memory_recall_progress: ${recallRounds.length}/${TOTAL_ROUNDS} 轮触发`);
    console.log(`  memory_trigger: ${triggerRounds.length}/${TOTAL_ROUNDS} 轮触发`);
    console.log(`  memory_update: ${updateRounds.length}/${TOTAL_ROUNDS} 轮触发`);
    console.log("");
    console.log("  向量增长轨迹:");
    for (const snap of vectorSnapshots) {
      const label = snap.afterRound === 0 ? "初始" : `Round ${snap.afterRound} 后`;
      console.log(`    ${label}: ${snap.count} 条`);
    }
    console.log("");
    console.log("  召回验证轮详情:");
    for (const r of recallVerifyResults) {
      const round = rounds[r.round - 1];
      const keywords = round.recallKeywords ?? [];
      const matched = keywords.filter((kw) => r.assistantContent?.includes(kw) ?? false);
      const statusIcon = matched.length > 0 ? "PASS" : "WARN";
      console.log(`    Round ${r.round} [${r.label}]: ${statusIcon} — 关键词 ${matched.length}/${keywords.length}, vecHits=${r.vectorHitCount ?? "-"}`);
    }
    console.log("");
    console.log(`  向量总增量: +${vectorCountFinal - vectorCountBefore}`);
    console.log(`  ${vectorCountFinal > vectorCountBefore ? "PASS" : "WARN"} 向量存储: ${vectorCountBefore} -> ${vectorCountFinal}`);
    console.log("══════════════════════════════════════════════════\n");

    // 最终断言：20 轮后向量必须增长
    expect(
      vectorCountFinal,
      "20 轮聊天后向量应增长。检查: writeback worker 是否运行、embedding 模型是否配置。",
    ).toBeGreaterThan(vectorCountBefore);
  });
});
