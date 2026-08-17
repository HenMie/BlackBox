import { api } from "@/lib/api";

export type MessageDeletionMode = "single" | "from-here";

export async function deleteStructuredMessage({
  mode,
  conversationId,
  messageId,
  deleteCurrentMessage,
  refetchThread,
}: {
  mode: MessageDeletionMode;
  conversationId: string;
  messageId: string;
  deleteCurrentMessage: () => void | Promise<void>;
  refetchThread?: () => Promise<void>;
}) {
  if (mode === "single") {
    await deleteCurrentMessage();
    return;
  }

  if (!refetchThread) {
    throw new Error("当前聊天运行时不支持重新加载消息，无法安全地从此处删除");
  }
  await api(`/v1/conversations/${conversationId}/messages/delete-from`, {
    method: "POST",
    body: JSON.stringify({ message_id: messageId }),
  });
  await refetchThread();
}
