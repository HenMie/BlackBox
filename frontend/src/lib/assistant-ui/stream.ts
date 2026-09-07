import type { ChatModelRunResult, ThreadAssistantMessagePart } from "@assistant-ui/react";
import { EventSourceParserStream } from "eventsource-parser/stream";

export type AssistantDataPartHandler = (name: string, data: unknown) => void;

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("Invalid chat event object");
  }
  return value as Record<string, unknown>;
}

/** Decode the Rust protocol v1 contract; EOF never substitutes for committed done. */
export async function* decodeAssistantRun(
  body: ReadableStream<Uint8Array<ArrayBuffer>>,
  onDataPart: AssistantDataPartHandler,
  expectedMessageId?: string,
): AsyncGenerator<ChatModelRunResult> {
  const reader = body
    .pipeThrough(new TextDecoderStream("utf-8", { fatal: true }))
    .pipeThrough(new EventSourceParserStream({ onError: "terminate" }))
    .getReader();
  let sequence = 0;
  let messageId = expectedMessageId;
  let text = "";
  let error: string | undefined;
  let dataParts: ThreadAssistantMessagePart[] = [];
  let metadata: Record<string, unknown> = {};
  const content = (): ThreadAssistantMessagePart[] => [
    ...(text ? [{ type: "text" as const, text }] : []), ...dataParts,
  ];
  try {
    while (true) {
      const frame = await reader.read();
      if (frame.done) throw new Error("Chat stream ended before its committed done event");
      const envelope = object(JSON.parse(frame.value.data));
      if (envelope.protocol_version !== 1 || envelope.event_id !== sequence + 1
        || frame.value.id !== String(envelope.event_id) || frame.value.event !== envelope.type) {
        throw new Error("Chat stream event version, type, or sequence mismatch");
      }
      sequence += 1;
      const data = object(envelope.data);
      const type = envelope.type;
      if (typeof type !== "string") throw new Error("Chat stream event has no type");
      if (["message_start", "content_chunk", "error", "done"].includes(type)) {
        if (typeof data.message_id !== "string" || !data.message_id
          || (messageId !== undefined && messageId !== data.message_id)) {
          throw new Error("Chat stream message ownership mismatch");
        }
        messageId = data.message_id;
      }
      if (type === "heartbeat") continue;
      if (type === "message_start") {
        yield { content: content(), status: { type: "running" } };
      } else if (type === "content_chunk") {
        if (typeof data.content !== "string") throw new Error("Chat content delta is not text");
        text += data.content;
        yield { content: content(), status: { type: "running" }, metadata: { custom: metadata } };
      } else if (type === "error") {
        if (typeof data.error !== "string") throw new Error("Chat error event has no explanation");
        error = data.error;
        metadata = { ...metadata, stream_error: { code: data.code, message: error } };
      } else if (type === "done") {
        const status = data.status;
        const reason = data.finishReason;
        if (typeof reason !== "string" || !reason
          || !["complete", "error", "incomplete", "cancelled"].includes(String(status))
          || (status === "error") !== (reason === "error")
          || (status === "incomplete") !== (reason === "interrupted")
          || (status === "cancelled") !== (reason === "cancelled")
          || (status === "complete" && error !== undefined)) {
          throw new Error("Chat done event has an invalid terminal state");
        }
        yield {
          content: content(),
          status: status === "complete"
            ? { type: "complete", reason: "stop" }
            : { type: "incomplete", reason: status === "cancelled" ? "cancelled" : "error", error: error ?? String(status) },
          metadata: { custom: { ...metadata, finish_reason: reason } },
        };
        return;
      } else {
        const name = type.replaceAll("_", "-");
        onDataPart(name, data);
        dataParts = [...dataParts.filter((part) => part.type !== "data" || part.name !== name), { type: "data", name, data }];
        metadata = { ...metadata, [type]: data };
        if (type === "token_usage") metadata = { ...metadata, usage_status: data.status };
        yield { content: content(), status: { type: "running" }, metadata: { custom: metadata } };
      }
    }
  } finally {
    await reader.cancel();
    reader.releaseLock();
  }
}
