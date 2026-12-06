const http = require("node:http");
const { execFileSync } = require("node:child_process");
const { createHash, randomUUID } = require("node:crypto");
const { controlledProvider } = require("./social-ui-provider.cjs");

const required = (name) => {
  if (!process.env[name]) throw new Error(`${name} is required for the isolated UI fixture service`);
  return process.env[name];
};
const container = required("BLACKBOX_SOCIAL_TEST_POSTGRES_CONTAINER");
const database = required("BLACKBOX_SOCIAL_TEST_POSTGRES_DATABASE");
const databaseUser = required("BLACKBOX_SOCIAL_TEST_POSTGRES_USER");
const apiBase = new URL(required("BLACKBOX_TEST_BASE_URL"));
if (apiBase.protocol !== "http:" || apiBase.hostname !== "127.0.0.1") {
  throw new Error("Native fixtures require an explicitly isolated loopback HTTP API");
}
const owned = new Map();
const quote = (text) => `'${String(text).replaceAll("'", "''")}'`;
const db = (sql) => execFileSync("docker", ["exec", "-i", container, "psql", "-U", databaseUser, "-d", database, "-At", "-v", "ON_ERROR_STOP=1"], { input: sql, encoding: "utf8" });
const uuidBytes = (uuid) => Buffer.from(String(uuid).replaceAll("-", ""), "hex");
const memoryBankId = (userId, characterId) => {
  const hash = createHash("sha256");
  hash.update(Buffer.from("blackbox-memory-bank-v1\0", "utf8"));
  hash.update(uuidBytes(userId));
  hash.update(uuidBytes(characterId));
  return `bb-${hash.digest("hex").slice(0, 32)}`;
};

function remove(userId) {
  if (!owned.has(userId)) return false;
  db(`DELETE FROM users WHERE id=${quote(userId)}`);
  const { proxy, presetId, provider, memoryBank } = owned.get(userId);
  if (memoryBank && process.env.HINDSIGHT_API_URL) {
    fetch(new URL(`/test/seed?bank=${encodeURIComponent(memoryBank)}&count=0`, process.env.HINDSIGHT_API_URL), { method: "POST" }).catch(() => {});
  }
  if (provider) provider.close();
  if (presetId) db(`DELETE FROM model_presets WHERE id=${quote(presetId)}`);
  if (proxy) { proxy.closeAllConnections(); proxy.close(); }
  owned.delete(userId);
  return true;
}

