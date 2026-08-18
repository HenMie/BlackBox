import {
  DataStreamEncoder,
  type AssistantStreamChunk,
} from "assistant-stream";
import { describe, expect, it, vi } from "vitest";

import { decodeAssistantRun } from "@/lib/assistant-ui/stream";

function encodedStream(chunks: readonly AssistantStreamChunk[]) {
  return new ReadableStream<AssistantStreamChunk>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  }).pipeThrough(new DataStreamEncoder());
}

describe("assistant-ui stream decoder", () => {
  it("decodes reasoning, text, and data through assistant-stream", async () => {
    const onDataPart = vi.fn();
    const updates = [];
    const body = encodedStream([
      { type: "part-start", path: [], part: { type: "reasoning" } },
      { type: "text-delta", path: [0], textDelta: "思考" },
      { type: "part-finish", path: [0] },
      { type: "part-start", path: [], part: { type: "text" } },
      { type: "text-delta", path: [1], textDelta: "你好" },
      { type: "part-finish", path: [1] },
      {
        type: "part-start",
        path: [],
        part: {
          type: "data",
          name: "memory-recall",
          data: { status: "completed" },
        },
      },
      { type: "part-finish", path: [2] },
      {
        type: "part-start",
        path: [],
        part: {
          type: "data",
          name: "memory-retain",
          data: { status: "completed", operation_id: "operation-1" },
        },
      },
      { type: "part-finish", path: [3] },
      {
        type: "message-finish",
        path: [],
        finishReason: "stop",
        usage: { inputTokens: 3, outputTokens: 2 },
      },
    ]);

    for await (const update of decodeAssistantRun(body, onDataPart)) {
      updates.push(update);
    }

    expect(onDataPart).toHaveBeenCalledTimes(2);
    expect(onDataPart).toHaveBeenCalledWith("memory-recall", {
      status: "completed",
    });
    expect(onDataPart).toHaveBeenCalledWith("memory-retain", {
      status: "completed",
      operation_id: "operation-1",
    });
    expect(updates.at(-1)).toMatchObject({
      status: { type: "complete", reason: "stop" },
      content: [
        { type: "reasoning", text: "思考" },
        { type: "text", text: "你好" },
        {
          type: "data",
          name: "memory-recall",
          data: { status: "completed" },
        },
        {
          type: "data",
          name: "memory-retain",
          data: { status: "completed", operation_id: "operation-1" },
        },
      ],
    });
  });

  it("surfaces protocol error frames as an incomplete run", async () => {
    const updates = [];
    const body = encodedStream([
      { type: "part-start", path: [], part: { type: "text" } },
      { type: "text-delta", path: [0], textDelta: "partial" },
      { type: "error", path: [], error: "provider failed" },
    ]);

    for await (const update of decodeAssistantRun(body, vi.fn())) {
      updates.push(update);
    }

    expect(updates.at(-1)).toMatchObject({
      status: { type: "incomplete", reason: "error" },
      content: [{ type: "text", text: "partial" }],
    });
  });
});
