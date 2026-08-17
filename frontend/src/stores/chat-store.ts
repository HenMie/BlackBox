"use client";

import { create } from "zustand";

import type { FillInstruction } from "@/hooks/use-table-fill";
import { api } from "@/lib/api";
import { registerSessionReset } from "@/lib/session-reset";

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

export interface MediaAttachment {
  id: string;
  media_asset_id: string;
  mime_type: string;
  filename: string;
  display_order: number;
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

type ConversationStatusFilter = "active" | "archived" | "all";

interface ChatShellState {
  conversations: Conversation[];
  conversationStatusFilter: ConversationStatusFilter;
  currentConversationId: string | null;
  currentConversation: Conversation | null;
  conversationsLoading: boolean;
  conversationsError: string | null;
  lastTokenUsage: { provider: string; model: string; completion_tokens?: number } | null;
  memoryStatus: MemoryStatus;
  memoryVisibility: MemoryVisibility;
  memoryVersion: number;
  imageJobs: Record<string, ImageJobState>;
  pendingTableEdits: Record<string, FillInstruction[]>;
  promptInspectData: Record<string, PromptInspectData>;
  loadConversations: (statusFilter?: ConversationStatusFilter) => Promise<ConversationLoadResult>;
  fetchConversations: (statusFilter?: ConversationStatusFilter) => Promise<Conversation[]>;
  createConversation: (
    characterId: string,
    title: string | undefined,
    userProfileId: string,
  ) => Promise<Conversation>;
  selectConversation: (
    id: string,
    conversation?: Conversation,
  ) => Promise<ConversationLoadResult>;
  deleteConversation: (id: string) => Promise<void>;
  updateConversation: (
    id: string,
    data: { title?: string; status?: string; user_profile_id?: string },
  ) => Promise<Conversation>;
  loadConversationsByCharacter: (characterId: string) => Promise<Conversation[]>;
  setMemoryVisibility: (visibility: Partial<MemoryVisibility>) => void;
  clearPendingTableEdits: (messageId: string) => void;
}

const initialMemoryStatus = (): MemoryStatus => ({
  recall: { steps: [], is_complete: false },
  updatedAt: null,
});

let conversationRequestSequence = 0;
let memoryVersion = 0;

function matchesFilter(conversation: Conversation, filter: ConversationStatusFilter) {
  return filter === "all" || conversation.status === filter;
}

function reconcileConversation(
  conversations: Conversation[],
  updated: Conversation,
  filter: ConversationStatusFilter,
) {
  const withoutUpdated = conversations.filter((conversation) => conversation.id !== updated.id);
  return matchesFilter(updated, filter) ? [updated, ...withoutUpdated] : withoutUpdated;
}

function resetConversationPresentation() {
  return {
    lastTokenUsage: null,
    memoryStatus: initialMemoryStatus(),
    imageJobs: {},
    pendingTableEdits: {},
    promptInspectData: {},
  };
}

export const useChatStore = create<ChatShellState>((set, get) => ({
  conversations: [],
  conversationStatusFilter: "active",
  currentConversationId: null,
  currentConversation: null,
  conversationsLoading: false,
  conversationsError: null,
  lastTokenUsage: null,
  memoryStatus: initialMemoryStatus(),
  memoryVisibility: { recallVisible: true, writeVisible: true },
  memoryVersion: 0,
  imageJobs: {},
  pendingTableEdits: {},
  promptInspectData: {},

  fetchConversations: async (statusFilter = "active") => {
    const query = new URLSearchParams({ status_filter: statusFilter });
    return api<Conversation[]>(`/v1/conversations?${query.toString()}`);
  },

  loadConversations: async (statusFilter = "active") => {
    const requestSequence = ++conversationRequestSequence;
    set({ conversationsLoading: true, conversationsError: null });
    try {
      const conversations = await get().fetchConversations(statusFilter);
      if (requestSequence !== conversationRequestSequence) return "superseded";
      const currentConversationId = get().currentConversationId;
      const currentConversation = currentConversationId
        ? conversations.find((conversation) => conversation.id === currentConversationId)
          ?? get().currentConversation
        : null;
      set({
        conversations,
        conversationStatusFilter: statusFilter,
        currentConversation,
        conversationsError: null,
      });
      return "applied";
    } catch (error) {
      if (requestSequence === conversationRequestSequence) {
        set({
          conversationsError:
            error instanceof Error ? error.message : "Failed to load conversations",
        });
      }
      throw error;
    } finally {
      if (requestSequence === conversationRequestSequence) {
        set({ conversationsLoading: false });
      }
    }
  },

  createConversation: async (characterId, title, userProfileId) => {
    const conversation = await api<Conversation>("/v1/conversations", {
      method: "POST",
      body: JSON.stringify({
        character_id: characterId,
        title,
        user_profile_id: userProfileId,
      }),
    });
    conversationRequestSequence += 1;
    set((state) => ({
      conversations: reconcileConversation(
        state.conversations,
        conversation,
        state.conversationStatusFilter,
      ),
      conversationsLoading: false,
    }));
    return conversation;
  },

  selectConversation: async (id, suppliedConversation) => {
    const knownConversation = suppliedConversation
      ?? get().conversations.find((conversation) => conversation.id === id)
      ?? (get().currentConversation?.id === id ? get().currentConversation : null);
    const conversation = knownConversation
      ?? await api<Conversation>(`/v1/conversations/${id}`);
    set({
      currentConversationId: id,
      currentConversation: conversation,
      ...resetConversationPresentation(),
    });
    return "applied";
  },

  deleteConversation: async (id) => {
    await api(`/v1/conversations/${id}`, { method: "DELETE" });
    conversationRequestSequence += 1;
    set((state) => ({
      conversations: state.conversations.filter((conversation) => conversation.id !== id),
      ...(state.currentConversationId === id
        ? {
            currentConversationId: null,
            currentConversation: null,
            ...resetConversationPresentation(),
          }
        : {}),
    }));
  },

  updateConversation: async (id, data) => {
    const updated = await api<Conversation>(`/v1/conversations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
    conversationRequestSequence += 1;
    set((state) => ({
      conversations: reconcileConversation(
        state.conversations,
        updated,
        state.conversationStatusFilter,
      ),
      currentConversation:
        state.currentConversationId === id ? updated : state.currentConversation,
    }));
    return updated;
  },

  loadConversationsByCharacter: async (characterId) => {
    const query = new URLSearchParams({ status_filter: "all", character_id: characterId });
    return api<Conversation[]>(`/v1/conversations?${query.toString()}`);
  },

  setMemoryVisibility: (visibility) => {
    set((state) => ({
      memoryVisibility: { ...state.memoryVisibility, ...visibility },
    }));
  },

  clearPendingTableEdits: (messageId) => {
    set((state) => {
      const pendingTableEdits = { ...state.pendingTableEdits };
      delete pendingTableEdits[messageId];
      return { pendingTableEdits };
    });
  },
}));

export function ingestAssistantDataPart(name: string, data: unknown) {
  if (!data || typeof data !== "object") return;
  const payload = data as Record<string, unknown>;
  const now = new Date().toISOString();

  if (name === "token-usage") {
    if (typeof payload.provider !== "string" || typeof payload.model !== "string") return;
    useChatStore.setState({
      lastTokenUsage: {
        provider: payload.provider,
        model: payload.model,
        completion_tokens:
          typeof payload.completion_tokens === "number"
            ? payload.completion_tokens
            : undefined,
      },
    });
    return;
  }

  if (name === "memory-write") {
    const state = useChatStore.getState();
    if (!state.memoryVisibility.writeVisible) return;
    useChatStore.setState({
      memoryStatus: {
        ...state.memoryStatus,
        write: {
          message_id: typeof payload.message_id === "string" ? payload.message_id : undefined,
          status: typeof payload.status === "string" ? payload.status : undefined,
        },
        updatedAt: now,
      },
    });
    return;
  }

  if (name === "memory-recall") {
    const state = useChatStore.getState();
    if (!state.memoryVisibility.recallVisible) return;
    const step = typeof payload.step === "string" ? payload.step : "recall";
    const status = ["running", "completed", "skipped", "error"].includes(
      String(payload.status),
    )
      ? payload.status as MemoryRecallStep["status"]
      : "running";
    const previous = state.memoryStatus.recall ?? { steps: [], is_complete: false };
    useChatStore.setState({
      memoryStatus: {
        ...state.memoryStatus,
        recall: {
          ...previous,
          message_id:
            typeof payload.message_id === "string" ? payload.message_id : previous.message_id,
          steps: [
            ...previous.steps,
            {
              step,
              status,
              detail:
                payload.detail && typeof payload.detail === "object"
                  ? payload.detail as Record<string, unknown>
                  : undefined,
              timestamp: now,
            },
          ],
          current_step: step === "done" ? undefined : step,
          is_complete: step === "done",
        },
        updatedAt: now,
      },
    });
    return;
  }

  if (name === "image-job" && typeof payload.job_id === "string") {
    useChatStore.setState((state) => ({
      imageJobs: {
        ...state.imageJobs,
        [payload.job_id as string]: {
          status: payload.status as ImageJobState["status"],
          url: typeof payload.url === "string" ? payload.url : undefined,
          width: typeof payload.width === "number" ? payload.width : undefined,
          height: typeof payload.height === "number" ? payload.height : undefined,
          error: typeof payload.error === "string" ? payload.error : undefined,
        },
      },
    }));
  }
}

export function incrementMemoryVersion(writeStatus?: string) {
  memoryVersion += 1;
  useChatStore.setState((state) => ({
    memoryVersion,
    memoryStatus: writeStatus
      ? {
          ...state.memoryStatus,
          write: { status: writeStatus },
          updatedAt: new Date().toISOString(),
        }
      : state.memoryStatus,
  }));
}

export function resetChatSession() {
  conversationRequestSequence += 1;
  memoryVersion = 0;
  useChatStore.setState({
    conversations: [],
    conversationStatusFilter: "active",
    currentConversationId: null,
    currentConversation: null,
    conversationsLoading: false,
    conversationsError: null,
    memoryVisibility: { recallVisible: true, writeVisible: true },
    memoryVersion: 0,
    ...resetConversationPresentation(),
  });
}

registerSessionReset(resetChatSession);