async function create({ longMoment = false, settings = false, lifecycle = false, seedContent = false,
  templates = false, longList = false, memoryCount = 0, characterName = "小禾与安静的九月" } = {}) {
  const password = randomUUID();
  const email = `ui-social-${randomUUID()}@example.com`;
  let token;
  async function api(path, body, method = "POST", idempotencyKey) {
    const response = await fetch(new URL(`/api/v1${path}`, apiBase), {
      method, headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {}) }, body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error(`Fixture ${path}: HTTP ${response.status}`);
    return response.json();
  }
  const auth = await api("/auth/register", { email, password, username: "原生界面验收" });
  token = auth.access_token;
  const userId = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString()).sub;
  const state = { proxy: null, presetId: null, api, characterId: null, taskReads: 0, feedCursors: [],
    memoryCount, memoryBank: null, memoryOffsets: [],
    network: { mode: "online", blocked: 0, logins: 0, writes: [] } };
  owned.set(userId, state);
  try {
    const character = await api("/characters", { name: characterName, memory_enabled: memoryCount > 0, diary_enabled: false, moment_enabled: false,
      diary_auto_rule: { time: "23:00" }, moment_auto_rule: { mode: "fixed_time", daily_max_posts: 2, fixed_time: { time: "20:00" } } });
    state.characterId = character.id;
    if (memoryCount > 0) {
      const hindsightBase = new URL(required("HINDSIGHT_API_URL"));
      state.memoryBank = memoryBankId(userId, character.id);
      const seedResponse = await fetch(new URL(`/test/seed?bank=${encodeURIComponent(state.memoryBank)}&count=${memoryCount}`, hindsightBase), { method: "POST" });
      if (!seedResponse.ok) throw new Error(`Seed Hindsight failed: HTTP ${seedResponse.status}`);
    }
    const diaryTemplate = templates ? await api("/prompts/templates", { name: `原生日记模板 ${randomUUID().slice(0, 8)}`, scope: "diary", character_id: character.id }) : null;
    const momentTemplate = templates ? await api("/prompts/templates", { name: `原生动态模板 ${randomUUID().slice(0, 8)}`, scope: "moment", character_id: character.id }) : null;
    if (settings || lifecycle) {
      // Ordinary settings tests use no provider; lifecycle tests opt into the local controlled SSE server.
      state.presetId = randomUUID();
      state.presetName = `原生配置验收模型 ${state.presetId.slice(0, 8)}`;
      if (lifecycle) state.provider = await controlledProvider(required("ENCRYPTION_KEY"));
      db(`INSERT INTO model_presets(id,name,provider,model_name,encrypted_key,is_valid,max_output_tokens,capabilities)
        VALUES (${quote(state.presetId)},${quote(state.presetName)},'openai','gpt-4o-mini',${quote(state.provider?.encryptedKey ?? "configuration-test-only")},TRUE,4096,'{"temperature":true,"top_p":true}')`);
      if (lifecycle) {
        db(`UPDATE model_presets SET base_url=${quote(state.provider.baseURL)} WHERE id=${quote(state.presetId)}`);
        for (const kind of ["diary", "moment"]) {
          await api(`/settings/models/${kind}`, { assignment_mode: "custom", model_preset_id: state.presetId,
            generation_config: { max_tokens: 512, temperature: null, top_p: null, reasoning_effort: null, thinking_mode: "auto" } }, "PATCH");
        }
        const conversation = await api("/conversations", { character_id: character.id, title: "生命周期当日互动" }, "POST", randomUUID());
        const messageId = randomUUID();
        db(`INSERT INTO chat_messages(id,conversation_id,role,parts) VALUES (${quote(messageId)},${quote(conversation.id)},'user','[{"type":"text","text":"今天在图书馆阅读京都庭园资料，并练习了二十分钟日语听力。"}]');
          UPDATE conversations SET active_message_id=${quote(messageId)} WHERE id=${quote(conversation.id)}`);
      }
    }
    await api("/user-profiles", { username: "周末的我" });
    const diary = "# 今天的小事\n\n今天在图书馆读了关于京都庭园的书，回家后练习了二十分钟日语听力。\n\n安静的一天，也值得被记住。这里是测试用的长段落，用来检查大字体下的换行与阅读宽度。\n\n- 京都庭园\n- 日语听力\n\n`一段短代码`\n\n[阅读链接](https://example.com)";
    const moment = longMoment
      ? `长文起点。${"窗边的书读到一半，天色慢慢暗下来。今天有一点安静，也有一点值得记住的小事。".repeat(8)}长文终点。`
      : "窗边的书读到一半，天色慢慢暗下来。今天有一点安静，也有一点值得记住的小事。";
    if (!lifecycle || seedContent) {
      state.seedMomentId = randomUUID();
      db(`INSERT INTO ai_diary_entries(id,user_id,character_id,entry_date,content,scope,memory_sync_status) VALUES (${quote(randomUUID())},${quote(userId)},${quote(character.id)},CURRENT_DATE,${quote(diary)},'diary','disabled');
        INSERT INTO ai_moments(id,user_id,character_id,content,trigger_type,memory_sync_status) VALUES (${quote(state.seedMomentId)},${quote(userId)},${quote(character.id)},${quote(moment)},'manual','disabled');`);
    }
    if (longList) {
      db(`INSERT INTO ai_moments(id,user_id,character_id,content,trigger_type,memory_sync_status,published_at)
        SELECT gen_random_uuid(),${quote(userId)},${quote(character.id)},
          '滚动验收动态 ' || lpad(i::text,4,'0') || '：今天在图书馆读完了一篇文章。',
          'manual','disabled',NOW()-i*INTERVAL '1 minute' FROM generate_series(1,999) AS i`);
    }
    const proxy = http.createServer((incoming, outgoing) => {
      if (state.network.mode === "offline") {
        state.network.blocked += 1;
        incoming.resume();
        outgoing.destroy();
        return;
      }
      if (incoming.method === "GET" && incoming.url.startsWith("/api/v1/social/tasks")) state.taskReads += 1;
      const pathname = new URL(incoming.url, apiBase).pathname;
      if (incoming.method === "GET" && pathname === "/api/v1/moments/feed") {
        state.feedCursors.push(new URL(incoming.url, apiBase).searchParams.get("cursor") ?? "");
      }
      if (incoming.method === "GET" && /^\/api\/v1\/memory\/[^/]+\/memories$/.test(pathname)) {
        const parsed = new URL(incoming.url, apiBase);
        state.memoryOffsets.push({
          limit: Number(parsed.searchParams.get("limit") ?? "0"),
          offset: Number(parsed.searchParams.get("offset") ?? "0"),
        });
      }
      if (incoming.method === "POST" && pathname === "/api/v1/auth/login") state.network.logins += 1;
      const isSocialWrite = incoming.method === "POST" && (
        ["/api/v1/moments/generate", "/api/v1/diary/generate"].includes(pathname)
        || /^\/api\/v1\/moments\/[^/]+\/comment$/.test(pathname));
      const write = isSocialWrite ? { path: pathname, key: incoming.headers["idempotency-key"], mode: state.network.mode } : null;
      if (write) state.network.writes.push(write);
      const upstream = http.request(new URL(incoming.url, apiBase), { method: incoming.method, headers: incoming.headers }, (result) => {
        if (write) write.status = result.statusCode;
        if (write?.mode === "drop-writes") {
          // The API really commits the write; only its response to the client is lost.
          result.on("end", () => outgoing.destroy());
          result.resume();
          return;
        }
        outgoing.writeHead(result.statusCode, result.headers);
        result.pipe(outgoing);
      });
      upstream.on("error", (error) => { console.error("Fixture proxy:", error.message); outgoing.writeHead(502).end(); });
      incoming.pipe(upstream);
    });
    await new Promise((resolve) => proxy.listen(0, "127.0.0.1", resolve));
    state.proxy = proxy;
    return { email, password, userId, characterId: character.id, characterName, diaryTemplateId: diaryTemplate?.id ?? null, diaryTemplateName: diaryTemplate?.name ?? null, momentTemplateId: momentTemplate?.id ?? null, momentTemplateName: momentTemplate?.name ?? null, presetId: state.presetId, presetName: state.presetName, baseURL: `http://127.0.0.1:${proxy.address().port}` };
  } catch (error) { remove(userId); throw error; }
}

