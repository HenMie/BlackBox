"use client";

import {
  AssistantRuntimeProvider,
  ExportedMessageRepository,
  useLocalRuntime,
  useRemoteThreadListRuntime,
  type AttachmentAdapter,
  type ChatModelAdapter,
  type CompleteAttachment,
  type ExportedMessageRepositoryItem,
  type RemoteThreadListAdapter,
  type ThreadAssistantMessagePart,
  type ThreadHistoryAdapter,
  type ThreadMessage,
  type ThreadMessageLike,
} from "@assistant-ui/react";
import type { AssistantStream, AssistantStreamChunk } from "assistant-stream";
import { useEffect, useMemo, useRef, type PropsWithChildren } from "react";
import { toast } from "sonner";

import { API_BASE, api, apiResponse } from "@/lib/api";
import { ingestAssistantDataPart } from "@/stores/chat-store";
import type {
  BlackBoxMessagePart,
  BlackBoxMessagePage,
  BlackBoxStoredMessage,
} from "@/lib/assistant-ui/protocol";

type ConversationRecord = Readonly<{
  id: string;
  title: string | null;
  status: "active" | "archived";
  updated_at: string;
  character_id: string;
}>;

type MediaAssetRecord = Readonly<{
  id: string;
  filename: string;
  mime_type: string;
}>;

function messageStatus(status: BlackBoxStoredMessage["status"]) {
  if (status === "running") return { type: "running" as const };
  if (status === "complete") {
    return { type: "complete" as const, reason: "stop" as const };
  }
  return {
    type: "incomplete" as const,
    reason:
      status === "cancelled" ? ("cancelled" as const) : ("error" as const),
  };
}

function toRuntimePart(part: BlackBoxMessagePart) {
  switch (part.type) {
    case "text":
    case "reasoning":
      return part;
    case "image":
      return {
        type: "image" as const,
        image: part.image,
        filename: part.filename,
        providerMetadata: part.provider_metadata,
      };
    case "file":
      return {
        type: "file" as const,
        data: part.data,
        filename: part.filename,
        mimeType: part.mime_type,
        providerMetadata: part.provider_metadata,
      };
    case "source":
      return part.source_type === "url"
        ? {
            type: "source" as const,
            sourceType: "url" as const,
            id: part.id,
            url: part.url ?? "",
            title: part.title,
          }
        : {
            type: "source" as const,
            sourceType: "document" as const,
            id: part.id,
            title: part.title ?? part.id,
            mediaType: "application/octet-stream",
          };
    case "tool-call":
      return {
        type: "tool-call" as const,
        toolCallId: part.tool_call_id,
        toolName: part.tool_name,
        args: part.args,
        result: part.result,
      };
    default:
      return {
        type: "data" as const,
        name: part.type.slice(5),
        data: part.data,
      };
  }
}

function toMessageLike(message: BlackBoxStoredMessage): ThreadMessageLike {
  const content = message.parts.map(toRuntimePart);
  return {
    id: message.id,
    role: message.role,
    content,
    createdAt: new Date(message.created_at),
    ...(message.role === "assistant" ? { status: messageStatus(message.status) } : {}),
    metadata: { custom: message.metadata },
  } as ThreadMessageLike;
}

function toStoredPart(part: ThreadMessage["content"][number]): BlackBoxMessagePart {
  switch (part.type) {
    case "text":
      return { type: "text", text: part.text };
    case "reasoning":
      return { type: "reasoning", text: part.text };
    case "image":
      return {
        type: "image",
        image: part.image,
        filename: part.filename,
        provider_metadata: part.providerMetadata,
      };
    case "file":
      return {
        type: "file",
        data: part.data,
        filename: part.filename,
        mime_type: part.mimeType,
        provider_metadata: part.providerMetadata,
      };
    case "data":
      return { type: `data-${part.name}`, data: part.data };
    case "source":
      return {
        type: "source",
        id: part.id,
        source_type: part.sourceType,
        title: part.title,
        url: part.sourceType === "url" ? part.url : undefined,
      };
    case "tool-call":
      return {
        type: "tool-call",
        tool_call_id: part.toolCallId,
        tool_name: part.toolName,
        args: part.args,
        result: part.result,
        status: part.result === undefined ? "running" : "complete",
      };
    default:
      throw new Error(`Unsupported assistant-ui message part: ${part.type}`);
  }
}

function storedStatus(message: ThreadMessage): BlackBoxStoredMessage["status"] {
  if (message.role !== "assistant") return "complete";
  if (message.status.type === "running") return "running";
  if (message.status.type === "complete") return "complete";
  return message.status.reason === "cancelled" ? "cancelled" : "incomplete";
}

