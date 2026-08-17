import { beforeEach, describe, expect, it, vi } from "vitest";

import { deleteStructuredMessage } from "@/lib/assistant-ui/message-deletion";

const mocks = vi.hoisted(() => ({ api: vi.fn() }));

vi.mock("@/lib/api", () => ({ api: mocks.api }));

describe("deleteStructuredMessage", () => {
  beforeEach(() => {
    mocks.api.mockReset();
    mocks.api.mockResolvedValue({ deleted_count: 3 });
  });

  it("delegates a single-node delete to assistant-ui history", async () => {
    const deleteCurrentMessage = vi.fn();
    const refetchThread = vi.fn();

    await deleteStructuredMessage({
      mode: "single",
      conversationId: "conversation-1",
      messageId: "message-1",
      deleteCurrentMessage,
      refetchThread,
    });

    expect(deleteCurrentMessage).toHaveBeenCalledOnce();
    expect(mocks.api).not.toHaveBeenCalled();
    expect(refetchThread).not.toHaveBeenCalled();
  });

  it("deletes a subtree and reloads the runtime after persistence", async () => {
    const refetchThread = vi.fn();

    await deleteStructuredMessage({
      mode: "from-here",
      conversationId: "conversation-1",
      messageId: "message-7",
      deleteCurrentMessage: vi.fn(),
      refetchThread,
    });

    expect(mocks.api).toHaveBeenCalledWith(
      "/v1/conversations/conversation-1/messages/delete-from",
      {
        method: "POST",
        body: JSON.stringify({ message_id: "message-7" }),
      },
    );
    expect(refetchThread).toHaveBeenCalledOnce();
    expect(mocks.api.mock.invocationCallOrder[0]).toBeLessThan(
      refetchThread.mock.invocationCallOrder[0]!,
    );
  });

  it("fails before mutation when the runtime cannot refetch", async () => {
    await expect(
      deleteStructuredMessage({
        mode: "from-here",
        conversationId: "conversation-1",
        messageId: "message-7",
        deleteCurrentMessage: vi.fn(),
      }),
    ).rejects.toThrow("不支持重新加载消息");

    expect(mocks.api).not.toHaveBeenCalled();
  });
});