const server = http.createServer(async (request, response) => {
  try {
    const url = new URL(request.url, "http://127.0.0.1:18082");
    if (request.method === "POST" && url.pathname === "/fixtures") {
      const fixture = await create({ longMoment: url.searchParams.get("long") === "1",
        settings: url.searchParams.get("settings") === "1", lifecycle: url.searchParams.get("lifecycle") === "1",
        seedContent: url.searchParams.get("seed") === "1", templates: url.searchParams.get("templates") === "1",
        longList: url.searchParams.get("longList") === "1", memoryCount: Number(url.searchParams.get("memoryCount") ?? "0"),
        characterName: url.searchParams.get("name") ?? undefined });
      response.writeHead(201, { "Content-Type": "application/json" }).end(JSON.stringify(fixture));
    } else if (request.method === "POST" && /^\/fixtures\/[^/]+\/network\/(online|offline|drop-writes)$/.test(url.pathname)) {
      const parts = url.pathname.split("/");
      const state = owned.get(parts[2]);
      if (!state?.provider) { response.writeHead(404).end(); return; }
      state.network.mode = parts[4];
      response.writeHead(204).end();
    } else if (request.method === "POST" && /^\/fixtures\/[^/]+\/model-key\/(invalid|restore)$/.test(url.pathname)) {
      const parts = url.pathname.split("/");
      const state = owned.get(parts[2]);
      if (!state?.provider) { response.writeHead(404).end(); return; }
      db(`UPDATE model_presets SET encrypted_key=${quote(parts[4] === "restore" ? state.provider.encryptedKey : "invalid-test-ciphertext")} WHERE id=${quote(state.presetId)}`);
      response.writeHead(204).end();
    } else if (/^\/fixtures\/[^/]+\/lifecycle(?:\/(release|interrupt)\/\d+)?$/.test(url.pathname)) {
      const parts = url.pathname.split("/");
      const state = owned.get(parts[2]);
      if (!state?.provider) { response.writeHead(404).end(); return; }
      if (request.method === "POST" && parts[4] === "release") {
        state.provider.release(Number(parts[5]));
        response.writeHead(204).end();
      } else if (request.method === "POST" && parts[4] === "interrupt") {
        state.provider.interrupt(Number(parts[5]));
        response.writeHead(204).end();
      } else if (request.method === "GET" && parts.length === 4) {
        const tasks = await state.api(`/social/tasks?character_id=${state.characterId}`, undefined, "GET");
        const momentTask = tasks.items.find(task => task.kind === "moment" && task.result_id);
        const momentId = momentTask?.result_id ?? state.seedMomentId;
        const moment = momentId ? await state.api(`/moments/${momentId}`, undefined, "GET") : null;
        const usage = Number(db(`SELECT count(*) FROM token_usage_ledger WHERE user_id=${quote(parts[2])}`));
        response.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({ tasks: tasks.items, moment, usage, taskReads: state.taskReads, network: state.network, provider: state.provider.snapshot() }));
      } else response.writeHead(405).end();
    } else if (request.method === "GET" && /^\/fixtures\/[^/]+\/feed$/.test(url.pathname)) {
      const userId = url.pathname.split("/")[2];
      const state = owned.get(userId);
      if (!state) { response.writeHead(404).end(); return; }
      const count = Number(db(`SELECT count(*) FROM ai_moments WHERE user_id=${quote(userId)}`));
      response.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({ count, cursors: state.feedCursors }));
    } else if (request.method === "GET" && /^\/fixtures\/[^/]+\/memories$/.test(url.pathname)) {
      const userId = url.pathname.split("/")[2];
      const state = owned.get(userId);
      if (!state) { response.writeHead(404).end(); return; }
      response.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({ count: state.memoryCount, requests: state.memoryOffsets }));
    } else if (request.method === "GET" && /^\/fixtures\/[^/]+\/settings$/.test(url.pathname)) {
      const state = owned.get(url.pathname.split("/")[2]);
      if (!state) { response.writeHead(404).end(); return; }
      const character = await state.api(`/characters/${state.characterId}`, undefined, "GET");
      const diary = await state.api("/settings/models/diary", undefined, "GET");
      const moment = await state.api("/settings/models/moment", undefined, "GET");
      response.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({ character, diary, moment }));
    } else if (request.method === "DELETE" && request.url.startsWith("/fixtures/")) {
      response.writeHead(remove(request.url.slice("/fixtures/".length)) ? 204 : 404).end();
    } else response.writeHead(404).end();
  } catch (error) { console.error(error.message); response.writeHead(500).end("Fixture failed"); }
});
server.listen(18082, "127.0.0.1", () => console.log("Native UI fixtures listening on 127.0.0.1:18082"));
for (const signal of ["SIGTERM", "SIGINT"]) process.on(signal, () => {
  for (const userId of owned.keys()) remove(userId);
  server.closeAllConnections();
  server.close();
});
