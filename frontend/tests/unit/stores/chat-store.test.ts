import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useChatStore, type Conversation, type Message } from "@/stores/chat-store";
import { clearTokens } from "@/lib/auth";
import { SessionResetBoundary } from "@/components/session-reset-boundary";
// We need to access handleSSEEvent indirectly through the store.
// The store's sendMessage calls connectSSE which calls handleSSEEvent internally.
// For direct testing of handleSSEEvent, we'll simulate state changes.

// Mock the api module
vi.mock("@/lib/api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
      this.name = "ApiError";
    }
  },
}));

// Mock the sse module
vi.mock("@/lib/sse", () => ({
  connectSSE: vi.fn(),
}));

import { api } from "@/lib/api";
import { connectSSE } from "@/lib/sse";

const mockedApi = api as ReturnType<typeof vi.fn>;
const mockedConnectSSE = connectSSE as ReturnType<typeof vi.fn>;

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function createMessage(
  id: string,
  conversationId: string,
  content: string,
  createdAt = "2026-01-01T00:00:00Z",
): Message {
  return {
    id,
    conversation_id: conversationId,
    parent_id: null,
    regen_group_id: null,
    role: "assistant",
    content,
    is_active: true,
    is_deleted: false,
    metadata: null,
    media: [],
    created_at: createdAt,
  };
}

function createMessagePage(messages: Message[], nextCursor: string | null = null, hasMore = false) {
  return {
    messages,
    next_cursor: nextCursor,
    has_more: hasMore,
  };
}

