import { describe, it, expect, beforeEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useStickerPacks } from "@/hooks/use-stickers";

describe("useStickerPacks", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("fetches sticker packs on mount", async () => {
    const { result } = renderHook(() => useStickerPacks());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // MSW handler returns empty array for sticker packs
    expect(result.current.packs).toEqual([]);
    expect(result.current.error).toBeNull();
  });

  it("starts with loading true and empty packs", () => {
    const { result } = renderHook(() => useStickerPacks());

    expect(result.current.loading).toBe(true);
    expect(result.current.packs).toEqual([]);
  });

  it("transitions from loading to loaded", async () => {
    const { result } = renderHook(() => useStickerPacks());

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.loading).toBe(false);
  });

  it("refresh reloads packs", async () => {
    const { result } = renderHook(() => useStickerPacks());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    await act(async () => {
      await result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.packs).toEqual([]);
  });

  it("exposes createPack and deletePack callbacks", async () => {
    const { result } = renderHook(() => useStickerPacks());

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(typeof result.current.createPack).toBe("function");
    expect(typeof result.current.deletePack).toBe("function");
  });
});
