import { api } from "@/lib/api";
import { assertSessionEpoch, getSessionEpoch } from "@/lib/session-reset";

type ConversationPage<T> = {
  items: T[];
  next_cursor: string | null;
  has_more: boolean;
};

export async function fetchConversationList<T>(filters: URLSearchParams): Promise<T[]> {
  const epoch = getSessionEpoch();
  const query = new URLSearchParams(filters);
  const items: T[] = [];
  while (true) {
    const page = await api<ConversationPage<T>>(`/v1/conversations?${query.toString()}`);
    assertSessionEpoch(epoch);
    items.push(...page.items);
    if (!page.has_more) return items;
    if (!page.next_cursor) throw new Error("Conversation page is missing its next cursor");
    query.set("cursor", page.next_cursor);
  }
}