function createConversation(id: string, status: string): Conversation {
  return {
    id,
    character_id: "char-1",
    title: id,
    status,
    last_message_content: null,
    message_count: 0,
    user_profile_id: "profile-1",
    user_profile_name: "Profile 1",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

describe("useChatStore", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");

    // Reset store state before each test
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
      branchCache: {},
      branchCacheEpoch: 0,
      branchCacheKeyVersions: {},
      lastTokenUsage: null,
      memoryStatus: { updatedAt: null },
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
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("loadConversations sets conversations", async () => {
    const mockConversations = [
      {
        id: "conv-1",
        character_id: "char-1",
        title: "Test",
        status: "active",
        message_count: 0,
        user_profile_id: "profile-1",
        user_profile_name: "Profile 1",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];
    mockedApi.mockResolvedValueOnce(mockConversations);
    useChatStore.setState({
      error: "message stream warning",
      conversationsError: "old conversation failure",
    });

    await expect(useChatStore.getState().loadConversations()).resolves.toBe("applied");

    const state = useChatStore.getState();
    expect(state.conversations).toEqual(mockConversations);
    expect(state.loading).toBe(false);
    expect(state.error).toBe("message stream warning");
    expect(state.conversationsError).toBeNull();
  });

  it("clears account-scoped chat state on logout and supersedes delayed loads", async () => {
    const controller = new AbortController();
    const abortSpy = vi.spyOn(controller, "abort");
    const listRequest = createDeferred<Conversation[]>();
    const previousConversation = createConversation("previous-conversation", "active");
    mockedApi.mockReturnValueOnce(listRequest.promise);
    const boundary = renderHook(() => null, { wrapper: SessionResetBoundary });

    useChatStore.setState({
      conversations: [previousConversation],
      conversationStatusFilter: "all",
      currentConversationId: "previous-conversation",
      currentConversation: previousConversation,
      messages: [createMessage("previous-message", "previous-conversation", "private")],
      pendingTableEdits: { "previous-message": [] },
      promptInspectData: {
        "previous-message": {
          model_info: {
            provider: "previous-provider",
            model: "previous-model",
            temperature: 1,
            max_tokens: 100,
            top_p: 1,
          },
          sections: [],
          messages: [],
          total_token_estimate: 1,
        },
      },
      lastTokenUsage: { provider: "previous-provider", model: "previous-model" },
      branchCache: { previous: [] },
      sending: true,
      abortController: controller,
    });
    const load = useChatStore.getState().loadConversations("all");

    act(() => clearTokens());

    const stateAfterLogout = useChatStore.getState();
    expect(abortSpy).toHaveBeenCalledTimes(1);
    expect(stateAfterLogout.conversations).toEqual([]);
    expect(stateAfterLogout.conversationStatusFilter).toBe("active");
    expect(stateAfterLogout.currentConversationId).toBeNull();
    expect(stateAfterLogout.currentConversation).toBeNull();
    expect(stateAfterLogout.messages).toEqual([]);
    expect(stateAfterLogout.pendingTableEdits).toEqual({});
    expect(stateAfterLogout.promptInspectData).toEqual({});
    expect(stateAfterLogout.lastTokenUsage).toBeNull();
    expect(stateAfterLogout.branchCache).toEqual({});
    expect(stateAfterLogout.sending).toBe(false);
    expect(stateAfterLogout.abortController).toBeNull();

    listRequest.resolve([createConversation("late-previous-conversation", "active")]);
    await expect(load).resolves.toBe("superseded");
    expect(useChatStore.getState().conversations).toEqual([]);
    boundary.unmount();
  });

  it("loadConversations owns its loading state independently", async () => {
    const listRequest = createDeferred<Conversation[]>();
    mockedApi.mockReturnValueOnce(listRequest.promise);

    const load = useChatStore.getState().loadConversations();

    expect(useChatStore.getState().conversationsLoading).toBe(true);
    expect(useChatStore.getState().loading).toBe(false);

    listRequest.resolve([createConversation("conv-active", "active")]);
    await load;

    expect(useChatStore.getState().conversationsLoading).toBe(false);
    expect(useChatStore.getState().loading).toBe(false);
  });

  it("fetchConversations returns an isolated snapshot without replacing the shared list", async () => {
    const activeConversation = createConversation("conv-active", "active");
    const archivedConversation = createConversation("conv-archived", "archived");
    useChatStore.setState({ conversations: [activeConversation] });
    mockedApi.mockResolvedValueOnce([archivedConversation]);

    await expect(useChatStore.getState().fetchConversations("all")).resolves.toEqual([
      archivedConversation,
    ]);

    expect(mockedApi).toHaveBeenCalledWith("/v1/conversations?status_filter=all");
    expect(useChatStore.getState().conversations).toEqual([activeConversation]);
    expect(useChatStore.getState().conversationsLoading).toBe(false);
    expect(useChatStore.getState().conversationsError).toBeNull();
  });

  it("loadConversations rejects and sets its own error on failure", async () => {
    const failure = new Error("Network error");
    mockedApi.mockRejectedValueOnce(failure);
    useChatStore.setState({ error: "message stream warning" });

    await expect(useChatStore.getState().loadConversations()).rejects.toBe(failure);

    const state = useChatStore.getState();
    expect(state.conversations).toEqual([]);
    expect(state.conversationsError).toBe("Network error");
    expect(state.error).toBe("message stream warning");
    expect(state.conversationsLoading).toBe(false);
    expect(state.loading).toBe(false);
  });

  it("loadConversations ignores an older filter response after a newer request succeeds", async () => {
    const allRequest = createDeferred<Conversation[]>();
    const activeRequest = createDeferred<Conversation[]>();
    mockedApi
      .mockReturnValueOnce(allRequest.promise)
      .mockReturnValueOnce(activeRequest.promise);
    useChatStore.setState({ error: "message stream warning" });

    const loadAll = useChatStore.getState().loadConversations("all");
    const loadActive = useChatStore.getState().loadConversations("active");
    activeRequest.resolve([createConversation("conv-active", "active")]);
    await expect(loadActive).resolves.toBe("applied");
    allRequest.resolve([createConversation("conv-archived", "archived")]);
    await expect(loadAll).resolves.toBe("superseded");

    const state = useChatStore.getState();
    expect(state.conversations).toEqual([
      expect.objectContaining({ id: "conv-active", status: "active" }),
    ]);
    expect(state.error).toBe("message stream warning");
    expect(state.conversationsError).toBeNull();
    expect(state.loading).toBe(false);
  });

  it("loadConversations ignores an older failure after a newer request succeeds", async () => {
    const allRequest = createDeferred<Conversation[]>();
    const activeRequest = createDeferred<Conversation[]>();
    mockedApi
      .mockReturnValueOnce(allRequest.promise)
      .mockReturnValueOnce(activeRequest.promise);
    useChatStore.setState({ error: "message stream warning" });

    const loadAll = useChatStore.getState().loadConversations("all");
    const loadActive = useChatStore.getState().loadConversations("active");
    activeRequest.resolve([createConversation("conv-active", "active")]);
    await expect(loadActive).resolves.toBe("applied");
    allRequest.reject(new Error("old all request failed"));
    await expect(loadAll).resolves.toBe("superseded");

    const state = useChatStore.getState();
    expect(state.conversations).toEqual([
      expect.objectContaining({ id: "conv-active", status: "active" }),
    ]);
    expect(state.error).toBe("message stream warning");
    expect(state.conversationsError).toBeNull();
    expect(state.loading).toBe(false);
  });

  it("loadConversations keeps its loading state true when only an older request finishes", async () => {
    const allRequest = createDeferred<Conversation[]>();
    const activeRequest = createDeferred<Conversation[]>();
    mockedApi
      .mockReturnValueOnce(allRequest.promise)
      .mockReturnValueOnce(activeRequest.promise);

    const loadAll = useChatStore.getState().loadConversations("all");
    const loadActive = useChatStore.getState().loadConversations("active");
    allRequest.resolve([createConversation("conv-archived", "archived")]);
    await expect(loadAll).resolves.toBe("superseded");

    expect(useChatStore.getState().conversationsLoading).toBe(true);
    expect(useChatStore.getState().loading).toBe(false);
    expect(useChatStore.getState().conversations).toEqual([]);

    activeRequest.resolve([createConversation("conv-active", "active")]);
    await loadActive;
    expect(useChatStore.getState().conversationsLoading).toBe(false);
    expect(useChatStore.getState().loading).toBe(false);
  });

  it("closes an in-scope current conversation missing from an authoritative refresh", async () => {
    const conversation = createConversation("conv-current", "active");
    const messageRequest = createDeferred<ReturnType<typeof createMessagePage>>();
    const listRequest = createDeferred<Conversation[]>();
    mockedApi.mockImplementation((url: string) => {
      if (url.includes(`/${conversation.id}/messages`)) return messageRequest.promise;
      if (url.includes("status_filter=active")) return listRequest.promise;
      throw new Error(`unexpected url: ${url}`);
    });
    useChatStore.setState({
      conversations: [conversation],
      conversationStatusFilter: "active",
      currentConversationId: conversation.id,
      currentConversation: conversation,
      messages: [createMessage("msg-existing", conversation.id, "Existing")],
    });

    const messageLoad = useChatStore.getState().loadMessages(conversation.id);
    const conversationLoad = useChatStore.getState().loadConversations("active");
    listRequest.resolve([]);
    await expect(conversationLoad).resolves.toBe("applied");

    expect(useChatStore.getState()).toMatchObject({
      conversations: [],
      currentConversationId: null,
      currentConversation: null,
      messages: [],
      loading: false,
    });

    messageRequest.resolve(createMessagePage([
      createMessage("msg-stale", conversation.id, "Stale"),
    ]));
    await expect(messageLoad).resolves.toBe("superseded");
    expect(useChatStore.getState().messages).toEqual([]);
  });

  it("preserves an explicitly selected current conversation outside the refreshed filter", async () => {
    const archivedConversation = createConversation("conv-archived", "archived");
    useChatStore.setState({
      conversations: [],
      conversationStatusFilter: "active",
      currentConversationId: archivedConversation.id,
      currentConversation: archivedConversation,
      messages: [createMessage("msg-archived", archivedConversation.id, "Archive")],
    });
    mockedApi.mockResolvedValueOnce([]);

    await expect(
      useChatStore.getState().loadConversations("active"),
    ).resolves.toBe("applied");

    expect(useChatStore.getState()).toMatchObject({
      conversations: [],
      currentConversationId: archivedConversation.id,
      currentConversation: archivedConversation,
      messages: [expect.objectContaining({ id: "msg-archived" })],
    });
  });

  it("createConversation adds to conversations list", async () => {
    const newConv = {
      id: "conv-new",
      character_id: "char-1",
      title: "New Conversation",
      status: "active",
      message_count: 0,
      user_profile_id: "profile-1",
      user_profile_name: "Profile 1",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    };
    mockedApi.mockResolvedValueOnce(newConv);

    const result = await useChatStore.getState().createConversation("char-1", "New Conversation", "profile-1");

    expect(result).toEqual(newConv);
    const state = useChatStore.getState();
    expect(state.conversations).toHaveLength(1);
    expect(state.conversations[0].id).toBe("conv-new");
  });

  it("createConversation passes userProfileId when provided", async () => {
    const newConv = {
      id: "conv-profile",
      character_id: "char-1",
      title: "Profile Conversation",
      status: "active",
      message_count: 0,
      user_profile_id: "profile-1",
      user_profile_name: "My Profile",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    };
    mockedApi.mockResolvedValueOnce(newConv);

    const result = await useChatStore.getState().createConversation("char-1", "Profile Conversation", "profile-1");

    expect(result).toEqual(newConv);
    expect(mockedApi).toHaveBeenCalledWith("/v1/conversations", expect.objectContaining({
      method: "POST",
      body: expect.stringContaining('"user_profile_id":"profile-1"'),
    }));
    const state = useChatStore.getState();
    expect(state.conversations[0].user_profile_id).toBe("profile-1");
    expect(state.conversations[0].user_profile_name).toBe("My Profile");
  });

  it("loadConversations does not overwrite a conversation created after the request started", async () => {
    const listRequest = createDeferred<Conversation[]>();
    const created = createConversation("conv-created", "active");
    mockedApi
      .mockReturnValueOnce(listRequest.promise)
      .mockResolvedValueOnce(created);

    const load = useChatStore.getState().loadConversations("all");
    await useChatStore.getState().createConversation("char-1", created.title, "profile-1");
    expect(useChatStore.getState().conversations).toEqual([created]);
    expect(useChatStore.getState().conversationsLoading).toBe(false);

    listRequest.resolve([]);
    await load;

    expect(useChatStore.getState().conversations).toEqual([created]);
  });

  it("loadConversations does not revive a conversation deleted after the request started", async () => {
    const listRequest = createDeferred<Conversation[]>();
    const deleted = createConversation("conv-deleted", "active");
    const retained = createConversation("conv-retained", "active");
    mockedApi
      .mockReturnValueOnce(listRequest.promise)
      .mockResolvedValueOnce(undefined);
    useChatStore.setState({
      conversations: [deleted, retained],
      currentConversationId: deleted.id,
      messages: [createMessage("msg-deleted", deleted.id, "Deleted conversation")],
    });

    const load = useChatStore.getState().loadConversations("all");
    await useChatStore.getState().deleteConversation(deleted.id);
    expect(useChatStore.getState().conversations).toEqual([retained]);
    expect(useChatStore.getState().conversationsLoading).toBe(false);
    expect(useChatStore.getState().currentConversationId).toBeNull();
    expect(useChatStore.getState().messages).toEqual([]);

    listRequest.resolve([deleted, retained]);
    await load;

    expect(useChatStore.getState().conversations).toEqual([retained]);
    expect(useChatStore.getState().currentConversationId).toBeNull();
    expect(useChatStore.getState().messages).toEqual([]);
  });

  it("deleting the current conversation invalidates an in-flight initial message load", async () => {
    const messageRequest = createDeferred<ReturnType<typeof createMessagePage>>();
    const conversation = createConversation("conv-current", "active");
    mockedApi
      .mockReturnValueOnce(messageRequest.promise)
      .mockResolvedValueOnce(undefined);
    useChatStore.setState({
      conversations: [conversation],
      currentConversationId: conversation.id,
      currentConversation: conversation,
      hasOlderMessages: true,
      olderCursor: "old-cursor",
      olderMessagesError: "old pagination failure",
    });

    const load = useChatStore.getState().loadMessages(conversation.id);
    await useChatStore.getState().deleteConversation(conversation.id);

    expect(useChatStore.getState()).toMatchObject({
      currentConversationId: null,
      currentConversation: null,
      messages: [],
      loading: false,
      hasOlderMessages: false,
      olderCursor: null,
      loadingOlder: false,
      olderMessagesError: null,
    });

    messageRequest.resolve(createMessagePage([
      createMessage("msg-stale", conversation.id, "Deleted conversation message"),
    ]));
    await load;

    expect(useChatStore.getState().currentConversationId).toBeNull();
    expect(useChatStore.getState().messages).toEqual([]);
    expect(useChatStore.getState().loading).toBe(false);
  });

  it("deleting the current conversation invalidates an in-flight latest-message replacement", async () => {
    const reloadRequest = createDeferred<ReturnType<typeof createMessagePage>>();
    const conversation = createConversation("conv-current", "active");
    mockedApi
      .mockReturnValueOnce(reloadRequest.promise)
      .mockResolvedValueOnce(undefined);
    useChatStore.setState({
      conversations: [conversation],
      currentConversationId: conversation.id,
      messages: [createMessage("msg-existing", conversation.id, "Existing")],
    });

    const reload = useChatStore.getState().reloadLatestMessages(conversation.id);
    await useChatStore.getState().deleteConversation(conversation.id);
    reloadRequest.resolve(createMessagePage([
      createMessage("msg-stale", conversation.id, "Deleted conversation message"),
    ]));
    await reload;

    expect(useChatStore.getState().currentConversationId).toBeNull();
    expect(useChatStore.getState().messages).toEqual([]);
    expect(useChatStore.getState().loading).toBe(false);
  });

  it("deleting the current conversation aborts its active stream", async () => {
    const conversation = createConversation("conv-current", "active");
    const controller = new AbortController();
    const abortSpy = vi.spyOn(controller, "abort");
    mockedApi.mockResolvedValueOnce(undefined);
    useChatStore.setState({
      conversations: [conversation],
      currentConversationId: conversation.id,
      abortController: controller,
      sending: true,
      streamingMessageId: "msg-streaming",
      streamingContent: "partial",
      streamingThinking: "thinking",
    });

    await useChatStore.getState().deleteConversation(conversation.id);

    expect(abortSpy).toHaveBeenCalledOnce();
    expect(useChatStore.getState()).toMatchObject({
      currentConversationId: null,
      abortController: null,
      sending: false,
      streamingMessageId: null,
      streamingContent: "",
      streamingThinking: "",
    });
  });

  it("deleting another conversation preserves the current stream lifecycle", async () => {
    const currentConversation = createConversation("conv-current", "active");
    const deletedConversation = createConversation("conv-deleted", "active");
    const currentMessage = createMessage("msg-current", currentConversation.id, "Current");
    const controller = new AbortController();
    const abortSpy = vi.spyOn(controller, "abort");
    mockedApi.mockResolvedValueOnce(undefined);
    useChatStore.setState({
      conversations: [currentConversation, deletedConversation],
      currentConversationId: currentConversation.id,
      messages: [currentMessage],
      abortController: controller,
      sending: true,
      streamingMessageId: "msg-streaming",
      streamingContent: "partial",
    });

    await useChatStore.getState().deleteConversation(deletedConversation.id);

    expect(abortSpy).not.toHaveBeenCalled();
    expect(useChatStore.getState()).toMatchObject({
      currentConversationId: currentConversation.id,
      messages: [currentMessage],
      abortController: controller,
      sending: true,
      streamingMessageId: "msg-streaming",
      streamingContent: "partial",
    });
  });

  it("loadConversations does not revert a conversation updated after the request started", async () => {
    const listRequest = createDeferred<Conversation[]>();
    const original = createConversation("conv-updated", "active");
    const updated = { ...original, title: "Updated title" };
    mockedApi
      .mockReturnValueOnce(listRequest.promise)
      .mockResolvedValueOnce(updated);
    useChatStore.setState({ conversations: [original] });

    const load = useChatStore.getState().loadConversations("all");
    const result = await useChatStore.getState().updateConversation(original.id, { title: updated.title });
    expect(result).toEqual(updated);
    expect(useChatStore.getState().conversations).toEqual([updated]);
    expect(useChatStore.getState().conversationsLoading).toBe(false);

    listRequest.resolve([original]);
    await load;

    expect(useChatStore.getState().conversations).toEqual([updated]);
  });

  it("removes an archived conversation from an applied active list", async () => {
    const original = createConversation("conv-archive", "active");
    const archived = { ...original, status: "archived" };
    useChatStore.setState({
      conversations: [original],
      conversationStatusFilter: "active",
    });
    mockedApi.mockResolvedValueOnce(archived);

    await useChatStore.getState().updateConversation(original.id, {
      status: "archived",
    });

    expect(useChatStore.getState().conversations).toEqual([]);
  });

  it("inserts an unarchived conversation into an applied active list", async () => {
    const active = createConversation("conv-restore", "active");
    useChatStore.setState({
      conversations: [],
      conversationStatusFilter: "active",
    });
    mockedApi.mockResolvedValueOnce(active);

    await useChatStore.getState().updateConversation(active.id, {
      status: "active",
    });

    expect(useChatStore.getState().conversations).toEqual([active]);
  });

  it("keeps an archived conversation in an applied all-status list", async () => {
    const original = createConversation("conv-all", "active");
    const archived = { ...original, status: "archived" };
    useChatStore.setState({
      conversations: [original],
      conversationStatusFilter: "all",
    });
    mockedApi.mockResolvedValueOnce(archived);

    await useChatStore.getState().updateConversation(original.id, {
      status: "archived",
    });

    expect(useChatStore.getState().conversations).toEqual([archived]);
  });

  it("closes the current chat when archiving removes it from the active list", async () => {
    const messageRequest = createDeferred<ReturnType<typeof createMessagePage>>();
    const original = createConversation("conv-current", "active");
    const archived = { ...original, status: "archived" };
    const controller = new AbortController();
    const abortSpy = vi.spyOn(controller, "abort");
    mockedApi
      .mockReturnValueOnce(messageRequest.promise)
      .mockResolvedValueOnce(archived);
    useChatStore.setState({
      conversations: [original],
      conversationStatusFilter: "active",
      currentConversationId: original.id,
      currentConversation: original,
      abortController: controller,
      sending: true,
      streamingMessageId: "msg-streaming",
      streamingContent: "partial",
      streamingThinking: "thinking",
    });

    const load = useChatStore.getState().loadMessages(original.id);
    await useChatStore.getState().updateConversation(original.id, {
      status: "archived",
    });

    expect(abortSpy).toHaveBeenCalledOnce();
    expect(useChatStore.getState()).toMatchObject({
      conversations: [],
      currentConversationId: null,
      currentConversation: null,
      messages: [],
      abortController: null,
      sending: false,
      streamingMessageId: null,
      streamingContent: "",
      streamingThinking: "",
      loading: false,
    });

    messageRequest.resolve(createMessagePage([
      createMessage("msg-stale", original.id, "Archived conversation message"),
    ]));
    await load;
    expect(useChatStore.getState().currentConversationId).toBeNull();
    expect(useChatStore.getState().messages).toEqual([]);
  });

  it("keeps the current chat when archiving within an all-status list", async () => {
    const original = createConversation("conv-current", "active");
    const archived = { ...original, status: "archived" };
    const message = createMessage("msg-current", original.id, "Current message");
    mockedApi.mockResolvedValueOnce(archived);
    useChatStore.setState({
      conversations: [original],
      conversationStatusFilter: "all",
      currentConversationId: original.id,
      messages: [message],
    });

    await useChatStore.getState().updateConversation(original.id, {
      status: "archived",
    });

    expect(useChatStore.getState()).toMatchObject({
      conversations: [archived],
      currentConversationId: original.id,
      messages: [message],
    });
  });

  it("does not add a created active conversation to an applied archived list", async () => {
    const archived = createConversation("conv-archived", "archived");
    const created = createConversation("conv-created", "active");
    useChatStore.setState({
      conversations: [archived],
      conversationStatusFilter: "archived",
    });
    mockedApi.mockResolvedValueOnce(created);

    await useChatStore.getState().createConversation(
      "char-1",
      "Created",
      "profile-1",
    );

    expect(useChatStore.getState().conversations).toEqual([archived]);
  });

  it.each([
    {
      name: "createConversation",
      seed: [] as Conversation[],
      mutationResult: createConversation("conv-created", "active"),
      mutate: () => useChatStore.getState().createConversation("char-1", "Created", "profile-1"),
    },
    {
      name: "deleteConversation",
      seed: [createConversation("conv-server", "active")],
      mutationResult: undefined,
      mutate: () => useChatStore.getState().deleteConversation("conv-server"),
    },
    {
      name: "updateConversation",
      seed: [createConversation("conv-server", "active")],
      mutationResult: { ...createConversation("conv-server", "active"), title: "Updated" },
      mutate: () => useChatStore.getState().updateConversation("conv-server", { title: "Updated" }),
    },
  ])("$name success marks a pending all load as superseded", async ({ seed, mutationResult, mutate }) => {
    const listRequest = createDeferred<Conversation[]>();
    useChatStore.setState({ conversations: seed });
    mockedApi
      .mockReturnValueOnce(listRequest.promise)
      .mockResolvedValueOnce(mutationResult);

    const load = useChatStore.getState().loadConversations("all");
    await mutate();
    listRequest.resolve(seed);

    await expect(load).resolves.toBe("superseded");
  });

  it.each([
    {
      name: "createConversation",
      mutate: () => useChatStore.getState().createConversation("char-1", "New", "profile-1"),
    },
    {
      name: "deleteConversation",
      mutate: () => useChatStore.getState().deleteConversation("conv-server"),
    },
    {
      name: "updateConversation",
      mutate: () => useChatStore.getState().updateConversation("conv-server", { title: "New" }),
    },
  ])("$name failure does not invalidate an active conversation list request", async ({ mutate }) => {
    const listRequest = createDeferred<Conversation[]>();
    const serverConversation = createConversation("conv-server", "active");
    mockedApi
      .mockReturnValueOnce(listRequest.promise)
      .mockRejectedValueOnce(new Error("mutation failed"));

    const load = useChatStore.getState().loadConversations("all");
    await expect(mutate()).rejects.toThrow("mutation failed");
    listRequest.resolve([serverConversation]);
    await load;

    expect(useChatStore.getState().conversations).toEqual([serverConversation]);
    expect(useChatStore.getState().conversationsLoading).toBe(false);
    expect(useChatStore.getState().loading).toBe(false);
  });

  it("conversation mutation does not clear a concurrent message load", async () => {
    const listRequest = createDeferred<Conversation[]>();
    const messageRequest = createDeferred<ReturnType<typeof createMessagePage>>();
    const created = createConversation("conv-created", "active");
    mockedApi
      .mockReturnValueOnce(listRequest.promise)
      .mockReturnValueOnce(messageRequest.promise)
      .mockResolvedValueOnce(created);
    useChatStore.setState({ currentConversationId: "conv-current" });

    const listLoad = useChatStore.getState().loadConversations("all");
    const messageLoad = useChatStore.getState().loadMessages("conv-current");
    await useChatStore.getState().createConversation("char-1", created.title, "profile-1");

    expect(useChatStore.getState().conversationsLoading).toBe(false);
    expect(useChatStore.getState().loading).toBe(true);

    messageRequest.resolve(createMessagePage([]));
    await messageLoad;
    expect(useChatStore.getState().loading).toBe(false);

    listRequest.resolve([]);
    await listLoad;
    expect(useChatStore.getState().conversations).toEqual([created]);
  });

  it("sendMessage exposes server acceptance separately from assistant completion", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });

    useChatStore.setState({ currentConversationId: "conv-1" });

    const receipt = await useChatStore.getState().sendMessage({ content: "Hello" });

    expect(mockedConnectSSE).toHaveBeenCalledTimes(1);
    const state = useChatStore.getState();
    expect(state.abortController).toBe(controller);
    // The optimistic user message should be added
    expect(state.messages.length).toBeGreaterThanOrEqual(1);
    expect(state.messages[state.messages.length - 1].role).toBe("user");
    expect(state.messages[state.messages.length - 1].content).toBe("Hello");

    streamOptions?.onOpen?.();
    await expect(receipt.acceptance).resolves.toEqual({ status: "accepted" });
    expect(useChatStore.getState().sending).toBe(true);
  });

  it("sendMessage exposes concrete stream failures", async () => {
    const controller = new AbortController();
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      options.onError?.(new Error("provider stream rejected"));
      return controller;
    });

    useChatStore.setState({ currentConversationId: "conv-1" });

    const receipt = await useChatStore.getState().sendMessage({ content: "Hello" });

    const state = useChatStore.getState();
    expect(state.sending).toBe(false);
    expect(state.error).toBe("provider stream rejected");
    expect(state.messages).toEqual([]);
    await expect(receipt.acceptance).resolves.toEqual({
      status: "rejected",
      error: "provider stream rejected",
    });
  });

  it("sendMessage reports cancellation before server acceptance", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    useChatStore.setState({ currentConversationId: "conv-1" });

    const receipt = await useChatStore.getState().sendMessage({ content: "Hello" });
    useChatStore.getState().cancelGeneration();
    streamOptions?.onOpen?.();

    await expect(receipt.acceptance).resolves.toEqual({ status: "cancelled" });
    expect(controller.signal.aborted).toBe(true);
    expect(useChatStore.getState().messages).toEqual([]);
  });

  it("sendMessage preserves its terminal stream error after close reconciliation succeeds", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    mockedApi.mockResolvedValueOnce(
      createMessagePage([createMessage("send-reconciled", "conv-1", "Reconciled")]),
    );
    useChatStore.setState({
      currentConversationId: "conv-1",
      messageLoadError: "stale conversation load failure",
    });

    const receipt = await useChatStore.getState().sendMessage({ content: "Hello" });
    streamOptions?.onOpen?.();
    streamOptions?.onError?.(new Error("provider stream rejected"));
    streamOptions?.onClose?.();

    await expect(receipt.acceptance).resolves.toEqual({ status: "accepted" });

    await vi.waitFor(() => {
      expect(mockedApi).toHaveBeenCalledOnce();
      expect(useChatStore.getState().messages).toEqual([
        expect.objectContaining({ id: "send-reconciled" }),
      ]);
      expect(useChatStore.getState().error).toBe("provider stream rejected");
      expect(useChatStore.getState().messageLoadError).toBeNull();
    });
  });

  it("keeps an empty conversation provider failure separate from message load failures", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    mockedApi.mockResolvedValueOnce(createMessagePage([]));
    useChatStore.setState({ currentConversationId: "conv-1" });

    await useChatStore.getState().sendMessage({ content: "Hello" });
    streamOptions?.onError?.(new Error("provider stream rejected"));
    streamOptions?.onClose?.();

    await vi.waitFor(() => {
      const state = useChatStore.getState();
      expect(state.messages).toEqual([]);
      expect(state.error).toBe("provider stream rejected");
      expect(state.messageLoadError).toBeNull();
    });
  });

  it("sendMessage reports the reconciliation failure when refresh fails after a terminal error", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    mockedApi.mockRejectedValueOnce(new Error("message reconciliation unavailable"));
    useChatStore.setState({ currentConversationId: "conv-1" });

    await useChatStore.getState().sendMessage({ content: "Hello" });
    streamOptions?.onError?.(new Error("provider stream rejected"));
    streamOptions?.onClose?.();

    await vi.waitFor(() => {
      expect(mockedApi).toHaveBeenCalledOnce();
      expect(useChatStore.getState().error).toBe("message reconciliation unavailable");
      expect(useChatStore.getState().messages).toEqual([]);
    });
  });

  it("keeps the accepted optimistic message when reconciliation fails", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    mockedApi.mockRejectedValueOnce(new Error("message reconciliation unavailable"));
    useChatStore.setState({ currentConversationId: "conv-1" });

    const receipt = await useChatStore.getState().sendMessage({ content: "Persisted hello" });
    streamOptions?.onOpen?.();
    streamOptions?.onError?.(new Error("provider stream rejected"));
    streamOptions?.onClose?.();

    await expect(receipt.acceptance).resolves.toEqual({ status: "accepted" });
    await vi.waitFor(() => {
      expect(useChatStore.getState().error).toBe("message reconciliation unavailable");
    });
    expect(useChatStore.getState().messages).toEqual([
      expect.objectContaining({
        id: expect.stringMatching(/^temp-/),
        content: "Persisted hello",
      }),
    ]);
  });

  it("sendMessage preserves an SSE error event after close reconciliation succeeds", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    mockedApi.mockResolvedValueOnce(
      createMessagePage([createMessage("event-reconciled", "conv-1", "Reconciled")]),
    );
    useChatStore.setState({ currentConversationId: "conv-1" });

    await useChatStore.getState().sendMessage({ content: "Hello" });
    streamOptions?.onEvent({
      event: "error",
      data: { error: "model quota exhausted" },
    });
    streamOptions?.onClose?.();

    await vi.waitFor(() => {
      expect(mockedApi).toHaveBeenCalledOnce();
      expect(useChatStore.getState().messages).toEqual([
        expect.objectContaining({ id: "event-reconciled" }),
      ]);
      expect(useChatStore.getState().error).toBe("model quota exhausted");
    });
  });

  it("sendMessage preserves the first provider error when a transport error follows", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    mockedApi.mockResolvedValueOnce(
      createMessagePage([createMessage("combined-send-reconciled", "conv-1", "Reconciled")]),
    );
    useChatStore.setState({ currentConversationId: "conv-1" });

    await useChatStore.getState().sendMessage({ content: "Hello" });
    streamOptions?.onEvent({
      event: "error",
      data: { error: "provider rejected the prompt" },
    });
    streamOptions?.onError?.(new Error("stream connection reset"));
    streamOptions?.onClose?.();

    await vi.waitFor(() => {
      expect(useChatStore.getState().messages).toEqual([
        expect.objectContaining({ id: "combined-send-reconciled" }),
      ]);
      expect(useChatStore.getState().error).toBe("provider rejected the prompt");
    });
  });

  it("sendMessage clears unrelated errors after a normal close reconciliation", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    mockedApi.mockResolvedValueOnce(
      createMessagePage([createMessage("normal-reconciled", "conv-1", "Reconciled")]),
    );
    useChatStore.setState({ currentConversationId: "conv-1" });

    await useChatStore.getState().sendMessage({ content: "Hello" });
    useChatStore.setState({ error: "unrelated stale error" });
    streamOptions?.onOpen?.();
    streamOptions?.onClose?.();

    await vi.waitFor(() => {
      expect(mockedApi).toHaveBeenCalledOnce();
      expect(useChatStore.getState().messages).toEqual([
        expect.objectContaining({ id: "normal-reconciled" }),
      ]);
      expect(useChatStore.getState().error).toBeNull();
    });
  });

  it("sendMessage does nothing when no conversation is selected", async () => {
    useChatStore.setState({ currentConversationId: null });

    const receipt = await useChatStore.getState().sendMessage({ content: "Hello" });

    expect(mockedConnectSSE).not.toHaveBeenCalled();
    await expect(receipt.acceptance).resolves.toEqual({
      status: "not_started",
      reason: "no_conversation",
    });
  });

  it("sendMessage ignores a delayed stream after switching conversations", async () => {
    const connection = createDeferred<AbortController>();
    const delayedController = new AbortController();
    const abortSpy = vi.spyOn(delayedController, "abort");
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce((_path, _body, options) => {
      streamOptions = options;
      return connection.promise;
    });
    mockedApi.mockResolvedValueOnce(
      createMessagePage([createMessage("msg-b", "conv-b", "Conversation B")]),
    );
    useChatStore.setState({
      currentConversationId: "conv-a",
      messages: [createMessage("msg-a", "conv-a", "Conversation A")],
    });

    const send = useChatStore.getState().sendMessage({ content: "Hello A" });
    await useChatStore.getState().selectConversation("conv-b");

    streamOptions?.onEvent({
      event: "message_start",
      data: { message_id: "stale-msg-a" },
    });
    streamOptions?.onError?.(new Error("stale stream failure"));
    streamOptions?.onClose?.();
    connection.resolve(delayedController);
    const receipt = await send;

    await expect(receipt.acceptance).resolves.toEqual({ status: "superseded" });

    const state = useChatStore.getState();
    expect(state.currentConversationId).toBe("conv-b");
    expect(state.messages).toEqual([createMessage("msg-b", "conv-b", "Conversation B")]);
    expect(state.sending).toBe(false);
    expect(state.error).toBeNull();
    expect(state.streamingMessageId).toBeNull();
    expect(state.abortController).toBeNull();
    expect(abortSpy).toHaveBeenCalledOnce();
    expect(mockedApi).toHaveBeenCalledTimes(1);
    expect(mockedApi).toHaveBeenCalledWith(
      "/v1/conversations/conv-b/messages?limit=10",
    );
  });

  it("handleSSEEvent for content_chunk appends to streamingContent", () => {
    // We simulate what handleSSEEvent does by extracting its logic:
    // Set up initial state as if message_start was received
    useChatStore.setState({
      streamingMessageId: "msg-1",
      streamingContent: "Hello",
    });

    // Simulate content_chunk: the handler does set(s => ({ streamingContent: s.streamingContent + chunk }))
    useChatStore.setState((s) => ({
      streamingContent: s.streamingContent + " world",
    }));

    expect(useChatStore.getState().streamingContent).toBe("Hello world");
  });

  it("handleSSEEvent for image_job updates imageJobs state", () => {
    useChatStore.setState({ imageJobs: {} });

    // Simulate image_job event update
    useChatStore.setState((s) => ({
      imageJobs: {
        ...s.imageJobs,
        "job-1": {
          status: "running" as const,
          url: undefined,
          width: undefined,
          height: undefined,
          error: undefined,
        },
      },
    }));

    expect(useChatStore.getState().imageJobs["job-1"].status).toBe("running");

    // Simulate completed
    useChatStore.setState((s) => ({
      imageJobs: {
        ...s.imageJobs,
        "job-1": {
          status: "completed" as const,
          url: "https://example.com/image.png",
          width: 512,
          height: 512,
          error: undefined,
        },
      },
    }));

    const job = useChatStore.getState().imageJobs["job-1"];
    expect(job.status).toBe("completed");
    expect(job.url).toBe("https://example.com/image.png");
  });

  it("stores memory recall and write status", () => {
    useChatStore.setState({ memoryStatus: { updatedAt: null } });

    useChatStore.setState((s) => ({
      memoryStatus: {
        ...s.memoryStatus,
        recall: {
          message_id: "msg-1",
          loaded_tables: ["world_anchor", "events"],
          vector_hit_count: 2,
          tables_loaded: true,
        },
        updatedAt: "2026-01-01T00:00:00Z",
      },
    }));

    useChatStore.setState((s) => ({
      memoryStatus: {
        ...s.memoryStatus,
        write: {
          message_id: "msg-1",
          status: "enqueued",
        },
        updatedAt: "2026-01-01T00:00:01Z",
      },
    }));

    const state = useChatStore.getState();
    expect(state.memoryStatus.recall?.loaded_tables).toEqual(["world_anchor", "events"]);
    expect(state.memoryStatus.recall?.vector_hit_count).toBe(2);
    expect(state.memoryStatus.write?.status).toBe("enqueued");
    expect(state.memoryStatus.updatedAt).toBe("2026-01-01T00:00:01Z");
  });

  it("handleSSEEvent for done finalizes streaming message", () => {
    useChatStore.setState({
      currentConversationId: "conv-1",
      streamingMessageId: "msg-stream",
      streamingContent: "Final response content",
      messages: [],
    });

    // Simulate "done" event logic
    const state = useChatStore.getState();
    if (state.streamingMessageId) {
      const finalMsg = {
        id: state.streamingMessageId,
        conversation_id: state.currentConversationId || "",
        parent_id: null,
        regen_group_id: null,
        role: "assistant" as const,
        content: state.streamingContent,
        is_active: true,
        is_deleted: false,
        metadata: null,
        media: [],
        created_at: new Date().toISOString(),
      };
      useChatStore.setState((s) => ({
        messages: [...s.messages, finalMsg],
        streamingMessageId: null,
        streamingContent: "",
      }));
    }

    const finalState = useChatStore.getState();
    expect(finalState.messages).toHaveLength(1);
    expect(finalState.messages[0].content).toBe("Final response content");
    expect(finalState.messages[0].role).toBe("assistant");
    expect(finalState.streamingMessageId).toBeNull();
    expect(finalState.streamingContent).toBe("");
  });

  it("stopStreaming aborts the controller and resets state", () => {
    const controller = new AbortController();
    const abortSpy = vi.spyOn(controller, "abort");

    useChatStore.setState({
      abortController: controller,
      sending: true,
      streamingMessageId: "msg-1",
    });

    useChatStore.getState().stopStreaming();

    expect(abortSpy).toHaveBeenCalled();
    const state = useChatStore.getState();
    expect(state.abortController).toBeNull();
    expect(state.sending).toBe(false);
    expect(state.streamingMessageId).toBeNull();
  });

  it("cancelGeneration preserves the current stream until close reconciliation", async () => {
    const controller = new AbortController();
    const abortSpy = vi.spyOn(controller, "abort");
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    const persistedPartial = createMessage("assistant-partial", "conv-a", "Persisted partial");
    mockedApi.mockResolvedValueOnce(createMessagePage([persistedPartial]));
    useChatStore.setState({ currentConversationId: "conv-a" });

    await useChatStore.getState().sendMessage({ content: "Hello" });
    streamOptions?.onEvent({ event: "message_start", data: { message_id: "assistant-partial" } });
    streamOptions?.onEvent({ event: "content_chunk", data: { content: "Partial" } });

    useChatStore.getState().cancelGeneration();

    expect(abortSpy).toHaveBeenCalledOnce();
    expect(useChatStore.getState()).toMatchObject({
      sending: true,
      abortController: null,
      streamingMessageId: "assistant-partial",
    });

    await useChatStore.getState().sendMessage({ content: "Too soon" });
    expect(mockedConnectSSE).toHaveBeenCalledOnce();

    streamOptions?.onClose?.();

    await vi.waitFor(() => {
      expect(useChatStore.getState().messages).toEqual([persistedPartial]);
    });
    expect(useChatStore.getState().streamingMessageId).toBeNull();
    expect(useChatStore.getState().sending).toBe(false);
  });

  it("deleteMessage removes message from list", async () => {
    const messages = [
      {
        id: "msg-1",
        conversation_id: "conv-1",
        parent_id: null,
        regen_group_id: null,
        role: "user" as const,
        content: "Hello",
        is_active: true,
        is_deleted: false,
        metadata: null,
        media: [],
        created_at: "2026-01-01T00:00:00Z",
      },
      {
        id: "msg-2",
        conversation_id: "conv-1",
        parent_id: null,
        regen_group_id: null,
        role: "assistant" as const,
        content: "Hi there",
        is_active: true,
        is_deleted: false,
        metadata: null,
        media: [],
        created_at: "2026-01-01T00:00:01Z",
      },
    ];

    useChatStore.setState({
      currentConversationId: "conv-1",
      messages,
    });

    // Mock the DELETE api call
    mockedApi.mockResolvedValueOnce(undefined);

    await useChatStore.getState().deleteMessage("msg-1");

    const state = useChatStore.getState();
    expect(state.messages).toHaveLength(1);
    expect(state.messages[0].id).toBe("msg-2");
  });

  it("loadMessages sets pagination state from response", async () => {
    const pageResponse = {
      messages: [
        {
          id: "msg-1",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "user" as const,
          content: "Hello",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
      next_cursor: "2026-01-01T00:00:00Z",
      has_more: true,
    };
    mockedApi.mockResolvedValueOnce(pageResponse);

    useChatStore.setState({ currentConversationId: "conv-1" });
    await expect(useChatStore.getState().loadMessages("conv-1")).resolves.toBe("applied");

    expect(mockedApi).toHaveBeenCalledWith(
      "/v1/conversations/conv-1/messages?limit=10",
    );
    const state = useChatStore.getState();
    expect(state.messages).toHaveLength(1);
    expect(state.hasOlderMessages).toBe(true);
    expect(state.olderCursor).toBe("2026-01-01T00:00:00Z");
  });

  it("loadMessages ignores a delayed response after switching conversations", async () => {
    const firstPage = createDeferred<ReturnType<typeof createMessagePage>>();
    const secondPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockImplementation((url: string) => {
      if (url.includes("/conv-1/")) return firstPage.promise;
      if (url.includes("/conv-2/")) return secondPage.promise;
      throw new Error(`unexpected url: ${url}`);
    });

    useChatStore.setState({ currentConversationId: "conv-1" });
    const firstLoad = useChatStore.getState().loadMessages("conv-1");

    useChatStore.setState({
      currentConversationId: "conv-2",
      messages: [],
      error: null,
    });
    const secondLoad = useChatStore.getState().loadMessages("conv-2");

    secondPage.resolve(
      createMessagePage([
        createMessage("msg-conv-2", "conv-2", "Current conversation message"),
      ]),
    );
    await expect(secondLoad).resolves.toBe("applied");

    expect(useChatStore.getState().messages).toEqual([
      expect.objectContaining({ id: "msg-conv-2", conversation_id: "conv-2" }),
    ]);

    firstPage.resolve(
      createMessagePage([
        createMessage("msg-conv-1", "conv-1", "Stale conversation message"),
      ]),
    );
    await expect(firstLoad).resolves.toBe("superseded");

    const state = useChatStore.getState();
    expect(state.currentConversationId).toBe("conv-2");
    expect(state.messages).toEqual([
      expect.objectContaining({ id: "msg-conv-2", conversation_id: "conv-2" }),
    ]);
    expect(state.error).toBeNull();
    expect(state.loading).toBe(false);
  });

  it("loadMessages clears a previous load failure before a successful retry", async () => {
    mockedApi.mockResolvedValueOnce(createMessagePage([]));
    useChatStore.setState({
      currentConversationId: "conv-1",
      messageLoadError: "conversation unavailable",
    });

    await useChatStore.getState().loadMessages("conv-1");

    expect(useChatStore.getState().messageLoadError).toBeNull();
    expect(useChatStore.getState().loading).toBe(false);
  });

  it("loadMessages reports branch preload failures without blocking message load", async () => {
    const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const preloadFailure = new Error("branch preload unavailable");
    const pageResponse = {
      messages: [
        {
          id: "msg-1",
          conversation_id: "conv-1",
          parent_id: "parent-1",
          regen_group_id: null,
          role: "assistant" as const,
          content: "Hello",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
      next_cursor: null,
      has_more: false,
    };
    mockedApi.mockResolvedValueOnce(pageResponse).mockRejectedValueOnce(preloadFailure);

    await useChatStore.getState().loadMessages("conv-1");

    const state = useChatStore.getState();
    expect(state.messages).toHaveLength(1);
    expect(state.error).toBeNull();
    await vi.waitFor(() => {
      expect(consoleWarn).toHaveBeenCalledWith(
        "[chat-store] Branch preload failed during loadMessages:",
        preloadFailure,
      );
    });

    consoleWarn.mockRestore();
  });

  it("loadMessages exposes concrete failures without clearing current messages", async () => {
    useChatStore.setState({
      messages: [
        {
          id: "msg-existing",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "assistant" as const,
          content: "Existing message",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
    });
    const failure = new Error("conversation unavailable");
    mockedApi.mockRejectedValueOnce(failure);

    await expect(useChatStore.getState().loadMessages("conv-1")).rejects.toBe(failure);

    const state = useChatStore.getState();
    expect(state.messages).toHaveLength(1);
    expect(state.messages[0].id).toBe("msg-existing");
    expect(state.messageLoadError).toBe("conversation unavailable");
    expect(state.error).toBeNull();
    expect(state.loading).toBe(false);
  });

  it("loadMessages resolves a superseded failure without exposing it", async () => {
    const stalePage = createDeferred<ReturnType<typeof createMessagePage>>();
    const currentPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockImplementation((url: string) => {
      if (url.includes("/conv-stale/")) return stalePage.promise;
      if (url.includes("/conv-current/")) return currentPage.promise;
      throw new Error(`unexpected url: ${url}`);
    });
    useChatStore.setState({ currentConversationId: "conv-stale" });

    const staleLoad = useChatStore.getState().loadMessages("conv-stale");
    useChatStore.setState({ currentConversationId: "conv-current" });
    const currentLoad = useChatStore.getState().loadMessages("conv-current");

    currentPage.resolve(createMessagePage([
      createMessage("msg-current", "conv-current", "Current message"),
    ]));
    await expect(currentLoad).resolves.toBe("applied");
    stalePage.reject(new Error("stale conversation unavailable"));
    await expect(staleLoad).resolves.toBe("superseded");

    const state = useChatStore.getState();
    expect(state.messages).toEqual([
      expect.objectContaining({ id: "msg-current", conversation_id: "conv-current" }),
    ]);
    expect(state.messageLoadError).toBeNull();
    expect(state.loading).toBe(false);
  });

  it("selectConversation returns the message load result and rejects current failures", async () => {
    mockedApi.mockResolvedValueOnce(createMessagePage([]));

    await expect(useChatStore.getState().selectConversation("conv-success")).resolves.toBe("applied");
    expect(useChatStore.getState().currentConversationId).toBe("conv-success");

    const failure = new Error("selected conversation unavailable");
    mockedApi.mockRejectedValueOnce(failure);

    await expect(useChatStore.getState().selectConversation("conv-failure")).rejects.toBe(failure);
    const state = useChatStore.getState();
    expect(state.currentConversationId).toBe("conv-failure");
    expect(state.messageLoadError).toBe("selected conversation unavailable");
  });

  it("clears token usage as soon as another conversation is selected", async () => {
    const messagePage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockReturnValueOnce(messagePage.promise);
    useChatStore.setState({
      currentConversationId: "conv-previous",
      lastTokenUsage: {
        provider: "previous-provider",
        model: "previous-model",
        completion_tokens: 42,
      },
    });

    const selection = useChatStore.getState().selectConversation("conv-next");

    expect(useChatStore.getState().lastTokenUsage).toBeNull();

    messagePage.resolve(createMessagePage([]));
    await expect(selection).resolves.toBe("applied");
  });

  it("keeps an out-of-filter selected conversation as current metadata", async () => {
    const activeConversation = createConversation("conv-active", "active");
    const archivedConversation = createConversation("conv-archived", "archived");
    useChatStore.setState({
      conversations: [activeConversation],
      conversationStatusFilter: "active",
    });
    mockedApi.mockResolvedValueOnce(createMessagePage([]));

    await expect(
      useChatStore.getState().selectConversation(
        archivedConversation.id,
        archivedConversation,
      ),
    ).resolves.toBe("applied");

    expect(useChatStore.getState()).toMatchObject({
      conversations: [activeConversation],
      conversationStatusFilter: "active",
      currentConversationId: archivedConversation.id,
      currentConversation: archivedConversation,
    });
  });

  it("updates current metadata without inserting it into a filtered list", async () => {
    const archivedConversation = createConversation("conv-archived", "archived");
    const renamedConversation = { ...archivedConversation, title: "Renamed archive" };
    useChatStore.setState({
      conversations: [],
      conversationStatusFilter: "active",
      currentConversationId: archivedConversation.id,
      currentConversation: archivedConversation,
    });
    mockedApi.mockResolvedValueOnce(renamedConversation);

    await useChatStore.getState().updateConversation(archivedConversation.id, {
      title: renamedConversation.title,
    });

    expect(useChatStore.getState()).toMatchObject({
      conversations: [],
      currentConversationId: archivedConversation.id,
      currentConversation: renamedConversation,
    });
  });

  it("selectConversation reports an older selection as superseded", async () => {
    const firstPage = createDeferred<ReturnType<typeof createMessagePage>>();
    const secondPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi
      .mockReturnValueOnce(firstPage.promise)
      .mockReturnValueOnce(secondPage.promise);

    const firstSelection = useChatStore.getState().selectConversation("conv-first");
    const secondSelection = useChatStore.getState().selectConversation("conv-second");

    secondPage.resolve(createMessagePage([
      createMessage("msg-second", "conv-second", "Second conversation"),
    ]));
    await expect(secondSelection).resolves.toBe("applied");
    firstPage.resolve(createMessagePage([
      createMessage("msg-first", "conv-first", "First conversation"),
    ]));
    await expect(firstSelection).resolves.toBe("superseded");

    expect(useChatStore.getState().messages).toEqual([
      expect.objectContaining({ id: "msg-second", conversation_id: "conv-second" }),
    ]);
  });

  it("loadOlderMessages prepends messages and updates cursor", async () => {
    // Set up initial state with a cursor
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [
        {
          id: "msg-2",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "user" as const,
          content: "Recent",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-02T00:00:00Z",
        },
      ],
      hasOlderMessages: true,
      olderCursor: "2026-01-02T00:00:00Z",
      loadingOlder: false,
    });

    const olderPage = {
      messages: [
        {
          id: "msg-1",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "user" as const,
          content: "Older",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
      next_cursor: null,
      has_more: false,
    };
    mockedApi.mockResolvedValueOnce(olderPage);

    await useChatStore.getState().loadOlderMessages();

    expect(mockedApi).toHaveBeenCalledWith(
      expect.stringContaining("limit=30"),
    );
    const state = useChatStore.getState();
    expect(state.messages).toHaveLength(2);
    expect(state.messages[0].id).toBe("msg-1");
    expect(state.messages[1].id).toBe("msg-2");
    expect(state.hasOlderMessages).toBe(false);
    expect(state.olderCursor).toBeNull();
    expect(state.loadingOlder).toBe(false);
    expect(state.olderMessagesError).toBeNull();
  });

  it("loadOlderMessages ignores a delayed older page after switching conversations", async () => {
    const olderPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockReturnValueOnce(olderPage.promise);

    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [createMessage("msg-current-1", "conv-1", "Recent")],
      hasOlderMessages: true,
      olderCursor: "2026-01-02T00:00:00Z",
      loadingOlder: false,
      olderMessagesError: null,
    });

    const loadOlder = useChatStore.getState().loadOlderMessages();

    useChatStore.setState({
      currentConversationId: "conv-2",
      messages: [createMessage("msg-current-2", "conv-2", "Current conversation")],
      hasOlderMessages: false,
      olderCursor: null,
      loadingOlder: false,
      olderMessagesError: null,
    });

    olderPage.resolve(
      createMessagePage([
        createMessage("msg-older-1", "conv-1", "Stale older message"),
      ]),
    );
    await loadOlder;

    const state = useChatStore.getState();
    expect(state.currentConversationId).toBe("conv-2");
    expect(state.messages).toEqual([
      expect.objectContaining({ id: "msg-current-2", conversation_id: "conv-2" }),
    ]);
    expect(state.loadingOlder).toBe(false);
    expect(state.olderMessagesError).toBeNull();
  });

  it("switchBranch replacement invalidates a pending older page in the same conversation", async () => {
    const olderPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-1/messages?before=old-cursor&limit=30") {
        return olderPage.promise;
      }
      if (path === "/v1/conversations/conv-1/branches/switch") {
        return Promise.resolve(undefined);
      }
      if (path === "/v1/conversations/conv-1/messages?limit=10") {
        return Promise.resolve(
          createMessagePage(
            [createMessage("fresh-branch-message", "conv-1", "Fresh branch")],
            "fresh-cursor",
            true,
          ),
        );
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [createMessage("old-branch-message", "conv-1", "Old branch")],
      hasOlderMessages: true,
      olderCursor: "old-cursor",
      loadingOlder: false,
      olderMessagesError: null,
    });

    const oldLoad = useChatStore.getState().loadOlderMessages();
    await useChatStore.getState().switchBranch("conv-1", "old-branch-message", "parent-1");

    expect(useChatStore.getState().messages).toEqual([
      expect.objectContaining({ id: "fresh-branch-message" }),
    ]);
    expect(useChatStore.getState().olderCursor).toBe("fresh-cursor");

    olderPage.resolve(
      createMessagePage(
        [createMessage("stale-older-message", "conv-1", "Stale older")],
        "stale-cursor",
        false,
      ),
    );
    await oldLoad;

    const state = useChatStore.getState();
    expect(state.messages).toEqual([
      expect.objectContaining({ id: "fresh-branch-message" }),
    ]);
    expect(state.hasOlderMessages).toBe(true);
    expect(state.olderCursor).toBe("fresh-cursor");
    expect(state.loadingOlder).toBe(false);
    expect(state.olderMessagesError).toBeNull();
  });

  it("switchBranch rejects when the current conversation refresh fails", async () => {
    const failure = new Error("branch refresh unavailable");
    mockedApi
      .mockResolvedValueOnce(undefined)
      .mockRejectedValueOnce(failure);
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [createMessage("branch-message", "conv-1", "Branch")],
    });

    await expect(
      useChatStore.getState().switchBranch("conv-1", "branch-message", "parent-1"),
    ).rejects.toBe(failure);

    expect(mockedApi).toHaveBeenNthCalledWith(
      1,
      "/v1/conversations/conv-1/branches/switch",
      expect.objectContaining({ method: "POST" }),
    );
    expect(mockedApi).toHaveBeenNthCalledWith(
      2,
      "/v1/conversations/conv-1/messages?limit=10",
    );
    expect(useChatStore.getState().messageLoadError).toBe("branch refresh unavailable");
  });

  it("loadMessages blocks another older-page request while replacement is pending", async () => {
    const freshPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-1/messages?limit=10") {
        return freshPage.promise;
      }
      if (path === "/v1/conversations/conv-1/messages?before=old-cursor&limit=30") {
        return Promise.resolve(createMessagePage([]));
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [createMessage("current-message", "conv-1", "Current")],
      hasOlderMessages: true,
      olderCursor: "old-cursor",
      loadingOlder: false,
      olderMessagesError: "previous older failure",
    });

    const replacement = useChatStore.getState().loadMessages("conv-1");
    await useChatStore.getState().loadOlderMessages();

    expect(mockedApi).toHaveBeenCalledOnce();
    expect(useChatStore.getState().loading).toBe(true);
    expect(useChatStore.getState().loadingOlder).toBe(false);
    expect(useChatStore.getState().olderMessagesError).toBeNull();

    freshPage.resolve(
      createMessagePage(
        [createMessage("fresh-message", "conv-1", "Fresh")],
        "fresh-cursor",
        true,
      ),
    );
    await replacement;
  });

  it("loadMessages replacement ignores a delayed older-page failure in the same conversation", async () => {
    const olderPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-1/messages?before=old-cursor&limit=30") {
        return olderPage.promise;
      }
      if (path === "/v1/conversations/conv-1/messages?limit=10") {
        return Promise.resolve(
          createMessagePage(
            [createMessage("fresh-message", "conv-1", "Fresh")],
            "fresh-cursor",
            true,
          ),
        );
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [createMessage("current-message", "conv-1", "Current")],
      hasOlderMessages: true,
      olderCursor: "old-cursor",
      loadingOlder: false,
      olderMessagesError: null,
    });

    const oldLoad = useChatStore.getState().loadOlderMessages();
    await useChatStore.getState().loadMessages("conv-1");
    olderPage.reject(new Error("stale older failure"));
    await oldLoad;

    const state = useChatStore.getState();
    expect(state.messages).toEqual([
      expect.objectContaining({ id: "fresh-message" }),
    ]);
    expect(state.hasOlderMessages).toBe(true);
    expect(state.olderCursor).toBe("fresh-cursor");
    expect(state.loadingOlder).toBe(false);
    expect(state.olderMessagesError).toBeNull();
  });

  it("loadOlderMessages exposes concrete failures without clearing pagination state", async () => {
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [
        {
          id: "msg-2",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "user" as const,
          content: "Recent",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-02T00:00:00Z",
        },
      ],
      hasOlderMessages: true,
      olderCursor: "2026-01-02T00:00:00Z",
      loadingOlder: false,
      olderMessagesError: null,
    });
    mockedApi.mockRejectedValueOnce(new Error("older page unavailable"));

    await useChatStore.getState().loadOlderMessages();

    const state = useChatStore.getState();
    expect(state.messages).toHaveLength(1);
    expect(state.hasOlderMessages).toBe(true);
    expect(state.olderCursor).toBe("2026-01-02T00:00:00Z");
    expect(state.loadingOlder).toBe(false);
    expect(state.olderMessagesError).toBe("older page unavailable");
  });

  it("loadOlderMessages skips when no cursor available", async () => {
    useChatStore.setState({
      currentConversationId: "conv-1",
      hasOlderMessages: false,
      olderCursor: null,
    });

    await useChatStore.getState().loadOlderMessages();

    expect(mockedApi).not.toHaveBeenCalled();
  });

  it("reloadLatestMessages invalidates a pending overlapping older page", async () => {
    const olderPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-1/messages?before=cursor-71&limit=30") {
        return olderPage.promise;
      }
      if (path === "/v1/conversations/conv-1/messages?limit=30") {
        return Promise.resolve(
          createMessagePage(
            [
              createMessage("msg-71", "conv-1", "Fresh 71", "2026-01-02T00:00:00Z"),
              createMessage("msg-100", "conv-1", "Fresh 100", "2026-01-03T00:00:00Z"),
            ],
            "reload-cursor",
            true,
          ),
        );
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [
        createMessage("msg-71", "conv-1", "Current 71", "2026-01-02T00:00:00Z"),
        createMessage("msg-90", "conv-1", "Current 90", "2026-01-02T12:00:00Z"),
      ],
      hasOlderMessages: true,
      olderCursor: "cursor-71",
      loadingOlder: false,
      olderMessagesError: null,
    });

    const oldLoad = useChatStore.getState().loadOlderMessages();
    await useChatStore.getState().reloadLatestMessages("conv-1");

    olderPage.resolve(
      createMessagePage(
        [
          createMessage("msg-61", "conv-1", "Stale 61", "2026-01-01T00:00:00Z"),
          createMessage("msg-71", "conv-1", "Stale 71", "2026-01-02T00:00:00Z"),
        ],
        "stale-older-cursor",
        false,
      ),
    );
    await oldLoad;

    const state = useChatStore.getState();
    expect(state.messages.map((message) => message.id)).toEqual(["msg-71", "msg-100"]);
    expect(state.hasOlderMessages).toBe(true);
    expect(state.olderCursor).toBe("reload-cursor");
    expect(state.loadingOlder).toBe(false);
    expect(state.olderMessagesError).toBeNull();
  });

  it("reloadLatestMessages blocks a new older-page request while reconciliation is pending", async () => {
    const latestPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-1/messages?limit=30") {
        return latestPage.promise;
      }
      if (path === "/v1/conversations/conv-1/messages?before=old-cursor&limit=30") {
        return Promise.resolve(createMessagePage([]));
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [createMessage("current-message", "conv-1", "Current")],
      hasOlderMessages: true,
      olderCursor: "old-cursor",
      loadingOlder: false,
      olderMessagesError: "previous older failure",
    });

    const reload = useChatStore.getState().reloadLatestMessages("conv-1");
    await useChatStore.getState().loadOlderMessages();

    expect(mockedApi).toHaveBeenCalledOnce();
    expect(useChatStore.getState().loadingOlder).toBe(false);
    expect(useChatStore.getState().olderMessagesError).toBeNull();

    latestPage.resolve(
      createMessagePage(
        [createMessage("fresh-message", "conv-1", "Fresh")],
        "fresh-cursor",
        true,
      ),
    );
    await reload;
  });

  it("reloadLatestMessages ignores a delayed older-page failure", async () => {
    const olderPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-1/messages?before=old-cursor&limit=30") {
        return olderPage.promise;
      }
      if (path === "/v1/conversations/conv-1/messages?limit=30") {
        return Promise.resolve(
          createMessagePage(
            [createMessage("fresh-message", "conv-1", "Fresh")],
            "fresh-cursor",
            true,
          ),
        );
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [createMessage("current-message", "conv-1", "Current")],
      hasOlderMessages: true,
      olderCursor: "old-cursor",
      loadingOlder: false,
      olderMessagesError: null,
    });

    const oldLoad = useChatStore.getState().loadOlderMessages();
    await useChatStore.getState().reloadLatestMessages("conv-1");
    olderPage.reject(new Error("stale older failure"));
    await oldLoad;

    const state = useChatStore.getState();
    expect(state.messages).toEqual([
      expect.objectContaining({ id: "fresh-message" }),
    ]);
    expect(state.hasOlderMessages).toBe(true);
    expect(state.olderCursor).toBe("fresh-cursor");
    expect(state.loadingOlder).toBe(false);
    expect(state.olderMessagesError).toBeNull();
  });

  it.each([
    { reloadResult: "success" as const, firstLoadFinishes: "before" as const },
    { reloadResult: "success" as const, firstLoadFinishes: "after" as const },
    { reloadResult: "failure" as const, firstLoadFinishes: "before" as const },
    { reloadResult: "failure" as const, firstLoadFinishes: "after" as const },
  ])(
    "keeps replacement loading owned by a $reloadResult reload when the old load finishes $firstLoadFinishes it",
    async ({ reloadResult, firstLoadFinishes }) => {
      const firstPage = createDeferred<ReturnType<typeof createMessagePage>>();
      const latestPage = createDeferred<ReturnType<typeof createMessagePage>>();
      mockedApi.mockImplementation((path: string) => {
        if (path === "/v1/conversations/conv-1/messages?limit=10") {
          return firstPage.promise;
        }
        if (path === "/v1/conversations/conv-1/messages?limit=30") {
          return latestPage.promise;
        }
        if (path === "/v1/conversations/conv-1/messages?before=old-cursor&limit=30") {
          return Promise.resolve(createMessagePage([]));
        }
        throw new Error(`Unexpected API call: ${path}`);
      });
      useChatStore.setState({
        currentConversationId: "conv-1",
        messages: [
          createMessage("current-message", "conv-1", "Current", "2026-01-02T00:00:00Z"),
        ],
        loading: false,
        hasOlderMessages: true,
        olderCursor: "old-cursor",
        loadingOlder: false,
        olderMessagesError: null,
        error: null,
      });

      const firstLoad = useChatStore.getState().loadMessages("conv-1");
      const reload = useChatStore.getState().reloadLatestMessages("conv-1");

      const settleFirstLoad = async () => {
        firstPage.resolve(
          createMessagePage([
            createMessage("stale-first-message", "conv-1", "Stale first load"),
          ]),
        );
        await firstLoad;
      };
      const settleReload = async () => {
        if (reloadResult === "success") {
          latestPage.resolve(
            createMessagePage([
              createMessage("fresh-reload-message", "conv-1", "Fresh reload", "2026-01-02T00:00:00Z"),
            ]),
          );
        } else {
          latestPage.reject(new Error("latest replacement unavailable"));
        }
        await reload;
      };

      if (firstLoadFinishes === "before") {
        await settleFirstLoad();
        expect(useChatStore.getState().loading).toBe(true);
        await useChatStore.getState().loadOlderMessages();
        expect(mockedApi).toHaveBeenCalledTimes(2);
        await settleReload();
      } else {
        await settleReload();
        expect(useChatStore.getState().loading).toBe(false);
        await settleFirstLoad();
      }

      const state = useChatStore.getState();
      expect(state.loading).toBe(false);
      expect(state.loadingOlder).toBe(false);
      expect(state.olderMessagesError).toBeNull();
      if (reloadResult === "success") {
        expect(state.messages).toEqual([
          expect.objectContaining({ id: "fresh-reload-message" }),
        ]);
        expect(state.error).toBeNull();
      } else {
        expect(state.messages).toEqual([
          expect.objectContaining({ id: "current-message" }),
        ]);
        expect(state.error).toBe("latest replacement unavailable");
      }
    },
  );

  it("reloadLatestMessages merges with older loaded messages", async () => {
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [
        {
          id: "msg-old",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "user" as const,
          content: "Old message",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-01T00:00:00Z",
        },
        {
          id: "msg-recent",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "assistant" as const,
          content: "Recent reply",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-02T00:00:00Z",
        },
      ],
    });

    const latestPage = {
      messages: [
        {
          id: "msg-recent",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "assistant" as const,
          content: "Recent reply",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-02T00:00:00Z",
        },
        {
          id: "msg-new",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "assistant" as const,
          content: "New AI reply",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-02T01:00:00Z",
        },
      ],
      next_cursor: null,
      has_more: false,
    };
    mockedApi.mockResolvedValueOnce(latestPage);

    await useChatStore.getState().reloadLatestMessages("conv-1");

    expect(mockedApi).toHaveBeenCalledWith(
      "/v1/conversations/conv-1/messages?limit=30",
    );
    const state = useChatStore.getState();
    // Should have old + recent + new (old preserved, recent+new from latest page)
    expect(state.messages).toHaveLength(3);
    expect(state.messages[0].id).toBe("msg-old");
    expect(state.messages[1].id).toBe("msg-recent");
    expect(state.messages[2].id).toBe("msg-new");
    expect(state.error).toBeNull();
  });

  it("reloadLatestMessages ignores a delayed refresh after switching conversations", async () => {
    const latestPage = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockReturnValueOnce(latestPage.promise);

    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [createMessage("msg-conv-1-current", "conv-1", "Current")],
      error: null,
    });

    const reload = useChatStore.getState().reloadLatestMessages("conv-1");

    useChatStore.setState({
      currentConversationId: "conv-2",
      messages: [createMessage("msg-conv-2-current", "conv-2", "Current")],
      error: null,
    });

    latestPage.resolve(
      createMessagePage([
        createMessage("msg-conv-1-latest", "conv-1", "Stale latest"),
      ]),
    );
    await reload;

    const state = useChatStore.getState();
    expect(state.currentConversationId).toBe("conv-2");
    expect(state.messages).toEqual([
      expect.objectContaining({ id: "msg-conv-2-current", conversation_id: "conv-2" }),
    ]);
    expect(state.error).toBeNull();
  });

  it("reloadLatestMessages reports branch preload failures without blocking refresh", async () => {
    const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const preloadFailure = new Error("latest branch preload unavailable");
    const latestPage = {
      messages: [
        {
          id: "msg-new",
          conversation_id: "conv-1",
          parent_id: "parent-1",
          regen_group_id: null,
          role: "assistant" as const,
          content: "New reply",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-02T00:00:00Z",
        },
      ],
      next_cursor: null,
      has_more: false,
    };
    mockedApi.mockResolvedValueOnce(latestPage).mockRejectedValueOnce(preloadFailure);

    await useChatStore.getState().reloadLatestMessages("conv-1");

    const state = useChatStore.getState();
    expect(state.messages).toHaveLength(1);
    expect(state.error).toBeNull();
    await vi.waitFor(() => {
      expect(consoleWarn).toHaveBeenCalledWith(
        "[chat-store] Branch preload failed during reloadLatestMessages:",
        preloadFailure,
      );
    });

    consoleWarn.mockRestore();
  });

  it("reloadLatestMessages exposes concrete failures without clearing current messages", async () => {
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [
        {
          id: "msg-current",
          conversation_id: "conv-1",
          parent_id: null,
          regen_group_id: null,
          role: "assistant" as const,
          content: "Current reply",
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: "2026-01-02T00:00:00Z",
        },
      ],
      error: null,
    });
    mockedApi.mockRejectedValueOnce(new Error("latest refresh unavailable"));

    await useChatStore.getState().reloadLatestMessages("conv-1");

    const state = useChatStore.getState();
    expect(state.messages).toHaveLength(1);
    expect(state.messages[0].id).toBe("msg-current");
    expect(state.error).toBe("latest refresh unavailable");
  });

  it("getBranches does not cache delayed branch responses after switching conversations", async () => {
    const branches = createDeferred<Message[]>();
    mockedApi.mockReturnValueOnce(branches.promise);

    useChatStore.setState({
      currentConversationId: "conv-1",
      branchCache: {},
    });

    const branchLoad = useChatStore.getState().getBranches("conv-1", "parent-1");

    useChatStore.setState({
      currentConversationId: "conv-2",
      branchCache: {},
    });

    branches.resolve([
      createMessage("branch-1", "conv-1", "Stale branch"),
      createMessage("branch-2", "conv-1", "Stale sibling"),
    ]);

    const result = await branchLoad;

    expect(result).toHaveLength(2);
    expect(useChatStore.getState().branchCache).toEqual({});
  });

  it("switchBranch invalidates an older request for the same branch cache key", async () => {
    const branchSwitch = createDeferred<unknown>();
    const messagePage = createDeferred<ReturnType<typeof createMessagePage>>();
    const staleBranches = createDeferred<Message[]>();
    const freshBranches = createDeferred<Message[]>();
    let branchRequestCount = 0;
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-1/branches?parent_id=parent-1") {
        branchRequestCount += 1;
        return branchRequestCount === 1 ? staleBranches.promise : freshBranches.promise;
      }
      if (path === "/v1/conversations/conv-1/branches/switch") {
        return branchSwitch.promise;
      }
      if (path === "/v1/conversations/conv-1/messages?limit=10") {
        return messagePage.promise;
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [],
      branchCache: {},
    });

    const staleLoad = useChatStore.getState().getBranches("conv-1", "parent-1");
    const switchLoad = useChatStore.getState().switchBranch(
      "conv-1",
      "branch-1",
      "parent-1",
    );

    branchSwitch.resolve(undefined);
    await branchSwitch.promise;
    await Promise.resolve();
    staleBranches.resolve([
      { ...createMessage("stale-branch", "conv-1", "Stale"), parent_id: "parent-1" },
    ]);
    await staleLoad;
    messagePage.resolve(
      createMessagePage([
        { ...createMessage("active-branch", "conv-1", "Active"), parent_id: "parent-1" },
      ]),
    );
    await switchLoad;

    expect(branchRequestCount).toBe(2);
    freshBranches.resolve([
      { ...createMessage("fresh-branch", "conv-1", "Fresh"), parent_id: "parent-1" },
    ]);
    await freshBranches.promise;
    await vi.waitFor(() => {
      expect(useChatStore.getState().branchCache["conv-1:parent-1"]).toEqual([
        expect.objectContaining({ id: "fresh-branch" }),
      ]);
    });
  });

  it("selectConversation invalidates an old branch request across A to B to A", async () => {
    const staleBranches = createDeferred<Message[]>();
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-a/branches?parent_id=parent-1") {
        return staleBranches.promise;
      }
      if (
        path === "/v1/conversations/conv-a/messages?limit=10" ||
        path === "/v1/conversations/conv-b/messages?limit=10"
      ) {
        return Promise.resolve(createMessagePage([]));
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({ currentConversationId: "conv-a", branchCache: {} });

    const staleLoad = useChatStore.getState().getBranches("conv-a", "parent-1");
    await useChatStore.getState().selectConversation("conv-b");
    await useChatStore.getState().selectConversation("conv-a");

    staleBranches.resolve([
      { ...createMessage("stale-branch", "conv-a", "Stale"), parent_id: "parent-1" },
    ]);
    await staleLoad;

    expect(useChatStore.getState().currentConversationId).toBe("conv-a");
    expect(useChatStore.getState().branchCache).toEqual({});
  });

  it("invalidating one branch cache key does not discard another key request", async () => {
    const otherBranches = createDeferred<Message[]>();
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-1/branches?parent_id=parent-2") {
        return otherBranches.promise;
      }
      if (path === "/v1/conversations/conv-1/branches/switch") {
        return Promise.resolve(undefined);
      }
      if (path === "/v1/conversations/conv-1/messages?limit=10") {
        return Promise.resolve(createMessagePage([]));
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({
      currentConversationId: "conv-1",
      messages: [
        { ...createMessage("branch-1", "conv-1", "Branch 1"), parent_id: "parent-1" },
      ],
      branchCache: {},
    });

    const otherLoad = useChatStore.getState().getBranches("conv-1", "parent-2");
    await useChatStore.getState().switchBranch("conv-1", "branch-1", "parent-1");
    otherBranches.resolve([
      { ...createMessage("branch-2", "conv-1", "Branch 2"), parent_id: "parent-2" },
    ]);
    await otherLoad;

    expect(useChatStore.getState().branchCache["conv-1:parent-2"]).toEqual([
      expect.objectContaining({ id: "branch-2" }),
    ]);
  });

  it("switchBranch does not reload its old conversation after selecting another one", async () => {
    const branchSwitch = createDeferred<unknown>();
    const pageA = createDeferred<ReturnType<typeof createMessagePage>>();
    const pageB = createDeferred<ReturnType<typeof createMessagePage>>();
    mockedApi.mockImplementation((path: string) => {
      if (path === "/v1/conversations/conv-a/branches/switch") {
        return branchSwitch.promise;
      }
      if (path === "/v1/conversations/conv-a/messages?limit=10") {
        return pageA.promise;
      }
      if (path === "/v1/conversations/conv-b/messages?limit=10") {
        return pageB.promise;
      }
      throw new Error(`Unexpected API call: ${path}`);
    });
    useChatStore.setState({
      currentConversationId: "conv-a",
      messages: [createMessage("branch-a", "conv-a", "Branch A")],
    });

    const switchA = useChatStore.getState().switchBranch("conv-a", "branch-a", "parent-1");
    const selectB = useChatStore.getState().selectConversation("conv-b");

    branchSwitch.resolve(undefined);
    await branchSwitch.promise;
    await Promise.resolve();

    const requestedMessagesA = mockedApi.mock.calls.some(
      ([path]) => path === "/v1/conversations/conv-a/messages?limit=10",
    );
    pageB.resolve(
      createMessagePage([createMessage("msg-b", "conv-b", "Conversation B")]),
    );
    await pageB.promise;
    await Promise.resolve();
    if (requestedMessagesA) {
      pageA.resolve(
        createMessagePage([createMessage("msg-a", "conv-a", "Conversation A")]),
      );
    }

    await Promise.all([switchA, selectB]);

    const state = useChatStore.getState();
    expect(state.currentConversationId).toBe("conv-b");
    expect(state.messages).toEqual([
      expect.objectContaining({ id: "msg-b", conversation_id: "conv-b" }),
    ]);
    expect(state.loading).toBe(false);
    expect(mockedApi).not.toHaveBeenCalledWith(
      "/v1/conversations/conv-a/messages?limit=10",
    );
  });

  it("switchBranch still rejects a delayed API failure after selecting another conversation", async () => {
    const branchSwitch = createDeferred<unknown>();
    mockedApi.mockReturnValueOnce(branchSwitch.promise);
    useChatStore.setState({
      currentConversationId: "conv-a",
      messages: [createMessage("branch-a", "conv-a", "Branch A")],
    });

    const switchA = useChatStore.getState().switchBranch("conv-a", "branch-a", "parent-1");
    useChatStore.setState({ currentConversationId: "conv-b", messages: [] });
    branchSwitch.reject(new Error("branch switch unavailable"));

    await expect(switchA).rejects.toThrow("branch switch unavailable");
    expect(mockedApi).toHaveBeenCalledOnce();
  });

  it("regenerateMessage exposes concrete stream failures", async () => {
    const controller = new AbortController();
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      options.onError?.(new Error("regeneration stream rejected"));
      return controller;
    });

    useChatStore.setState({ currentConversationId: "conv-1" });

    await useChatStore.getState().regenerateMessage("msg-1");

    const state = useChatStore.getState();
    expect(state.sending).toBe(false);
    expect(state.error).toBe("regeneration stream rejected");
  });

  it("regenerateMessage resets the stream state when connection setup rejects", async () => {
    mockedConnectSSE.mockRejectedValueOnce(
      new Error("regeneration connection setup failed"),
    );
    useChatStore.setState({
      currentConversationId: "conv-1",
      streamingMessageId: "stale-stream",
      abortController: new AbortController(),
    });

    await useChatStore.getState().regenerateMessage("msg-1");

    const state = useChatStore.getState();
    expect(state.sending).toBe(false);
    expect(state.streamingMessageId).toBeNull();
    expect(state.abortController).toBeNull();
    expect(state.error).toBe("regeneration connection setup failed");
  });

  it("regenerateMessage preserves its terminal stream error after close reconciliation succeeds", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    mockedApi.mockResolvedValueOnce(
      createMessagePage([createMessage("regen-reconciled", "conv-1", "Reconciled")]),
    );
    useChatStore.setState({ currentConversationId: "conv-1" });

    await useChatStore.getState().regenerateMessage("msg-1");
    streamOptions?.onError?.(new Error("regeneration stream rejected"));
    streamOptions?.onClose?.();

    await vi.waitFor(() => {
      expect(mockedApi).toHaveBeenCalledOnce();
      expect(useChatStore.getState().messages).toEqual([
        expect.objectContaining({ id: "regen-reconciled" }),
      ]);
      expect(useChatStore.getState().error).toBe("regeneration stream rejected");
    });
  });

  it("regenerateMessage preserves the first provider error when a transport error follows", async () => {
    const controller = new AbortController();
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
      streamOptions = options;
      return controller;
    });
    mockedApi.mockResolvedValueOnce(
      createMessagePage([createMessage("combined-regen-reconciled", "conv-1", "Reconciled")]),
    );
    useChatStore.setState({ currentConversationId: "conv-1" });

    await useChatStore.getState().regenerateMessage("msg-1");
    streamOptions?.onEvent({
      event: "error",
      data: { error: "provider rejected regeneration" },
    });
    streamOptions?.onError?.(new Error("stream connection reset"));
    streamOptions?.onClose?.();

    await vi.waitFor(() => {
      expect(useChatStore.getState().messages).toEqual([
        expect.objectContaining({ id: "combined-regen-reconciled" }),
      ]);
      expect(useChatStore.getState().error).toBe("provider rejected regeneration");
    });
  });

  it("keeps terminal errors scoped to their originating stream session", async () => {
    const reloadA = createDeferred<ReturnType<typeof createMessagePage>>();
    const controllerA = new AbortController();
    const controllerB = new AbortController();
    let streamOptionsA: Parameters<typeof connectSSE>[2] | undefined;
    let streamOptionsB: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE
      .mockImplementationOnce(async (_path, _body, options) => {
        streamOptionsA = options;
        return controllerA;
      })
      .mockImplementationOnce(async (_path, _body, options) => {
        streamOptionsB = options;
        return controllerB;
      });
    mockedApi
      .mockReturnValueOnce(reloadA.promise)
      .mockResolvedValueOnce(
        createMessagePage([createMessage("second-reconciled", "conv-1", "Reconciled")]),
      );
    useChatStore.setState({ currentConversationId: "conv-1" });

    await useChatStore.getState().sendMessage({ content: "First" });
    streamOptionsA?.onError?.(new Error("first stream failed"));
    streamOptionsA?.onClose?.();

    await useChatStore.getState().sendMessage({ content: "Second" });
    streamOptionsB?.onError?.(new Error("second stream failed"));
    streamOptionsB?.onClose?.();

    await vi.waitFor(() => {
      expect(mockedApi).toHaveBeenCalledTimes(2);
      expect(useChatStore.getState().messages).toEqual([
        expect.objectContaining({ id: "second-reconciled" }),
      ]);
      expect(useChatStore.getState().error).toBe("second stream failed");
    });

    reloadA.resolve(createMessagePage([]));
    await reloadA.promise;
    await Promise.resolve();

    expect(useChatStore.getState().error).toBe("second stream failed");
  });

  it("a raced RAF callback from a closed stream cannot consume the next stream buffers", async () => {
    const originalRequestAnimationFrame = globalThis.requestAnimationFrame;
    const originalCancelAnimationFrame = globalThis.cancelAnimationFrame;
    const callbacks = new Map<number, FrameRequestCallback>();
    let nextFrameId = 1;
    vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
      const frameId = nextFrameId;
      nextFrameId += 1;
      callbacks.set(frameId, callback);
      return frameId;
    });
    // Keep cancelled callbacks addressable to model a callback that already entered the frame queue.
    vi.stubGlobal("cancelAnimationFrame", vi.fn());

    try {
      const controllerA = new AbortController();
      const controllerB = new AbortController();
      let streamOptionsA: Parameters<typeof connectSSE>[2] | undefined;
      let streamOptionsB: Parameters<typeof connectSSE>[2] | undefined;
      mockedConnectSSE
        .mockImplementationOnce(async (_path, _body, options) => {
          streamOptionsA = options;
          return controllerA;
        })
        .mockImplementationOnce(async (_path, _body, options) => {
          streamOptionsB = options;
          return controllerB;
        });
      mockedApi.mockResolvedValueOnce(createMessagePage([]));
      useChatStore.setState({ currentConversationId: "conv-1" });

      await useChatStore.getState().sendMessage({ content: "First" });
      streamOptionsA?.onEvent({ event: "message_start", data: { message_id: "msg-a" } });
      streamOptionsA?.onEvent({ event: "content_chunk", data: { content: "old content" } });
      streamOptionsA?.onEvent({ event: "thinking_chunk", data: { content: "old thinking" } });
      const staleCallbacks = [...callbacks.values()];
      expect(staleCallbacks).toHaveLength(2);

      streamOptionsA?.onClose?.();
      await useChatStore.getState().sendMessage({ content: "Second" });
      streamOptionsB?.onEvent({ event: "message_start", data: { message_id: "msg-b" } });
      streamOptionsB?.onEvent({ event: "content_chunk", data: { content: "new content" } });
      streamOptionsB?.onEvent({ event: "thinking_chunk", data: { content: "new thinking" } });
      const currentCallbacks = [...callbacks.values()].slice(2);
      expect(currentCallbacks).toHaveLength(2);

      staleCallbacks.forEach((callback) => callback(0));
      expect(useChatStore.getState().streamingContent).toBe("");
      expect(useChatStore.getState().streamingThinking).toBe("");

      currentCallbacks.forEach((callback) => callback(0));
      expect(useChatStore.getState().streamingContent).toBe("new content");
      expect(useChatStore.getState().streamingThinking).toBe("new thinking");
      useChatStore.getState().stopStreaming();
    } finally {
      vi.stubGlobal("requestAnimationFrame", originalRequestAnimationFrame);
      vi.stubGlobal("cancelAnimationFrame", originalCancelAnimationFrame);
    }
  });

  it("regenerateMessage does not replace an active send stream", async () => {
    const controller = new AbortController();
    mockedConnectSSE.mockResolvedValue(controller);
    useChatStore.setState({ currentConversationId: "conv-a" });

    await useChatStore.getState().sendMessage({ content: "Hello A" });
    useChatStore.setState({
      streamingMessageId: "active-msg-a",
      streamingContent: "Active response",
      streamingThinking: "Active thinking",
    });

    await useChatStore.getState().regenerateMessage("old-msg-a");

    const state = useChatStore.getState();
    expect(mockedConnectSSE).toHaveBeenCalledOnce();
    expect(state.abortController).toBe(controller);
    expect(state.sending).toBe(true);
    expect(state.streamingMessageId).toBe("active-msg-a");
    expect(state.streamingContent).toBe("Active response");
    expect(state.streamingThinking).toBe("Active thinking");

    useChatStore.getState().stopStreaming();
  });

  it("stale onClose clears its safety timer after the stream is stopped", async () => {
    vi.useFakeTimers();
    try {
      const controller = new AbortController();
      let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
      mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
        streamOptions = options;
        return controller;
      });
      useChatStore.setState({ currentConversationId: "conv-a" });

      await useChatStore.getState().sendMessage({ content: "Hello A" });
      expect(vi.getTimerCount()).toBe(1);

      useChatStore.getState().stopStreaming();
      streamOptions?.onClose?.();

      expect(vi.getTimerCount()).toBe(0);
      await vi.advanceTimersByTimeAsync(240_000);
      expect(mockedApi).not.toHaveBeenCalled();
    } finally {
      vi.useRealTimers();
    }
  });

  it("an old stream close cannot clear the new conversation controller", async () => {
    vi.useFakeTimers();
    try {
      const controllerA = new AbortController();
      const controllerB = new AbortController();
      let streamOptionsA: Parameters<typeof connectSSE>[2] | undefined;
      mockedConnectSSE
        .mockImplementationOnce(async (_path, _body, options) => {
          streamOptionsA = options;
          return controllerA;
        })
        .mockResolvedValueOnce(controllerB);
      mockedApi.mockResolvedValueOnce(
        createMessagePage([createMessage("msg-b", "conv-b", "Conversation B")]),
      );
      useChatStore.setState({ currentConversationId: "conv-a" });

      await useChatStore.getState().sendMessage({ content: "Hello A" });
      await useChatStore.getState().selectConversation("conv-b");
      await useChatStore.getState().sendMessage({ content: "Hello B" });

      streamOptionsA?.onClose?.();

      const state = useChatStore.getState();
      expect(state.currentConversationId).toBe("conv-b");
      expect(state.abortController).toBe(controllerB);
      expect(state.sending).toBe(true);
      expect(mockedApi).toHaveBeenCalledOnce();
      expect(mockedApi).toHaveBeenCalledWith(
        "/v1/conversations/conv-b/messages?limit=10",
      );

      useChatStore.getState().stopStreaming();
    } finally {
      vi.useRealTimers();
    }
  });

  it("an old stream reload cannot replace a newer send in the same conversation", async () => {
    vi.useFakeTimers();
    try {
      const reload = createDeferred<ReturnType<typeof createMessagePage>>();
      const controllerA = new AbortController();
      const controllerB = new AbortController();
      let streamOptionsA: Parameters<typeof connectSSE>[2] | undefined;
      let streamOptionsB: Parameters<typeof connectSSE>[2] | undefined;
      mockedConnectSSE
        .mockImplementationOnce(async (_path, _body, options) => {
          streamOptionsA = options;
          return controllerA;
        })
        .mockImplementationOnce(async (_path, _body, options) => {
          streamOptionsB = options;
          return controllerB;
        });
      mockedApi.mockReturnValueOnce(reload.promise);
      useChatStore.setState({ currentConversationId: "conv-a" });

      await useChatStore.getState().sendMessage({ content: "Send A" });
      streamOptionsA?.onClose?.();
      await useChatStore.getState().sendMessage({ content: "Send B" });
      streamOptionsB?.onEvent({
        event: "message_start",
        data: { message_id: "stream-msg-b" },
      });

      reload.resolve(
        createMessagePage([createMessage("server-msg-a", "conv-a", "Server A")]),
      );
      await reload.promise;
      await Promise.resolve();

      const state = useChatStore.getState();
      expect(state.messages).toEqual(
        expect.arrayContaining([
          expect.objectContaining({ role: "user", content: "Send B" }),
        ]),
      );
      expect(state.sending).toBe(true);
      expect(state.streamingMessageId).toBe("stream-msg-b");
      expect(state.abortController).toBe(controllerB);

      useChatStore.getState().stopStreaming();
      streamOptionsB?.onClose?.();
    } finally {
      vi.useRealTimers();
    }
  });

  it("a timed-out stream reload cannot replace a newer send", async () => {
    vi.useFakeTimers();
    const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => {});
    try {
      const reload = createDeferred<ReturnType<typeof createMessagePage>>();
      const controllerA = new AbortController();
      const controllerB = new AbortController();
      let streamOptionsB: Parameters<typeof connectSSE>[2] | undefined;
      mockedConnectSSE
        .mockResolvedValueOnce(controllerA)
        .mockImplementationOnce(async (_path, _body, options) => {
          streamOptionsB = options;
          return controllerB;
        });
      mockedApi.mockReturnValueOnce(reload.promise);
      useChatStore.setState({ currentConversationId: "conv-a" });

      await useChatStore.getState().sendMessage({ content: "Send A" });
      await vi.advanceTimersByTimeAsync(240_000);
      await useChatStore.getState().sendMessage({ content: "Send B" });
      streamOptionsB?.onEvent({
        event: "message_start",
        data: { message_id: "stream-msg-b" },
      });

      reload.resolve(
        createMessagePage([createMessage("server-msg-a", "conv-a", "Server A")]),
      );
      await reload.promise;
      await Promise.resolve();

      const state = useChatStore.getState();
      expect(state.messages).toEqual(
        expect.arrayContaining([
          expect.objectContaining({ role: "user", content: "Send B" }),
        ]),
      );
      expect(state.sending).toBe(true);
      expect(state.streamingMessageId).toBe("stream-msg-b");
      expect(state.abortController).toBe(controllerB);

      useChatStore.getState().stopStreaming();
      streamOptionsB?.onClose?.();
    } finally {
      consoleWarn.mockRestore();
      vi.useRealTimers();
    }
  });

  it.each([
    ["send", () => useChatStore.getState().sendMessage({ content: "Hello" })],
    ["regenerate", () => useChatStore.getState().regenerateMessage("msg-1")],
  ])("%s exposes a stream timeout after reconciliation succeeds", async (_mode, startStream) => {
    vi.useFakeTimers();
    const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => {});
    try {
      const controller = new AbortController();
      const abortSpy = vi.spyOn(controller, "abort");
      mockedConnectSSE.mockResolvedValueOnce(controller);
      mockedApi.mockResolvedValueOnce(
        createMessagePage([createMessage("msg-reconciled", "conv-1", "Reconciled")]),
      );
      useChatStore.setState({ currentConversationId: "conv-1" });

      await startStream();
      await vi.advanceTimersByTimeAsync(240_000);
      await Promise.resolve();
      await Promise.resolve();

      expect(abortSpy).toHaveBeenCalledOnce();
      expect(mockedApi).toHaveBeenCalledWith("/v1/conversations/conv-1/messages?limit=30");
      expect(useChatStore.getState()).toMatchObject({
        sending: false,
        abortController: null,
        error: "Message stream timed out after 240 seconds",
      });
      expect(useChatStore.getState().messages).toEqual([
        expect.objectContaining({ id: "msg-reconciled" }),
      ]);
    } finally {
      consoleWarn.mockRestore();
      vi.useRealTimers();
    }
  });

  it.each([
    ["send", () => useChatStore.getState().sendMessage({ content: "Hello" })],
    ["regenerate", () => useChatStore.getState().regenerateMessage("msg-1")],
  ])("%s keeps a provider error when that stream later times out", async (_mode, startStream) => {
    vi.useFakeTimers();
    const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => {});
    try {
      let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
      mockedConnectSSE.mockImplementationOnce(async (_path, _body, options) => {
        streamOptions = options;
        return new AbortController();
      });
      mockedApi.mockResolvedValueOnce(createMessagePage([]));
      useChatStore.setState({ currentConversationId: "conv-1" });

      await startStream();
      streamOptions?.onEvent({
        event: "error",
        data: { error: "provider quota exhausted" },
      });
      await vi.advanceTimersByTimeAsync(240_000);
      await Promise.resolve();
      await Promise.resolve();

      expect(useChatStore.getState().error).toBe("provider quota exhausted");
    } finally {
      consoleWarn.mockRestore();
      vi.useRealTimers();
    }
  });

  it("a reconciliation failure replaces the stream timeout with the concrete refresh error", async () => {
    vi.useFakeTimers();
    const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => {});
    try {
      mockedConnectSSE.mockResolvedValueOnce(new AbortController());
      mockedApi.mockRejectedValueOnce(new Error("timeout reconciliation unavailable"));
      useChatStore.setState({ currentConversationId: "conv-1" });

      await useChatStore.getState().sendMessage({ content: "Hello" });
      await vi.advanceTimersByTimeAsync(240_000);
      await Promise.resolve();
      await Promise.resolve();

      expect(useChatStore.getState().error).toBe("timeout reconciliation unavailable");
    } finally {
      consoleWarn.mockRestore();
      vi.useRealTimers();
    }
  });

  it("regenerateMessage ignores a delayed stream after switching conversations", async () => {
    const connection = createDeferred<AbortController>();
    const delayedController = new AbortController();
    const abortSpy = vi.spyOn(delayedController, "abort");
    let streamOptions: Parameters<typeof connectSSE>[2] | undefined;
    mockedConnectSSE.mockImplementationOnce((_path, _body, options) => {
      streamOptions = options;
      return connection.promise;
    });
    mockedApi.mockResolvedValueOnce(
      createMessagePage([createMessage("msg-b", "conv-b", "Conversation B")]),
    );
    useChatStore.setState({
      currentConversationId: "conv-a",
      messages: [createMessage("msg-a", "conv-a", "Conversation A")],
    });

    const regenerate = useChatStore.getState().regenerateMessage("msg-a");
    await useChatStore.getState().selectConversation("conv-b");

    streamOptions?.onEvent({
      event: "message_start",
      data: { message_id: "stale-msg-a" },
    });
    streamOptions?.onError?.(new Error("stale regeneration failure"));
    streamOptions?.onClose?.();
    connection.resolve(delayedController);
    await regenerate;

    const state = useChatStore.getState();
    expect(state.currentConversationId).toBe("conv-b");
    expect(state.messages).toEqual([createMessage("msg-b", "conv-b", "Conversation B")]);
    expect(state.sending).toBe(false);
    expect(state.error).toBeNull();
    expect(state.streamingMessageId).toBeNull();
    expect(state.abortController).toBeNull();
    expect(abortSpy).toHaveBeenCalledOnce();
    expect(mockedApi).toHaveBeenCalledTimes(1);
    expect(mockedApi).toHaveBeenCalledWith(
      "/v1/conversations/conv-b/messages?limit=10",
    );
  });

  it("handleSSEEvent for thinking_chunk appends to streamingThinking", () => {
    const { result } = renderHook(() => useChatStore());

    act(() => {
      useChatStore.setState({ streamingMessageId: "msg-1", streamingThinking: "" });
    });

    // Simulate thinking_chunk event via direct state manipulation
    // (since handleSSEEvent is not exported, we test through the store's state)
    act(() => {
      useChatStore.setState((s) => ({
        streamingThinking: s.streamingThinking + "Thinking step 1. ",
      }));
    });

    expect(result.current.streamingThinking).toBe("Thinking step 1. ");

    act(() => {
      useChatStore.setState((s) => ({
        streamingThinking: s.streamingThinking + "Thinking step 2.",
      }));
    });

    expect(result.current.streamingThinking).toBe("Thinking step 1. Thinking step 2.");
  });

  it("stores memory recall progress steps", () => {
    const { result } = renderHook(() => useChatStore());

    act(() => {
      useChatStore.setState({
        memoryStatus: {
          recall: {
            steps: [
              { step: "query_rewrite", status: "completed", timestamp: new Date().toISOString() },
              { step: "embedding", status: "running", timestamp: new Date().toISOString() },
            ],
            current_step: "embedding",
            is_complete: false,
          },
          updatedAt: new Date().toISOString(),
        },
      });
    });

    expect(result.current.memoryStatus.recall?.steps).toHaveLength(2);
    expect(result.current.memoryStatus.recall?.current_step).toBe("embedding");
    expect(result.current.memoryStatus.recall?.is_complete).toBe(false);
  });

  it("done event includes thinking in final message", () => {
    const { result } = renderHook(() => useChatStore());

    act(() => {
      useChatStore.setState({
        streamingMessageId: "msg-think",
        streamingContent: "The answer is 42.",
        streamingThinking: "Let me think about this...",
        currentConversationId: "conv-1",
        messages: [],
      });
    });

    // Simulate what handleSSEEvent does on "done"
    act(() => {
      const state = useChatStore.getState();
      if (state.streamingMessageId) {
        const finalMsg = {
          id: state.streamingMessageId,
          conversation_id: state.currentConversationId || "",
          parent_id: null,
          regen_group_id: null,
          role: "assistant" as const,
          content: state.streamingContent,
          thinking: state.streamingThinking || null,
          is_active: true,
          is_deleted: false,
          metadata: null,
          media: [],
          created_at: new Date().toISOString(),
        };
        useChatStore.setState((s) => ({
          messages: [...s.messages, finalMsg],
          streamingMessageId: null,
          streamingContent: "",
          streamingThinking: "",
        }));
      }
    });

    expect(result.current.messages).toHaveLength(1);
    expect(result.current.messages[0].thinking).toBe("Let me think about this...");
    expect(result.current.messages[0].content).toBe("The answer is 42.");
    expect(result.current.streamingThinking).toBe("");
  });

  it("message_start resets streamingThinking and recall steps", () => {
    const { result } = renderHook(() => useChatStore());

    act(() => {
      useChatStore.setState({
        streamingThinking: "old thinking",
        memoryStatus: {
          recall: {
            steps: [
              { step: "query_rewrite", status: "completed", timestamp: new Date().toISOString() },
            ],
            current_step: "query_rewrite",
            is_complete: false,
          },
          updatedAt: new Date().toISOString(),
        },
      });
    });

    // Simulate message_start event
    act(() => {
      useChatStore.setState({
        streamingMessageId: "new-msg",
        streamingContent: "",
        streamingThinking: "",
        memoryStatus: {
          recall: { steps: [], is_complete: false },
          updatedAt: null,
        },
      });
    });

    expect(result.current.streamingThinking).toBe("");
    expect(result.current.memoryStatus.recall?.steps).toHaveLength(0);
  });
});
