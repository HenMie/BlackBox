import { describe, expect, it, vi } from "vitest";
import { decodeAssistantRun } from "@/lib/assistant-ui/stream";

function event(id: number, type: string, data: Record<string, unknown> = {}) {
  return `id: ${id}\nevent: ${type}\ndata: ${JSON.stringify({ protocol_version: 1, event_id: id, type, data: { message_id: "assistant", ...data } })}\n\n`;
}
const done = (id: number, status = "complete", finishReason = "stop") => event(id, "done", { status, finishReason });
function stream(text: string) {
  return new ReadableStream<Uint8Array<ArrayBuffer>>({ start(controller) {
    for (const byte of new TextEncoder().encode(text)) controller.enqueue(new Uint8Array([byte]));
    controller.close();
  } });
}

describe("Rust chat SSE decoder", () => {
  it("preserves split UTF-8 text, data events and explicit unknown usage", async () => {
    const callback = vi.fn();
    const updates = [];
    for await (const update of decodeAssistantRun(stream(
      event(1, "message_start") + event(2, "content_chunk", { content: "你好👋" })
      + event(3, "memory_retain", { status: "processing", operation_id: "op" })
      + event(4, "content_chunk", { content: "\n**世界**" })
      + event(5, "token_usage", { status: "unknown", prompt_tokens: null, completion_tokens: null }) + done(6),
    ), callback)) updates.push(update);
    expect(updates.at(-1)).toMatchObject({ status: { type: "complete" }, content: expect.arrayContaining([{ type: "text", text: "你好👋\n**世界**" }]), metadata: { custom: { usage_status: "unknown" } } });
    expect(callback).toHaveBeenCalledWith("memory-retain", expect.objectContaining({ operation_id: "op" }));
  });

  it("yields first text while the upstream remains open", async () => {
    let source!: ReadableStreamDefaultController<Uint8Array<ArrayBuffer>>;
    const body = new ReadableStream<Uint8Array<ArrayBuffer>>({ start(controller) { source = controller; } });
    const iterator = decodeAssistantRun(body, vi.fn());
    source.enqueue(new TextEncoder().encode(event(1, "content_chunk", { content: "first" })));
    expect((await iterator.next()).value).toMatchObject({ content: [{ text: "first" }], status: { type: "running" } });
    source.enqueue(new TextEncoder().encode(done(2)));
    source.close();
    expect((await iterator.next()).value).toMatchObject({ status: { type: "complete" } });
    await iterator.return();
  });

  it("retains partial text when the model fails", async () => {
    const updates = [];
    for await (const update of decodeAssistantRun(stream(event(1, "content_chunk", { content: "partial" })
      + event(2, "error", { error: "provider failed" }) + done(3, "error", "error")), vi.fn())) updates.push(update);
    expect(updates.at(-1)).toMatchObject({ status: { type: "incomplete", reason: "error", error: "provider failed" }, content: [{ text: "partial" }] });
  });

  it.each([
    event(1, "content_chunk", { content: "partial" }),
    event(1, "error", { error: "failure" }),
    "data: [DONE]\n\n", event(1, "done"), done(2),
    done(1).replace("event: done", "event: heartbeat"),
  ])("rejects missing or malformed terminal evidence", async (transcript) => {
    await expect(async () => { for await (const update of decodeAssistantRun(stream(transcript), vi.fn())) void update; }).rejects.toThrow();
  });
});