function createHistoryAdapter(conversationId: string): ThreadHistoryAdapter {
  const persist = async (item: ExportedMessageRepositoryItem) => {
    await api(`/v1/conversations/${conversationId}/messages/${item.message.id}`, {
      method: "PUT",
      body: JSON.stringify({
        parent_id: item.parentId,
        role: item.message.role,
        parts: item.message.content.map(toStoredPart),
        metadata: item.message.metadata.custom,
        status: storedStatus(item.message),
        format_version: 1,
      }),
    });
  };

  return {
    async load() {
      const page = await api<BlackBoxMessagePage>(
        `/v1/conversations/${conversationId}/messages`,
      );
      return ExportedMessageRepository.fromBranchableArray(
        page.messages.map((message) => ({
          parentId: message.parent_id,
          message: toMessageLike(message),
        })),
        { headId: page.head_id },
      );
    },
    append: persist,
    update: persist,
    async delete(items) {
      await Promise.all(
        items.map((item) =>
          api(
            `/v1/conversations/${conversationId}/messages/${item.message.id}`,
            { method: "DELETE" },
          ),
        ),
      );
    },
  };
}

function parseStreamLine(line: string): { type: string; value: unknown } {
  const separator = line.indexOf(":");
  if (separator < 1) throw new Error(`Invalid assistant stream frame: ${line}`);
  return {
    type: line.slice(0, separator),
    value: JSON.parse(line.slice(separator + 1)),
  };
}

function createModelAdapter(conversationId: string): ChatModelAdapter {
  return {
    async *run(options) {
      const userMessage = [...options.messages]
        .reverse()
        .find((message) => message.role === "user");
      if (!userMessage) throw new Error("Cannot start a run without a user message");
      const assistantMessageId = options.unstable_assistantMessageId;
      if (!assistantMessageId) {
        throw new Error("assistant-ui did not provide an assistant message id");
      }

      const response = await apiResponse(`/v1/conversations/${conversationId}/runs`, {
        method: "POST",
        signal: options.abortSignal,
        body: JSON.stringify({
          parent_id: options.unstable_parentId ?? null,
          user_message_id: userMessage.id,
          assistant_message_id: assistantMessageId,
          parts: userMessage.content.map(toStoredPart),
          memory_enabled: true,
        }),
      });
      if (!response.body) throw new Error("Chat run returned an empty response body");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let pending = "";
      let content: ThreadAssistantMessagePart[] = [];
      let finished = false;

      const appendText = (type: "text" | "reasoning", delta: string) => {
        const last = content.at(-1);
        if (last?.type === type) {
          content = [
            ...content.slice(0, -1),
            { ...last, text: last.text + delta },
          ];
        } else {
          content = [...content, { type, text: delta }];
        }
      };

      while (!finished) {
        const { done, value } = await reader.read();
        pending += decoder.decode(value, { stream: !done });
        const lines = pending.split("\n");
        pending = done ? "" : (lines.pop() ?? "");
        for (const line of lines) {
          if (!line) continue;
          const frame = parseStreamLine(line);
          if (frame.type === "0") appendText("text", String(frame.value));
          else if (frame.type === "g") appendText("reasoning", String(frame.value));
          else if (frame.type === "aui-data") {
            const value = frame.value as { name: string; data: unknown };
            ingestAssistantDataPart(value.name, value.data);
            content = [...content, { type: "data", name: value.name, data: value.data }];
          } else if (frame.type === "3") {
            throw new Error(String(frame.value));
          } else if (frame.type === "d") {
            finished = true;
          }
          yield { content: [...content] };
        }
        if (done) break;
      }

      yield {
        content,
        status: { type: "complete", reason: "stop" },
      };
      window.dispatchEvent(new CustomEvent("blackbox:chat-run-complete", {
        detail: { conversationId },
      }));
      return;
    },
  };
}

const attachmentAdapter: AttachmentAdapter = {
  accept: "image/*,application/pdf,text/plain,text/markdown,text/csv,application/json",
  async add({ file }) {
    return {
      id: crypto.randomUUID(),
      type: file.type.startsWith("image/") ? "image" : "document",
      name: file.name,
      contentType: file.type,
      file,
      status: { type: "requires-action", reason: "composer-send" },
    };
  },
  async send(attachment) {
    const body = new FormData();
    body.append("file", attachment.file);
    const asset = await api<MediaAssetRecord>("/v1/media/upload", {
      method: "POST",
      body,
    });
    const providerMetadata = { blackbox: { media_asset_id: asset.id } };
    const mediaUrl = `${API_BASE}/v1/media/${asset.id}`;
    const content = asset.mime_type.startsWith("image/")
      ? [{ type: "image" as const, image: mediaUrl, filename: asset.filename, providerMetadata }]
      : [{
          type: "file",
          data: mediaUrl,
          filename: asset.filename,
          mimeType: asset.mime_type,
          sourceType: "url",
          providerMetadata,
        }];
    return { ...attachment, content, status: { type: "complete" } } as unknown as CompleteAttachment;
  },
  async remove() {},
};

