"use client";

import { create } from "zustand";
import { api } from "@/lib/api";
import { connectSSE, type SSEEvent } from "@/lib/sse";
import type { FillInstruction } from "@/hooks/use-table-fill";
import { registerSessionReset } from "@/lib/session-reset";

const ERROR_LOAD_CONVERSATIONS = "Failed to load conversations";
const ERROR_LOAD_MESSAGES = "Failed to load messages";
const ERROR_LOAD_OLDER_MESSAGES = "Failed to load older messages";
const ERROR_SEND_MESSAGE = "Message send failed";
const ERROR_STREAM_CLOSED_BEFORE_ACCEPTANCE =
  "Message stream closed before the request was accepted";
const ERROR_REFRESH_MESSAGES = "Failed to refresh messages";
const ERROR_STREAM_TIMEOUT = "Message stream timed out after 240 seconds";
const INITIAL_MESSAGES_LIMIT = 10;
const PAGE_MESSAGES_LIMIT = 30;

// ---- 类型 ----

export interface Conversation {
  id: string;
  character_id: string;
  title: string | null;
  status: string;
  last_message_content: string | null;
  message_count: number;
  user_profile_id: string;
  user_profile_name: string;
  created_at: string;
  updated_at: string;
}

export type ConversationLoadResult = "applied" | "superseded";
export type MessageLoadResult = ConversationLoadResult;

export interface MediaAttachment {
  id: string;
  media_asset_id: string;
  mime_type: string;
  filename: string;
  display_order: number;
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
  metadata: Record<string, unknown> | null;
  thinking?: string | null;
  media: MediaAttachment[];
  created_at: string;
}

export interface SendMessagePayload {
  content?: string | null;
  parent_id?: string | null;
  sticker_id?: string | null;
  media_asset_ids?: string[];
}

export type SendMessageAcceptance =
  | { readonly status: "accepted" }
  | { readonly status: "rejected"; readonly error: string }
  | { readonly status: "not_started"; readonly reason: "busy" | "no_conversation" }
  | { readonly status: "cancelled" }
  | { readonly status: "superseded" };

export interface SendMessageReceipt {
  readonly acceptance: Promise<SendMessageAcceptance>;
}

interface MessagePageResponse {
  messages: Message[];
  next_cursor: string | null;
  has_more: boolean;
}

export interface ImageJobState {
  status: "pending" | "running" | "completed" | "failed";
  url?: string;
  width?: number;
  height?: number;
  error?: string;
}

export interface PromptInspectSection {
  key: string;
  content: string;
  char_count: number;
  token_estimate: number;
  message_count?: number;
}

export interface PromptInspectMessage {
  role: string;
  content: string;
  token_estimate: number;
}

export interface PromptInspectData {
  model_info: {
    provider: string;
    model: string;
    base_url?: string | null;
    temperature: number;
    max_tokens: number;
    top_p: number;
    token_estimate_mode?: string;
    token_estimate_source?: string;
    token_estimate_reason?: string | null;
  };
  sections: PromptInspectSection[];
  messages: PromptInspectMessage[];
  total_token_estimate: number;
}

export interface MemoryRecallStep {
  step: string;
  status: "running" | "completed" | "skipped" | "error";
  detail?: Record<string, unknown>;
  timestamp: string;
}

export interface MemoryRecallStatus {
  message_id?: string;
  steps: MemoryRecallStep[];
  current_step?: string;
  is_complete: boolean;
  // legacy fields preserved
  loaded_tables?: string[];
  vector_hit_count?: number;
  tables_loaded?: boolean;
}

export interface MemoryWriteStatus {
  message_id?: string;
  status?: string;
}

export interface MemoryStatus {
  recall?: MemoryRecallStatus;
  write?: MemoryWriteStatus;
  updatedAt: string | null;
}

export interface MemoryVisibility {
  recallVisible: boolean;
  writeVisible: boolean;
}

// Monotonic counter incremented after auto-fill writes.
// Components that display memory data can use this as a refresh trigger.
let _memoryVersion = 0;

const SSE_SAFETY_TIMEOUT_MS = 240_000;

type StreamChunkBuffer = {
  chunks: string;
  rafId: number | null;
  sessionId: number | null;
};

const contentChunkBuffer: StreamChunkBuffer = { chunks: "", rafId: null, sessionId: null };
const thinkingChunkBuffer: StreamChunkBuffer = { chunks: "", rafId: null, sessionId: null };
let conversationListRequestSeq = 0;
let messageListRequestSeq = 0;
let olderMessagesRequestSeq = 0;
let messageSetReplacementSeq = 0;
let activeMessageSetReplacementSeq: number | null = null;
let streamSessionId = 0;

function discardChunkBuffer(buffer: StreamChunkBuffer, expectedSessionId?: number) {
  if (expectedSessionId !== undefined && buffer.sessionId !== expectedSessionId) return;
  if (buffer.rafId !== null) {
    cancelAnimationFrame(buffer.rafId);
  }
  buffer.chunks = "";
  buffer.rafId = null;
  buffer.sessionId = null;
}

function discardPendingStreamChunks(expectedSessionId?: number) {
  discardChunkBuffer(contentChunkBuffer, expectedSessionId);
  discardChunkBuffer(thinkingChunkBuffer, expectedSessionId);
}

function flushChunkBuffer(
  buffer: StreamChunkBuffer,
  sessionId: number,
  append: (chunks: string) => void,
) {
  if (buffer.sessionId !== sessionId) return;
  const chunks = buffer.chunks;
  discardChunkBuffer(buffer, sessionId);
  if (chunks && streamSessionId === sessionId) append(chunks);
}

function enqueueStreamChunk(
  buffer: StreamChunkBuffer,
  sessionId: number,
  chunk: string,
  append: (chunks: string) => void,
) {
  if (buffer.sessionId !== sessionId) {
    discardChunkBuffer(buffer);
    buffer.sessionId = sessionId;
  }
  buffer.chunks += chunk;
  if (buffer.rafId === null) {
    buffer.rafId = requestAnimationFrame(() => {
      flushChunkBuffer(buffer, sessionId, append);
    });
  }
}

