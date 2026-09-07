"use client";

import { create } from "zustand";

import { api } from "@/lib/api";
import { fetchConversationList } from "@/lib/conversations";
import { registerSessionReset } from "@/lib/session-reset";
import type { GenerationConfig } from "@/hooks/use-providers";

export interface Conversation {
  id: string;
  character_id: string;
  title: string | null;
  status: string;
  last_message_content: string | null;
  message_count: number;
  user_profile_id: string;
  user_profile_name: string;
  model_preset_id: string | null;
  preset_name: string | null;
  provider: string | null;
  model: string | null;
  generation_config: GenerationConfig;
  model_configuration_invalidated_at: string | null;
  model_available: boolean;
  created_at: string;
  updated_at: string;
}

export type ConversationLoadResult = "applied" | "superseded";

type ConversationStatusFilter = "active" | "archived" | "all";

export interface PromptContextUsage {
  system_tokens: number;
  tools_tokens: number;
  messages_tokens: number;
  total_prompt_tokens: number;
  estimation_mode: string;
}

interface ChatShellState {
  conversations: Conversation[];
  conversationStatusFilter: ConversationStatusFilter;
  currentConversationId: string | null;
  currentConversation: Conversation | null;
  conversationsLoading: boolean;
  conversationsError: string | null;
  lastContextUsage: PromptContextUsage | null;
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
    data: {
      title?: string;
      status?: string;
      user_profile_id?: string;
      model_preset_id?: string | null;
      generation_config?: GenerationConfig;
    },
  ) => Promise<Conversation>;
  loadConversationsByCharacter: (characterId: string) => Promise<Conversation[]>;
}

let conversationRequestSequence = 0;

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
    lastContextUsage: null,
  };
}

export const useChatStore = create<ChatShellState>((set, get) => ({
  conversations: [],
  conversationStatusFilter: "active",
  currentConversationId: null,
  currentConversation: null,
  conversationsLoading: false,
  conversationsError: null,
  lastContextUsage: null,

  fetchConversations: async (statusFilter = "active") => {
    const query = new URLSearchParams({ status_filter: statusFilter });
    return fetchConversationList<Conversation>(query);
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
      headers: { "Idempotency-Key": crypto.randomUUID() },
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
      ...(state.currentConversationId === id && data.model_preset_id !== undefined
        ? resetConversationPresentation()
        : {}),
    }));
    return updated;
  },

  loadConversationsByCharacter: async (characterId) => {
    const query = new URLSearchParams({ status_filter: "all", character_id: characterId });
    return fetchConversationList<Conversation>(query);
  },

}));

function isPromptContextUsage(value: unknown): value is PromptContextUsage {
  if (!value || typeof value !== "object") return false;
  const usage = value as Record<string, unknown>;
  return (
    typeof usage.system_tokens === "number" &&
    typeof usage.tools_tokens === "number" &&
    typeof usage.messages_tokens === "number" &&
    typeof usage.total_prompt_tokens === "number" &&
    typeof usage.estimation_mode === "string"
  );
}

export function ingestAssistantDataPart(
  name: string,
  data: unknown,
  conversationId?: string,
) {
  if (!data || typeof data !== "object") return;
  if (
    conversationId !== undefined &&
    useChatStore.getState().currentConversationId !== conversationId
  ) {
    return;
  }
  const payload = data as Record<string, unknown>;
  if (name === "prompt-inspect" && isPromptContextUsage(payload.context_usage)) {
    useChatStore.setState({ lastContextUsage: payload.context_usage });
    return;
  }
}

export function resetChatSession() {
  conversationRequestSequence += 1;
  useChatStore.setState({
    conversations: [],
    conversationStatusFilter: "active",
    currentConversationId: null,
    currentConversation: null,
    conversationsLoading: false,
    conversationsError: null,
    ...resetConversationPresentation(),
  });
}

registerSessionReset(resetChatSession);
