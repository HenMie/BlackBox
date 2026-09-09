const http = require("node:http");
const { createCipheriv, randomBytes } = require("node:crypto");

async function controlledProvider(encryptionKey) {
  const key = Buffer.from(encryptionKey, "base64");
  if (key.length !== 32) throw new Error("Lifecycle fixtures require the isolated API encryption key");
  const nonce = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", key, nonce);
  const encryptedKey = Buffer.concat([
    nonce, cipher.update("native-lifecycle-test-only"), cipher.final(), cipher.getAuthTag(),
  ]).toString("base64");
  let calls = 0;
  const pending = new Map();
  const server = http.createServer(async (request, response) => {
    try {
      if (request.method !== "POST" || request.url !== "/v1/chat/completions") {
        throw new Error("Unexpected lifecycle provider route");
      }
      const chunks = [];
      for await (const chunk of request) chunks.push(chunk);
      const body = JSON.parse(Buffer.concat(chunks).toString());
      if (body.stream !== true || !Array.isArray(body.messages)) throw new Error("Expected streaming chat request");
      const number = ++calls;
      response.writeHead(200, { "Content-Type": "text/event-stream" });
      response.write(`data: ${JSON.stringify({ choices: [{ index: 0, delta: { content: `原生生命周期测试内容 ${number}` }, finish_reason: null }] })}\n\n`);
      pending.set(number, response);
      response.on("close", () => pending.delete(number));
    } catch (error) {
      console.error("Lifecycle provider:", error.message);
      response.writeHead(500).end("Invalid lifecycle test request");
    }
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  return {
    baseURL: `http://127.0.0.1:${server.address().port}/v1`, encryptedKey,
    snapshot: () => ({ calls, pending: [...pending.keys()] }),
    interrupt(number) {
      const response = pending.get(number);
      if (!response) throw new Error(`No pending lifecycle response ${number}`);
      pending.delete(number);
      response.end(`data: ${JSON.stringify({ error: { message: "Injected lifecycle stream failure" } })}\n\n`);
    },
    release(number) {
      const response = pending.get(number);
      if (!response) throw new Error(`No pending lifecycle response ${number}`);
      pending.delete(number);
      response.end(`data: ${JSON.stringify({ choices: [{ index: 0, delta: {}, finish_reason: "stop" }], usage: { prompt_tokens: 20, completion_tokens: 7, total_tokens: 27 } })}\n\ndata: [DONE]\n\n`);
    },
    close() { server.closeAllConnections(); server.close(); },
  };
}

module.exports = { controlledProvider };