function cancelAndFlushStreamChunks(
  set: (fn: Partial<ChatState> | ((s: ChatState) => Partial<ChatState>)) => void,
  sessionId: number,
) {
  flushChunkBuffer(contentChunkBuffer, sessionId, (chunks) => {
    set((s) => ({ streamingContent: s.streamingContent + chunks }));
  });
  flushChunkBuffer(thinkingChunkBuffer, sessionId, (chunks) => {
    set((s) => ({ streamingThinking: s.streamingThinking + chunks }));
  });
}

function resolveStoreErrorMessage(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

function reportBranchPreloadFailure(scope: "loadMessages" | "reloadLatestMessages", error: unknown) {
  console.warn(`[chat-store] Branch preload failed during ${scope}:`, error);
}

function resolvedSendMessageReceipt(acceptance: SendMessageAcceptance): SendMessageReceipt {
  return { acceptance: Promise.resolve(acceptance) };
}

function createPendingSendMessageReceipt() {
  let settled = false;
  let settledResult: SendMessageAcceptance | null = null;
  let resolveAcceptance!: (acceptance: SendMessageAcceptance) => void;
  const acceptance = new Promise<SendMessageAcceptance>((resolve) => {
    resolveAcceptance = resolve;
  });

  return {
    receipt: { acceptance } satisfies SendMessageReceipt,
    isSettled: () => settled,
    isAccepted: () => settledResult?.status === "accepted",
    settle: (result: SendMessageAcceptance) => {
      if (settled) return;
      settled = true;
      settledResult = result;
      resolveAcceptance(result);
    },
  };
}

interface ChatState {
  // 会话列表
  conversations: Conversation[];
  conversationStatusFilter: "active" | "archived" | "all";
  currentConversationId: string | null;
  currentConversation: Conversation | null;

  // 消息
  messages: Message[];
  streamingMessageId: string | null;
  streamingContent: string;
  streamingThinking: string;

  // 生图任务状态
  imageJobs: Record<string, ImageJobState>;

  // AI 填表建议 (key = message_id)
  pendingTableEdits: Record<string, FillInstruction[]>;

  // Prompt inspect data (key = message_id)
  promptInspectData: Record<string, PromptInspectData>;

  // Token 用量 (最近一次 LLM 调用)
  lastTokenUsage: { provider: string; model: string; completion_tokens?: number } | null;

  // Memory recall/write status
  memoryStatus: MemoryStatus;
  memoryVisibility: MemoryVisibility;
  memoryVersion: number;

  // Branch cache
  branchCache: Record<string, Message[]>;
  branchCacheEpoch: number;
  branchCacheKeyVersions: Record<string, number>;

  // UI 状态
  loading: boolean;
  messageLoadError: string | null;
  conversationsLoading: boolean;
  conversationsError: string | null;
  sending: boolean;
  error: string | null;
  lastEventId: string | null;
  abortController: AbortController | null;

  // 分页状态
  hasOlderMessages: boolean;
  olderCursor: string | null;
  loadingOlder: boolean;
  olderMessagesError: string | null;

  // 操作
  loadConversations: (
    statusFilter?: "active" | "archived" | "all",
  ) => Promise<ConversationLoadResult>;
  fetchConversations: (
    statusFilter?: "active" | "archived" | "all",
  ) => Promise<Conversation[]>;
  createConversation: (characterId: string, title: string | undefined, userProfileId: string) => Promise<Conversation>;
  selectConversation: (
    id: string,
    conversation?: Conversation,
  ) => Promise<MessageLoadResult>;
  loadMessages: (conversationId: string) => Promise<MessageLoadResult>;
  sendMessage: (payload: SendMessagePayload) => Promise<SendMessageReceipt>;
  regenerateMessage: (messageId: string) => Promise<void>;
  editMessage: (messageId: string, content: string) => Promise<void>;
  deleteMessage: (messageId: string) => Promise<void>;
  deleteMessagesFrom: (messageId: string) => Promise<number>;
  switchBranch: (conversationId: string, messageId: string, parentId: string) => Promise<void>;
  getBranches: (conversationId: string, parentId: string | null) => Promise<Message[]>;
  cancelGeneration: () => void;
  stopStreaming: () => void;
  deleteConversation: (id: string) => Promise<void>;
  updateConversation: (id: string, data: { title?: string; status?: string; user_profile_id?: string }) => Promise<Conversation>;
  loadConversationsByCharacter: (characterId: string) => Promise<Conversation[]>;
  setMemoryVisibility: (visibility: Partial<MemoryVisibility>) => void;
  clearPendingTableEdits: (messageId: string) => void;
  loadOlderMessages: () => Promise<void>;
  reloadLatestMessages: (
    conversationId: string,
    expectedStreamSessionId?: number,
    preservedError?: string,
  ) => Promise<void>;
}

function canApplyConversationListResponse(requestSeq: number) {
  return requestSeq === conversationListRequestSeq;
}

function matchesConversationStatusFilter(
  conversation: Conversation,
  filter: ChatState["conversationStatusFilter"],
) {
  return filter === "all" || conversation.status === filter;
}

function reconcileConversation(
  conversations: Conversation[],
  updated: Conversation,
  filter: ChatState["conversationStatusFilter"],
) {
  const existingIndex = conversations.findIndex((conversation) => conversation.id === updated.id);
  if (!matchesConversationStatusFilter(updated, filter)) {
    return existingIndex === -1
      ? conversations
      : conversations.filter((conversation) => conversation.id !== updated.id);
  }
  if (existingIndex === -1) {
    return [updated, ...conversations];
  }
  return conversations.map((conversation, index) =>
    index === existingIndex ? { ...conversation, ...updated } : conversation
  );
}

function canApplyMessageListResponse(
  state: ChatState,
  requestSeq: number,
  conversationId: string,
) {
  return (
    requestSeq === messageListRequestSeq &&
    (state.currentConversationId === null || state.currentConversationId === conversationId)
  );
}

function canApplyOlderMessagesResponse(
  state: ChatState,
  requestSeq: number,
  conversationId: string,
) {
  return requestSeq === olderMessagesRequestSeq && state.currentConversationId === conversationId;
}

function isCurrentStreamSession(
  sessionId: number,
  conversationId: string,
  get: () => ChatState,
) {
  return streamSessionId === sessionId && get().currentConversationId === conversationId;
}

function canApplyLatestMessagesResponse(
  state: ChatState,
  requestSeq: number,
  conversationId: string,
  expectedStreamSessionId?: number,
) {
  return (
    canApplyMessageListResponse(state, requestSeq, conversationId) &&
    (expectedStreamSessionId === undefined || expectedStreamSessionId === streamSessionId)
  );
}

function invalidateAllBranchCache(state: ChatState) {
  return {
    branchCache: {},
    branchCacheEpoch: state.branchCacheEpoch + 1,
    branchCacheKeyVersions: {},
  };
}

function invalidateMessageRequests() {
  messageListRequestSeq += 1;
  olderMessagesRequestSeq += 1;
  messageSetReplacementSeq += 1;
  activeMessageSetReplacementSeq = null;
}

function clearedCurrentConversationState(state: ChatState): Partial<ChatState> {
  return {
    currentConversationId: null,
    currentConversation: null,
    messages: [],
    ...invalidateAllBranchCache(state),
    imageJobs: {},
    promptInspectData: {},
    streamingContent: "",
    streamingThinking: "",
    loading: false,
    messageLoadError: null,
    error: null,
    hasOlderMessages: false,
    olderCursor: null,
    loadingOlder: false,
    olderMessagesError: null,
  };
}

export const useChatStore = create<ChatState>((set, get) => ({
  conversations: [],
  conversationStatusFilter: "active",
  currentConversationId: null,
  currentConversation: null,
  messages: [],
  streamingMessageId: null,
  streamingContent: "",
  streamingThinking: "",
  imageJobs: {},
  pendingTableEdits: {},
  promptInspectData: {},
  lastTokenUsage: null,
  memoryStatus: { recall: { steps: [], is_complete: false }, updatedAt: null },
  memoryVisibility: { recallVisible: true, writeVisible: true },
  memoryVersion: 0,
  branchCache: {},
  branchCacheEpoch: 0,
  branchCacheKeyVersions: {},
  loading: false,
  messageLoadError: null,
  conversationsLoading: false,
  conversationsError: null,
  sending: false,
  error: null,
  lastEventId: null,
  abortController: null,
  hasOlderMessages: false,
  olderCursor: null,
  loadingOlder: false,
  olderMessagesError: null,

  loadConversations: async (statusFilter = "active") => {
    const requestSeq = conversationListRequestSeq + 1;
    conversationListRequestSeq = requestSeq;
    set({ conversationsLoading: true, conversationsError: null });
    try {
      const data = await get().fetchConversations(statusFilter);
      if (!canApplyConversationListResponse(requestSeq)) return "superseded";
      const stateBeforeRefresh = get();
      const currentConversationId = stateBeforeRefresh.currentConversationId;
      const refreshedCurrentConversation = currentConversationId
        ? data.find((conversation) => conversation.id === currentConversationId)
        : undefined;
      const previousCurrentConversation = currentConversationId
        ? (
            stateBeforeRefresh.currentConversation?.id === currentConversationId
              ? stateBeforeRefresh.currentConversation
              : stateBeforeRefresh.conversations.find(
                  (conversation) => conversation.id === currentConversationId,
                )
          )
        : undefined;
      const shouldCloseCurrent = Boolean(
        currentConversationId
        && !refreshedCurrentConversation
        && (
          !previousCurrentConversation
          || matchesConversationStatusFilter(previousCurrentConversation, statusFilter)
        ),
      );
      if (shouldCloseCurrent) {
        get().stopStreaming();
        invalidateMessageRequests();
      }
      set((state) => ({
        conversations: data,
        conversationStatusFilter: statusFilter,
        ...(shouldCloseCurrent
          ? clearedCurrentConversationState(state)
          : {
              currentConversation:
                refreshedCurrentConversation
                ?? previousCurrentConversation
                ?? null,
            }),
        conversationsError: null,
      }));
      return "applied";
    } catch (error) {
      if (!canApplyConversationListResponse(requestSeq)) return "superseded";
      set({
        conversationsError: resolveStoreErrorMessage(error, ERROR_LOAD_CONVERSATIONS),
      });
      throw error;
    } finally {
      if (canApplyConversationListResponse(requestSeq)) {
        set({ conversationsLoading: false });
      }
    }
  },

  fetchConversations: async (statusFilter = "active") => {
    const qs = new URLSearchParams();
    qs.set("status_filter", statusFilter);
    return api<Conversation[]>(`/v1/conversations?${qs.toString()}`);
  },

  createConversation: async (characterId, title, userProfileId) => {
    const conv = await api<Conversation>("/v1/conversations", {
      method: "POST",
      body: JSON.stringify({
        character_id: characterId,
        title,
        user_profile_id: userProfileId,
      }),
    });
    conversationListRequestSeq += 1;
    set((s) => ({
      conversations: matchesConversationStatusFilter(conv, s.conversationStatusFilter)
        ? [conv, ...s.conversations]
        : s.conversations,
      conversationsLoading: false,
    }));
    return conv;
  },

  selectConversation: async (id, conversation) => {
    const selectedConversation = conversation
      ?? get().conversations.find((candidate) => candidate.id === id)
      ?? (get().currentConversation?.id === id ? get().currentConversation : null);
    get().stopStreaming();
    set((s) => ({
      currentConversationId: id,
      currentConversation: selectedConversation,
      messages: [],
      streamingMessageId: null,
      streamingContent: "",
      streamingThinking: "",
      imageJobs: {},
      promptInspectData: {},
      lastTokenUsage: null,
      memoryStatus: { recall: { steps: [], is_complete: false }, updatedAt: null },
      ...invalidateAllBranchCache(s),
      error: null,
      hasOlderMessages: false,
      olderCursor: null,
      loadingOlder: false,
      messageLoadError: null,
      olderMessagesError: null,
    }));
    return get().loadMessages(id);
  },

  loadMessages: async (conversationId) => {
    const requestSeq = messageListRequestSeq + 1;
    messageListRequestSeq = requestSeq;
    const replacementSeq = messageSetReplacementSeq + 1;
    messageSetReplacementSeq = replacementSeq;
    activeMessageSetReplacementSeq = replacementSeq;
    olderMessagesRequestSeq += 1;
    set({
      loading: true,
      loadingOlder: false,
      messageLoadError: null,
      olderMessagesError: null,
    });
    try {
      const data = await api<MessagePageResponse>(
        `/v1/conversations/${conversationId}/messages?limit=${INITIAL_MESSAGES_LIMIT}`,
      );
      if (!canApplyMessageListResponse(get(), requestSeq, conversationId)) return "superseded";
      const extracted = extractPromptInspectFromMessages(data.messages);
      set((s) => ({
        messages: data.messages,
        hasOlderMessages: data.has_more,
        olderCursor: data.next_cursor,
        olderMessagesError: null,
        promptInspectData: { ...s.promptInspectData, ...extracted },
      }));
      // Prefetch branches for all messages with a parent
      const messagesWithParent = data.messages.filter(m => m.parent_id);
      const uniqueParentIds = [...new Set(messagesWithParent.map(m => m.parent_id!))];
      void Promise.all(
        uniqueParentIds.map(parentId => get().getBranches(conversationId, parentId))
      ).catch((error) => {
        reportBranchPreloadFailure("loadMessages", error);
      });
      return "applied";
    } catch (error) {
      if (!canApplyMessageListResponse(get(), requestSeq, conversationId)) return "superseded";
      set({
        messageLoadError: resolveStoreErrorMessage(error, ERROR_LOAD_MESSAGES),
      });
      throw error;
    } finally {
      if (activeMessageSetReplacementSeq === replacementSeq) {
        activeMessageSetReplacementSeq = null;
        set({ loading: false });
      }
    }
  },

  loadOlderMessages: async () => {
    const { olderCursor, hasOlderMessages, loadingOlder, currentConversationId } = get();
    if (
      !currentConversationId ||
      !hasOlderMessages ||
      !olderCursor ||
      activeMessageSetReplacementSeq !== null ||
      loadingOlder
    ) return;

    const requestConversationId = currentConversationId;
    const requestSeq = olderMessagesRequestSeq + 1;
    olderMessagesRequestSeq = requestSeq;
    set({ loadingOlder: true, olderMessagesError: null });
    try {
      const params = new URLSearchParams({
        before: olderCursor,
        limit: String(PAGE_MESSAGES_LIMIT),
      });
      const data = await api<MessagePageResponse>(
        `/v1/conversations/${requestConversationId}/messages?${params}`,
      );
      if (!canApplyOlderMessagesResponse(get(), requestSeq, requestConversationId)) return;
      const extracted = extractPromptInspectFromMessages(data.messages);
      set((s) => ({
        messages: [...data.messages, ...s.messages],
        hasOlderMessages: data.has_more,
        olderCursor: data.next_cursor,
        olderMessagesError: null,
        promptInspectData: { ...s.promptInspectData, ...extracted },
      }));
    } catch (error) {
      if (!canApplyOlderMessagesResponse(get(), requestSeq, requestConversationId)) return;
      set({
        olderMessagesError: resolveStoreErrorMessage(error, ERROR_LOAD_OLDER_MESSAGES),
      });
    } finally {
      if (canApplyOlderMessagesResponse(get(), requestSeq, requestConversationId)) {
        set({ loadingOlder: false });
      }
    }
  },

  reloadLatestMessages: async (conversationId, expectedStreamSessionId, preservedError) => {
    const requestSeq = messageListRequestSeq + 1;
    messageListRequestSeq = requestSeq;
    const replacementSeq = messageSetReplacementSeq + 1;
    messageSetReplacementSeq = replacementSeq;
    activeMessageSetReplacementSeq = replacementSeq;
    olderMessagesRequestSeq += 1;
    set({ loading: true, loadingOlder: false, olderMessagesError: null });
    try {
      const data = await api<MessagePageResponse>(
        `/v1/conversations/${conversationId}/messages?limit=${PAGE_MESSAGES_LIMIT}`,
      );
      if (!canApplyLatestMessagesResponse(
        get(),
        requestSeq,
        conversationId,
        expectedStreamSessionId,
      )) return;
      const extracted = extractPromptInspectFromMessages(data.messages);
      set((s) => {
        const newEarliest = data.messages[0]?.created_at;
        const olderMessages = newEarliest
          ? s.messages.filter((m) => m.created_at < newEarliest)
          : [];
        return {
          messages: [...olderMessages, ...data.messages],
          hasOlderMessages: olderMessages.length > 0 || data.has_more,
          olderCursor:
            olderMessages.length > 0
              ? (olderMessages[0]?.created_at ?? data.next_cursor)
              : data.next_cursor,
          messageLoadError: null,
          error: preservedError ?? null,
          promptInspectData: { ...s.promptInspectData, ...extracted },
        };
      });
      // Clear branch cache before prefetch so stale entries are discarded
      set((s) => invalidateAllBranchCache(s));
      const allMessages = get().messages;
      const messagesWithParent = allMessages.filter(m => m.parent_id);
      const uniqueParentIds = [...new Set(messagesWithParent.map(m => m.parent_id!))];
      void Promise.all(
        uniqueParentIds.map(parentId => get().getBranches(conversationId, parentId))
      ).catch((error) => {
        reportBranchPreloadFailure("reloadLatestMessages", error);
      });
    } catch (error) {
      if (!canApplyLatestMessagesResponse(
        get(),
        requestSeq,
        conversationId,
        expectedStreamSessionId,
      )) return;
      set({ error: resolveStoreErrorMessage(error, ERROR_REFRESH_MESSAGES) });
    } finally {
      if (activeMessageSetReplacementSeq === replacementSeq) {
        activeMessageSetReplacementSeq = null;
        set({ loading: false });
      }
    }
  },

  sendMessage: async (payload) => {
    if (get().sending) {
      return resolvedSendMessageReceipt({ status: "not_started", reason: "busy" });
    }
    const convId = get().currentConversationId;
    if (!convId) {
      return resolvedSendMessageReceipt({
        status: "not_started",
        reason: "no_conversation",
      });
    }
    discardPendingStreamChunks();
    const sessionId = ++streamSessionId;
    const acceptance = createPendingSendMessageReceipt();

    // 乐观添加用户消息到列表
    const optimisticUserMsg: Message = {
      id: `temp-${Date.now()}`,
      conversation_id: convId,
      parent_id: payload.parent_id ?? null,
      regen_group_id: null,
      role: "user",
      content: payload.content ?? null,
      is_active: true,
      is_deleted: false,
      metadata: null,
      media: [],
      created_at: new Date().toISOString(),
    };
    const removeUnacceptedOptimisticMessage = () => {
      if (acceptance.isSettled() && !acceptance.isAccepted()) {
        set((state) => ({
          messages: state.messages.filter((message) => message.id !== optimisticUserMsg.id),
        }));
      }
    };
    set((s) => ({
      messages: [...s.messages, optimisticUserMsg],
      sending: true,
      error: null,
      streamingContent: "",
      streamingThinking: "",
      lastEventId: null,
    }));

    const body: Record<string, unknown> = {};
    if (payload.content) body.content = payload.content;
    if (payload.parent_id) body.parent_id = payload.parent_id;
    if (payload.sticker_id) body.sticker_id = payload.sticker_id;
    if (payload.media_asset_ids?.length) body.media_asset_ids = payload.media_asset_ids;

    let safetyTimer: ReturnType<typeof setTimeout> | null = null;
    let terminalError: string | undefined;

    let controller: AbortController;
    try {
      controller = await connectSSE(
        `/v1/conversations/${convId}/messages`,
        body,
        {
          lastEventId: get().lastEventId || undefined,
          onOpen: () => {
            acceptance.settle({ status: "accepted" });
          },
          onEvent: (event) => {
            if (!isCurrentStreamSession(sessionId, convId, get)) return;
            if (event.event === "error" && typeof event.data.error === "string") {
              terminalError ??= event.data.error;
            }
            handleSSEEvent(event, set, get, sessionId);
          },
          onError: (error) => {
            if (!isCurrentStreamSession(sessionId, convId, get)) {
              acceptance.settle({ status: "superseded" });
              return;
            }
            if (safetyTimer) clearTimeout(safetyTimer);
            terminalError ??= resolveStoreErrorMessage(error, ERROR_SEND_MESSAGE);
            acceptance.settle({ status: "rejected", error: terminalError });
            removeUnacceptedOptimisticMessage();
            set({
              sending: false,
              error: terminalError,
            });
          },
          onClose: () => {
            if (safetyTimer) clearTimeout(safetyTimer);
            if (!isCurrentStreamSession(sessionId, convId, get)) {
              acceptance.settle({ status: "superseded" });
              return;
            }
            if (!acceptance.isSettled()) {
              terminalError ??= ERROR_STREAM_CLOSED_BEFORE_ACCEPTANCE;
              acceptance.settle({ status: "rejected", error: terminalError });
            }
            removeUnacceptedOptimisticMessage();
            discardPendingStreamChunks(sessionId);
            const reloadSessionId = ++streamSessionId;
            set({ sending: false, streamingMessageId: null, abortController: null });
            // 重新加载消息确保一致性
            get().reloadLatestMessages(convId, reloadSessionId, terminalError);
          },
        },
      );
    } catch (error) {
      const sendError = resolveStoreErrorMessage(error, ERROR_SEND_MESSAGE);
      acceptance.settle({ status: "rejected", error: sendError });
      removeUnacceptedOptimisticMessage();
      if (isCurrentStreamSession(sessionId, convId, get)) {
        set({ sending: false, error: sendError, abortController: null });
      }
      return acceptance.receipt;
    }

    if (!isCurrentStreamSession(sessionId, convId, get)) {
      acceptance.settle({ status: "superseded" });
      controller.abort();
      return acceptance.receipt;
    }
    if (acceptance.isSettled() && !get().sending) {
      controller.abort();
      set({ abortController: null });
      return acceptance.receipt;
    }
    controller.signal.addEventListener(
      "abort",
      () => {
        acceptance.settle({ status: "cancelled" });
        removeUnacceptedOptimisticMessage();
      },
      { once: true },
    );
    set({ abortController: controller });

    // Safety timeout: force-reset if sending stays true for >240s
    safetyTimer = setTimeout(() => {
      if (isCurrentStreamSession(sessionId, convId, get) && get().sending) {
        console.warn("[chat-store] SSE stream timeout after 240s, force-resetting");
        const timeoutError = terminalError ?? ERROR_STREAM_TIMEOUT;
        acceptance.settle({ status: "rejected", error: timeoutError });
        removeUnacceptedOptimisticMessage();
        get().stopStreaming();
        const reloadSessionId = streamSessionId;
        set({ sending: false, streamingMessageId: null, error: timeoutError });
        get().reloadLatestMessages(convId, reloadSessionId, timeoutError);
      }
    }, SSE_SAFETY_TIMEOUT_MS);
    return acceptance.receipt;
  },

  regenerateMessage: async (messageId) => {
    if (get().sending) return;
    const convId = get().currentConversationId;
    if (!convId) return;
    discardPendingStreamChunks();
    const sessionId = ++streamSessionId;

    set({ sending: true, error: null, streamingContent: "", streamingThinking: "" });

    let safetyTimer: ReturnType<typeof setTimeout> | null = null;
    let terminalError: string | undefined;

    let controller: AbortController;
    try {
      controller = await connectSSE(
        `/v1/conversations/messages/${messageId}/regenerate`,
        {},
        {
          onEvent: (event) => {
            if (!isCurrentStreamSession(sessionId, convId, get)) return;
            if (event.event === "error" && typeof event.data.error === "string") {
              terminalError ??= event.data.error;
            }
            handleSSEEvent(event, set, get, sessionId);
          },
          onError: (error) => {
            if (!isCurrentStreamSession(sessionId, convId, get)) return;
            if (safetyTimer) clearTimeout(safetyTimer);
            terminalError ??= resolveStoreErrorMessage(error, ERROR_SEND_MESSAGE);
            set({
              sending: false,
              error: terminalError,
            });
          },
          onClose: () => {
            if (safetyTimer) clearTimeout(safetyTimer);
            if (!isCurrentStreamSession(sessionId, convId, get)) return;
            discardPendingStreamChunks(sessionId);
            const reloadSessionId = ++streamSessionId;
            set({ sending: false, streamingMessageId: null, abortController: null });
            get().reloadLatestMessages(convId, reloadSessionId, terminalError);
          },
        },
      );
    } catch (error) {
      if (!isCurrentStreamSession(sessionId, convId, get)) return;
      terminalError ??= resolveStoreErrorMessage(error, ERROR_SEND_MESSAGE);
      discardPendingStreamChunks(sessionId);
      set({
        sending: false,
        streamingMessageId: null,
        error: terminalError,
        abortController: null,
      });
      return;
    }

    if (!isCurrentStreamSession(sessionId, convId, get)) {
      controller.abort();
      return;
    }
    set({ abortController: controller });

    // Safety timeout: force-reset if sending stays true for >240s
    safetyTimer = setTimeout(() => {
      if (isCurrentStreamSession(sessionId, convId, get) && get().sending) {
        console.warn("[chat-store] SSE stream timeout after 240s, force-resetting");
        const timeoutError = terminalError ?? ERROR_STREAM_TIMEOUT;
        get().stopStreaming();
        const reloadSessionId = streamSessionId;
        set({ sending: false, streamingMessageId: null, error: timeoutError });
        get().reloadLatestMessages(convId, reloadSessionId, timeoutError);
      }
    }, SSE_SAFETY_TIMEOUT_MS);
  },

  editMessage: async (messageId, content) => {
    const convId = get().currentConversationId;
    if (!convId) return;

    const updated = await api<Message>(
      `/v1/conversations/messages/${messageId}`,
      { method: "PATCH", body: JSON.stringify({ content }) },
    );
    set((s) => ({
      messages: s.messages.map((m) => (m.id === messageId ? { ...m, content: updated.content } : m)),
    }));
  },

  deleteMessage: async (messageId) => {
    const convId = get().currentConversationId;
    if (!convId) return;

    await api(`/v1/conversations/messages/${messageId}`, { method: "DELETE" });
    set((s) => ({
      messages: s.messages.filter((m) => m.id !== messageId),
    }));
  },

  deleteMessagesFrom: async (messageId) => {
    const convId = get().currentConversationId;
    if (!convId) return 0;
    const result = await api<{ deleted_count: number }>(
      `/v1/conversations/${convId}/messages/delete-from`,
      { method: "POST", body: JSON.stringify({ message_id: messageId }) },
    );
    const target = get().messages.find((m) => m.id === messageId);
    if (target) {
      set((s) => ({
        messages: s.messages.filter(
          (m) =>
            new Date(m.created_at).getTime() <
            new Date(target.created_at).getTime(),
        ),
      }));
    }
    return result.deleted_count;
  },

  switchBranch: async (conversationId, messageId, parentId) => {
    await api(`/v1/conversations/${conversationId}/branches/switch`, {
      method: "POST",
      body: JSON.stringify({ message_id: messageId }),
    });
    if (get().currentConversationId !== conversationId) return;
    // Invalidate branch cache for this parent so next load gets fresh data
    const cacheKey = `${conversationId}:${parentId}`;
    set((s) => {
      const newCache = { ...s.branchCache };
      delete newCache[cacheKey];
      return {
        branchCache: newCache,
        branchCacheKeyVersions: {
          ...s.branchCacheKeyVersions,
          [cacheKey]: (s.branchCacheKeyVersions[cacheKey] ?? 0) + 1,
        },
      };
    });
    await get().loadMessages(conversationId);
  },

  getBranches: async (conversationId, parentId) => {
    const cacheKey = `${conversationId}:${parentId}`;
    const requestState = get();
    const cached = requestState.branchCache[cacheKey];
    if (cached) return cached;
    const requestEpoch = requestState.branchCacheEpoch;
    const requestKeyVersion = requestState.branchCacheKeyVersions[cacheKey] ?? 0;

    const query = parentId ? `?parent_id=${parentId}` : "";
    const res = await api<Message[]>(`/v1/conversations/${conversationId}/branches${query}`);
    const responseState = get();
    if (
      (responseState.currentConversationId === null ||
        responseState.currentConversationId === conversationId) &&
      responseState.branchCacheEpoch === requestEpoch &&
      (responseState.branchCacheKeyVersions[cacheKey] ?? 0) === requestKeyVersion
    ) {
      set((s) => ({
        branchCache: { ...s.branchCache, [cacheKey]: res },
      }));
    }
    return res;
  },

  stopStreaming: () => {
    streamSessionId += 1;
    discardPendingStreamChunks();
    const controller = get().abortController;
    if (controller) {
      controller.abort();
    }
    set({ abortController: null, sending: false, streamingMessageId: null });
  },

  cancelGeneration: () => {
    const { abortController, sending } = get();
    if (!sending || !abortController) return;

    abortController.abort();
    set({ abortController: null });
  },

  setMemoryVisibility: (visibility: Partial<MemoryVisibility>) => {
    set((s) => {
      const nextVisibility: MemoryVisibility = {
        ...s.memoryVisibility,
        ...visibility,
      };
      return {
        memoryVisibility: nextVisibility,
        memoryStatus: {
          recall: nextVisibility.recallVisible
            ? (s.memoryStatus.recall ?? { steps: [], is_complete: false })
            : { steps: [], is_complete: false },
          write: nextVisibility.writeVisible ? s.memoryStatus.write : undefined,
          updatedAt: s.memoryStatus.updatedAt,
        },
      };
    });
  },

  clearPendingTableEdits: (messageId: string) => {
    set((s) => {
      const next = { ...s.pendingTableEdits };
      delete next[messageId];
      return { pendingTableEdits: next };
    });
  },

  deleteConversation: async (id) => {
    await api(`/v1/conversations/${id}`, { method: "DELETE" });
    conversationListRequestSeq += 1;
    const wasCurrent = get().currentConversationId === id;
    if (wasCurrent) {
      get().stopStreaming();
      invalidateMessageRequests();
    }
    set((s) => {
      return {
        conversations: s.conversations.filter((c) => c.id !== id),
        conversationsLoading: false,
        ...(wasCurrent ? clearedCurrentConversationState(s) : {}),
      };
    });
  },

  updateConversation: async (id, data) => {
    const updated = await api<Conversation>(`/v1/conversations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
    conversationListRequestSeq += 1;
    const stateBeforeUpdate = get();
    const currentConversationBeforeUpdate =
      stateBeforeUpdate.currentConversation
      ?? stateBeforeUpdate.conversations.find((conversation) => conversation.id === id);
    const shouldCloseCurrent = (
      stateBeforeUpdate.currentConversationId === id
      && currentConversationBeforeUpdate !== undefined
      && currentConversationBeforeUpdate !== null
      && matchesConversationStatusFilter(
        currentConversationBeforeUpdate,
        stateBeforeUpdate.conversationStatusFilter,
      )
      && !matchesConversationStatusFilter(
        updated,
        stateBeforeUpdate.conversationStatusFilter,
      )
    );
    if (shouldCloseCurrent) {
      get().stopStreaming();
      invalidateMessageRequests();
    }
    set((s) => ({
      conversations: reconcileConversation(
        s.conversations,
        updated,
        s.conversationStatusFilter,
      ),
      currentConversation:
        s.currentConversationId === id ? updated : s.currentConversation,
      conversationsLoading: false,
      ...(shouldCloseCurrent ? clearedCurrentConversationState(s) : {}),
    }));
    return updated;
  },

  loadConversationsByCharacter: async (characterId) => {
    const data = await api<Conversation[]>(
      `/v1/conversations?character_id=${characterId}&status_filter=all`
    );
    return data;
  },
}));

export function resetChatSession() {
  const state = useChatStore.getState();
  state.stopStreaming();
  conversationListRequestSeq += 1;
  invalidateMessageRequests();
  _memoryVersion = 0;
  useChatStore.setState({
    conversations: [],
    conversationStatusFilter: "active",
    currentConversationId: null,
    currentConversation: null,
    messages: [],
    streamingMessageId: null,
    streamingContent: "",
    streamingThinking: "",
    imageJobs: {},
    pendingTableEdits: {},
    promptInspectData: {},
    lastTokenUsage: null,
    memoryStatus: { recall: { steps: [], is_complete: false }, updatedAt: null },
    memoryVisibility: { recallVisible: true, writeVisible: true },
    memoryVersion: 0,
    branchCache: {},
    branchCacheEpoch: state.branchCacheEpoch + 1,
    branchCacheKeyVersions: {},
    loading: false,
    messageLoadError: null,
    conversationsLoading: false,
    conversationsError: null,
    sending: false,
    error: null,
    lastEventId: null,
    abortController: null,
    hasOlderMessages: false,
    olderCursor: null,
    loadingOlder: false,
    olderMessagesError: null,
  });
}

registerSessionReset(resetChatSession);

// ---- SSE 事件处理 ----

function handleSSEEvent(
  event: SSEEvent,
  set: (fn: Partial<ChatState> | ((s: ChatState) => Partial<ChatState>)) => void,
  get: () => ChatState,
  sessionId: number,
) {
  if (event.id) {
    set({ lastEventId: event.id });
  }

  switch (event.event) {
    case "message_start": {
      const msgId = event.data.message_id as string;
      set({
        streamingMessageId: msgId,
        streamingContent: "",
        streamingThinking: "",
        memoryStatus: {
          recall: { steps: [], is_complete: false },
          updatedAt: null,
        },
      });
      break;
    }
    case "content_chunk": {
      const chunk = event.data.content as string;
      enqueueStreamChunk(contentChunkBuffer, sessionId, chunk, (chunks) => {
        set((s) => ({ streamingContent: s.streamingContent + chunks }));
      });
      break;
    }
    case "thinking_chunk": {
      const chunk = event.data.content as string;
      enqueueStreamChunk(thinkingChunkBuffer, sessionId, chunk, (chunks) => {
        set((s) => ({ streamingThinking: s.streamingThinking + chunks }));
      });
      break;
    }
    case "memory_recall_progress": {
      if (!get().memoryVisibility.recallVisible) {
        break;
      }
      const step = event.data.step as string;
      const stepStatus = event.data.status as MemoryRecallStep["status"];
      const detail = event.data.detail as Record<string, unknown> | undefined;
      const msgId = event.data.message_id as string | undefined;
      const isDone = step === "done";

      set((s) => {
        const prevSteps = s.memoryStatus.recall?.steps ?? [];
        const newStep: MemoryRecallStep = {
          step,
          status: stepStatus,
          detail,
          timestamp: new Date().toISOString(),
        };
        return {
          memoryStatus: {
            ...s.memoryStatus,
            recall: {
              ...s.memoryStatus.recall,
              message_id: msgId ?? s.memoryStatus.recall?.message_id,
              steps: [...prevSteps, newStep],
              current_step: isDone ? undefined : step,
              is_complete: isDone,
            },
            updatedAt: new Date().toISOString(),
          },
        };
      });
      break;
    }
    case "memory_trigger": {
      if (!get().memoryVisibility.recallVisible) {
        break;
      }
      const loadedTables = toStringArray(event.data.loaded_tables);
      const vectorHitCount =
        typeof event.data.vector_hit_count === "number"
          ? event.data.vector_hit_count
          : undefined;
      const tablesLoaded =
        typeof event.data.tables_loaded === "boolean"
          ? event.data.tables_loaded
          : undefined;

      set((s) => ({
        memoryStatus: {
          ...s.memoryStatus,
          recall: {
            ...s.memoryStatus.recall,
            steps: s.memoryStatus.recall?.steps ?? [],
            is_complete: s.memoryStatus.recall?.is_complete ?? false,
            message_id:
              typeof event.data.message_id === "string"
                ? event.data.message_id
                : undefined,
            loaded_tables: loadedTables,
            vector_hit_count: vectorHitCount,
            tables_loaded: tablesLoaded,
          },
          updatedAt: new Date().toISOString(),
        },
      }));
      break;
    }
    case "memory_update": {
      if (!get().memoryVisibility.writeVisible) {
        break;
      }
      set((s) => ({
        memoryStatus: {
          ...s.memoryStatus,
          write: {
            message_id:
              typeof event.data.message_id === "string"
                ? event.data.message_id
                : undefined,
            status:
              typeof event.data.status === "string"
                ? event.data.status
                : undefined,
          },
          updatedAt: new Date().toISOString(),
        },
      }));
      break;
    }
    case "token_usage": {
      set({
        lastTokenUsage: {
          provider: event.data.provider as string,
          model: event.data.model as string,
          completion_tokens: event.data.completion_tokens as number | undefined,
        },
      });
      break;
    }
    case "error": {
      set({ error: event.data.error as string });
      break;
    }
    case "image_job": {
      const jobId = event.data.job_id as string;
      const status = event.data.status as ImageJobState["status"];
      set((s) => ({
        imageJobs: {
          ...s.imageJobs,
          [jobId]: {
            status,
            url: (event.data.url as string) || s.imageJobs[jobId]?.url,
            width: (event.data.width as number) || s.imageJobs[jobId]?.width,
            height: (event.data.height as number) || s.imageJobs[jobId]?.height,
            error: event.data.error as string | undefined,
          },
        },
      }));
      break;
    }
    case "table_edit_suggestion": {
      const payload = event.data as { message_id?: string; instructions?: FillInstruction[] };
      const edits = payload.instructions ?? [];
      const msgId = payload.message_id ?? get().streamingMessageId;
      if (msgId && edits.length > 0) {
        set((s) => ({
          pendingTableEdits: {
            ...s.pendingTableEdits,
            [msgId]: edits,
          },
        }));
      }
      break;
    }
    case "prompt_inspect": {
      const piMsgId = event.data.message_id as string;
      const piModelInfo = event.data.model_info;
      const piSections = event.data.sections;
      const piMessages = event.data.messages;
      const piTotal = event.data.total_token_estimate;
      if (
        piMsgId &&
        piModelInfo &&
        typeof piModelInfo === "object" &&
        Array.isArray(piSections) &&
        Array.isArray(piMessages) &&
        typeof piTotal === "number"
      ) {
        const inspectData: PromptInspectData = {
          model_info: piModelInfo as PromptInspectData["model_info"],
          sections: piSections as PromptInspectSection[],
          messages: piMessages as PromptInspectMessage[],
          total_token_estimate: piTotal,
        };
        set((s) => ({
          promptInspectData: {
            ...s.promptInspectData,
            [piMsgId]: inspectData,
          },
        }));
      }
      break;
    }
    case "done": {
      // Flush any remaining buffered chunks before finalizing
      cancelAndFlushStreamChunks(set, sessionId);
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
          thinking: state.streamingThinking || null,
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: new Date().toISOString(),
        };
        set((s) => ({
          messages: [...s.messages, finalMsg],
          streamingMessageId: null,
          streamingContent: "",
          streamingThinking: "",
        }));
      }
      break;
    }
  }
}

function toStringArray(value: unknown): string[] | undefined {
  if (!Array.isArray(value)) return undefined;
  return value.filter((item): item is string => typeof item === "string");
}

/**
 * Extract prompt_inspect data from message metadata for messages loaded from API.
 */
function extractPromptInspectFromMessages(messages: Message[]): Record<string, PromptInspectData> {
  const result: Record<string, PromptInspectData> = {};
  for (const msg of messages) {
    const pi = msg.metadata?.prompt_inspect as PromptInspectData | undefined;
    if (pi && pi.model_info && Array.isArray(pi.sections) && Array.isArray(pi.messages) && typeof pi.total_token_estimate === "number") {
      result[msg.id] = pi;
    }
  }
  return result;
}

/**
 * Increment the memory version counter so components displaying memory data
 * (e.g. MemoryHUD) know to re-fetch.  Can also update the write status.
 */
export function incrementMemoryVersion(writeStatus?: string) {
  _memoryVersion += 1;
  useChatStore.setState((s) => ({
    memoryVersion: _memoryVersion,
    memoryStatus: writeStatus
      ? {
          ...s.memoryStatus,
          write: { status: writeStatus },
          updatedAt: new Date().toISOString(),
        }
      : s.memoryStatus,
  }));
}