function useThreadRuntime(conversationId: string) {
  const model = useMemo(() => createModelAdapter(conversationId), [conversationId]);
  const history = useMemo(() => createHistoryAdapter(conversationId), [conversationId]);
  return useLocalRuntime(model, {
    adapters: { history, attachments: attachmentAdapter },
  });
}

function titleStream(title: string): AssistantStream {
  return new ReadableStream<AssistantStreamChunk>({
    start(controller) {
      controller.enqueue({
        type: "part-start",
        path: [],
        part: { type: "text" },
      });
      controller.enqueue({ type: "text-delta", path: [0], textDelta: title });
      controller.enqueue({ type: "part-finish", path: [0] });
      controller.close();
    },
  });
}

function createThreadListAdapter(): RemoteThreadListAdapter {
  const threadCache = new Map<string, ConversationRecord>();
  return {
    async list() {
      const conversations = await api<ConversationRecord[]>("/v1/conversations?scope=all");
      for (const conversation of conversations) threadCache.set(conversation.id, conversation);
      return {
        threads: conversations.map((conversation) => ({
          remoteId: conversation.id,
          externalId: conversation.id,
          status: conversation.status === "archived" ? "archived" : "regular",
          title: conversation.title ?? undefined,
          lastMessageAt: new Date(conversation.updated_at),
          custom: { characterId: conversation.character_id },
        })),
      };
    },
    async rename(remoteId, newTitle) {
      await api(`/v1/conversations/${remoteId}`, {
        method: "PATCH",
        body: JSON.stringify({ title: newTitle }),
      });
    },
    async archive(remoteId) {
      await api(`/v1/conversations/${remoteId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "archived" }),
      });
    },
    async unarchive(remoteId) {
      await api(`/v1/conversations/${remoteId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "active" }),
      });
    },
    async delete(remoteId) {
      await api(`/v1/conversations/${remoteId}`, { method: "DELETE" });
    },
    async initialize() {
      throw new Error("请先从联系人列表选择角色并创建会话");
    },
    async generateTitle(_remoteId, messages) {
      const firstText = messages
        .filter((message) => message.role === "user")
        .flatMap((message) => message.content)
        .find((part) => part.type === "text");
      return titleStream(firstText?.type === "text" ? firstText.text.slice(0, 28) : "新对话");
    },
    async fetch(threadId) {
      const conversation = threadCache.get(threadId)
        ?? await api<ConversationRecord>(`/v1/conversations/${threadId}`);
      return {
        remoteId: conversation.id,
        externalId: conversation.id,
        status: conversation.status === "archived" ? "archived" : "regular",
        title: conversation.title ?? undefined,
        lastMessageAt: new Date(conversation.updated_at),
        custom: { characterId: conversation.character_id },
      };
    },
  };
}

export function BlackBoxAssistantRuntimeProvider({
  conversationId,
  onConversationIdChange,
  children,
}: PropsWithChildren<{
  conversationId: string;
  onConversationIdChange?: (conversationId: string | undefined) => void;
}>) {
  const adapter = useMemo(() => createThreadListAdapter(), []);
  const runtime = useRemoteThreadListRuntime({
    runtimeHook: function useConfiguredThreadRuntime() {
      return useThreadRuntime(conversationId);
    },
    adapter,
    threadId: conversationId,
    onThreadIdChange: onConversationIdChange,
  });

  const persistedHeadRef = useRef<string | null | undefined>(undefined);
  useEffect(() => {
    persistedHeadRef.current = undefined;
    return runtime.thread.subscribe(() => {
      const state = runtime.thread.getState();
      if (state.isRunning || state.isLoading) return;
      const headId = state.messages.at(-1)?.id ?? null;
      if (persistedHeadRef.current === undefined) {
        persistedHeadRef.current = headId;
        return;
      }
      if (persistedHeadRef.current === headId) return;
      const previousHead = persistedHeadRef.current;
      persistedHeadRef.current = headId;
      void api(`/v1/conversations/${conversationId}/branches/head`, {
        method: "POST",
        body: JSON.stringify({ message_id: headId }),
      }).catch(async (error) => {
        persistedHeadRef.current = previousHead;
        toast.error(error instanceof Error ? error.message : "分支切换失败");
        await runtime.threads.reloadMainThread();
      });
    });
  }, [conversationId, runtime]);

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
