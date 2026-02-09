"use client";

import { create } from "zustand";
import { api } from "@/lib/api";
import { connectSSE, type SSEEvent } from "@/lib/sse";

// ---- 类型 ----

export interface Conversation {
  id: string;
  character_id: string;
  title: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  parent_id: string | null;
  regen_group_id: string | null;
  role: "user" | "assistant" | "system";
  content: string | null;
  is_active: boolean;
  is_deleted: boolean;
  created_at: string;
}

interface ChatState {
  // 会话列表
  conversations: Conversation[];
  currentConversationId: string | null;

  // 消息
  messages: Message[];
  streamingMessageId: string | null;
  streamingContent: string;

  // UI 状态
  loading: boolean;
  sending: boolean;
  error: string | null;
  lastEventId: string | null;
  abortController: AbortController | null;

  // 操作
  loadConversations: () => Promise<void>;
  createConversation: (characterId: string, title?: string) => Promise<Conversation>;
  selectConversation: (id: string) => Promise<void>;
  loadMessages: (conversationId: string) => Promise<void>;
  sendMessage: (content: string, parentId?: string | null) => Promise<void>;
  regenerateMessage: (messageId: string) => Promise<void>;
  editMessage: (messageId: string, content: string) => Promise<void>;
  deleteMessage: (messageId: string) => Promise<void>;
  switchBranch: (conversationId: string, messageId: string) => Promise<void>;
  getBranches: (conversationId: string, parentId: string | null) => Promise<Message[]>;
  stopStreaming: () => void;
}

export const useChatStore = create<ChatState>((set, get) => ({
  conversations: [],
  currentConversationId: null,
  messages: [],
  streamingMessageId: null,
  streamingContent: "",
  loading: false,
  sending: false,
  error: null,
  lastEventId: null,
  abortController: null,

  loadConversations: async () => {
    set({ loading: true, error: null });
    try {
      const data = await api<Conversation[]>("/v1/conversations");
      set({ conversations: data });
    } catch (err) {
      set({ error: String(err) });
    } finally {
      set({ loading: false });
    }
  },

  createConversation: async (characterId, title) => {
    const conv = await api<Conversation>("/v1/conversations", {
      method: "POST",
      body: JSON.stringify({ character_id: characterId, title }),
    });
    set((s) => ({ conversations: [conv, ...s.conversations] }));
    return conv;
  },

  selectConversation: async (id) => {
    get().stopStreaming();
    set({ currentConversationId: id, messages: [], streamingMessageId: null, streamingContent: "" });
    await get().loadMessages(id);
  },

  loadMessages: async (conversationId) => {
    set({ loading: true, error: null });
    try {
      const data = await api<Message[]>(`/v1/conversations/${conversationId}/messages`);
      set({ messages: data });
    } catch (err) {
      set({ error: String(err) });
    } finally {
      set({ loading: false });
    }
  },

  sendMessage: async (content, parentId) => {
    const convId = get().currentConversationId;
    if (!convId) return;

    // 乐观添加用户消息到列表
    const optimisticUserMsg: Message = {
      id: `temp-${Date.now()}`,
      conversation_id: convId,
      parent_id: parentId ?? null,
      regen_group_id: null,
      role: "user",
      content,
      is_active: true,
      is_deleted: false,
      created_at: new Date().toISOString(),
    };
    set((s) => ({
      messages: [...s.messages, optimisticUserMsg],
      sending: true,
      error: null,
      streamingContent: "",
    }));

    const body: Record<string, unknown> = { content };
    if (parentId !== undefined && parentId !== null) {
      body.parent_id = parentId;
    }

    const controller = await connectSSE(
      `/v1/conversations/${convId}/messages`,
      body,
      {
        lastEventId: get().lastEventId || undefined,
        onEvent: (event) => handleSSEEvent(event, set, get),
        onError: (err) => {
          set({ sending: false, error: err.message });
        },
        onClose: () => {
          set({ sending: false, streamingMessageId: null });
          // 重新加载消息确保一致性
          get().loadMessages(convId);
        },
      },
    );

    set({ abortController: controller });
  },

  regenerateMessage: async (messageId) => {
    const convId = get().currentConversationId;
    if (!convId) return;

    set({ sending: true, error: null, streamingContent: "" });

    const controller = await connectSSE(
      `/v1/conversations/messages/${messageId}/regenerate`,
      {},
      {
        onEvent: (event) => handleSSEEvent(event, set, get),
        onError: (err) => {
          set({ sending: false, error: err.message });
        },
        onClose: () => {
          set({ sending: false, streamingMessageId: null });
          get().loadMessages(convId);
        },
      },
    );

    set({ abortController: controller });
  },

  editMessage: async (messageId, content) => {
    const convId = get().currentConversationId;
    if (!convId) return;

    set({ sending: true, error: null, streamingContent: "" });

    const controller = await connectSSE(
      `/v1/conversations/messages/${messageId}`,
      { content },
      {
        onEvent: (event) => handleSSEEvent(event, set, get),
        onError: (err) => {
          set({ sending: false, error: err.message });
        },
        onClose: () => {
          set({ sending: false, streamingMessageId: null });
          get().loadMessages(convId);
        },
      },
    );

    set({ abortController: controller });
  },

  deleteMessage: async (messageId) => {
    const convId = get().currentConversationId;
    if (!convId) return;

    await api(`/v1/conversations/messages/${messageId}`, { method: "DELETE" });
    set((s) => ({
      messages: s.messages.filter((m) => m.id !== messageId),
    }));
  },

  switchBranch: async (conversationId, messageId) => {
    await api(`/v1/conversations/${conversationId}/branches/switch`, {
      method: "POST",
      body: JSON.stringify({ message_id: messageId }),
    });
    await get().loadMessages(conversationId);
  },

  getBranches: async (conversationId, parentId) => {
    const query = parentId ? `?parent_id=${parentId}` : "";
    return api<Message[]>(`/v1/conversations/${conversationId}/branches${query}`);
  },

  stopStreaming: () => {
    const controller = get().abortController;
    if (controller) {
      controller.abort();
      set({ abortController: null, sending: false, streamingMessageId: null });
    }
  },
}));

// ---- SSE 事件处理 ----

function handleSSEEvent(
  event: SSEEvent,
  set: (fn: Partial<ChatState> | ((s: ChatState) => Partial<ChatState>)) => void,
  get: () => ChatState,
) {
  if (event.id) {
    set({ lastEventId: event.id });
  }

  switch (event.event) {
    case "message_start": {
      const msgId = event.data.message_id as string;
      set({ streamingMessageId: msgId, streamingContent: "" });
      break;
    }
    case "content_chunk": {
      const chunk = event.data.content as string;
      set((s) => ({ streamingContent: s.streamingContent + chunk }));
      break;
    }
    case "token_usage": {
      // 可在此记录使用量，暂不处理
      break;
    }
    case "error": {
      set({ error: event.data.error as string });
      break;
    }
    case "done": {
      // 流完成，将流式内容合并为正式消息
      const state = get();
      if (state.streamingMessageId) {
        const finalMsg: Message = {
          id: state.streamingMessageId,
          conversation_id: state.currentConversationId || "",
          parent_id: null,
          regen_group_id: null,
          role: "assistant",
          content: state.streamingContent,
          is_active: true,
          is_deleted: false,
          created_at: new Date().toISOString(),
        };
        set((s) => ({
          messages: [...s.messages, finalMsg],
          streamingMessageId: null,
          streamingContent: "",
        }));
      }
      break;
    }
  }
}
