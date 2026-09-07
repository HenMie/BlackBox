import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { fetchConversationList } from "@/lib/conversations";
import { advanceSessionEpoch } from "@/lib/session-reset";

vi.mock("@/lib/api", () => ({ api: vi.fn() }));

describe("conversation pagination", () => {
  beforeEach(() => vi.mocked(api).mockReset());

  it("loads all Rust pages while preserving filters and encoding cursors", async () => {
    vi.mocked(api)
      .mockResolvedValueOnce({ items: [{ id: "first" }], has_more: true, next_cursor: "a+b=" })
      .mockResolvedValueOnce({ items: [{ id: "second" }], has_more: false, next_cursor: null });
    const filters = new URLSearchParams({ status_filter: "all", character_id: "character" });
    expect(await fetchConversationList(filters)).toEqual([{ id: "first" }, { id: "second" }]);
    const lastURL = new URL(vi.mocked(api).mock.calls[1][0], "http://test");
    expect(lastURL.searchParams.get("cursor")).toBe("a+b=");
    expect(lastURL.searchParams.get("character_id")).toBe("character");
    expect(filters.has("cursor")).toBe(false);
  });

  it("reports a broken pagination contract instead of returning a partial list", async () => {
    vi.mocked(api).mockResolvedValue({ items: [], has_more: true, next_cursor: null });
    await expect(fetchConversationList(new URLSearchParams())).rejects.toThrow("next cursor");
  });

  it("does not combine pages across account sessions", async () => {
    vi.mocked(api).mockImplementationOnce(async () => {
      advanceSessionEpoch();
      return { items: [{ id: "other-user" }], has_more: false, next_cursor: null };
    });
    await expect(fetchConversationList(new URLSearchParams())).rejects.toThrow();
  });
});
