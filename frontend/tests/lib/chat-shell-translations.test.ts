import { describe, expect, it } from "vitest";

import en from "../../messages/en.json";
import zhCN from "../../messages/zh-CN.json";

const requiredKeys = {
  nav: [
    "chat",
    "friends",
    "discovery",
    "settings",
    "accountMenu",
    "brandTagline",
    "expandNavigation",
    "collapseNavigation",
  ],
  chat: [
    "inputPlaceholder",
    "composerTools",
    "conversationMenu",
    "conversationProfile",
    "characterSettings",
  ],
  contacts: [
    "recentTitle",
    "searchConversationPlaceholder",
    "noSearchResults",
    "newConversationDesc",
    "profileRequired",
    "selectCharacter",
    "selectProfile",
    "startConversation",
  ],
  friends: [
    "title",
    "selectFriend",
    "characterSettings",
    "searchLabel",
    "searchPlaceholder",
    "noSearchResults",
    "emptyTitle",
    "emptyDescription",
    "friendActions",
  ],
} as const;

describe.each([
  ["en", en],
  ["zh-CN", zhCN],
])("chat shell translations for %s", (_locale, messages) => {
  it.each(Object.entries(requiredKeys))("defines every %s key", (namespace, keys) => {
    const section = messages[namespace as keyof typeof requiredKeys] as Record<string, unknown>;

    for (const key of keys) {
      expect(section[key], `${namespace}.${key}`).toEqual(expect.any(String));
      expect(section[key], `${namespace}.${key}`).not.toBe("");
    }
  });
});
