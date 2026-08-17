import type {
  ChatModelRunResult,
  ThreadAssistantMessagePart,
} from "@assistant-ui/react";
import {
  AssistantMessageAccumulator,
  DataStreamDecoder,
  type AssistantMessage,
  type AssistantStreamChunk,
} from "assistant-stream";

export type AssistantDataPartHandler = (name: string, data: unknown) => void;

function toThreadPart(
  part: AssistantMessage["parts"][number],
): ThreadAssistantMessagePart {
  switch (part.type) {
    case "text":
    case "reasoning":
    case "source":
    case "file":
    case "data":
      return part;
    case "tool-call":
      return {
        type: "tool-call",
        toolCallId: part.toolCallId,
        toolName: part.toolName,
        args: part.args,
        argsText: part.argsText,
        result: part.result,
        isError: part.isError,
        artifact: part.artifact,
        timing: part.timing,
        modelContent: part.modelContent,
        parentId: part.parentId,
      };
  }
}

function toRunResult(message: AssistantMessage): ChatModelRunResult {
  return {
    content: message.parts.map(toThreadPart),
    status: message.status,
    metadata: {
      unstable_state: message.metadata.unstable_state,
      unstable_annotations: message.metadata.unstable_annotations,
      unstable_data: message.metadata.unstable_data,
      steps: message.metadata.steps,
      timing: message.metadata.timing,
      custom: message.metadata.custom,
    },
  };
}

export async function* decodeAssistantRun(
  body: ReadableStream<Uint8Array<ArrayBuffer>>,
  onDataPart: AssistantDataPartHandler,
): AsyncGenerator<ChatModelRunResult> {
  const observedChunks = body
    .pipeThrough(new DataStreamDecoder())
    .pipeThrough(
      new TransformStream<AssistantStreamChunk, AssistantStreamChunk>({
        transform(chunk, controller) {
          if (chunk.type === "part-start" && chunk.part.type === "data") {
            onDataPart(chunk.part.name, chunk.part.data);
          }
          controller.enqueue(chunk);
        },
      }),
    );

  const messages = observedChunks.pipeThrough(new AssistantMessageAccumulator());
  const reader = messages.getReader();
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      yield toRunResult(value);
    }
  } finally {
    reader.releaseLock();
  }
}
