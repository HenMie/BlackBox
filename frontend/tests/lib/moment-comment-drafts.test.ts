import { beforeEach, describe, expect, it, vi } from "vitest";
import { createMomentCommentDrafts } from "@/lib/moment-comment-drafts";

const scope = { server: "https://one.example/api", userId: "user", momentId: "moment" };
const create = (overrides = {}) => createMomentCommentDrafts(localStorage, { ...scope, ...overrides }, () => crypto.randomUUID());

describe("moment comment drafts", () => {
  beforeEach(() => localStorage.clear());

  it("recovers the same request, identity and text after reopening", () => {
    const store = create();
    store.edit("profile-a", " Original ");
    const intent = store.prepare("profile-a", "Alice");
    const reopened = create();
    expect(reopened.pending()).toEqual([intent]);
    expect(reopened.prepare("profile-a", "Renamed")).toEqual(intent);
    expect(intent.content).toBe("Original");
    reopened.confirm(intent);
    expect(reopened.pending()).toEqual([]);
    expect(reopened.readDraft("profile-a").text).toBe("");
  });

  it("a late success cannot erase newer text or another identity's draft", () => {
    const store = create();
    store.edit("a", "First");
    const first = store.prepare("a", "Alice");
    create().edit("a", "Second");
    store.edit("b", "Other identity");
    store.confirm(first);
    expect(store.readDraft("a").text).toBe("Second");
    expect(store.readDraft("b").text).toBe("Other identity");
  });

  it("isolates server, account and moment and preserves separate concurrent intents", () => {
    const store = create();
    store.edit("a", "First");
    const first = store.prepare("a", "Alice");
    const secondView = create();
    secondView.edit("a", "Second");
    const second = secondView.prepare("a", "Alice");
    expect(store.pending()).toEqual([first, second]);
    for (const other of [{ server: "https://two.example/api" }, { userId: "other" }, { momentId: "other" }]) {
      expect(create(other).pending()).toEqual([]);
      expect(create(other).readDraft("a").text).toBe("");
    }
    store.confirm(first);
    expect(secondView.pending()).toEqual([second]);
  });

  it("exposes corrupt storage without overwriting it", () => {
    const store = create();
    store.edit("a", "Original");
    const key = localStorage.key(0)!;
    localStorage.setItem(key, "invalid json");
    expect(() => store.edit("a", "New")).toThrow();
    expect(() => store.prepare("a", "Alice")).toThrow();
    expect(localStorage.getItem(key)).toBe("invalid json");
  });

  it("fails before yielding a request when persistence fails", () => {
    const store = create();
    store.edit("a", "Original");
    const failingStorage = { ...localStorage, getItem: localStorage.getItem.bind(localStorage),
      key: localStorage.key.bind(localStorage), length: localStorage.length,
      setItem: vi.fn(() => { throw new DOMException("Quota exceeded", "QuotaExceededError"); }),
      removeItem: localStorage.removeItem.bind(localStorage), clear: localStorage.clear.bind(localStorage) };
    const failing = createMomentCommentDrafts(failingStorage, scope, () => "intent");
    expect(() => failing.prepare("a", "Alice")).toThrow("Quota exceeded");
    expect(store.pending()).toEqual([]);
  });
});
